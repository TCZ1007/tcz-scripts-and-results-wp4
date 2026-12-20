#!/usr/bin/env python3
"""s08 (local, read-only on the data, CPU): figures of the WP4 v2 results doc (/paper-figure, format png).

    <venv with matplotlib + numpy>/bin/python scripts/make_figures.py [--only NAME ...]

One function per figure (as round 1, wp4-correction/scripts/make_figures.py: they share the loaders, the palette and the
artist dump). Inputs are only products that s07 checked:
  - run files through scripts/results_check.py's `Truth` (remote-mirror/outputs/ = tool wp4v2/outputs/: plan.tsv,
    formal_log.tsv, <run>/eval_v2/val_summary.json, val_record.json (camera exports), eval_v2_snap/, cost.json,
    run_meta.json, candidate.json, verdict.json, e1_checks.json, match_cache/, checks/R0b_T019.json) and
    remote-mirror/logs/env/s07_common_depth.json (common-support depth, s07);
  - the epipolar figure (E3-14): match_cache/<key>/matches.npz, the HE run's v2rec/cameras/step-*.npz and the two training
    frames copied by scripts/s08_epi_inputs.py on tool (remote-mirror/docs/figures/inputs/, sha256 = cache);
  - the bundle's own point choice robust3dgs.v2.epipolar.stratified + term_rng (pure numpy; mirror of bundle d).
No test value is read. Nothing is judged anew: rule values are recomputed with the plan's formulas only to be drawn, and
scripts/figure_asserts.py compares every drawn value with the run files and with the checked s07 tables.

Writes figures/<name>.png (300 dpi), figures/data/figure_numbers.json (every drawn element read back from the matplotlib
artists, each with a gid; PNG and input sha256) and figures/data/captions.json (EN + ZH captions, numbers formatted from
the same values).
"""
import argparse
import hashlib
import json
import math
import statistics as stt
import sys

if not __debug__:   # s09 (A13): the checks are assert statements; python -O would skip them
    sys.exit("refusing to run under python -O: the checks in this script are assert statements")
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg                                                 # noqa: E402
import matplotlib.pyplot as plt                                                  # noqa: E402
from matplotlib.collections import LineCollection, PathCollection               # noqa: E402
from matplotlib.lines import Line2D                                              # noqa: E402
from matplotlib.markers import MarkerStyle                                       # noqa: E402
from matplotlib.patches import Patch, Rectangle                                  # noqa: E402
from matplotlib.text import Text                                                 # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import results_check as rc  # noqa: E402

BUNDLE = ROOT / "remote-mirror" / "code" / "wp4v2_bundle_20261214d" / "Towards_Robuster_3DGS"
sys.path.insert(0, str(BUNDLE))
from robust3dgs.v2 import epipolar as EPI  # noqa: E402   (numpy only; its geometry import loads torch lazily)

O = rc.O
FIG = ROOT / "figures"
EPI_IN = ROOT / "remote-mirror" / "docs" / "figures" / "inputs"
EPI_CHECK = ROOT / "remote-mirror" / "logs" / "env" / "s08_epi_check.json"
DEPTH_VIEW = ROOT / "remote-mirror" / "docs" / "figures" / "renders" / "depth_err_train_%03d_final"   # s08_depth_view.py on tool
SCENES, CONDS, CORE, LABEL = rc.SCENES, rc.CONDS, rc.CORE, rc.LABEL
SHORTC = {"clean": "Clean", "rot": "Rot L5", "trans": "Trans L5", "scale": "Scale L4", "yaw": "Yaw L4", "exp": "Exp L5"}
PCT = [0, 10, 30, 60, 100]
STEPS = rc.STEPS
# Okabe-Ito (colour-blind safe); a marker per method as a second cue; X+E = same colour, open marker
COLOR = {"fixed": "#000000", "H": "#D55E00", "L": "#56B4E9", "S": "#009E73", "D": "#CC79A7", "DOFrot": "#E69F00",
         "DOFtrans": "#0072B2"}
MARK = {"fixed": "o", "H": "D", "L": "v", "S": "^", "D": "s", "DOFrot": "P", "DOFtrans": "X"}
for _x in ("H", "L", "S", "D"):
    COLOR[_x + "E"], MARK[_x + "E"] = COLOR[_x], MARK[_x]
SCENE_MARK = {"fr1": "o", "fr3": "s"}
CELL_MARK = {"P00": "o", "P01": "s", "P10": "^", "P11": "D"}
CELL_COLOR = {"P00": "#999999", "P01": "#E69F00", "P10": "#56B4E9", "P11": "#D55E00"}
PASS_C, FAIL_C = "#009E73", "#D55E00"
PASS_BG = "#CCEBE1"                  # light tint of PASS_C for table cells
SET_COLOR = {"input": "#E69F00", "30 %": "#56B4E9", "final": "#D55E00"}
SET_LS = {"input": ":", "30 %": "--", "final": "-"}

plt.rcParams.update({
    "font.size": 9, "font.family": "serif", "font.serif": ["DejaVu Serif"], "axes.labelsize": 9, "axes.titlesize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "figure.dpi": 300, "savefig.dpi": 300,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.05, "axes.spines.top": False, "axes.spines.right": False,
    "mathtext.fontset": "dejavuserif", "svg.hashsalt": "wp4v2-s08", "path.simplify": False, "axes.axisbelow": True})

INPUTS = {}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def note_input(p):
    INPUTS[str(Path(p).resolve().relative_to(ROOT.parent))] = sha(p)


def m2(x):
    return stt.mean(x)


def f(v, d, sign=False):
    return rc.fx(v, d, sign).replace("-", "−")


# ------------------------------------------------------------------ data (verified products only)
class Data:
    def __init__(self):
        self.T = rc.Truth()
        T = self.T
        self.C = T.C
        for p in ("plan.tsv", "formal_log.tsv", "candidate.json", "verdict.json", "e1_checks.json", "lambda.json",
                  "match_cache/index.json", "checks/R0b_T019.json"):
            note_input(O / p)
        note_input(rc.LOGS / "env" / "s07_common_depth.json")
        note_input(O / "checks" / "s06_common_depth.json")
        self.read = set()

    def S(self, rel):
        self.read.add(rel)
        return self.T.S(rel)

    def ex(self, rel):
        self.read.add(rel)
        return self.T.exports(rel)

    def snap(self, rel, st):
        self.read.add(rel)
        return self.T.snap(rel, st)

    def meta(self, rel):
        self.read.add(rel)
        return self.T.meta(rel)

    def cost(self, rel):
        self.read.add(rel)
        return self.T.cost(rel)


# ------------------------------------------------------------------ artist dump (as round 1)
def color_hex(c):
    return matplotlib.colors.to_hex(c, keep_alpha=False)


MARKERS = ("o", "s", "D", "^", "v", "P", "X", "*", "|", "<", ">", "_", "x")


def marker_name(coll):
    v = coll.get_paths()[0].vertices
    for name in MARKERS:
        ms = MarkerStyle(name)
        ref = ms.get_path().transformed(ms.get_transform()).vertices
        if ref.shape == v.shape and abs(ref - v).max() < 1e-9:
            return name
    return "?"


def dump(fig):
    """everything drawn, read back after drawing: elements with a gid, axes limits/scales/labels, visible tick labels,
    every legend and every other text of the figure"""
    fig.canvas.draw()
    out = {}

    def put(g, v):
        assert g not in out, "duplicate gid %s" % g
        out[g] = v

    tick_ids = set()

    def tr_kind(a, ax):
        t = a.get_data_transform() if isinstance(a, Rectangle) else a.get_transform()   # patches: data, not patch, transform
        for name, cands in (("axes", [ax.transAxes]), ("data", [ax.transData]),
                            ("yaxis", [ax.get_yaxis_transform(), ax.get_yaxis_transform(which="grid")]),
                            ("xaxis", [ax.get_xaxis_transform(), ax.get_xaxis_transform(which="grid")])):
            if any(t is c_ for c_ in cands):
                return name
        for name, cands in (("data", [ax.transData]), ("axes", [ax.transAxes]),
                            ("yaxis", [ax.get_yaxis_transform(), ax.get_yaxis_transform(which="grid")]),
                            ("xaxis", [ax.get_xaxis_transform(), ax.get_xaxis_transform(which="grid")])):
            if any(t == c_ for c_ in cands):
                return name
        return "other"

    for i, ax in enumerate(fig.axes):
        cb = getattr(ax, "_colorbar", None)
        native = set()
        if cb is not None:      # the colour bar's own artists only; anything else on its axes still needs a gid
            native = {id(x) for x in [cb.solids, cb.dividers, cb.outline, getattr(cb, "_extend_patches", None)]
                      + list(getattr(cb, "_extend_patches", None) or []) + list(getattr(cb, "lines", None) or []) if x is not None}
        x0, x1 = sorted(ax.get_xlim())
        y0, y1 = sorted(ax.get_ylim())
        # limits in axes order (left/right, bottom/top): an inverted axis has the larger value first
        put("axes|%d" % i, {"type": "axes", "xlim": [float(v) for v in ax.get_xlim()], "ylim": [float(v) for v in ax.get_ylim()],
                            "xscale": ax.get_xscale(), "yscale": ax.get_yscale(), "xlabel": ax.get_xlabel(),
                            "ylabel": ax.get_ylabel(), "title": ax.get_title(), "gid": ax.get_gid() or ""})
        for axis, lo, hi in (("x", x0, x1), ("y", y0, y1)):
            ax_ = ax.xaxis if axis == "x" else ax.yaxis
            for t in ax_.get_ticklabels(which="both"):
                tick_ids.add(id(t))
            vis = [(float(p), t.get_text()) for p, t in zip(ax_.get_majorticklocs(), ax_.get_ticklabels())
                   if lo - 1e-9 * max(1, abs(lo)) <= p <= hi + 1e-9 * max(1, abs(hi))]
            put("%sticks|%d" % (axis, i), {"type": "ticks", "pos": [v[0] for v in vis], "labels": [v[1] for v in vis]})
        for a in ax.get_children():
            g = a.get_gid()
            if not g:
                # every data artist must carry a gid (else figure_asserts could not see it); colour-bar axes hold only
                # the bar itself (its limits are in the axes record of the image)
                if id(a) not in native and (
                        isinstance(a, (PathCollection, LineCollection, matplotlib.image.AxesImage))
                        or (isinstance(a, Line2D) and a.get_visible())
                        or (isinstance(a, Rectangle) and a is not ax.patch and a.get_visible())):
                    raise AssertionError("data artist without gid in axes %d: %r" % (i, a))
                continue
            if isinstance(a, Line2D):
                put(g, {"type": "line", "x": [float(v) for v in a.get_xdata()], "y": [float(v) for v in a.get_ydata()],
                        "color": color_hex(a.get_color()), "ls": str(a.get_linestyle()), "marker": str(a.get_marker()), "ax": i,
                        "tr": tr_kind(a, ax)})
            elif isinstance(a, PathCollection):
                put(g, {"type": "points", "xy": [[float(p[0]), float(p[1])] for p in a.get_offsets()],
                        "edge": color_hex(a.get_edgecolor()[0]), "face": color_hex(a.get_facecolor()[0]) if len(a.get_facecolor()) else "none",
                        "marker": marker_name(a), "ax": i})
            elif isinstance(a, LineCollection):
                put(g, {"type": "segments", "segs": [[[float(p[0]), float(p[1])] for p in s] for s in a.get_segments()], "ax": i})
            elif isinstance(a, Rectangle):
                if g in out or g + "#0" in out:          # one bar() call with several bars: number them in drawing order
                    if g in out:
                        out[g + "#0"] = out.pop(g)
                    g = g + "#%d" % sum(1 for kk in out if kk.startswith(g + "#"))
                put(g, {"type": "rect", "x": float(a.get_x()), "y": float(a.get_y()), "w": float(a.get_width()),
                        "h": float(a.get_height()), "face": color_hex(a.get_facecolor()), "hatch": a.get_hatch() or "",
                        "alpha": a.get_alpha(), "ax": i, "tr": tr_kind(a, ax)})
            elif isinstance(a, Text):
                put(g, {"type": "text", "text": a.get_text(), "x": float(a.get_position()[0]), "y": float(a.get_position()[1]),
                        "coords": tr_kind(a, ax), "ax": i})
            elif isinstance(a, matplotlib.image.AxesImage):
                arr = a.get_array()                       # keep the mask (np.asarray would drop it)
                put(g, {"type": "image", "shape": list(arr.shape), "extent": [float(v) for v in a.get_extent()],
                        "sha256_pixels": hashlib.sha256(np.ascontiguousarray(np.ma.getdata(arr)).tobytes()).hexdigest(),
                        "masked": int(np.ma.count_masked(arr)), "clim": [float(v) for v in a.get_clim()], "ax": i})
    for t in fig.texts:                         # figure-level texts: every one needs a gid
        assert t.get_gid(), "figure text without gid: %r" % t.get_text()[:40]
        put(t.get_gid(), {"type": "text", "text": t.get_text(), "x": float(t.get_position()[0]), "y": float(t.get_position()[1]),
                          "coords": "figure" if t.get_transform() is fig.transFigure else "other", "ax": None})
    legs = list(fig.legends) + [ax.get_legend() for ax in fig.axes if ax.get_legend()]
    for i, lg in enumerate(legs):
        put("legend|%d" % i, {"type": "legend", "labels": [t.get_text() for t in lg.get_texts()]})
    texts = sorted({t.get_text() for t in fig.findobj(Text) if t.get_visible() and t.get_text().strip() and id(t) not in tick_ids})
    put("alltext", {"type": "alltext", "texts": texts})
    return out


