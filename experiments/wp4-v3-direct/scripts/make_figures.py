#!/usr/bin/env python3
"""s11 (local, read-only on the data, CPU): figures of the WP4 v3 results doc (/paper-figure, format png).

    <venv with matplotlib 3.11.2 + numpy 2.5.5>/bin/python scripts/make_figures.py [--only NAME ...]

Inputs are only products that s10 checked (no run is re-scored, no verdict is re-judged; verdict words are read from the
step tables):
  refine-logs/s03_fig_data/fig1_displacements.json, fig2_branch_diffs.json, refine-logs/s03_tables.json (experiment 1)
  refine-logs/s06_tables.json (main 3a), s07_tables.json (experiment 2), s07b_tables.json (O12)
  remote-mirror/outputs/{fr1,fr3}/traj/<cell>_robust/eval_v3/edges.json (Robust edge median / p90 per run; = tool outputs)
  remote-mirror/outputs/s05/r0_report.json (R0)
  refine-logs/s09_test_tables.json (only for fig_val_test, the one test figure)
  remote-mirror/docs/figures/renders/*.png + renders.json (fig_renders; written by scripts/s11_renders.py on tool with the
  bundle's own render calls) and, for the PSNR labels, the stored per-view val metrics of those models
  (remote-mirror/outputs/fr1/runs/<run>/eval_v3/val_metrics.json, branch U; outputs/s07b/fr1/<run>/eval/val_metrics.json,
  branch R)
Writes figures/<name>.png (300 dpi), figures/data/figure_numbers.json (every drawn element read back from the matplotlib
artists, each with a gid; PNG and input sha256) and figures/data/captions.json (EN + ZH caption templates, the values
that fill them and the filled text).  scripts/figure_asserts.py recomputes every value independently.
"""
import argparse
import hashlib
import io
import json
import math
import statistics as stt
import sys

if not __debug__:
    sys.exit("refusing to run under python -O: the checks in this script are assert statements")
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                                  # noqa: E402
from matplotlib.collections import LineCollection, PathCollection               # noqa: E402
from matplotlib.image import AxesImage                                           # noqa: E402
from matplotlib.lines import Line2D                                              # noqa: E402
from matplotlib.markers import MarkerStyle                                       # noqa: E402
from matplotlib.patches import Patch, Rectangle                                  # noqa: E402
from matplotlib.text import Text                                                 # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RL = ROOT / "refine-logs"
O = ROOT / "remote-mirror" / "outputs"
FIG = ROOT / "figures"
FIGS = ["fig_exp1_offsets", "fig_exp1_branches", "fig_main_psnr", "fig_main_traj", "fig_o12", "fig_exp2", "fig_r0",
        "fig_val_test", "fig_renders"]
SC = ("fr1", "fr3")
COND4 = ["clean", "rot", "trans", "mixed"]
CLS = {"clean": "Clean", "rot": "Rot L5", "trans": "Trans L5", "mixed": "Mixed"}
CLONG = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "mixed": "Mixed"}
E1C = ["Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4", "Exposure L5"]
E1S = {"Clean": "Clean", "Rotation L5": "Rot L5", "Translation L5": "Trans L5", "Scale L4": "Scale L4",
       "Yaw L4": "Yaw L4", "Exposure L5": "Exp L5"}
MINUS = "−"
# Okabe-Ito (colour-blind safe); every series also has its own marker
C_BLACK, C_ORANGE, C_SKY, C_GREEN, C_YELLOW, C_BLUE, C_VERM, C_PURPLE, C_GREY = (
    "#000000", "#e69f00", "#56b4e9", "#009e73", "#f0e442", "#0072b2", "#d55e00", "#cc79a7", "#999999")
METHOD_STYLE = {"frozen": (C_BLACK, "o"), "nf": (C_VERM, "D"), "robust": (C_BLUE, "s"), "uniform": (C_ORANGE, "^")}
MNAME = {"frozen": "Frozen", "nf": "NF", "robust": "Robust", "uniform": "Uniform (trajectory only)"}
BRANCH_STYLE = {"U": (C_BLACK, "o"), "T": (C_ORANGE, "D"), "R": (C_BLUE, "s"), "S": (C_PURPLE, "^")}
SCENE_MARK = {"fr1": "o", "fr3": "s"}
THR = {"psnr": 0.3, "cm": 0.3}           # §5.3 magnitudes (DECISIONS S3), drawn as bands only
VWORD = {"成立": "holds", "方向一致但在噪声内": "within noise", "不稳定": "unstable"}
DIRW = {"minuend better": "1st better", "minuend worse": "1st worse"}

plt.rcParams.update({
    "font.size": 8, "font.family": "serif", "font.serif": ["DejaVu Serif"], "axes.labelsize": 8, "axes.titlesize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7, "figure.dpi": 300, "savefig.dpi": 300,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.05, "axes.spines.top": False, "axes.spines.right": False,
    "mathtext.fontset": "dejavuserif", "path.simplify": False, "axes.axisbelow": True})

INPUTS = {}
IMGSRC = {}   # image gid -> sha256 of the PNG file it was read from


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def J(p):
    p = Path(p)
    INPUTS[str(p.resolve().relative_to(ROOT))] = sha(p)
    with open(p) as f:
        return json.load(f)


def fx(v, d, sign=False):
    s = (("%+." if sign else "%.") + str(d) + "f") % v
    if s.startswith("-"):
        s = MINUS + s[1:]
    if sign and float(s.replace(MINUS, "-")) == 0:
        s = "±" + s[1:]
    return s


def nrm(v):
    return math.sqrt(sum(x * x for x in v))


def med(x):
    return stt.median(x)


def vlabel(m):
    """short label of a step-table metric block: word (+ direction) — never re-judged here"""
    w = VWORD[m["verdict"]]
    if m["verdict"] == "不稳定":
        return w
    d = m.get("direction") or ("minuend better" if m.get("sign", 0) > 0 else "minuend worse")
    return "%s, %s" % (w, DIRW[d])


# ------------------------------------------------------------------ artist dump (as WP4 v2 s08)
def color_hex(c):
    return matplotlib.colors.to_hex(c, keep_alpha=False)


MARKERS = ("o", "s", "D", "^", "v", "P", "X", "*", "<", ">", "x", "|", "_")


def marker_name(coll):
    v = coll.get_paths()[0].vertices
    for name in MARKERS:
        ms = MarkerStyle(name)
        ref = ms.get_path().transformed(ms.get_transform()).vertices
        if ref.shape == v.shape and abs(ref - v).max() < 1e-9:
            return name
    return "?"


def tr_kind(a, ax):
    t = a.get_data_transform() if isinstance(a, Rectangle) else a.get_transform()
    for name, cands in (("data", [ax.transData]), ("axes", [ax.transAxes]),
                        ("yaxis", [ax.get_yaxis_transform(), ax.get_yaxis_transform(which="grid")]),
                        ("xaxis", [ax.get_xaxis_transform(), ax.get_xaxis_transform(which="grid")])):
        if any(t is c_ or t == c_ for c_ in cands):
            return name
    return "other"


def dump(fig):
    fig.canvas.draw()
    out = {}

    def put(g, v):
        assert g not in out, "duplicate gid %s" % g
        out[g] = v

    tick_ids = set()
    for i, ax in enumerate(fig.axes):
        x0, x1 = sorted(ax.get_xlim())
        y0, y1 = sorted(ax.get_ylim())
        put("axes|%d" % i, {"type": "axes", "xlim": [float(v) for v in ax.get_xlim()], "ylim": [float(v) for v in ax.get_ylim()],
                            "xscale": ax.get_xscale(), "yscale": ax.get_yscale(), "xlabel": ax.get_xlabel(),
                            "ylabel": ax.get_ylabel(), "title": ax.get_title(), "gid": ax.get_gid() or "",
                            "axison": bool(ax.axison)})
        for axis, lo, hi in (("x", x0, x1), ("y", y0, y1)):
            ax_ = ax.xaxis if axis == "x" else ax.yaxis
            for t in ax_.get_ticklabels(which="both"):
                tick_ids.add(id(t))
            vis = [(float(p), t.get_text()) for p, t in zip(ax_.get_majorticklocs(), ax_.get_ticklabels())
                   if lo - 1e-9 * max(1, abs(lo)) <= p <= hi + 1e-9 * max(1, abs(hi))] if ax.axison else []
            put("%sticks|%d" % (axis, i), {"type": "ticks", "pos": [v[0] for v in vis], "labels": [v[1] for v in vis]})
        for a in ax.get_children():
            g = a.get_gid()
            if not g:
                if (isinstance(a, (PathCollection, LineCollection))
                        or (isinstance(a, Line2D) and a.get_visible())
                        or (isinstance(a, Rectangle) and a is not ax.patch and a.get_visible())
                        or (isinstance(a, Text) and a.get_visible() and a.get_text().strip()
                            and a not in (ax.title, ax._left_title, ax._right_title, ax.xaxis.label, ax.yaxis.label))):
                    raise AssertionError("artist without gid in axes %d: %r" % (i, a))
                continue
            if isinstance(a, Line2D):
                put(g, {"type": "line", "x": [float(v) for v in a.get_xdata()], "y": [float(v) for v in a.get_ydata()],
                        "color": color_hex(a.get_color()), "ls": str(a.get_linestyle()), "ax": i, "tr": tr_kind(a, ax)})
            elif isinstance(a, PathCollection):
                fc = a.get_facecolor()
                put(g, {"type": "points", "xy": [[float(p[0]), float(p[1])] for p in a.get_offsets()],
                        "edge": color_hex(a.get_edgecolor()[0]) if len(a.get_edgecolor()) else "none",
                        "face": color_hex(fc[0]) if len(fc) else "none", "marker": marker_name(a), "ax": i})
            elif isinstance(a, LineCollection):
                put(g, {"type": "segments", "segs": [[[float(p[0]), float(p[1])] for p in s] for s in a.get_segments()],
                        "ax": i})
            elif isinstance(a, Rectangle):
                put(g, {"type": "rect", "x": float(a.get_x()), "y": float(a.get_y()), "w": float(a.get_width()),
                        "h": float(a.get_height()), "face": color_hex(a.get_facecolor()), "ax": i, "tr": tr_kind(a, ax)})
            elif isinstance(a, AxesImage):
                put(g, {"type": "image", "shape": [int(v) for v in a.get_array().shape], "src_sha256": IMGSRC[g],
                        "ax": i})
            elif isinstance(a, Text):
                put(g, {"type": "text", "text": a.get_text(), "x": float(a.get_position()[0]),
                        "y": float(a.get_position()[1]), "coords": tr_kind(a, ax), "ax": i})
    for t in fig.texts:
        assert t.get_gid(), "figure text without gid: %r" % t.get_text()[:40]
        put(t.get_gid(), {"type": "text", "text": t.get_text(), "x": float(t.get_position()[0]),
                          "y": float(t.get_position()[1]), "coords": "figure", "ax": None})
    legs = list(fig.legends) + [ax.get_legend() for ax in fig.axes if ax.get_legend()]
    for i, lg in enumerate(legs):
        put("legend|%d" % i, {"type": "legend", "labels": [t.get_text() for t in lg.get_texts()]})
    seen = set()
    texts = []                          # every visible non-tick text object once (duplicates kept: counts are checked)
    for t in fig.findobj(Text):
        if id(t) in seen or not t.get_visible() or not t.get_text().strip() or id(t) in tick_ids:
            continue
        seen.add(id(t))
        texts.append(t.get_text())
    texts.sort()
    put("alltext", {"type": "alltext", "texts": texts})
    return out


# ------------------------------------------------------------------ drawing helpers (every artist gets a gid)
def pts(ax, xs, ys, gid, color, marker, open_=False, s=14, lw=0.8, z=3, alpha=1.0):
    return ax.scatter(list(xs), list(ys), s=s, marker=marker, facecolors="white" if open_ else color, edgecolors=color,
                      linewidths=lw, zorder=z, gid=gid, alpha=alpha)


def dash(ax, x, y, w, gid, color, lw=1.6, z=4):
    ax.add_line(Line2D([x - w / 2, x + w / 2], [y, y], color=color, lw=lw, zorder=z, gid=gid, solid_capstyle="butt"))


def hline(ax, y, gid, color="#444444", ls="-", lw=0.6, z=1):
    ax.axhline(y, color=color, ls=ls, lw=lw, zorder=z, gid=gid)


def band(ax, lo, hi, gid, color="#e0e0e0", z=0):
    r = ax.axhspan(lo, hi, color=color, lw=0, zorder=z)
    r.set_gid(gid)


def tx(ax, x, y, s, gid, **kw):
    kw.setdefault("fontsize", 6)
    return ax.text(x, y, s, gid=gid, **kw)


def cats(ax, labels, rot=0):
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=rot)
    ax.set_xlim(-0.6, len(labels) - 0.4)


def tag(ax, s):
    ax.text(-0.01, 1.02, s, transform=ax.transAxes, ha="right", va="bottom", fontsize=8, fontweight="bold",
            gid="tag|%s" % s)


def handles(items):
    return [Line2D([], [], color=c, marker=m, ls="none", ms=4.5, mfc="white" if o else c, label=l) for l, c, m, o in items]


# ------------------------------------------------------------------ data
class Data:
    def __init__(self, test=False):
        self.f1 = J(RL / "s03_fig_data" / "fig1_displacements.json")
        self.f2 = J(RL / "s03_fig_data" / "fig2_branch_diffs.json")
        self.s03 = J(RL / "s03_tables.json")
        self.s06 = J(RL / "s06_tables.json")
        self.s07 = J(RL / "s07_tables.json")
        self.s07b = J(RL / "s07b_tables.json")
        self.r0 = J(O / "s05" / "r0_report.json")
        self.edges = {}
        for s in SC:
            for t in self.s06["trajectory_only"]:
                if t["scene"] == s and t["cond"] in COND4:
                    run = "%s_k%d_robust" % (t["base"], t["k"])
                    self.edges[run] = J(O / s / "traj" / run / "eval_v3" / "edges.json")
        self.test = J(RL / "s09_test_tables.json") if test else None

    def renders(self):
        """loaded only by fig_renders (its inputs are recorded when it is drawn)"""
        R = ROOT / "remote-mirror" / "docs" / "figures" / "renders"
        rec = J(R / "renders.json")
        stored = {}
        for c in COND4:
            run = RCOND[c]
            for m in ("frozen", "nf", "robust"):
                stored[(c, m)] = J(O / "fr1" / "runs" / ("%s_k3_%s" % (run, m)) / "eval_v3" / "val_metrics.json")["branches"]["U"]
            stored[(c, "nf_R")] = J(O / "s07b" / "fr1" / ("%s_k3_nf" % run) / "eval" / "val_metrics.json")["branches"]["R"]
        return R, rec, stored


CAPS = {}     # name -> {"en": template, "zh": template, "values": {...}}


def caption(name, en, zh, **values):
    CAPS[name] = {"en": en, "zh": zh, "values": values,
                  "text": {"en": en.format(**values), "zh": zh.format(**values)}}


# ------------------------------------------------------------------ figure 1: experiment 1, displacements
POS1 = [("H", 1), ("H", 2), ("HE", 1), ("HE", 2)]
A_STYLE = {"AT": (C_ORANGE, "D"), "AR": (C_BLUE, "s"), "AS": (C_PURPLE, "^")}