def leg_handles(methods, open_=()):
    return [Line2D([], [], color=COLOR[m], marker=MARK[m], ls="none", ms=5, mfc="white" if m in open_ else COLOR[m],
                   label=m) for m in methods]


def panel_tag(ax, s):
    ax.text(-0.02, 1.02, s, transform=ax.transAxes, ha="right", va="bottom", fontsize=9, fontweight="bold", gid="tag|%s" % s)


# ------------------------------------------------------------------ figure 1: experiment 1
def fig_e1_cells(D):
    T = D.T
    fig = plt.figure(figsize=(7.2, 8.4))
    gs = fig.add_gridspec(3, 2, height_ratios=[1.15, 1.0, 0.75], hspace=0.55, wspace=0.28)
    ax_a, ax_b = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    ax_c, ax_d = fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1])
    ax_e = fig.add_subplot(gs[2, :])
    off = {"P00": -0.27, "P01": -0.09, "P10": 0.09, "P11": 0.27}
    val = {}
    for ax, sc, tag in ((ax_a, "fr1", "a"), (ax_b, "fr3", "b")):
        for ci, c in enumerate(CONDS):
            hs = [D.S(T.e1[(sc, c, k, "so3hi_exp_linear")]) for k in (0, 1)]
            fx_ = [D.S(T.e1[(sc, c, k, "fixed")]) for k in (0, 1)]
            for p in ("P00", "P01", "P10", "P11"):
                ks = [h[p]["psnr"] for h in hs]
                val[(sc, c, p)] = m2(ks)
                ax.scatter([ci + off[p]] * 2, ks, s=7, marker=CELL_MARK[p], facecolors="white", edgecolors=CELL_COLOR[p],
                           linewidths=0.6, zorder=3, gid="seed|%s|%s|%s" % (sc, c, p))
                ax.scatter([ci + off[p]], [m2(ks)], s=26, marker=CELL_MARK[p], color=CELL_COLOR[p], zorder=4,
                           gid="mean|%s|%s|%s" % (sc, c, p))
            f00 = m2([x["P00"]["psnr"] for x in fx_])
            f11 = m2([x["P11"]["psnr"] for x in fx_])
            ax.hlines([f00], ci - 0.38, ci - 0.02, colors="black", lw=1.0, zorder=2, gid="fixedP00|%s|%s" % (sc, c))
            ax.hlines([f11], ci + 0.02, ci + 0.38, colors="black", lw=1.0, linestyles="--", zorder=2, gid="fixedP11|%s|%s" % (sc, c))
        ax.set_xticks(range(len(CONDS)))
        ax.set_xticklabels([SHORTC[c] for c in CONDS], rotation=30, ha="right", rotation_mode="anchor")
        ax.set_ylim(11.5, 25.5)
        ax.set_ylabel("val PSNR (dB), run mean")
        ax.text(0.02, 0.98, {"fr1": "fr1/desk", "fr3": "fr3/long_office_household"}[sc], transform=ax.transAxes,
                va="top", fontsize=8, gid="scene|%s" % sc)
        ax.grid(axis="y", color="0.92", lw=0.6)
        panel_tag(ax, tag)
    hs_ = [Line2D([], [], color=CELL_COLOR[p], marker=CELL_MARK[p], ls="none", ms=5, label="H %s" % p) for p in CELL_MARK]
    hs_ += [Line2D([], [], color="black", lw=1.0, label="fixed P00 = P01"), Line2D([], [], color="black", lw=1.0, ls="--",
                                                                                  label="fixed P10 = P11"),
            Line2D([], [], color="0.4", marker="o", mfc="white", ls="none", ms=3, label="k0, k1")]
    fig.legend(handles=hs_, loc="upper center", bbox_to_anchor=(0.5, 0.965), ncol=7, frameon=False, fontsize=7,
               handletextpad=0.3, columnspacing=0.9)
    # (c) H's own split, (d) H against fixed — seed means per scene (as table e1_diff)
    agg = {}
    for c in CONDS:
        for sc in SCENES:
            v = {}
            for k in (0, 1):
                h = D.S(T.e1[(sc, c, k, "so3hi_exp_linear")])
                fx_ = D.S(T.e1[(sc, c, k, "fixed")])
                d = h["psnr_differences"]
                x = {"exp": d["P01-P00"], "reg": d["P11-P01"], "int": h["interaction"],
                     "g01": h["P01"]["psnr"] - fx_["P00"]["psnr"], "g11": h["P11"]["psnr"] - fx_["P11"]["psnr"],
                     "e16": d["P11-P01"] - fx_["psnr_differences"]["P11-P01"]}
                for kk, vv in x.items():
                    v.setdefault(kk, []).append(vv)
            agg[(sc, c)] = {kk: m2(vv) for kk, vv in v.items()}
    w = 0.36
    for ci, c in enumerate(CONDS):
        for si, sc in enumerate(SCENES):
            x = ci + (si - 0.5) * (w + 0.04)
            a = agg[(sc, c)]
            ax_c.bar([x], [a["exp"]], width=w, color="#E69F00", edgecolor="white", hatch="" if sc == "fr1" else "///",
                     gid="exp|%s|%s" % (sc, c))
            ax_c.bar([x], [a["reg"]], width=w, bottom=[a["exp"]], color="#0072B2", edgecolor="white",
                     hatch="" if sc == "fr1" else "///", gid="reg|%s|%s" % (sc, c))
            ax_d.scatter([x], [a["g01"]], s=22, marker="s", facecolors="white" if sc == "fr3" else "#E69F00",
                         edgecolors="#E69F00", zorder=4, gid="g01|%s|%s" % (sc, c))
            ax_d.scatter([x], [a["g11"]], s=24, marker="D", facecolors="white" if sc == "fr3" else "#D55E00",
                         edgecolors="#D55E00", zorder=4, gid="g11|%s|%s" % (sc, c))
            ax_d.scatter([x], [a["e16"]], s=20, marker="^", facecolors="white" if sc == "fr3" else "#0072B2",
                         edgecolors="#0072B2", zorder=4, gid="e16|%s|%s" % (sc, c))
    for ax in (ax_c, ax_d):
        ax.set_xticks(range(len(CONDS)))
        ax.set_xticklabels([SHORTC[c] for c in CONDS], rotation=30, ha="right", rotation_mode="anchor")
        ax.axhline(0, color="0.3", lw=0.7, gid="zero|%s" % ("c" if ax is ax_c else "d"))
        ax.grid(axis="y", color="0.92", lw=0.6)
    ax_c.set_ylabel("H: P11 − P00 split (dB)")
    ax_c.set_ylim(0, 9.6)
    ax_d.set_ylabel("H − fixed (dB)")
    ax_d.set_ylim(-4, 13.5)
    panel_tag(ax_c, "c")
    panel_tag(ax_d, "d")
    ax_c.legend(handles=[Patch(color="#E69F00", label="exposure P01 − P00"), Patch(color="#0072B2", label="registration P11 − P01"),
                         Patch(facecolor="white", edgecolor="0.3", label="fr1 plain"), Patch(facecolor="white", edgecolor="0.3", hatch="///",
                                                                                            label="fr3 hatched")],
                loc="upper left", frameon=False, fontsize=6.5, ncol=2, handlelength=1.2, columnspacing=0.8)
    ax_d.legend(handles=[Line2D([], [], color="#E69F00", marker="s", ls="none", ms=4, label="H P01 − fixed P00"),
                         Line2D([], [], color="#D55E00", marker="D", ls="none", ms=4, label="H P11 − fixed P11"),
                         Line2D([], [], color="#0072B2", marker="^", ls="none", ms=4, label="(P11 − P01)_H − (P11 − P01)_fixed"),
                         Line2D([], [], color="0.3", marker="o", mfc="white", ls="none", ms=4, label="open: fr3")],
                loc="upper left", frameon=False, fontsize=6.5, ncol=2, handlelength=1.0, columnspacing=0.8)
    # (e) negative controls and recompute
    ec = rc.J(O / "e1_checks.json")
    pairs = {"fixed": ["P01-P00", "P10-P00", "P11-P00", "P10-P01", "P11-P01", "P11-P10"], "exp_linear": ["P10-P00", "P11-P01"],
             "so3hi": ["P01-P00", "P11-P10"]}
    floor = 1e-7
    xs, labs = [], []
    worst = 0.0
    for i, (m, sc, k) in enumerate([(m, sc, k) for m in ("fixed", "exp_linear", "so3hi") for sc in SCENES for k in (0, 1)]):
        rel = T.e1[(sc, "clean", k, m)]
        d = D.S(rel)["psnr_differences"]
        mx = max(abs(d[p]) for p in pairs[m])
        worst = max(worst, mx)
        y = mx if mx > 0 else floor
        ax_e.scatter([i], [y], s=26, marker="o" if mx > 0 else "v", facecolors=PASS_C if mx > 0 else "white",
                     edgecolors=PASS_C, zorder=4, gid="ctrl|%s|%s|k%d" % (m, sc, k))
        labs.append("%s\n%s k%d" % ({"fixed": "fixed", "exp_linear": "exp", "so3hi": "so3hi"}[m], sc, k))
        xs.append(i)
    m00 = max(D.T.R(rel)["checks"]["recompute"]["max_abs_P00_db"] for rel in T.e1.values())
    m11 = max(D.T.R(rel)["checks"]["recompute"]["max_abs_P11_db"] for rel in T.e1.values())
    tol, n_mod = ec["tolerance_db"], len(ec["models"])
    assert n_mod == len(T.e1), (n_mod, len(T.e1))
    ax_e.axhline(tol, color=FAIL_C, ls="--", lw=1.0, gid="tol")
    ax_e.text(11.4, tol * 1.4, "tolerance %s dB" % f(tol, 2), ha="right", va="bottom", fontsize=7, color=FAIL_C, gid="tol_label")
    ax_e.axhline(m11, color="0.45", ls=":", lw=1.0, gid="recompute_P11")
    ax_e.text(11.4, m11 * 1.4, "recompute check, %d models: max |P11 − round-1 localw (aligned if none)| = %s dB; P00: %s" % (
        n_mod, "%.1e" % m11, "0" if m00 == 0 else "%.1e" % m00), ha="right", va="bottom", fontsize=6.5, color="0.35", gid="recompute_label")
    ax_e.set_yscale("log")
    ax_e.set_ylim(floor / 2, 0.2)
    ax_e.set_xlim(-0.6, 11.6)
    ax_e.set_xticks(xs)
    ax_e.set_xticklabels(labs, fontsize=6.5)
    ax_e.set_ylabel("max |Δ| (dB), log")
    ax_e.text(0.0, floor * 1.6, "open triangle at the floor = exactly 0", fontsize=6.5, color="0.35", gid="zero_note")
    panel_tag(ax_e, "e")
    D.e1 = {"agg": agg, "val": val, "worst": worst, "m11": m11, "m00": m00}
    # captions
    neg_g01 = [c for c in CONDS if all(agg[(sc, c)]["g01"] < 0 for sc in SCENES)]
    pos_g11 = all(agg[(sc, c)]["g11"] > 0 for sc in SCENES for c in CONDS)
    reg_larger = all(agg[(sc, c)]["reg"] > agg[(sc, c)]["exp"] for sc in SCENES for c in CONDS)
    assert pos_g11 and reg_larger and neg_g01 == ["clean", "scale", "yaw"], (neg_g01, pos_g11, reg_larger)
    cap = {
        "en": "**Figure 1 (`fig_e1_cells`).** Experiment 1 on the 24 round-1 H models and the 24 WP2 `fixed` models "
              "(2 scenes × 6 conditions, seeds k0 and k1; val, run means). (a, b) The four cells of H per condition (large "
              "marker: seed mean; small open markers: k0 and k1) and `fixed` P00 (= P01, solid dash) and P11 (= P10, dashed), both seed means of k0 and k1. "
              "(c) H's P11 − P00 split into the exposure part P01 − P00 (lower bar) and the local-registration part P11 − P01 "
              "(upper bar; measured with interpolated exposure, so it also holds the interaction), seed means per scene (fr3 hatched); the registration part is the larger one in every condition and "
              "scene. (d) H against `fixed`: under the global pose with exposure (H P01 − fixed P00) H is below `fixed` on "
              "Clean, Scale L4 and Yaw L4 in both scenes; under local registration (H P11 − fixed P11) it is above in every "
              "cell; triangles show the registration gain of H beyond `fixed`. (e) The 12 negative controls (clean condition; largest "
              "|Δ| of each control, log axis; open triangle = exactly 0) against the tolerance ≤ %s dB; all pass, and the "
              "recompute check of the %d models stays within %s dB." % (f(tol, 2), n_mod, "%.1e" % m11),
        "zh": "**图 1（`fig_e1_cells`）。** 实验 1：24 个第一轮 H 模型和 24 个 WP2 `fixed` 模型（2 个场景 × 6 个条件，种子 k0 和 "
              "k1；val，运行均值）。(a, b) 每个条件下 H 的四格（大标记：种子均值；小空心标记：k0 和 k1），以及 `fixed` 的 P00"
              "（= P01，实线短横）和 P11（= P10，虚线短横），都是 k0 和 k1 的种子均值。(c) H 的 P11 − P00 拆成曝光部分 P01 − P00（下段）和局部配准部分 "
              "P11 − P01（上段；在插值曝光下量出，因此也包含交互项），按场景取种子均值（fr3 带斜线）；每个条件、每个场景都是配准部分更大。(d) H 对 `fixed`：全局位姿"
              "加曝光（H 的 P01 − fixed 的 P00）下，两个场景的 Clean、Scale L4、Yaw L4 上 H 都低于 `fixed`；局部配准（H 的 "
              "P11 − fixed 的 P11）下每格都高于 `fixed`；三角形是 H 超出 `fixed` 的配准增益。(e) 12 个负对照（Clean 条件；每个对照的最大 "
              "|Δ|，对数轴；空心倒三角 = 正好为 0），容差 ≤ %s dB，全部通过；%d 个模型的重算检查在 %s dB 以内。" % (f(tol, 2), n_mod, "%.1e" % m11)}
    return fig, cap