def fig_exp1_offsets(D):
    models = {(m["scene"], m["condition"], m["method"], m["k"]): m for m in D.f1["models"]}
    assert len(models) == 48 == len(D.f1["models"])
    fig, axs = plt.subplots(2, 6, figsize=(7.2, 4.2), sharey=True)
    ymax = 0
    for i, s in enumerate(SC):
        for j, c in enumerate(E1C):
            ax = axs[i, j]
            for p, (meth, k) in enumerate(POS1):
                m = models[(s, c, meth, k)]
                nd = [nrm(v) for v in m["d_cm"]]
                n = len(nd)
                assert n == len(m["names"])
                xs = [p - 0.34 + 0.68 * q / (n - 1) for q in range(n)]
                pts(ax, xs, nd, "d|%s|%s|%s|k%d" % (s, c, meth, k), C_GREY, "o", s=0.5, lw=0, z=2)
                ymax = max(ymax, max(nd))
                for key, vec in (("AT", m["t_hat_T_cm"]), ("AR", m["A_R_t_cm"]), ("AS", m["A_S_t_cm"])):
                    col, mk = A_STYLE[key]
                    pts(ax, [p], [nrm(vec)], "%s|%s|%s|%s|k%d" % (key, s, c, meth, k), col, mk, s=16, lw=0.7, z=4)
            ax.set_xticks(range(4))
            ax.set_xticklabels(["H k1", "H k2", "HE k1", "HE k2"], rotation=90, fontsize=6)
            ax.set_xlim(-0.55, 3.55)
            if i == 0:
                ax.set_title(E1S[c])
            if j == 0:
                ax.set_ylabel("%s: displacement (cm)" % s)
    axs[0, 0].set_ylim(0, math.ceil(ymax * 1.04))
    fig.legend(handles=handles([("per-frame ‖d_i‖ (frames in order)", C_GREY, "o", False),
                                ("‖t̂‖ of A_T", C_ORANGE, "D", False), ("‖t_R‖ of A_R", C_BLUE, "s", False),
                                ("‖t_S‖ of A_S (first frame)", C_PURPLE, "^", False)]),
               loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    off = {}
    for m in D.f1["models"]:
        off.setdefault((m["method"], m["scene"], m["condition"]), []).append(nrm(m["t_hat_T_cm"]))
    cm = [med(v) for v in off.values()]
    caption("fig_exp1_offsets",
            "Experiment 1 (val; historical model; poses read back through the old (clean-derived) `norm.json` metric "
            "conversion; GT not used to estimate U/T/R/S). Grey: per-frame displacement ‖d_i‖ = ‖C(X_i) − C(P_i)‖ of the "
            "{n1} (fr1) / {n3} (fr3) training cameras of each of the {nm} H / HE models (k1, k2), frames in order from left "
            "to right inside each strip; markers: translation of the GT-free whole-map transforms A_T (‖t̂‖), A_R (‖t_R‖) "
            "and A_S (‖t_S‖, first-frame alignment). Per-cell medians of ‖t̂‖ over k1, k2 range from {tmin} to {tmax} cm.",
            "实验一（val；历史模型；位姿经旧的（由 clean 推出的）`norm.json` 米制换算读回；GT 不用于估计 U/T/R/S）。灰点：{nm} 个 "
            "H / HE 模型（k1、k2）各自 {n1}（fr1）/ {n3}（fr3）个训练相机的逐帧位移 ‖d_i‖ = ‖C(X_i) − C(P_i)‖，每一条内从左到右按帧序；"
            "标记：无 GT 整图变换 A_T（‖t̂‖）、A_R（‖t_R‖）和 A_S（‖t_S‖，首帧对齐）的平移。按格（k1、k2 的中位数）‖t̂‖ 在 {tmin} 到 "
            "{tmax} cm 之间。",
            n1=len(models[("fr1", "Clean", "H", 1)]["d_cm"]), n3=len(models[("fr3", "Clean", "H", 1)]["d_cm"]),
            nm=len(D.f1["models"]), tmin=fx(min(cm), 2), tmax=fx(max(cm), 2))
    return fig


# ------------------------------------------------------------------ figure 2: experiment 1, branches
OFF_K = {("H", 1): -0.05, ("H", 2): -0.05, ("HE", 1): 0.05, ("HE", 2): 0.05}


def fig_exp1_branches(D):
    f2 = {(m["scene"], m["condition"], m["method"], m["k"]): m for m in D.f2["models"]}
    s3 = {(m["scene"], m["condition"], m["method"], m["k"]): m for m in D.s03["models"] if m["method"] in ("H", "HE")}
    assert len(f2) == 48 == len(s3)
    fig, axs = plt.subplots(5, 2, figsize=(7.2, 9.8), sharex=True, sharey="row")
    rows = [("dpsnr", ["T", "R", "S"], "branch − U\nPSNR (dB)"), ("rp00", ["R"], "R − old P00\nPSNR (dB)"),
            ("centre", ["U", "T", "R", "S"], "unaligned centre\nRMSE (cm)"),
            ("dmae", ["T", "R", "S"], "common-support\nΔMAE vs U (mm)"), ("dcov", ["T", "R", "S"], "depth coverage\nchange vs U (pp)")]
    for i, (row, brs, ylab) in enumerate(rows):
        for j, s in enumerate(SC):
            ax = axs[i, j]
            hline(ax, 0, "zero|%s|%s" % (row, s))
            if row == "dpsnr":
                hline(ax, 0.3, "g1|%s" % s, color=C_VERM, ls="--", lw=0.8)
                tx(ax, 5.45, 0.3, "G1: 0.3 dB", "g1lab|%s" % s, ha="right", va="bottom", color=C_VERM)
            if row == "rp00":
                r = ax.axvspan(1.5, 4.5, color="#f2e6d0", lw=0, zorder=0)
                r.set_gid("biased|%s" % s)
                tx(ax, 3.62, 0.97, "input biased:\nR can only return\nto the input frame", "biasedlab|%s" % s,
                   transform=ax.get_xaxis_transform(), ha="center", va="top")
            nb = len(brs)
            for bi, b in enumerate(brs):
                bo = (bi - (nb - 1) / 2) * 0.22
                col, mk = BRANCH_STYLE[b]
                for meth in ("H", "HE"):
                    xs, ys = [], []
                    for ci, c in enumerate(E1C):
                        for k in (1, 2):
                            m, q = f2[(s, c, meth, k)], s3[(s, c, meth, k)]
                            v = {"dpsnr": lambda: m["%s-U" % b], "rp00": lambda: q["R-P00"],
                                 "centre": lambda: m["centre_rmse_cm"][b], "dmae": lambda: m["cs_dmae_mm"][b],
                                 "dcov": lambda: 100 * (m["depth_cov"][b] - m["depth_cov"]["U"])}[row]()
                            xs.append(ci + bo + OFF_K[(meth, k)])
                            ys.append(v)
                    pts(ax, xs, ys, "%s|%s|%s|%s" % (row, s, b, meth), col, mk, open_=(meth == "HE"), s=9, lw=0.7)
                if row == "dpsnr":
                    for ci, c in enumerate(E1C):
                        mv = med([f2[(s, c, "H", k)]["%s-U" % b] for k in (1, 2)])
                        dash(ax, ci + bo, mv, 0.2, "medH|%s|%s|%s" % (s, c, b), col)
            if i == 0:
                ax.set_title(s)
            if j == 0:
                ax.set_ylabel(ylab)
            tag(ax, "abcdefghij"[2 * i + j])
    for ax in axs[-1]:
        cats(ax, [E1S[c] for c in E1C], rot=30)
    items = [("branch %s" % b, BRANCH_STYLE[b][0], BRANCH_STYLE[b][1], False) for b in "UTRS"] + [
        ("H model (filled)", C_GREY, "o", False), ("HE model (open)", C_GREY, "o", True), ("H median (G1 input)", C_GREY, "_", False)]
    fig.legend(handles=handles(items), loc="lower center", ncol=7, frameon=False, bbox_to_anchor=(0.5, -0.01), fontsize=6)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    g1c = [c for c in ("Clean", "Rotation L5", "Translation L5")
           if all(max(med([f2[(s, c, "H", k)]["T-U"] for k in (1, 2)]), med([f2[(s, c, "H", k)]["R-U"] for k in (1, 2)])) >= 0.3
                  for s in SC)]
    rp = [s3[(s, c, mt, k)]["R-P00"] for s in SC for c in ("Translation L5", "Scale L4", "Yaw L4") for mt in ("H",)
          for k in (1, 2)]
    rp_cells = [med([s3[(s, c, "H", k)]["R-P00"] for k in (1, 2)]) for s in SC for c in ("Translation L5", "Scale L4", "Yaw L4")]
    caption("fig_exp1_branches",
            "Experiment 1 (val; historical model; poses read back through the old (clean-derived) `norm.json` metric "
            "conversion; GT not used to estimate U/T/R/S): per model (H filled, HE open; k1, k2) (a, b) PSNR of the "
            "branches T, R, S minus in-place U with the H medians (dashes) and the G1 magnitude 0.3 dB; (c, d) R minus the "
            "old GT-aligned P00: on the conditions whose input is biased (shaded: Translation L5, Scale L4, Yaw L4) the H "
            "medians of R − P00 are all negative (down to {rpmin} dB), because a GT-free transform can only return the map "
            "to the input coordinate frame; (e, f) unaligned centre RMSE of the training cameras per branch; (g, h) "
            "common-support depth MAE change against U; (i, j) depth coverage change against U. G1 fires on {g1n} of the "
            "three G1 conditions.",
            "实验一（val；历史模型；位姿经旧的（由 clean 推出的）`norm.json` 米制换算读回；GT 不用于估计 U/T/R/S）：逐模型（H 实心，"
            "HE 空心；k1、k2）(a, b) 分支 T、R、S 减原位 U 的 PSNR，短横为 H 中位数，虚线为 G1 幅度 0.3 dB；(c, d) R 减旧的 GT 对齐 "
            "P00：在输入本身有偏差的条件上（阴影：Translation L5、Scale L4、Yaw L4）R − P00 的 H 中位数全部为负（最低 {rpmin} dB），"
            "因为无 GT 的变换只能把地图移回输入坐标系；(e, f) 各分支训练相机的未对齐中心 RMSE；(g, h) 公共支撑深度 MAE 相对 U 的变化；"
            "(i, j) 深度覆盖率相对 U 的变化。三个 G1 条件中有 {g1n} 个满足 G1。",
            rpmin=fx(min(rp_cells), 2, True), g1n=len(g1c))
    assert max(rp_cells) < 0 and len(rp) == 12
    return fig


# ------------------------------------------------------------------ main 3a helpers
OFF3 = {"frozen": -0.25, "nf": 0.0, "robust": 0.25}
OFF4 = {"frozen": -0.3, "nf": -0.1, "robust": 0.1, "uniform": 0.3}
CMP6 = [("robust-nf", "Robust − NF"), ("robust-frozen", "Robust − Frozen"), ("nf-frozen", "NF − Frozen")]


def method_panel(ax, D, s, field, off, gidp):
    runs = D.s06["runs"]
    for meth, o in off.items():
        col, mk = METHOD_STYLE[meth]
        xs, ys = [], []
        for ci, c in enumerate(COND4):
            if meth == "uniform":
                rr = sorted([t for t in D.s06["trajectory_only"] if t["scene"] == s and t["cond"] == c], key=lambda t: t["k"])
                v = [t["uniform"][field] for t in rr]
            else:
                rr = sorted([r for r in runs if r["scene"] == s and r["cond"] == c and r["method"] == meth], key=lambda r: r["k"])
                v = [r[field] for r in rr]
            assert [r["k"] for r in rr] == [3, 4, 5], (s, c, meth)
            xs += [ci + o] * 3
            ys += v
            dash(ax, ci + o, med(v), 0.18, "%smed|%s|%s|%s" % (gidp, s, c, meth), col)
        pts(ax, xs, ys, "%s|%s|%s" % (gidp, s, meth), col, mk, open_=(meth == "uniform"), s=10, lw=0.7)
    cats(ax, [CLS[c] for c in COND4])


def verdict_strip(ax, D, metric, unit_d, gidp):
    ax.set_axis_off()
    ax.set_xlim(-0.6 - 1.3, 3.6)
    ax.set_ylim(-len(CMP6) + 0.4, 0.8)
    for ri, (key, name) in enumerate(CMP6):
        tx(ax, -1.9, -ri, name, "%srow|%s" % (gidp, key), ha="left", va="center", fontsize=6.5)
        for ci, c in enumerate(COND4):
            m = D.s06["comparisons"]["%s|%s" % (key, c)][metric]
            s = "%s\nfr1 %s / fr3 %s" % (vlabel(m), fx(m["medians"]["fr1"], unit_d, True), fx(m["medians"]["fr3"], unit_d, True))
            tx(ax, ci, -ri, s, "%s|%s|%s" % (gidp, key, c), ha="center", va="center", fontsize=5.6)
    for ci, c in enumerate(COND4):
        tx(ax, ci, 0.62, CLS[c], "%scol|%s" % (gidp, c), ha="center", va="center", fontsize=6.5, fontweight="bold")


def fig_main_psnr(D):
    fig = plt.figure(figsize=(7.2, 4.9))
    gs = fig.add_gridspec(2, 2, height_ratios=[2.5, 1.35], hspace=0.28, wspace=0.18)
    a1 = fig.add_subplot(gs[0, 0])
    a2 = fig.add_subplot(gs[0, 1], sharey=a1)
    for ax, s in ((a1, "fr1"), (a2, "fr3")):
        method_panel(ax, D, s, "U_psnr", OFF3, "psnr")
        ax.set_title(s)
    a1.set_ylabel("val PSNR at the given pose, U (dB)")
    tag(a1, "a")
    tag(a2, "b")
    a1.legend(handles=handles([(MNAME[m], METHOD_STYLE[m][0], METHOD_STYLE[m][1], False) for m in OFF3]
                              + [("median over k3–k5 (dash)", C_GREY, "_", False)]), loc="upper right", frameon=False,
              fontsize=6)
    av = fig.add_subplot(gs[1, :])
    verdict_strip(av, D, "psnr", 3, "vpsnr")
    tag(av, "c")
    c = D.s06["comparisons"]
    nh = [k for k in COND4 if c["robust-nf|%s" % k]["psnr"]["verdict"] == "成立" and c["robust-nf|%s" % k]["psnr"]["sign"] == 1]
    lo = min(min(c["robust-nf|%s" % k]["psnr"]["medians"].values()) for k in COND4)
    hi = max(max(c["robust-nf|%s" % k]["psnr"]["medians"].values()) for k in COND4)
    rf = c["robust-frozen|clean"]["psnr"]["medians"]
    caption("fig_main_psnr",
            "Main experiment 3a (val, branch U = rendered at the given test pose, neutral exposure): PSNR of Frozen, NF and "
            "Robust per seed (k3, k4, k5; markers) and their median (dash) in (a) fr1 and (b) fr3. (c) Frozen §5.3 verdicts "
            "read from the step table, with the per-scene medians of the paired differences (dB). Robust − NF holds (Robust "
            "better) in {nh} of 4 conditions ({lo} to {hi} dB); on Clean Robust is worse than Frozen ({rf1} / {rf3} dB).",
            "主实验 3a（val，分支 U = 在给定 test 位姿处渲染，中性曝光）：Frozen、NF、Robust 的 PSNR，每个种子一个标记（k3、k4、k5），"
            "短横为中位数，(a) fr1，(b) fr3。(c) 取自步骤表的冻结 §5.3 判定，附配对差的各场景中位数（dB）。Robust − NF 在 4 个条件中的 "
            "{nh} 个成立（Robust 更好，{lo} 到 {hi} dB）；在 Clean 上 Robust 差于 Frozen（{rf1} / {rf3} dB）。",
            nh=len(nh), lo=fx(lo, 3, True), hi=fx(hi, 3, True), rf1=fx(rf["fr1"], 3, True), rf3=fx(rf["fr3"], 3, True))
    return fig


def fig_main_traj(D):
    fig = plt.figure(figsize=(7.2, 9.0))
    gs = fig.add_gridspec(4, 2, height_ratios=[2.2, 2.2, 1.35, 1.6], hspace=0.42, wspace=0.2)
    axc = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])]
    axr = [fig.add_subplot(gs[1, 0], sharex=axc[0]), fig.add_subplot(gs[1, 1], sharex=axc[1])]
    axc[1].sharey(axc[0])
    axr[1].sharey(axr[0])
    for j, s in enumerate(SC):
        method_panel(axc[j], D, s, "centre_rmse_cm", OFF4, "centre")
        method_panel(axr[j], D, s, "rot_err_mean_deg", OFF4, "rot")
        axc[j].set_title(s)
    axc[0].set_ylabel("unaligned centre RMSE (cm)")
    axr[0].set_ylabel("rotation error (°)")
    for ax, t in zip(axc + axr, "abcd"):
        tag(ax, t)
    axc[0].legend(handles=handles([(MNAME[m], METHOD_STYLE[m][0], METHOD_STYLE[m][1], m == "uniform") for m in OFF4]),
                  loc="upper left", frameon=False, fontsize=6)
    av = fig.add_subplot(gs[2, :])
    verdict_strip(av, D, "centre_rmse_cm", 3, "vcentre")
    tag(av, "e")
    # Robust edges per scene and seed (condition-independent: same in every condition, checked in figure_asserts)
    ae = fig.add_subplot(gs[3, 0])
    ar = fig.add_subplot(gs[3, 1])
    xt, xl = [], []
    for si, s in enumerate(SC):
        for ki, k in enumerate((3, 4, 5)):
            e = D.edges["%s_clean_k%d_robust" % (s, k)]
            x = si * 4 + ki
            xt.append(x)
            xl.append("%s k%d" % (s, k))
            pts(ae, [x], [e["trans_err_cm"]["median"]], "emed|%s|k%d" % (s, k), C_BLUE, "s", s=14)
            pts(ae, [x], [e["trans_err_cm"]["p90"]], "ep90|%s|k%d" % (s, k), C_BLUE, "s", open_=True, s=14)
            pts(ar, [x], [e["rot_err_deg"]["median"]], "rmed|%s|k%d" % (s, k), C_BLUE, "s", s=14)
            pts(ar, [x], [e["rot_err_deg"]["p90"]], "rp90|%s|k%d" % (s, k), C_BLUE, "s", open_=True, s=14)
            tx(ae, x, 1.0, "%d/%d\n%s %%" % (e["n_accepted"], e["n_candidate_edges"],
                                             fx(100 * e["n_accepted"] / e["n_candidate_edges"], 1)),
               "acc|%s|k%d" % (s, k), transform=ae.get_xaxis_transform(), ha="center", va="bottom", fontsize=5.3)
    for ax, lab, t in ((ae, "Robust edge error,\ntranslation (cm)", "f"), (ar, "Robust edge error,\nrotation (°)", "g")):
        ax.set_xticks(xt)
        ax.set_xticklabels(xl, rotation=30, fontsize=6)
        ax.set_xlim(-0.6, 6.6)
        ax.set_ylim(0, None)
        ax.set_ylabel(lab, fontsize=6.5)
        tag(ax, t)
    ae.set_ylim(0, 1.3 * max(D.edges[r]["trans_err_cm"]["p90"] for r in D.edges))
    ar.legend(handles=handles([("median", C_BLUE, "s", False), ("90th percentile", C_BLUE, "s", True)]), loc="upper right",
              frameon=False, fontsize=6)
    c = D.s06["comparisons"]
    tj = D.s06["trajectory_only"]
    rob = [med([t["robust"]["centre_rmse_cm"] for t in tj if t["scene"] == s and t["cond"] == c]) for s in SC for c in COND4]
    uni = [med([t["uniform"]["centre_rmse_cm"] for t in tj if t["scene"] == s and t["cond"] == c]) for s in SC for c in COND4]
    caption("fig_main_traj",
            "Main experiment 3a (val): (a, b) unaligned camera-centre RMSE and (c, d) mean rotation error of the training "
            "cameras per seed (markers) and median (dash); Frozen keeps the input poses X, Uniform is the same pose graph "
            "with equal weights and no RANSAC and is scored on the trajectory only (open triangles). (e) Frozen §5.3 "
            "verdicts of the centre RMSE (step table) with per-scene medians (cm). (f, g) Robust's accepted edges per scene "
            "and seed (accepted / candidate, rate) with the median and 90th percentile of the edge error against the "
            "reference; the edges are the same in every condition of a scene and seed. Over the four core conditions, the "
            "scene-and-condition medians of the centre RMSE (k3–k5) are {rmin} to {rmax} cm for Robust and {umin} to {umax} cm for Uniform.",
            "主实验 3a（val）：(a, b) 训练相机未对齐中心 RMSE 和 (c, d) 平均旋转误差，标记为各种子，短横为中位数；Frozen 保持输入位姿 "
            "X，Uniform 是等权、无 RANSAC 的同一位姿图，只评轨迹（空心三角）。(e) 中心 RMSE 的冻结 §5.3 判定（步骤表），附各场景中位数"
            "（cm）。(f, g) 每个场景和种子的 Robust 接受边（接受 / 候选、比例），以及边误差相对参考的中位数和第九十百分位数；同一场景、同一种子下，"
            "各条件的边相同。在四个核心条件上，中心 RMSE 按场景和条件取中位数（k3–k5），Robust 为 {rmin} 到 {rmax} cm，Uniform 为 {umin} 到 {umax} cm。",
            rmin=fx(min(rob), 2), rmax=fx(max(rob), 2), umin=fx(min(uni), 2), umax=fx(max(uni), 2))
    return fig


# ------------------------------------------------------------------ O12
VAR5 = [("nf", "U", "NF", C_VERM, "D", False), ("nf", "T", "NF∘T", C_ORANGE, "v", False),
        ("nf", "R", "NF∘R", C_GREEN, "P", False), ("robust", "U", "Robust", C_BLUE, "s", False),
        ("robust", "R", "Robust∘R", C_SKY, "X", False)]
OFFV = [-0.32, -0.16, 0.0, 0.16, 0.32]


def fig_o12(D):
    fig = plt.figure(figsize=(7.2, 5.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[2.4, 2.0], hspace=0.38, wspace=0.18, top=0.9)
    a1 = fig.add_subplot(gs[0, 0])
    a2 = fig.add_subplot(gs[0, 1], sharey=a1)
    mods = {(m["scene"], m["cond"], m["method"], m["k"]): m for m in D.s07b["models"]}
    for ax, s in ((a1, "fr1"), (a2, "fr3")):
        for (meth, b, name, col, mk, _), o in zip(VAR5, OFFV):
            xs, ys = [], []
            for ci, c in enumerate(COND4):
                v = [mods[(s, c, meth, k)]["branches"][b]["psnr"] for k in (3, 4, 5)]
                xs += [ci + o] * 3
                ys += v
                dash(ax, ci + o, med(v), 0.13, "o12med|%s|%s|%s" % (s, c, name), col)
            pts(ax, xs, ys, "o12|%s|%s" % (s, name), col, mk, s=9, lw=0.6)
        cats(ax, [CLS[c] for c in COND4])
        ax.set_title(s)
    a1.set_ylabel("val PSNR (dB)")
    tag(a1, "a")
    tag(a2, "b")
    a2.legend(handles=handles([(v[2], v[3], v[4], False) for v in VAR5]), loc="lower left", frameon=False, fontsize=6,
              ncol=2)
    ab = fig.add_subplot(gs[1, :])
    band(ab, -THR["psnr"], THR["psnr"], "band")
    hline(ab, 0, "zero")
    comp = {c["cond"]: c for c in D.s07b["comparisons"] if c["comparison"] == "NF∘R − Robust"}
    for ci, c in enumerate(COND4):
        m = comp[CLONG[c]]["psnr"]
        for s, o in (("fr1", -0.13), ("fr3", 0.13)):
            pts(ab, [ci + o] * len(m["pairs"][s]), m["pairs"][s], "d|%s|%s" % (s, c), C_GREEN, SCENE_MARK[s],
                open_=(s == "fr3"), s=14)
            dash(ab, ci + o, m["medians"][s], 0.18, "dmed|%s|%s" % (s, c), C_GREEN)
        tx(ab, ci, 1.0, vlabel(m), "v|%s" % c, transform=ab.get_xaxis_transform(), ha="center", va="bottom", fontsize=6)
    cats(ab, [CLS[c] for c in COND4])
    ab.set_ylabel("NF∘R − Robust, PSNR (dB)")
    ab.legend(handles=handles([("fr1 pair", C_GREEN, "o", False), ("fr3 pair", C_GREEN, "s", True)])
              + [Patch(color="#e0e0e0", label="±0.3 dB (§5.3 magnitude)")], loc="lower right", frameon=False, fontsize=6)
    tag(ab, "c")
    fig.text(0.5, 0.95, "Added analysis O12 — report only (val); not a frozen verdict, the verdicts of §3 stay as they are",
             ha="center", va="bottom", fontsize=8, fontweight="bold", color=C_VERM, gid="header")
    hold_b = [CLONG[c] for c in COND4 if comp[CLONG[c]]["psnr"]["verdict"] == "成立" and comp[CLONG[c]]["psnr"]["sign"] == 1]
    hold_w = [CLONG[c] for c in COND4 if comp[CLONG[c]]["psnr"]["verdict"] == "成立" and comp[CLONG[c]]["psnr"]["sign"] == -1]
    unst = [CLONG[c] for c in COND4 if comp[CLONG[c]]["psnr"]["verdict"] == "不稳定"]
    assert hold_b == ["Clean"] and hold_w == ["Rotation L5"], (hold_b, hold_w)
    caption("fig_o12",
            "Added analysis O12 (report only, val; the frozen verdicts of §3 are not changed): (a, b) PSNR of NF in place, "
            "NF∘T and NF∘R (NF with the GT-free whole-map transforms of experiment 1, fitted against the noisy input X), "
            "Robust in place and Robust∘R, per seed (k3–k5) and median (dash). (c) Paired difference NF∘R − Robust per "
            "seed (fr1 filled, fr3 open) with the ±0.3 dB band; NF∘R is better on {hb} ({c1} / {c3} dB), Robust is better "
            "on {hw} ({r1} / {r3} dB), {un} are unstable. On test the Clean advantage of NF∘R shrinks to within noise "
            "(§7), so it is weak.",
            "补充分析 O12（只报告，val；§3 的冻结判定不变）：(a, b) 原位 NF、NF∘T 和 NF∘R（NF 加实验一的无 GT 整图变换，相对带噪声的"
            "输入 X 拟合）、原位 Robust 和 Robust∘R 的 PSNR，标记为各种子（k3–k5），短横为中位数。(c) 每个种子的配对差 NF∘R − Robust"
            "（fr1 实心，fr3 空心），灰带为 ±0.3 dB；NF∘R 在 {hb} 上更好（{c1} / {c3} dB），Robust 在 {hw} 上更好（{r1} / {r3} dB），"
            "{un_zh} 不稳定。在 test 上，NF∘R 在 Clean 上的优势缩到噪声内（§7），所以这一点只能弱表述。",
            hb=hold_b[0], hw=hold_w[0], un=" and ".join(unst), un_zh=" 和 ".join(unst),
            c1=fx(comp["Clean"]["psnr"]["medians"]["fr1"], 3, True), c3=fx(comp["Clean"]["psnr"]["medians"]["fr3"], 3, True),
            r1=fx(comp["Rotation L5"]["psnr"]["medians"]["fr1"], 3, True),
            r3=fx(comp["Rotation L5"]["psnr"]["medians"]["fr3"], 3, True))
    return fig


# ------------------------------------------------------------------ experiment 2
XNAME = {"cl-cf": "CL − CF", "cl-(cf∘S)": "CL −\n(CF∘S)", "cf-nf": "CF − NF", "robust_ks-robust": "Robust\nknown start\n− Robust"}
SHIFT_M = {"cl": (C_GREEN, "CL"), "cf": (C_VERM, "CF"), "nf": (C_BLACK, "NF")}


def fig_exp2(D):
    fig = plt.figure(figsize=(7.2, 8.6))
    gs = fig.add_gridspec(3, 3, height_ratios=[2.0, 2.0, 2.0], hspace=0.55, wspace=0.34)
    ap = fig.add_subplot(gs[0, :])
    ac = fig.add_subplot(gs[1, :], sharex=ap)
    keys = list(D.s07["comparisons"])
    labels = []
    for ax, metric, unit, ylab in ((ap, "psnr", 3, "paired difference, PSNR (dB)"),
                                   (ac, "centre_1on_cm", 3, "paired difference,\ncentre RMSE frames ≥ 1 (cm)")):
        band(ax, -0.3, 0.3, "band|%s" % metric)
        hline(ax, 0, "zero|%s" % metric)
        for xi, key in enumerate(keys):
            c = D.s07["comparisons"][key]
            m = c[metric]
            for s, o in (("fr1", -0.14), ("fr3", 0.14)):
                pts(ax, [xi + o] * len(m["pairs"][s]), m["pairs"][s], "%s|%s|%s" % (metric, s, key), C_GREEN, SCENE_MARK[s],
                    open_=(s == "fr3"), s=12)
                dash(ax, xi + o, m["medians"][s], 0.2, "%smed|%s|%s" % (metric, s, key), C_GREEN)
            tx(ax, xi, 1.0, vlabel(m).replace(", ", "\n"), "v%s|%s" % (metric, key), transform=ax.get_xaxis_transform(),
               ha="center", va="bottom", fontsize=5.2)
            if metric == "psnr":
                labels.append("%s\n%s" % (XNAME[c["comparison"]], CLS[c["cond"]]))
        ax.set_ylabel(ylab)
        ax.set_xlim(-0.6, len(keys) - 0.4)
    ac.set_xticks(range(len(keys)))
    ac.set_xticklabels(labels, fontsize=5.6)
    plt.setp(ap.get_xticklabels(), visible=False)
    ap.legend(handles=handles([("fr1 pair", C_GREEN, "o", False), ("fr3 pair", C_GREEN, "s", True)])
              + [Patch(color="#e0e0e0", label="±0.3 (§5.3 magnitude)")], loc="lower left", frameon=False, fontsize=6,
              ncol=3, bbox_to_anchor=(0, -0.02))
    tag(ap, "a")
    tag(ac, "b")
    segax = [fig.add_subplot(gs[2, 0]), fig.add_subplot(gs[2, 1])]
    segax[1].sharey(segax[0])
    ccol = {"clean": C_BLACK, "rot": C_BLUE, "trans": C_ORANGE, "mixed": C_PURPLE}
    cmk = {"clean": "o", "rot": "s", "trans": "D", "mixed": "^"}
    for ax, s in zip(segax, SC):
        hline(ax, 0, "zero|seg|%s" % s)
        for c in COND4:
            v = D.s07["comparisons"]["cl-cf|%s" % c]["seg_centre_diff_median_cm"][s]
            ax.plot([1, 2, 3, 4], v, color=ccol[c], lw=0.9, marker=cmk[c], ms=3, gid="seg|%s|%s" % (s, c))
        ax.set_xticks([1, 2, 3, 4])
        ax.set_xlim(0.6, 4.4)
        ax.set_xlabel("quarter of the path (N15)")
        ax.set_title("%s: CL − CF" % s)
    segax[0].set_ylabel("Δ mean centre error (cm)")
    lo_ = min(min(D.s07["comparisons"]["cl-cf|%s" % c]["seg_centre_diff_median_cm"][s]) for c in COND4 for s in SC)
    hi_ = max(max(D.s07["comparisons"]["cl-cf|%s" % c]["seg_centre_diff_median_cm"][s]) for c in COND4 for s in SC)
    segax[0].set_ylim(lo_ - 0.3, hi_ + 0.08)
    segax[0].legend(handles=handles([(CLS[c], ccol[c], cmk[c], False) for c in COND4]), loc="lower left", frameon=False,
                    fontsize=5.5)
    tag(segax[0], "c")
    tag(segax[1], "d")
    ash = fig.add_subplot(gs[2, 2])
    rows = {}
    for key in ("cl-cf", "cf-nf"):
        for cname, comp in D.s07["comparisons"].items():
            if cname.startswith(key + "|"):
                for p in comp["pairs"]:
                    for side in ("minuend", "subtrahend"):
                        if p[side].endswith("[U]"):
                            rows[p[side]] = p[side + "_values"]["common_shift_cm"]
    hline(ash, 0, "zero|shift")
    for meth, (col, name) in SHIFT_M.items():
        for s in SC:
            sel = sorted(r for r in rows if r.startswith(s) and r[:-3].endswith("_" + meth))
            o = {"cl": -0.22, "cf": 0.0, "nf": 0.22}[meth] + (-0.05 if s == "fr1" else 0.05)
            xs = [ax_i + o for r in sel for ax_i in range(3)]
            ys = [rows[r][ax_i] for r in sel for ax_i in range(3)]
            pts(ash, xs, ys, "shift|%s|%s" % (meth, s), col, SCENE_MARK[s], open_=(s == "fr3"), s=6, lw=0.5)
    ash.set_xticks(range(3))
    ash.set_xticklabels(["x", "y", "z"])
    ash.set_xlim(-0.6, 2.6)
    ash.set_ylabel("common shift of frames ≥ 1 (cm)")
    ash.legend(handles=handles([(SHIFT_M[m][1], SHIFT_M[m][0], "o", False) for m in SHIFT_M]
                               + [("fr1", C_GREY, "o", False), ("fr3", C_GREY, "s", True)]), loc="upper left",
               frameon=False, fontsize=5.5)
    tag(ash, "e")
    z = [v[2] for v in rows.values()]
    cc = D.s07["comparisons"]
    hp = [CLONG[k.split("|")[1]] for k in keys if k.startswith("cl-cf|") and cc[k]["psnr"]["verdict"] == "成立"]
    caption("fig_exp2",
            "Experiment 2 (val, U, k3–k5; CL = first frame locked, CF = first frame restored and learnable, Clean CF = the "
            "s06 NF run): paired differences per seed (fr1 filled, fr3 open), scene medians (dash), §5.3 verdicts from the "
            "step table and the ±0.3 band for (a) PSNR and (b) centre RMSE of frames ≥ 1 (the first frame is excluded "
            "because its zero error is by design). CL − CF PSNR holds on {hp}. (c, d) N15: median paired difference CL − CF "
            "of the mean centre error of frames ≥ 1 (first frame excluded) per quarter of the reference path. (e) Common shift of frames ≥ 1 of the {n} CL, CF "
            "and NF runs (x, y, z); z lies between {zmin} and {zmax} cm in every run, locked or not.",
            "实验二（val，U，k3–k5；CL = 首帧锁定，CF = 首帧恢复且可学习，Clean CF = s06 的 NF 运行）：每个种子的配对差（fr1 实心，fr3 "
            "空心）、场景中位数（短横）、取自步骤表的 §5.3 判定和 ±0.3 灰带，(a) PSNR，(b) 第 1 帧起的中心 RMSE（首帧零误差是设计保证的，"
            "不计入）。CL − CF 的 PSNR 在 {hp_zh} 上成立。(c, d) N15：按参考路径四等分，各段第 1 帧起（首帧不计）平均中心误差的配对差 CL − CF 的中位数。"
            "(e) {n} 个 CL、CF、NF 运行第 1 帧起的共同位移（x、y、z）；不论是否锁定，每个运行的 z 都在 {zmin} 到 {zmax} cm 之间。",
            hp=" and ".join(hp), hp_zh=" 和 ".join(hp), n=len(rows), zmin=fx(min(z), 2), zmax=fx(max(z), 2))
    return fig


# ------------------------------------------------------------------ R0
def fig_r0(D):
    rows = D.r0["rows"]
    s3 = {m["run_id"]: m for m in D.s03["models"]}
    fig, (ap, aa) = plt.subplots(1, 2, figsize=(7.2, 3.0))
    labs = []
    for xi, r in enumerate(rows):
        cell = r["cell"]
        hist = r["hist_run"]
        base = hist[:-len("_k1_H")]
        labs.append("%s\n%s" % (r["scene"], "Clean" if "clean" in cell else "Trans L5"))
        for ax, key, tkey, unit in ((ap, "P00_psnr", "P00_psnr_db", "dB"), (aa, "aligned_ate_cm", "aligned_ate_cm", "cm")):
            v2, v3, tol = r["v2"][key], r["v3"][key], r["tolerance"][tkey]
            rr = Rectangle((xi - 0.3, v2 - tol), 0.6, 2 * tol, color="#e0e0e0", lw=0, zorder=0, gid="tol|%s|%s" % (key, cell))
            ax.add_patch(rr)
            pts(ax, [xi - 0.08], [v2], "v2|%s|%s" % (key, cell), C_BLACK, "o", open_=True, s=20)
            pts(ax, [xi + 0.08], [v3], "v3|%s|%s" % (key, cell), C_BLUE, "s", s=20)
            if key == "P00_psnr":
                rng = [s3["%s_k%d_%s" % (base, k, mt)]["P00_old_psnr"] for k in (1, 2) for mt in ("H", "HE")]
                ax.add_line(Line2D([xi - 0.22, xi - 0.22], [min(rng), max(rng)], color=C_GREY, lw=2.2, zorder=1,
                                   solid_capstyle="butt", gid="v2range|%s" % cell))
            if not r["within"][tkey]:
                tx(ax, xi, 1.0, "outside N9", "out|%s|%s" % (key, cell), transform=ax.get_xaxis_transform(), ha="center",
                   va="bottom", color=C_VERM, fontsize=6)
    for ax, lab, t in ((ap, "val P00, GT-aligned (dB)", "a"), (aa, "aligned ATE (cm)", "b")):
        cats(ax, labs)
        ax.set_ylabel(lab)
        tag(ax, t)
    ap.legend(handles=handles([("v2 H k1 (reference)", C_BLACK, "o", True), ("v3 NF k1", C_BLUE, "s", False)])
              + [Patch(color="#e0e0e0", label="N9 tolerance around v2"),
                 Line2D([], [], color=C_GREY, lw=2.2, label="v2 H / HE, k1 / k2 range")], loc="lower left", frameon=False,
              fontsize=5.8)
    fig.tight_layout()
    out = [r["run_id"] for r in rows if not r["all_within"]]
    assert len(out) == 1
    r = [x for x in rows if not x["all_within"]][0]
    caption("fig_r0",
            "R0 reproduction gate (s05, val, v2 scorer definitions): (a) GT-aligned P00 and (b) aligned ATE of the four v3 NF "
            "k1 trainings against the historical v2 H k1 model of the same cell, with the N9 tolerance band (P00 ±0.20 dB "
            "fr1 / ±0.35 dB fr3, ATE ±0.2 cm) and, for P00, the range of the four v2 models of the cell (H, HE × k1, k2). "
            "{nin} of 4 cells are within every tolerance; fr3 Translation L5 is outside ({dp} dB P00, {da} cm ATE, both in "
            "v3's favour) and lies inside the v2 range of its cell (report-only).",
            "R0 复现闸门（s05，val，v2 评分定义）：四个 v3 NF k1 训练相对同格历史 v2 H k1 模型的 (a) GT 对齐 P00 和 (b) 对齐 ATE，灰带为 "
            "N9 容差（P00 fr1 ±0.20 dB / fr3 ±0.35 dB，ATE ±0.2 cm），P00 另画出该格四个 v2 模型（H、HE × k1、k2）的范围。4 格中有 {nin} "
            "格在所有容差内；fr3 Translation L5 在容差外（P00 {dp} dB，ATE {da} cm，都对 v3 有利），并落在该格的 v2 范围内（只报告）。",
            nin=sum(1 for x in rows if x["all_within"]), dp=fx(r["delta"]["P00_psnr_db"], 3, True),
            da=fx(r["delta"]["aligned_ate_cm"], 3, True))
    return fig


# ------------------------------------------------------------------ val vs test
EXP_STYLE = {"s06": (C_BLUE, "s06 main 3a"), "s07": (C_GREEN, "s07 experiment 2"), "s07b": (C_PURPLE, "O12 (report only)")}


def fig_val_test(D):
    rows = D.test["val_vs_test"]
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.7))
    for ax, grp, lab in ((axs[0], "image", "PSNR median (dB)"), (axs[1], "centre", "centre RMSE median (cm)")):
        sel = [r for r in rows if (r["metric"] == "psnr") == (grp == "image")]
        allv = [r[k][s] for r in sel for k in ("val_medians", "test_medians") for s in SC]
        lo, hi = min(allv + [0]) - 0.3, max(allv + [0]) + 0.3
        ax.add_line(Line2D([lo, hi], [lo, hi], color=C_GREY, lw=0.6, ls="--", zorder=1, gid="diag|%s" % grp))
        hline(ax, 0, "zero|%s" % grp)
        ax.axvline(0, color="#444444", lw=0.6, zorder=1, gid="vzero|%s" % grp)
        for ex, (col, _) in EXP_STYLE.items():
            for s in SC:
                for weak in (False, True):
                    rs = [r for r in sel if r["experiment"] == ex and
                          ((r["val_verdict"].split(" ")[0] != r["test_verdict"].split(" ")[0]) == weak)]
                    if not rs:
                        continue
                    pts(ax, [r["val_medians"][s] for r in rs], [r["test_medians"][s] for r in rs],
                        "vt|%s|%s|%s|%s" % (grp, ex, s, "weaker" if weak else "same"), col, SCENE_MARK[s], open_=weak,
                        s=16 if weak else 10, lw=0.8)
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_aspect("equal")
        ax.set_xlabel("val " + lab)
        ax.set_ylabel("test " + lab)
        ax.set_title("image comparisons (PSNR)" if grp == "image" else "trajectory comparisons (centre RMSE)")
    for i, r in enumerate([r for r in rows if r["metric"] == "psnr"
                           and r["val_verdict"].split(" ")[0] != r["test_verdict"].split(" ")[0]]):
        ex = "O12" if r["experiment"] == "s07b" else r["experiment"]
        name = r["comparison"].replace("cl-cf", "CL − CF").replace("-", " − ") if r["experiment"] != "s07b" else r["comparison"]
        tx(axs[0], 0.02, 0.97 - 0.06 * i, "open: %s %s, %s" % (ex, name, r["condition"]), "weaklab|%d" % i,
           transform=axs[0].transAxes, ha="left", va="top", fontsize=5.5)
    tag(axs[0], "a")
    tag(axs[1], "b")
    fig.legend(handles=handles([(EXP_STYLE[e][1], EXP_STYLE[e][0], "o", False) for e in EXP_STYLE]
                               + [("fr1", C_GREY, "o", False), ("fr3", C_GREY, "s", False),
                                  ("verdict weaker on test", C_GREY, "o", True)]),
               loc="lower center", ncol=6, frameon=False, fontsize=6, bbox_to_anchor=(0.5, -0.02))
    fig.text(0.5, 0.985, "Test — scored once, report only (decisions were taken on val)", ha="center", va="top",
             fontsize=8, fontweight="bold", color=C_VERM, gid="header")
    fig.tight_layout(rect=(0, 0.05, 1, 0.94))
    sm = D.test["val_vs_test_summary"]
    weak = [r for r in rows if r["val_verdict"].split(" ")[0] != r["test_verdict"].split(" ")[0]]
    caption("fig_val_test",
            "Test (scored once, report only): scene medians of every comparison that holds on val, val (x) against test "
            "(y), fr1 circles and fr3 squares, coloured by experiment; open markers = verdict weaker on test. (a) the {ni} "
            "image comparisons (PSNR), (b) the {nt} trajectory comparisons (centre RMSE; equal on val and test by "
            "construction, so not independent test evidence). {nc} of {n} keep their val sign in both scene medians; {nw} "
            "image verdicts become weaker without a sign change.",
            "Test（只评分一次，只报告）：val 上成立的每个比较的场景中位数，val（横轴）对 test（纵轴），fr1 圆点、fr3 方块，颜色表示实验；"
            "空心 = test 上判定变弱。(a) {ni} 个图像比较（PSNR），(b) {nt} 个轨迹比较（中心 RMSE；按构造在 val 和 test 上相等，因此不是独立的 "
            "test 证据）。{n} 个中 {nc} 个在两个场景中位数上都保持 val 符号；{nw} 个图像判定变弱但没有变号。",
            ni=sm["n_image_metric"], nt=sm["n"] - sm["n_image_metric"], nc=sm["n_consistent"], n=sm["n"], nw=len(weak))
    return fig