# ------------------------------------------------------------------ figure 2: experiment 2, LR ablation + DOF
def fig_e2_lr(D):
    T = D.T
    fig = plt.figure(figsize=(7.2, 8.8))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1.55], hspace=0.42, wspace=0.42)
    axs = [fig.add_subplot(gs[0, i]) for i in range(3)]
    off = {"H": -0.24, "L": -0.08, "S": 0.08, "D": 0.24}
    qty = [("p11", "P11 PSNR (dB)"), ("ate", "ATE (cm)"), ("rot", "rot mean (°)")]
    for ax, (q, lab), tag in zip(axs, qty, "abc"):
        for ci, c in enumerate(CORE):
            for m in ("H", "L", "S", "D"):
                s = D.S(T.scr[(c, m)])
                v = {"p11": s["P11"]["psnr"], "ate": s["trajectory"]["ate_cm"], "rot": s["trajectory"]["rot_err_mean_deg"]}[q]
                ax.scatter([ci + off[m]], [v], s=22, marker=MARK[m], color=COLOR[m], zorder=4, gid="%s|%s|%s" % (q, c, m))
        ax.set_xticks(range(len(CORE)))
        ax.set_xticklabels([SHORTC[c] for c in CORE], rotation=35, ha="right", rotation_mode="anchor")
        ax.set_ylabel(lab)
        ax.grid(axis="y", color="0.92", lw=0.6)
        panel_tag(ax, tag)
    axs[0].set_ylim(13, 25)
    axs[1].set_ylim(0, 7)
    axs[2].set_ylim(0, 7)
    fig.legend(handles=leg_handles(["H", "L", "S", "D"]), loc="upper center", bbox_to_anchor=(0.5, 0.985), ncol=4,
               frameon=False, title="fr1 k0, one seed; H = rot/trans lr 1e-3, L = 1e-4/1e-4, S = 1e-3/1e-4, D = H decayed ×10 (20–50 %)",
               title_fontsize=7)
    # (d–k) DOF diagnostics: small multiples, one row per quantity, one column per condition
    sub = gs[1, :].subgridspec(4, 2, hspace=0.18, wspace=0.25)
    dof = {}
    MS = ["fixed", "H", "S", "DOFrot", "DOFtrans"]
    rows_q = [("p11", "P11 (dB),\naxis from 10", (10, 26)), ("ate", "ATE (cm)", (0, 11.5)), ("rot", "rot mean (°)", (0, 8.5)),
              ("mv", "centre move (cm)", (0, 11.5))]
    for gi, c in enumerate(("rot", "trans")):
        fr = D.S(T.e1[("fr1", c, 0, "fixed")])
        e0 = D.ex(T.scr[(c, "H")])["0"]
        dof[(c, "input")] = {"ate": e0["ate_cm"], "rot": e0["rot_err_mean_deg"]}
        for m in MS:
            if m == "fixed":
                dof[(c, m)] = {"p11": fr["P11"]["psnr"], "ate": fr["trajectory"]["ate_cm"], "rot": fr["trajectory"]["rot_err_mean_deg"],
                               "mv": None}
            else:
                rel = T.scr[(c, m)]
                s = D.S(rel)
                dof[(c, m)] = {"p11": s["P11"]["psnr"], "ate": s["trajectory"]["ate_cm"], "rot": s["trajectory"]["rot_err_mean_deg"],
                               "mv": D.ex(rel)["30000"]["move_cm"]["mean"]}
        for ri, (q, lab, lim) in enumerate(rows_q):
            ax = fig.add_subplot(sub[ri, gi])
            for xi, m in enumerate(MS):
                v = dof[(c, m)][q]
                if v is None:
                    ax.text(xi, lim[0] + 0.08 * (lim[1] - lim[0]), "n/a", ha="center", fontsize=5.8, color="0.4",
                            gid="dof_na|%s|%s|%s" % (q, c, m))
                    continue
                ax.bar([xi], [v - (lim[0] if q == "p11" else 0)], bottom=[lim[0] if q == "p11" else 0], width=0.62,
                       color=COLOR[m], gid="dof|%s|%s|%s" % (q, c, m))
                ax.text(xi, v + 0.03 * (lim[1] - lim[0]), f(v, 2), ha="center", va="bottom", fontsize=5.8,
                        gid="dof_value|%s|%s|%s" % (q, c, m))
            if q in ("ate", "rot"):
                ax.axhline(dof[(c, "input")][q], color="0.25", ls=":", lw=0.9, gid="dof_input|%s|%s" % (q, c))
            ax.set_ylim(*lim)
            ax.set_xlim(-0.5, len(MS) - 0.5)
            ax.set_xticks(range(len(MS)))
            ax.set_xticklabels(MS if ri == len(rows_q) - 1 else [""] * len(MS), fontsize=7)
            ax.tick_params(axis="y", labelsize=6.5)
            ax.set_ylabel(lab, fontsize=6.8)
            ax.grid(axis="y", color="0.94", lw=0.5)
            if ri == 0:
                ax.set_title("%s (fr1 k0)\ninput: ATE %s cm, rot mean %s° (dotted)" % (
                    LABEL[c], f(e0["ate_cm"], 2), f(e0["rot_err_mean_deg"], 2)), fontsize=7)
                panel_tag(ax, "de"[gi])
    D.e2 = dof
    r, t = dof[("rot", "H")], dof[("rot", "DOFtrans")]
    cap = {
        "en": "**Figure 2 (`fig_e2_lr`).** Experiment 2, fr1 k0 (one seed, values per run). (a–c) P11 PSNR, ATE and mean "
              "rotation error of H, L, S and D on the core five. (d, e) DOF diagnostics on Rotation L5 and Translation L5: P11, "
              "ATE, mean rotation error and mean camera-centre movement (used minus input centre, final cameras) of `fixed`, H, "
              "S, DOFrot and DOFtrans; dotted = the input error; the P11 axis of (a) starts at %s dB and the P11 bars of (d, e) at 10 dB; `fixed` learns no pose (movement "
              "n/a) and gives the map-learning reference. On Rotation L5 the input centres are exact, yet H moves them by %s cm; DOFtrans "
              "moves them by %s cm and lifts P11 above `fixed` without changing the orientations; DOFrot does not move the "
              "centres by construction." % (f(axs[0].get_ylim()[0], 0), f(r["mv"], 2), f(t["mv"], 2)),
        "zh": "**图 2（`fig_e2_lr`）。** 实验 2，fr1 k0（一个种子，按运行给值）。(a–c) H、L、S、D 在核心五条件上的 P11 PSNR、"
              "ATE 和平均旋转误差。(d, e) Rotation L5 和 Translation L5 上的自由度诊断：`fixed`、H、S、DOFrot、DOFtrans 的 P11、"
              "ATE、平均旋转误差和相机中心平均移动（最终相机的使用中心减输入中心）；点线 = 输入误差；(a) 的 P11 轴从 %s dB 起，(d, e) 的 P11 柱从 10 dB 起画；`fixed` 不学位姿（移动不适用），"
              "作为地图学习的参照。Rotation L5 的输入中心是准确的，H 仍把它们平均移动 %s cm；"
              "DOFtrans 移动 %s cm，不改朝向就把 P11 提到 `fixed` 之上；DOFrot 按构造不移动中心。" % (f(axs[0].get_ylim()[0], 0), f(r["mv"], 2), f(t["mv"], 2))}
    return fig, cap