# ------------------------------------------------------------------ renders (optional figure 9)
RCOND = {"clean": "fr1_clean", "rot": "fr1_pose_rot_7p34deg", "trans": "fr1_pose_trans_7p46cm",
         "mixed": "fr1_pose_rot_2deg__pose_trans_3cm"}
RCOLS = [("gt", "ground truth"), ("frozen", "Frozen"), ("nf", "NF"), ("nf_R", "NF∘R\n(O12, report only)"),
         ("robust", "Robust")]


def fig_renders(D):
    R, rec, stored = D.renders()
    assert rec["all_pass"] is True and rec["split"] == "val" and rec["scene"] == "fr1" and rec["k"] == 3
    fig, axs = plt.subplots(4, 5, figsize=(7.2, 4.45), gridspec_kw={"wspace": 0.03, "hspace": 0.06})
    for ri, c in enumerate(COND4):
        cr = rec["conditions"][c]
        view = cr["view"]
        for ci, (m, lab) in enumerate(RCOLS):
            ax = axs[ri][ci]
            f = R / ("%s_%s.png" % (c, m))
            want = cr["gt_png_sha256"] if m == "gt" else cr[m]["png_sha256"]
            got = sha(f)
            assert got == want, (f, got, want)
            INPUTS[str(f.relative_to(ROOT))] = got
            g = "img|%s|%s" % (c, m)
            IMGSRC[g] = got
            im = ax.imshow(plt.imread(str(f)), interpolation="lanczos")
            im.set_gid(g)
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_visible(False)
            if ri == 0:
                ax.set_title(lab, fontsize=7)
            if ci == 0:
                ax.set_ylabel(CLONG[c], fontsize=7)
            if m != "gt":
                v = stored[(c, m)][view]["psnr"]
                assert abs(v - cr[m]["psnr_render"]) <= 0.01 and cr[m]["pass"] is True
                tx(ax, 0.98, 0.03, "%.2f dB" % v, "psnr|%s|%s" % (c, m), transform=ax.transAxes, ha="right", va="bottom",
                   fontsize=6, color="white", bbox={"boxstyle": "square,pad=0.15", "fc": "black", "ec": "none", "alpha": 0.6})
    views = {rec["conditions"][c]["view"] for c in COND4}
    assert len(views) == 1
    caption("fig_renders",
            "Renders at the given test pose (branch U), one val view (the middle val view of fr1, the same frame in all "
            "rows), seed k3 of fr1, for the four core conditions; columns: ground truth, Frozen, NF, NF∘R and Robust. The "
            "number in each image is that view's stored val PSNR (each render reproduces it exactly). NF∘R is the added "
            "analysis O12 (report only, §4), not a frozen method. A single view of one seed: an illustration, not evidence; "
            "the verdicts are those of §3 and §4.",
            "在给定测试位姿下的渲染（分支 U），fr1 种子 k3、一个 val 视图（fr1 的中间 val 视图，各行同一帧），四个核心条件；列为真值、"
            "Frozen、NF、NF∘R、Robust。图中数字是该视图已存的 val PSNR（每张渲染都精确复现）。NF∘R 是补充分析 O12（只报告，§4），"
            "不是冻结方法。单视图、单种子：只作示意，不是证据；判定以 §3 和 §4 为准。")
    return fig