# ------------------------------------------------------------------ figure 3: experiment 2 curves
def fig_e2_curves(D):
    T = D.T
    ms = ["H", "L", "S", "D", "DOFrot", "DOFtrans"]
    cols = [("P01", "P01 PSNR (dB)"), ("P11", "P11 PSNR (dB)"), ("ate", "ATE (cm)"), ("rot", "rot mean (°)"),
            ("mv", "centre movement (cm)")]
    fig, axes = plt.subplots(2, 5, figsize=(7.4, 4.0), sharex=True)
    for ri, c in enumerate(("rot", "trans")):
        for m in ms:
            rel = T.scr[(c, m)]
            ss = [D.snap(rel, st) for st in STEPS]
            ex = D.ex(rel)
            ys = {"P01": [s["P01"]["psnr"] for s in ss], "P11": [s["P11"]["psnr"] for s in ss],
                  "ate": [ex[str(st)]["ate_cm"] for st in STEPS], "rot": [ex[str(st)]["rot_err_mean_deg"] for st in STEPS],
                  "mv": [ex[str(st)]["move_cm"]["mean"] for st in STEPS]}
            for ci, (q, lab) in enumerate(cols):
                ax = axes[ri, ci]
                ax.plot(range(len(PCT)), ys[q], color=COLOR[m], marker=MARK[m], ms=3.5, lw=1.0, gid="curve|%s|%s|%s" % (c, m, q),
                        ls="-" if not m.startswith("DOF") else "--")
        for ci, (q, lab) in enumerate(cols):
            ax = axes[ri, ci]
            ax.grid(color="0.93", lw=0.5)
            if ri == 1:
                ax.set_xlabel("% of training", fontsize=7.5)
            if ri == 0:
                ax.set_title(lab, fontsize=8)
            ax.set_xticks(range(len(PCT)))
            ax.set_xticklabels([str(p) for p in PCT], fontsize=6.5)
        axes[ri, 0].set_ylabel(LABEL[c], fontsize=8.5)
    for ci, (q, lab) in enumerate(cols):
        lo = min(min(a.get_ylim()[0] for a in axes[:, ci]), 0 if q in ("ate", "rot", "mv") else 9)
        hi = max(a.get_ylim()[1] for a in axes[:, ci])
        for a in axes[:, ci]:
            a.set_ylim(lo, hi)
        if q in ("P01", "P11"):
            assert lo == 9, (q, lo)
    fig.legend(handles=[Line2D([], [], color=COLOR[m], marker=MARK[m], ms=4, lw=1.0, ls="--" if m.startswith("DOF") else "-",
                               label=m) for m in ms],
               loc="upper center", bbox_to_anchor=(0.5, 1.07), ncol=6, frameon=False)
    fig.tight_layout(h_pad=0.6, w_pad=0.5)
    ex = D.ex(T.scr[("trans", "H")])
    cap = {
        "en": "**Figure 3 (`fig_e2_curves`).** The 12 curve runs of experiment 2 (fr1 k0): P01 and P11 PSNR of the model "
              "snapshots and ATE, mean rotation error and mean camera-centre movement of the camera exports at 0/10/30/60/100 "
              "%% of training (100 %% = final scoring; the five points equally spaced on x), Rotation L5 (top) and Translation "
              "L5 (bottom); same y scale per column; the PSNR axes start at 9 dB. "
              "On Rotation L5, H, S, D and DOFtrans move the centres almost fully within the first 10 %%; on Translation L5, "
              "H's ATE falls from %s to %s cm." % (f(ex["0"]["ate_cm"], 2), f(ex["30000"]["ate_cm"], 2)),
        "zh": "**图 3（`fig_e2_curves`）。** 实验 2 的 12 个曲线运行（fr1 k0）：训练 0/10/30/60/100 %% 时模型快照的 P01、P11 PSNR，"
              "以及相机导出的 ATE、平均旋转误差和相机中心平均移动（100 %% = 最终打分；横轴上五个点等距），上排 Rotation L5，下排 "
              "Translation L5；"
              "每列同一纵轴刻度，PSNR 轴从 9 dB 起。Rotation L5 上，H、S、D 和 DOFtrans 在前 10 %% 内几乎完成了中心移动；Translation L5 上，H 的 ATE "
              "从 %s 降到 %s cm。" % (f(ex["0"]["ate_cm"], 2), f(ex["30000"]["ate_cm"], 2))}
    cap = {k: v.replace("%%", "%") for k, v in cap.items()}
    return fig, cap


# ------------------------------------------------------------------ figure 4: experiment 3 pairs
def fig_e3_pairs(D):
    T = D.T
    fig = plt.figure(figsize=(7.2, 6.4))
    gs = fig.add_gridspec(2, 3, hspace=0.62, wspace=0.45)
    qty = [("p11", "ΔP11 PSNR (dB)"), ("ate", "ΔATE (cm)"), ("rot", "Δrot mean (°)"), ("mae", "ΔMAE common (m)")]
    off = {"H": -0.24, "L": -0.08, "S": 0.08, "D": 0.24}
    dd = {}
    for c in CORE:
        for x in ("H", "L", "S", "D"):
            a, b = D.S(T.scr[(c, x + "E")]), D.S(T.scr[(c, x)])
            dp = T.dpair7(c, x + "E", x)
            dd[(c, x)] = {"p11": a["P11"]["psnr"] - b["P11"]["psnr"], "ate": a["trajectory"]["ate_cm"] - b["trajectory"]["ate_cm"],
                          "rot": a["trajectory"]["rot_err_mean_deg"] - b["trajectory"]["rot_err_mean_deg"],
                          "mae": dp["mae_a"] - dp["mae_b"]}
    pos = [(0, 0), (0, 1), (0, 2), (1, 0)]
    for (q, lab), (r_, c_), tag in zip(qty, pos, "abcd"):
        ax = fig.add_subplot(gs[r_, c_])
        ax.axhline(0, color="0.3", lw=0.7, gid="zero|%s" % q)
        if q == "ate":
            ax.axhspan(-0.2, 0.2, color="0.9", zorder=0, gid="band02")
        for ci, c in enumerate(CORE):
            for x in ("H", "L", "S", "D"):
                ax.scatter([ci + off[x]], [dd[(c, x)][q]], s=22, marker=MARK[x], color=COLOR[x], zorder=4,
                           gid="pair|%s|%s|%s" % (q, c, x))
        ax.set_xticks(range(len(CORE)))
        ax.set_xticklabels([SHORTC[c] for c in CORE], rotation=35, ha="right", rotation_mode="anchor")
        ax.set_ylabel(lab)
        ax.grid(axis="y", color="0.93", lw=0.5)
        panel_tag(ax, tag)
        if q == "ate":
            ax.text(4.45, 0.21, "±0.2 cm", fontsize=6.5, ha="right", va="bottom", color="0.35", gid="band_label")
    # (e) (SE − S) − (HE − H)
    ax = fig.add_subplot(gs[1, 1])
    ax2 = fig.add_subplot(gs[1, 2])
    for a_, q, lab, tag in ((ax, "ate", "(SE − S) − (HE − H): ΔΔATE (cm)", "e"), (ax2, "p11", "(SE − S) − (HE − H): ΔΔP11 (dB)", "f")):
        a_.axhline(0, color="0.3", lw=0.7, gid="zero_dd|%s" % q)
        for ci, c in enumerate(CORE):
            v = dd[(c, "S")][q] - dd[(c, "H")][q]
            a_.bar([ci], [v], width=0.55, color="#009E73" if q == "ate" else "#0072B2", gid="dd|%s|%s" % (q, c))
        a_.set_xticks(range(len(CORE)))
        a_.set_xticklabels([SHORTC[c] for c in CORE], rotation=35, ha="right", rotation_mode="anchor")
        a_.set_ylabel(lab, fontsize=7.5)
        a_.grid(axis="y", color="0.93", lw=0.5)
        panel_tag(a_, tag)
    fig.legend(handles=leg_handles(["H", "L", "S", "D"]), loc="upper center", bbox_to_anchor=(0.5, 0.985), ncol=4, frameon=False,
               title="X+E − X, fr1 k0 (one seed); marker = strategy X", title_fontsize=7)
    sim = {x: D.S(T.scr[("scale", x)])["trajectory"]["sim3_scale"] for x in ("H", "HE")}
    fig.text(0.5, -0.02, "Scale negative control (unit test test_scale_negative_control, bundle tests 67/67): centres scaled about "
             "frame 0 by 0.98 / 1.00 / 1.02 give identical residuals within 1e-9 px, so the term cannot see scale. "
             "Sim(3) scale factor on Scale L4: H %s, HE %s." % (f(sim["H"], 4), f(sim["HE"], 4)),
             ha="center", va="top", fontsize=6.6, wrap=True, gid="scale_note")
    fig.texts[-1].set_gid("scale_note")
    D.e3 = dd
    h, d_ = dd[("rot", "H")], dd[("rot", "D")]
    others = max(abs(dd[(c, x)]["ate"]) for c in ("clean", "trans", "scale", "yaw") for x in ("H", "L", "S", "D"))
    big = sorted((c, x) for c in CORE for x in ("H", "L", "S", "D") if abs(dd[(c, x)]["ate"]) > 0.2)
    assert big == [("rot", "D"), ("rot", "H")], big
    bound = math.ceil(others * 100) / 100
    assert others < bound, (others, bound)
    cap = {
        "en": "**Figure 4 (`fig_e3_pairs`).** Experiment 3, paired differences X+E − X on fr1 k0 for X ∈ {H, L, S, D} "
              "(one seed). (a) ΔP11, (b) ΔATE (grey band ±0.2 cm), (c) Δ mean rotation error, (d) Δ depth MAE on the "
              "common support of the pair. Only on Rotation L5 and only for H and D does the term change ATE by more than "
              "0.2 cm (HE − H %s cm, DE − D %s cm); on the other four conditions |ΔATE| < %s cm for every strategy. "
              "(e, f) (SE − S) − (HE − H) for ATE and P11. Bottom line: the scale negative control and the Sim(3) scale "
              "factors (the term cannot recover true scale)." % (f(h["ate"], 3), f(d_["ate"], 3), f(bound, 2)),
        "zh": "**图 4（`fig_e3_pairs`）。** 实验 3，fr1 k0 上 X+E − X 的配对差，X ∈ {H, L, S, D}（一个种子）。(a) ΔP11，"
              "(b) ΔATE（灰带 ±0.2 cm），(c) 平均旋转误差的差，(d) 两模型共同有效区域上深度 MAE 的差。只有在 Rotation L5、"
              "只有对 H 和 D，极线项使 ATE 的变化超过 0.2 cm（HE − H %s cm，DE − D %s cm）；其他四个条件上每种策略的 "
              "|ΔATE| < %s cm。(e, f) ATE 和 P11 的 (SE − S) − (HE − H)。图下文字：尺度负对照和 Sim(3) 尺度因子（极线项不能"
              "恢复真实尺度）。" % (f(h["ate"], 3), f(d_["ate"], 3), f(bound, 2))}
    return fig, cap


# ------------------------------------------------------------------ figure 5: epipolar figure (E3-14)
def line_segment(l, w, h):
    """clip the line a x + b y + c = 0 to the drawn image area [-0.5, w - 0.5] x [-0.5, h - 0.5] (imshow extent, pixel
    centres at integers); returns two points or None"""
    a, b, c = l
    x0, x1, y0, y1 = -0.5, w - 0.5, -0.5, h - 0.5
    pts = []
    if abs(b) > 1e-12:
        for x in (x0, x1):
            y = -(a * x + c) / b
            if y0 - 1e-9 <= y <= y1 + 1e-9:
                pts.append((x, y))
    if abs(a) > 1e-12:
        for y in (y0, y1):
            x = -(b * y + c) / a
            if x0 - 1e-9 <= x <= x1 + 1e-9:
                pts.append((x, y))
    pts = sorted(set((round(p[0], 9), round(p[1], 9)) for p in pts))
    if len(pts) < 2:
        return None
    return pts[0], pts[-1]


def fundamental_np(c2w_i, c2w_j, K):
    """numpy version of the bundle's robust3dgs.v2.geometry.fundamental_ji (independent implementation)"""
    flip = np.diag([1.0, -1.0, -1.0])
    Ri, Rj = c2w_i[:, :3] @ flip, c2w_j[:, :3] @ flip
    Ci, Cj = c2w_i[:, 3], c2w_j[:, 3]
    t = Rj.T @ (Ci - Cj)
    t = t / np.linalg.norm(t)
    tx = np.array([[0, -t[2], t[1]], [t[2], 0, -t[0]], [-t[1], t[0], 0]])
    Kinv = np.linalg.inv(K)
    return Kinv.T @ tx @ (Rj.T @ Ri) @ Kinv


def residuals_np(F, xi, xj):
    hi, hj = np.c_[xi, np.ones(len(xi))], np.c_[xj, np.ones(len(xj))]
    lj, li = hi @ F.T, hj @ F
    dj = np.abs((hj * lj).sum(1)) / np.hypot(lj[:, 0], lj[:, 1])
    di = np.abs((hi * li).sum(1)) / np.hypot(li[:, 0], li[:, 1])
    return 0.5 * (di + dj), lj, li


def epi_data(D):
    T = D.T
    rel = T.scr[("rot", "HE")]
    assert rel == "fr1/runs/fr1_pose_rot_7p34deg_k0_HE", rel
    idx = rc.J(O / "match_cache" / "index.json")
    key = idx["conditions"]["fr1_pose_rot_7p34deg_k0"]["key"]
    npz = O / "match_cache" / key / "matches.npz"
    note_input(npz)
    a = np.load(npz)
    names = [str(x) for x in a["names"]]
    n = len(names)
    pairs = a["pairs"]
    rows = np.flatnonzero(pairs[:, 2] == 3)
    dist = np.abs(pairs[rows, 0] - n / 2.0)
    tied = rows[dist == dist.min()]
    r = int(tied[np.argmin(pairs[tied, 0])])
    i, j = int(pairs[r, 0]), int(pairs[r, 1])
    s, e = int(a["inl_offsets"][r]), int(a["inl_offsets"][r + 1])
    xi_all, xj_all = a["inl_a"][s:e].astype(np.float64), a["inl_b"][s:e].astype(np.float64)
    w, h = int(a["wh"][0]), int(a["wh"][1])
    pick = EPI.stratified(xi_all, w, h, 8, EPI.term_rng(0))
    xi, xj = xi_all[pick], xj_all[pick]
    K = a["K"].astype(np.float64)
    sets = {}
    for lab, st in (("input", 0), ("30 %", 9000), ("final", 30000)):
        p = O / rel / "v2rec" / "cameras" / ("step-%06d.npz" % st)
        note_input(p)
        d = np.load(p)
        en = [EPI.name_key(x) for x in d["names"]]
        ci, cj = en.index(names[i]), en.index(names[j])
        c2w = d["c2w_scene_gl"]
        if st == 0:
            assert np.abs(d["c2w_scene_gl"] - d["c2w_input_scene_gl"]).max() == 0.0
        F = fundamental_np(c2w[ci], c2w[cj], K)
        res, lj, li = residuals_np(F, xi, xj)
        sets[lab] = {"step": st, "F": F, "r": res, "lj": lj, "li": li}
    imgs = {}
    for fr in (i, j):
        p = EPI_IN / ("epi_frame_%03d.png" % fr)
        note_input(p)
        assert sha(p) == str(a["png_sha256"][fr]), "frame %d copy != cache sha256" % fr
        imgs[fr] = mpimg.imread(str(p))
    note_input(EPI_CHECK)
    return {"key": key, "row": r, "tied": [int(x) for x in tied], "i": i, "j": j, "n": n, "pick": [int(x) for x in pick],
            "xi": xi, "xj": xj, "w": w, "h": h, "sets": sets, "imgs": imgs, "n_inl": e - s, "rel": rel,
            "tied_pairs": [(int(pairs[t, 0]), int(pairs[t, 1])) for t in tied], "depth": depth_view(i)}


def depth_view(i):
    """E3-14 depth panel: |rendered - GT depth| of training view i under its final camera (s08_depth_view.py on tool)"""
    base = Path(str(DEPTH_VIEW) % i)
    js, npz = base.with_suffix(".json"), base.with_suffix(".npz")
    note_input(js)
    note_input(npz)
    doc = json.loads(js.read_text())
    assert doc["npz_sha256"] == sha(npz) and doc["frame_i"] == i
    assert doc["max_abs_vs_step30000_export"] <= 1e-5 and doc["max_abs_dataparser_vs_input_export"] <= 1e-6
    a = np.load(npz)
    err, sup = a["err_m"].astype(np.float64), a["support"]
    assert np.array_equal(np.isfinite(err), sup)
    return {"err": err, "sup": sup, "median": float(np.median(err[sup])), "frac": float(sup.mean()), "doc": doc}