BUILDERS = {"fig_exp1_offsets": fig_exp1_offsets, "fig_exp1_branches": fig_exp1_branches, "fig_main_psnr": fig_main_psnr,
            "fig_main_traj": fig_main_traj, "fig_o12": fig_o12, "fig_exp2": fig_exp2, "fig_r0": fig_r0,
            "fig_val_test": fig_val_test, "fig_renders": fig_renders}
TEST_FIGS = {"fig_val_test"}


def render(name, D):
    """build one figure; returns (dump, png bytes, caption record)"""
    fig = BUILDERS[name](D)
    d = dump(fig)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, metadata={"Software": None})
    plt.close(fig)
    return d, buf.getvalue(), CAPS[name]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    names = a.only or FIGS
    Dv = Data(test=False) if any(n not in TEST_FIGS for n in names) else None
    (FIG / "data").mkdir(parents=True, exist_ok=True)
    fn_path, cap_path = FIG / "data" / "figure_numbers.json", FIG / "data" / "captions.json"
    fn = json.loads(fn_path.read_text()) if fn_path.exists() and a.only else {"figures": {}}
    caps = json.loads(cap_path.read_text()) if cap_path.exists() and a.only else {}
    # val figures first: inputs_val_figures = every file read for the val data and the val figures (before any test read)
    names = [n for n in names if n not in TEST_FIGS] + [n for n in names if n in TEST_FIGS]
    inputs_val, Dt = None, None
    for name in names:
        if name in TEST_FIGS and Dt is None:
            inputs_val = dict(INPUTS)
            Dt = Data(test=True)
        D = Dt if name in TEST_FIGS else Dv
        d, png, cap = render(name, D)
        (FIG / (name + ".png")).write_bytes(png)
        fn["figures"][name] = {"png": "figures/%s.png" % name, "sha256": hashlib.sha256(png).hexdigest(),
                               "split": "test" if name in TEST_FIGS else "val", "n_elements": len(d), "elements": d}
        caps[name] = cap
        print("wrote", name, len(d), "elements")
    fn["inputs_sha256"] = dict(INPUTS)
    if Dv is not None:   # a partial build of the test figure only keeps the val-input list of the last val build
        fn["inputs_val_figures"] = sorted(inputs_val if inputs_val is not None else INPUTS)
    fn["matplotlib"], fn["numpy"], fn["python"] = matplotlib.__version__, np.__version__, sys.version.split()[0]
    fn_path.write_text(json.dumps(fn, indent=0, ensure_ascii=False) + "\n")
    cap_path.write_text(json.dumps(caps, indent=1, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