def fig_e3_epipolar(D):
    E = epi_data(D)
    D.epi = E
    fig = plt.figure(figsize=(7.4, 6.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 0.9], hspace=0.3, wspace=0.12)
    for col, (fr, pts, key) in enumerate(((E["i"], E["xi"], "li"), (E["j"], E["xj"], "lj"))):
        ax = fig.add_subplot(gs[0, col])
        im = E["imgs"][fr]
        ax.imshow(im, extent=(-0.5, im.shape[1] - 0.5, im.shape[0] - 0.5, -0.5), gid="image|%d" % fr)
        for lab, st in E["sets"].items():
            segs = []
            for l in st[key]:
                sg = line_segment(l, E["w"], E["h"])
                if sg is not None:
                    segs.append(sg)
            ax.add_collection(LineCollection(segs, colors=SET_COLOR[lab], linestyles=SET_LS[lab], linewidths=1.0,
                                             gid="lines|%d|%s" % (fr, lab)))
        ax.scatter(pts[:, 0], pts[:, 1], s=22, marker="o", facecolors="none", edgecolors="white", linewidths=1.4, zorder=5,
                   gid="pts|%d" % fr)
        for k_, (x, y) in enumerate(pts):
            ax.text(x + 7, y - 7, str(k_ + 1), color="white", fontsize=7, fontweight="bold", zorder=6, gid="ptlabel|%d|%d" % (fr, k_ + 1))
        ax.set_xlim(-0.5, im.shape[1] - 0.5)
        ax.set_ylim(im.shape[0] - 0.5, -0.5)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_xlabel("training frame %d (%s)%s" % (fr, "i" if col == 0 else "j = i + 3",
                                                  ": lines F^T x_j" if col == 0 else ": lines F x_i"), fontsize=7.5)
        panel_tag(ax, "ab"[col])
    ax = fig.add_subplot(gs[1, 0])
    off = {"input": -0.25, "30 %": 0.0, "final": 0.25}
    for lab, st in E["sets"].items():
        ax.bar(np.arange(1, 9) + off[lab], st["r"], width=0.24, color=SET_COLOR[lab], gid="r|%s" % lab,
               hatch={"input": "..", "30 %": "", "final": ""}[lab], edgecolor="white" if lab == "input" else None)
    ax.set_yscale("log")
    ax.set_ylim(0.1, 100)
    ax.set_xticks(range(1, 9))
    ax.set_xlabel("point (numbers as in a, b)")
    ax.set_ylabel("symmetric residual r (px), log")
    ax.grid(axis="y", color="0.93", lw=0.5)
    panel_tag(ax, "c")
    mr = {lab: float(np.mean(st["r"])) for lab, st in E["sets"].items()}
    fig.legend(handles=[Line2D([], [], color=SET_COLOR[lab], ls=SET_LS[lab], lw=1.3,
                               label="%s cameras (step %d): mean r %s px" % (lab, st["step"], f(mr[lab], 2)))
                        for lab, st in E["sets"].items()], loc="upper center", bbox_to_anchor=(0.5, 1.02), ncol=3,
               frameon=False, fontsize=6.8, title="HE, fr1 Rotation L5 k0 (%s); pair (%d, %d), gap 3, %d inliers; 8 points by "
               "the grid rule (term_rng(0))" % (D.T.ids[E["rel"]], E["i"], E["j"], E["n_inl"]), title_fontsize=7)
    # (d) depth error of training view i under the final camera
    dv = E["depth"]
    axd = fig.add_subplot(gs[1, 1])
    cmap = matplotlib.colormaps["viridis"].copy()
    cmap.set_bad("0.75")
    imd = axd.imshow(np.ma.masked_invalid(dv["err"]), cmap=cmap, vmin=0.0, vmax=0.5, interpolation="nearest",
                     extent=(-0.5, dv["err"].shape[1] - 0.5, dv["err"].shape[0] - 0.5, -0.5), gid="depth_err|%d" % E["i"])
    axd.set_xticks([])
    axd.set_yticks([])
    axd.set_xlabel("frame %d, final camera: |rendered − GT depth|\nmedian %s m on %s %% of pixels (grey: no support)"
                   % (E["i"], f(dv["median"], 3), f(100 * dv["frac"], 1)), fontsize=7)
    cb = fig.colorbar(imd, ax=axd, fraction=0.035, pad=0.02)
    cb.set_label("|depth error| (m), clipped at 0.5", fontsize=6.5)
    cb.ax.tick_params(labelsize=6)
    panel_tag(axd, "d")
    tp = [t for t in E["tied_pairs"] if t[0] != E["i"]][0]
    cap = {
        "en": "**Figure 5 (`fig_e3_epipolar`).** Epipolar figure of experiment 3 (plan §3.3, DECISIONS E3-14): fr1 "
              "Rotation L5 k0, HE run; the kept gap-3 pair (%d, %d) of its match cache (i closest to n_train/2; pair (%d, %d) "
              "is equally close and the smaller i is taken), 8 of its %d inliers chosen by the term's grid rule with seed 0. "
              "(a, b) The two training frames with the 8 points and their epipolar lines under the input cameras (dotted), "
              "the 30 %% export (dashed) and the final cameras (solid). (c) Symmetric residual r per point (log axis): mean "
              "%s px under the input cameras, %s px at 30 %% and %s px at the end. (d) Absolute depth error of training "
              "view i rendered by the final model under its final camera (equal to the step-30000 export), against the "
              "sensor depth, on pixels with depth and accumulation ≥ 0.5: median %s m on %s %% of the pixels; the colour "
              "scale is clipped at 0.5 m."
              % (E["i"], E["j"], tp[0], tp[1], E["n_inl"], f(mr["input"], 2), f(mr["30 %"], 2), f(mr["final"], 2),
                 f(dv["median"], 3), f(100 * dv["frac"], 1)),
        "zh": "**图 5（`fig_e3_epipolar`）。** 实验 3 的极线图（计划 §3.3，DECISIONS E3-14）：fr1 Rotation L5 k0 的 HE 运行；"
              "其匹配缓存中保留的间隔 3 图像对 (%d, %d)（i 最接近 n_train/2；(%d, %d) 同样接近，取较小的 i），用极线项的网格规则"
              "（种子 0）从 %d 个内点中选 8 个。(a, b) 两张训练帧，标出 8 个点及其在输入相机（点线）、30 %% 导出（虚线）和最终"
              "相机（实线）下的极线。(c) 每个点的对称残差 r（对数轴）：输入相机下平均 %s px，30 %% 时 %s px，最终 %s px。"
              "(d) 最终模型在训练视角 i 的最终相机（与 step 30000 的导出相同）下渲染的深度与传感器深度之差的绝对值，只算有深度且"
              "累积不透明度 ≥ 0.5 的像素：中位数 %s m，覆盖 %s %% 的像素；色标在 0.5 m 处截断。"
              % (E["i"], E["j"], tp[0], tp[1], E["n_inl"], f(mr["input"], 2), f(mr["30 %"], 2), f(mr["final"], 2),
                 f(dv["median"], 3), f(100 * dv["frac"], 1))}
    cap = {k: v.replace("%%", "%") for k, v in cap.items()}
    return fig, cap


# ------------------------------------------------------------------ figure 6: screening selection
def fig_selection(D):
    T = D.T
    cand = T.cand["result"]
    ms = rc.SCR[1:]
    v = {}
    for m in rc.SCR:
        v[m] = {}
        for c in CORE:
            rel = T.scr[(c, m)]
            s = D.S(rel)
            v[m][c] = {"p11": s["P11"]["psnr"], "ate": s["trajectory"]["ate_cm"], "rot": s["trajectory"]["rot_err_mean_deg"],
                       "cov": s["coverage_P00"]}
    H = v["H"]
    fig = plt.figure(figsize=(7.4, 5.8))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 1.0, 0.8], height_ratios=[1.25, 0.75], hspace=0.28, wspace=0.32)
    # (a) rule 1 as a table: one cell per method x item, the value written in it; pass = filled, fail = hatched
    ax_a = fig.add_subplot(gs[0, :])
    cols = [("p11", c) for c in CORE] + [("ate_trans", None), ("cov", None)]
    head = ["%s\nΔP11 (dB)\n%s" % (SHORTC[c], "≥ −0.1" if c == "clean" else "≥ −0.2") for c in CORE] + \
           ["Trans L5\nΔATE (cm)\n≤ +0.2", "min Δcov.\n(pp)\n≥ −1"]
    xs = [0, 1, 2, 3, 4, 5.25, 6.25]
    sel = {}
    for yi, m in enumerate(ms):
        r1 = cand["rule1"][m]
        for (kind, c), x in zip(cols, xs):
            if kind == "p11":
                d = v[m][c]["p11"] - H[c]["p11"]
                ok = d >= (-0.1 if c == "clean" else -0.2)
                assert ok == r1["p11_" + c]["ok"]
                sel[(m, "p11", c)] = (d, ok)
                gid, txt = "p11|%s|%s" % (m, c), f(d, 3, True)
            elif kind == "ate_trans":
                d = v[m]["trans"]["ate"] - H["trans"]["ate"]
                ok = d <= 0.2
                assert ok == r1["ate_trans"]["ok"]
                sel[(m, "ate_trans")] = (d, ok)
                gid, txt = "ate_trans|%s" % m, f(d, 3, True)
            else:
                d = min(100 * (v[m][c2]["cov"] - H[c2]["cov"]) for c2 in CORE)
                ok = d >= -1.0
                sel[(m, "cov")] = (d, ok)
                gid, txt = "cov|%s" % m, f(d, 2, True)
            ax_a.add_patch(Rectangle((x + 0.04, yi + 0.06), 0.92, 0.88, facecolor=PASS_BG if ok else "white",
                                     edgecolor=PASS_C if ok else FAIL_C, hatch="" if ok else "////", lw=1.0 if ok else 1.3,
                                     gid=gid))
            ax_a.text(x + 0.5, yi + 0.5, txt, ha="center", va="center", fontsize=7,
                      fontweight="normal" if ok else "bold", color="black" if ok else FAIL_C,
                      bbox=None if ok else dict(facecolor="white", edgecolor="none", pad=0.6), gid=gid + "|value")
        passed = r1["pass"]
        ax_a.text(7.55, yi + 0.5, "pass" if passed else "fail", fontsize=7.5, ha="left", va="center",
                  color=PASS_C if passed else FAIL_C, fontweight="bold", gid="rule1|%s" % m)
    for x, h in zip(xs, head):
        ax_a.text(x + 0.5, -0.12, h, ha="center", va="bottom", fontsize=6.3, gid="head|%g" % x)
    ax_a.text(7.55, -0.12, "rule 1", ha="left", va="bottom", fontsize=6.3, gid="head|rule1")
    ax_a.set_xlim(-0.05, 8.3)
    ax_a.set_ylim(len(ms) + 0.02, -0.02)
    ax_a.set_yticks([yi + 0.5 for yi in range(len(ms))])
    ax_a.set_yticklabels(ms)
    ax_a.set_xticks([])
    for sp in ("top", "right", "bottom", "left"):
        ax_a.spines[sp].set_visible(False)
    ax_a.tick_params(axis="y", length=0)
    ax_a.text(-0.02, 1.2, "a", transform=ax_a.transAxes, ha="right", va="bottom", fontsize=9, fontweight="bold", gid="tag|a")
    # (d) rule 2 for the rule-1 survivors (HE)
    ax_d = fig.add_subplot(gs[1, 0])
    ax_e = fig.add_subplot(gs[1, 1])
    passing = sorted(cand["rule2"])
    assert passing == ["HE"], passing
    m = passing[0]
    a_rot, a_H = v[m]["rot"]["ate"], H["rot"]["ate"]
    r_rot, r_H = v[m]["rot"]["rot"], H["rot"]["rot"]
    ax_d.scatter([a_H], [0], s=40, marker="D", color=COLOR["H"], zorder=5, gid="rule2_ate|H")
    ax_d.scatter([a_rot], [1], s=40, marker="D", facecolors="white", edgecolors=COLOR["H"], linewidths=1.3, zorder=5,
                 gid="rule2_ate|%s" % m)
    ax_d.axvline(a_H - 0.2, color=FAIL_C, ls="--", lw=0.9, gid="thr_rule2_ate")
    ax_d.set_yticks([0, 1])
    ax_d.set_yticklabels(["H", m])
    ax_d.set_xlim(4.0, 6.0)
    ax_d.set_xlabel("ATE Rotation L5 (cm); limit H − 0.2", fontsize=7.5)
    ax_e.scatter([r_H], [0], s=40, marker="D", color=COLOR["H"], zorder=5, gid="rule2_rot|H")
    ax_e.scatter([r_rot], [1], s=40, marker="D", facecolors="white", edgecolors=COLOR["H"], linewidths=1.3, zorder=5,
                 gid="rule2_rot|%s" % m)
    ax_e.axvline(r_H, color=FAIL_C, ls="--", lw=0.9, gid="thr_rule2_rot")
    ax_e.set_yticks([0, 1])
    ax_e.set_yticklabels(["H", m])
    ax_e.set_xlim(2.0, 3.0)
    ax_e.set_xlabel("rot mean Rotation L5 (°); limit H", fontsize=7.5)
    for a_, t, vv in ((ax_d, "b", (a_H, a_rot)), (ax_e, "c", (r_H, r_rot))):
        for yy, x in enumerate(vv):
            a_.text(x, yy - 0.22, f(x, 3), va="bottom", ha="center", fontsize=6.5, gid="rule2_value|%s|%d" % (t, yy))
        a_.set_ylim(-0.6, 1.6)
        a_.grid(axis="x", color="0.93", lw=0.5)
        a_.invert_yaxis()
        panel_tag(a_, t)
    axn = fig.add_subplot(gs[1, 2])
    axn.axis("off")
    axn.text(0.0, 0.95, "Rule 2 is applied only to the\nmethods passing rule 1: %s.\ncandidate = %s\n(outputs/candidate.json)."
             % (", ".join(passing), T.C), va="top", fontsize=7, transform=axn.transAxes, gid="cand_note")
    axn.legend(handles=[Patch(facecolor=PASS_BG, edgecolor=PASS_C, label="item passes (a)"),
                        Patch(facecolor="white", edgecolor=FAIL_C, hatch="////", label="item fails (a)"),
                        Line2D([], [], color=COLOR["H"], marker="D", ls="none", ms=5, label="H"),
                        Line2D([], [], color=COLOR["H"], marker="D", mfc="white", ls="none", ms=5, label="HE")],
               loc="lower left", frameon=False, fontsize=6.5)
    D.sel = sel
    dD, dDE = sel[("D", "ate_trans")][0], sel[("DE", "ate_trans")][0]
    cap = {
        "en": "**Figure 6 (`fig_selection`).** Screening selection (plan §3.4, frozen rules; fr1 k0, reference H). (a) Rule 1 "
              "for the seven methods, one cell per item with its value: ΔP11 against H on each core condition (limit −0.2 dB, "
              "Clean −0.1 dB), ΔATE on Translation L5 (limit +0.2 cm) and the smallest Δcoverage over the core five (limit "
              "−1 pp); filled green = item passes, hatched with red bold value = item fails. Only HE passes rule 1; the six "
              "others all fail the Translation L5 ATE item, D and DE only narrowly (%s and %s cm; D also fails Rotation L5 "
              "P11). (b, c) Rule 2 for HE on Rotation L5: ATE "
              "below H − 0.2 cm (dashed) and mean rotation error not above H's (dashed); candidate = HE."
              % (f(dD, 3, True), f(dDE, 3, True)),
        "zh": "**图 6（`fig_selection`）。** 筛选选择（计划 §3.4，冻结的规则；fr1 k0，参照 H）。(a) 七个方法的规则 1，每项一格并写出数值："
              "各核心条件上相对 H 的 ΔP11（下限 −0.2 dB，Clean −0.1 dB）、Translation L5 上的 ΔATE（上限 +0.2 cm）和核心五条件中"
              "最小的 Δ覆盖率（下限 −1 pp）；绿色实心 = 该项通过，斜线格加红色粗体数值 = 该项不通过。只有 HE 通过规则 1；其他六个"
              "方法都未通过 Translation L5 的 ATE 项，其中 D 和 DE 只差一点（%s 和 %s cm；D 还未通过 Rotation L5 的 P11）。(b, c) HE 在 Rotation L5 上的"
              "规则 2：ATE 低于 H − 0.2 cm（虚线），平均旋转误差不高于 H（虚线）；candidate = HE。"
              % (f(dD, 3, True), f(dDE, 3, True))}
    return fig, cap


# ------------------------------------------------------------------ figure 7: cross-scene confirmation
def fig_confirm(D):
    T = D.T
    V = T.verdict["result"]
    pairs = [(sc, k) for sc in SCENES for k in (1, 2)]
    rules = [("rot", "ate", "ΔATE Rotation L5 (cm)", -0.2, "≤ −0.2 cm"), ("trans", "ate", "ΔATE Translation L5 (cm)", 0.2, "≤ +0.2 cm"),
             ("exp", "p11", "ΔP11 Exposure L5 (dB)", -0.2, "≥ −0.2 dB")]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 3.3), sharey=False)
    vals = {}
    r0b = rc.J(O / "checks" / "R0b_T019.json")["diff"]["ATE_cm"]
    scr = D.S(T.scr[("rot", T.C)])["trajectory"]["ate_cm"] - D.S(T.scr[("rot", "H")])["trajectory"]["ate_cm"]
    for ax, (c, q, lab, thr, tl), tag in zip(axes, rules, "abc"):
        if c == "rot":
            ax.axhspan(-r0b, r0b, color="0.88", zorder=0, gid="r0b_band")
            ax.text(3.45, r0b, "R0b: same-cell H rerun\n|Δ| = %s cm" % f(r0b, 3), fontsize=6, ha="right", va="bottom",
                    color="0.3", gid="r0b_label")
            ax.scatter([-0.9], [scr], s=34, marker="D", facecolors="white", edgecolors=COLOR["H"], zorder=5, gid="screening_k0")
            ax.text(-0.9, scr + 0.06, "screening\nfr1 k0\n%s" % f(scr, 3), fontsize=6, ha="center", va="bottom", gid="screening_label")
        for xi, (sc, k) in enumerate(pairs):
            g = lambda m: D.S(T.conf[(sc, c, k, m)])
            x = (g(T.C)["trajectory"]["ate_cm"] - g("H")["trajectory"]["ate_cm"]) if q == "ate" else (g(T.C)["P11"]["psnr"] - g("H")["P11"]["psnr"])
            ok = x <= thr if q == "ate" else x >= thr
            key = {"rot": "ate_rot_ok", "trans": "ate_trans_ok", "exp": "p11_exposure_ok"}[c]
            assert ok == V["pairs"]["%s_k%d" % (sc, k)][key]
            vals[(sc, k, c)] = (x, ok)
            ax.bar([xi], [x], width=0.6, color=PASS_C if ok else "white", edgecolor=PASS_C if ok else FAIL_C,
                   hatch="" if ok else "xxx", gid="conf|%s|%s_k%d" % (c, sc, k))
            ax.text(xi, x + (0.02 if x >= 0 else -0.02), f(x, 3, True), ha="center", va="bottom" if x >= 0 else "top",
                    fontsize=6.3, gid="conf_value|%s|%s_k%d" % (c, sc, k))
        ax.axhline(thr, color=FAIL_C, ls="--", lw=0.9, gid="thr|%s" % c)
        ax.axhline(0, color="0.3", lw=0.6, gid="zero|%s" % c)
        ax.set_xticks(range(4))
        ax.set_xticklabels(["%s k%d" % p for p in pairs], rotation=30, ha="right", rotation_mode="anchor")
        if c == "rot":
            ax.set_xlim(-1.5, 3.5)
        ax.set_ylabel("HE − H: " + lab, fontsize=7.5)
        ax.text(0.98, 0.02 if thr < 0 else 0.98, "rule: " + tl, transform=ax.transAxes, ha="right",
                va="bottom" if thr < 0 else "top", fontsize=6.5, color=FAIL_C, gid="rule_label|%s" % c)
        ax.grid(axis="y", color="0.93", lw=0.5)
        panel_tag(ax, tag)
    axes[0].set_ylim(-0.75, 0.45)
    axes[1].set_ylim(-0.45, 0.3)
    axes[2].set_ylim(-0.3, 0.6)
    pp = {}
    for sc, k in pairs:
        okp = all(vals[(sc, k, c)][1] for c in ("rot", "trans", "exp"))
        assert okp == V["pairs"]["%s_k%d" % (sc, k)]["pass"]
        pp["%s_k%d" % (sc, k)] = okp
    fig.legend(handles=[Patch(facecolor=PASS_C, edgecolor=PASS_C, label="rule met"),
                        Patch(facecolor="white", edgecolor=FAIL_C, hatch="xxx", label="rule not met"),
                        Patch(color="0.88", label="± R0b rerun difference")],
               loc="upper center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False)
    fig.text(0.5, -0.04, "pair verdict: " + ", ".join("%s %s" % (p.replace("_", " "), "pass" if o else "fail") for p, o in pp.items())
             + "  →  not confirmed (outputs/verdict.json)", ha="center", fontsize=7, gid="verdict_note")
    fig.texts[-1].set_gid("verdict_note")
    fig.tight_layout(w_pad=1.2)
    assert V["confirmed"] is False and sorted(V["failing_pairs"]) == sorted(p for p, o in pp.items() if not o)
    D.conf = vals
    fails = sorted(p for p, o in pp.items() if not o)
    cap = {
        "en": "**Figure 7 (`fig_confirm`).** Cross-scene confirmation (plan §3.5, rule 3): HE − H in each of the 4 (scene, "
              "seed) pairs for the three rules, with the rule limits (dashed). (a) ΔATE on Rotation L5 (≤ −0.2 cm), with "
              "the screening value of fr1 k0 (%s cm, open diamond) and a grey band of ± the R0b difference between two H "
              "trainings of the same cell (%s cm); (b) ΔATE on Translation L5 (≤ +0.2 cm); (c) ΔP11 on Exposure L5 "
              "(≥ −0.2 dB). Hatched red = rule not met: fr1 k2 (%s cm) and fr3 k1 (%s cm) on Rotation L5, so the verdict "
              "is not confirmed; the Translation L5 and Exposure L5 rules are met in all four pairs."
              % (f(scr, 3), f(r0b, 3), f(vals[("fr1", 2, "rot")][0], 3), f(vals[("fr3", 1, "rot")][0], 3, True)),
        "zh": "**图 7（`fig_confirm`）。** 跨场景确认（计划 §3.5，规则 3）：4 个（场景, 种子）对中三条规则的 HE − H，虚线为规则"
              "界限。(a) Rotation L5 的 ΔATE（≤ −0.2 cm），空心菱形为筛选 fr1 k0 的值（%s cm），灰带为同一格两次 H 训练之差 R0b"
              "（± %s cm）；(b) Translation L5 的 ΔATE（≤ +0.2 cm）；(c) Exposure L5 的 ΔP11（≥ −0.2 dB）。红色斜线 = 不满足规则："
              "Rotation L5 上的 fr1 k2（%s cm）和 fr3 k1（%s cm），所以结论是未通过确认（not confirmed）；Translation L5 和 "
              "Exposure L5 的规则在四个对中都满足。"
              % (f(scr, 3), f(r0b, 3), f(vals[("fr1", 2, "rot")][0], 3), f(vals[("fr3", 1, "rot")][0], 3, True))}
    assert fails == ["fr1_k2", "fr3_k1"], fails
    return fig, cap


# ------------------------------------------------------------------ figure 8: cost
def fig_cost(D):
    T = D.T
    ms = rc.SCR + rc.DOF
    fig = plt.figure(figsize=(7.4, 6.0))
    gs = fig.add_gridspec(2, 3, hspace=0.62, wspace=0.42)
    st = {}
    for m in ms:
        rels = [T.scr[(c, m)] for c in CORE if (c, m) in T.scr]
        tw = [D.meta(r)["train_wall_s"] for r in rels]
        vr = [D.cost(r)["peak_gpu_mem_reserved_mb"] for r in rels]
        ng = [D.cost(r)["n_gaussians"] for r in rels]
        st[m] = {"n": len(rels), "tw": tw, "vr": vr, "ng": ng}
    x = {m: i for i, m in enumerate(ms)}
    for gi, (q, lab, tag) in enumerate((("tw", "training time (min)", "a"), ("vr", "peak VRAM reserved (MB)", "b"),
                                        ("ng", "Gaussians (k)", "c"))):
        ax = fig.add_subplot(gs[0, gi])
        for m in ms:
            vv = st[m][q]
            sc_ = {"tw": 1 / 60.0, "vr": 1.0, "ng": 1e-3}[q]
            hatch = "///" if m.endswith("E") and m not in rc.DOF else ""
            y = (m2(vv) if q != "vr" else max(vv)) * sc_
            ax.bar([x[m]], [y], width=0.65, color="white" if hatch else COLOR[m], edgecolor=COLOR[m], hatch=hatch,
                   gid="%s|%s" % (q, m))
            if q != "vr":
                ax.vlines([x[m]], min(vv) * sc_, max(vv) * sc_, color="0.2", lw=0.9, gid="%s_range|%s" % (q, m))
        ax.set_xticks(range(len(ms)))
        ax.set_xticklabels(["%s (%d)" % (m, st[m]["n"]) for m in ms], rotation=55, ha="right", rotation_mode="anchor", fontsize=6.5)
        ax.set_ylabel(lab + ("" if q == "vr" else ", mean (min–max)"), fontsize=7.5)
        ax.grid(axis="y", color="0.93", lw=0.5)
        panel_tag(ax, tag)
    # (d) X+E / X training time per condition
    ax = fig.add_subplot(gs[1, 0:2])
    off = {"H": -0.27, "L": -0.09, "S": 0.09, "D": 0.27}
    allr = []
    for xx in ("H", "L", "S", "D"):
        for ci, c in enumerate(CORE):
            a, b = D.meta(T.scr[(c, xx + "E")])["train_wall_s"], D.meta(T.scr[(c, xx)])["train_wall_s"]
            r = 100 * (a / b - 1)
            allr.append(r)
            ax.bar([ci + off[xx]], [r], width=0.17, color=COLOR[xx], gid="epair|%s|%s" % (xx, c))
    med = stt.median(allr)
    ax.axhline(med, color="0.2", ls="--", lw=0.9, gid="median")
    ax.text(4.55, med + 1, "median %s %%" % f(med, 1, True), fontsize=6.5, ha="right", gid="median_label")
    ax.axhline(0, color="0.3", lw=0.6, gid="zero_epair")
    ax.set_xticks(range(len(CORE)))
    ax.set_xticklabels([SHORTC[c] for c in CORE])
    ax.set_ylabel("X+E vs X training time (%)", fontsize=7.5)
    ax.legend(handles=[Patch(color=COLOR[xx], label="%sE / %s" % (xx, xx)) for xx in ("H", "L", "S", "D")], fontsize=6.5,
              frameon=False, ncol=4, loc="upper left")
    ax.set_ylim(-20, 45)
    ax.grid(axis="y", color="0.93", lw=0.5)
    panel_tag(ax, "d")
    # (e) confirmation cost rule (D27)
    ax = fig.add_subplot(gs[1, 2])
    V = T.verdict["result"]["cost"]
    idx = rc.J(O / "match_cache" / "index.json")
    cc = {}
    for si, sc in enumerate(SCENES):
        build = idx["conditions"]["%s_k1" % rc.BASE["rot"][si]]["first_build_time_s"]
        he = m2([D.meta(T.conf[(sc, c, k, T.C)])["train_wall_s"] for c in CONDS for k in (1, 2)])
        h = m2([D.meta(T.conf[(sc, c, k, "H")])["train_wall_s"] for c in CONDS for k in (1, 2)])
        r = (build + he) / h - 1
        assert abs(r - V[sc]["relative_extra"]) < 1e-9
        cc[sc] = r
        x0 = si * 2.6
        ax.bar([x0], [h / 60], width=0.8, color=COLOR["H"], gid="conf_H|%s" % sc)
        ax.bar([x0 + 0.9], [he / 60], width=0.8, color="white", edgecolor=COLOR["H"], hatch="///", gid="conf_HE|%s" % sc)
        ax.bar([x0 + 0.9], [build / 60], bottom=[he / 60], width=0.8, color="0.2", gid="conf_cache|%s" % sc)
        ax.hlines([1.2 * h / 60], x0 - 0.45, x0 + 1.35, colors=FAIL_C, linestyles="--", lw=0.9, gid="conf_limit|%s" % sc)
        ax.text(x0 + 0.9, (he + build) / 60 + 0.25, f(100 * r, 1, True) + " %", ha="center", fontsize=6.5, gid="conf_ratio|%s" % sc)
    ax.set_xticks([0, 0.9, 2.6, 3.5])
    ax.set_xticklabels(["fr1 H", "fr1 HE", "fr3 H", "fr3 HE"], rotation=35, ha="right", rotation_mode="anchor", fontsize=7)
    ax.set_ylabel("mean training time (min)\n12 runs each; HE + first cache build", fontsize=7)
    ax.set_ylim(0, 13)
    ax.text(0.0, 12.6, "dashed: H × 1.2 (high-cost limit)", fontsize=6, color=FAIL_C, va="top", gid="conf_limit_label")
    panel_tag(ax, "e")
    D.cost = {"st": st, "med": med, "cc": cc}
    cap = {
        "en": "**Figure 8 (`fig_cost`).** Cost. (a–c) Screening (fr1 k0; number of runs in brackets): training time (mean, "
              "min–max), peak reserved VRAM (largest run) and final Gaussian count (mean, min–max); X+E hatched. (d) Training "
              "time of X+E relative to X per condition; median %s %%. The Rotation L5 outliers follow the Gaussian count "
              "(LE and SE slower, DE faster than D). (e) Confirmation cost rule: mean training time of H and of HE plus the "
              "first match-cache build (dark top; a few seconds, drawn in minutes like the bars), 12 runs each, against H × 1.2 (dashed): %s %% in fr1 and %s %% "
              "in fr3, so HE is not a high-cost control." % (f(med, 1, True), f(100 * cc["fr1"], 1, True), f(100 * cc["fr3"], 1, True)),
        "zh": "**图 8（`fig_cost`）。** 代价。(a–c) 筛选（fr1 k0；括号内为运行数）：训练时间（平均，最小–最大）、峰值 reserved 显存"
              "（最大的运行）和最终高斯数（平均，最小–最大）；X+E 带斜线。(d) 各条件上 X+E 相对 X 的训练时间；中位数 %s %%。"
              "Rotation L5 的离群值跟高斯数有关（LE、SE 更慢，DE 比 D 快）。(e) 确认阶段的代价规则：H 的平均训练时间，HE 的平均"
              "训练时间加匹配缓存首次构建（深色顶部；只有几秒，和柱子一样按分钟画），各 12 次运行，对照 H × 1.2（虚线）：fr1 %s %%，fr3 %s %%，所以 HE "
              "不是高代价对照。" % (f(med, 1, True), f(100 * cc["fr1"], 1, True), f(100 * cc["fr3"], 1, True))}
    cap = {k: v.replace("%%", "%") for k, v in cap.items()}
    return fig, cap


FIGS = ["fig_e1_cells", "fig_e2_lr", "fig_e2_curves", "fig_e3_pairs", "fig_e3_epipolar", "fig_selection", "fig_confirm", "fig_cost"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    D = Data()
    FIG.mkdir(exist_ok=True)
    (FIG / "data").mkdir(exist_ok=True)
    jpath = FIG / "data" / "figure_numbers.json"
    cpath = FIG / "data" / "captions.json"
    J = json.loads(jpath.read_text()) if (a.only and jpath.exists()) else {"figures": {}}
    CAP = json.loads(cpath.read_text()) if (a.only and cpath.exists()) else {}
    for name in FIGS:
        if a.only and name not in a.only:
            continue
        fig, cap = globals()[name](D)
        el = dump(fig)
        p = FIG / (name + ".png")
        fig.savefig(p, metadata={"Software": None})
        plt.close(fig)
        J["figures"][name] = {"png": "figures/%s.png" % name, "sha256": sha(p), "n_elements": len(el), "elements": el}
        CAP[name] = cap
        print("wrote %s (%d plotted elements)" % (p.relative_to(ROOT), len(el)))
    J["runs_read"] = sorted(D.read)
    J["inputs_sha256"] = dict(sorted(INPUTS.items()))
    J["matplotlib"] = matplotlib.__version__
    J["numpy"] = np.__version__
    J["python"] = sys.version.split()[0]
    jpath.write_text(json.dumps(J, indent=1, ensure_ascii=False) + "\n")
    cpath.write_text(json.dumps(CAP, indent=1, ensure_ascii=False) + "\n")
    print("wrote", jpath.relative_to(ROOT), "and", cpath.relative_to(ROOT))


if __name__ == "__main__":
    main()
