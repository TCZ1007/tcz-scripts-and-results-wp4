#!/usr/bin/env python3
"""s07 (local, read-only on the data, CPU): figures of the WP4 round-1 results doc (/paper-figure, format png).

    <venv with matplotlib>/bin/python scripts/make_figures.py [--only NAME ...]

One function per figure (a deliberate alternative to one script per figure: they share the loaders, the palette and the
artist dump). Inputs are only the products s06 checked (all under wp4-correction/, read-only):
  remote-mirror/outputs/report_v2_localw/{cells.csv,winners.csv,report.md}   main report (localw, k0 + k1, 224 runs)
  remote-mirror/outputs/plan.tsv                                            level values per (scene, kind, level)
  refine-logs/orchestration/s06_tables.json                                 cost and parameters per method (s06)
  code/wp4_bundle_20261212/formal/analyze.py                                decision numbers (MIN_ADV, COLLAPSE, ATE_MARGIN)
  ../wp2-v2-degradations/refine-logs/EXPERIMENT_RESULTS.md §4.1, §4.3       WP2's 1 dB points (aligned, criterion (b))
  data/wp2_window_table.md                                                  WP2 so3 loss at fr1 pose_trans L5 (s06 §5 note)
  refine-logs/orchestration/s03_report.md, s04_report.md                    cross-host band, plan's blur-time assumption
Nothing is judged anew; no score is recomputed from the per-view metrics here (scripts/figure_asserts.py does that).

Writes figures/<name>.png (300 dpi) and figures/data/figure_numbers.json: every plotted number, read back from the
matplotlib artists after drawing (each artist carries a gid), the sha256 of every PNG and of every input.
"""
import argparse
import csv
import hashlib
import json
import re
import statistics as stt
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                                  # noqa: E402
from matplotlib.collections import LineCollection, PathCollection               # noqa: E402
from matplotlib.lines import Line2D                                              # noqa: E402
from matplotlib.markers import MarkerStyle                                       # noqa: E402
from matplotlib.patches import Patch, Rectangle                                  # noqa: E402
from matplotlib.text import Text                                                 # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
O = ROOT / "outputs"  # pub-vamr layout
REP = O / "report_v2_localw"
FIG = ROOT / "figures"
WP2_DOC = ROOT.parent / "wp2-v2-degradations" / "refine-logs" / "EXPERIMENT_RESULTS.md"
SCENES = ("fr1", "fr3")
SCENE_LONG = {"fr1": "fr1/desk", "fr3": "fr3/long_office_household"}
METHODS = ["fixed", "exp_linear", "so3", "so3hi", "so3hi_exp_linear", "so3hi_exp_blur"]
SHORT = {"fixed": "fixed", "exp_linear": "exp", "so3": "so3", "so3hi": "so3hi", "so3hi_exp_linear": "so3hi+exp",
         "so3hi_exp_blur": "so3hi+exp+blur"}
LONG = {v: k for k, v in SHORT.items()}
MAIN, BLUR = "so3hi_exp_linear", "so3hi_exp_blur"
KINDS = ["pose_rot", "pose_trans", "drift_scale", "drift_yaw", "blur", "exposure", "noise", "stride"]
UNIT = {"pose_rot": "°", "pose_trans": "cm", "drift_scale": "%", "drift_yaw": "°/m", "blur": "s", "exposure": "EV",
        "noise": "DN", "stride": ""}
XLABEL = {"pose_rot": "rotation jitter (°)", "pose_trans": "translation jitter (cm)", "drift_scale": "scale drift (%)",
          "drift_yaw": "yaw drift (°/m)", "blur": "blur exposure time (s)", "exposure": "exposure change (EV)",
          "noise": "sensor noise (DN)", "stride": "frame stride n (every n-th frame)"}
# Okabe-Ito (colour-blind safe), one marker per method as a second cue
COLOR = {"fixed": "#000000", "exp_linear": "#E69F00", "so3": "#56B4E9", "so3hi": "#009E73", MAIN: "#D55E00", BLUR: "#CC79A7"}
MARK = {"fixed": "o", "exp_linear": "v", "so3": "s", "so3hi": "^", MAIN: "D", BLUR: "P"}
SCENE_MARK = {"fr1": "o", "fr3": "s"}

plt.rcParams.update({
    "font.size": 9, "font.family": "serif", "font.serif": ["DejaVu Serif"], "axes.labelsize": 9, "axes.titlesize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "figure.dpi": 300, "savefig.dpi": 300,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.05, "axes.spines.top": False, "axes.spines.right": False,
    "mathtext.fontset": "dejavuserif", "svg.hashsalt": "wp4-s07", "path.simplify": False})

INPUTS = {}


def rd(p):
    p = Path(p)
    b = p.read_bytes()
    INPUTS[str(p.resolve().relative_to(ROOT.parent))] = hashlib.sha256(b).hexdigest()
    return b.decode()


# ------------------------------------------------------------------ loaders (verified products only)
def load_cells():
    """{(kind, level): {method: {(scene, k): {column: float}}}} from report_v2_localw/cells.csv"""
    C = defaultdict(lambda: defaultdict(dict))
    rows = list(csv.DictReader(rd(REP / "cells.csv").splitlines()))
    for r in rows:
        C[(r["kind"], int(r["level"]))][r["method"]][(r["scene"], int(r["k"]))] = {
            c: float(v) for c, v in r.items() if c not in ("scene", "kind", "level", "k", "method")}
    return C


def load_winners():
    return [dict(r, level=int(r["level"])) for r in csv.DictReader(rd(REP / "winners.csv").splitlines())]


def load_levels():
    """{(scene, kind, level): value} from plan.tsv"""
    out = {}
    for r in csv.DictReader(rd(O / "plan.tsv").splitlines(), delimiter="\t"):
        if r["value"]:
            v = float(r["value"])
            assert out.setdefault((r["scene"], r["kind"], int(r["level"])), v) == v
    return out


def decision():
    an = rd(ROOT / "code" / "wp4_bundle_20261212" / "formal" / "analyze.py")
    m = re.search(r"^MIN_ADV, SIDE, COLLAPSE, ATE_MARGIN, N_BOOT = (.+)$", an, re.M)
    return dict(zip(("MIN_ADV", "SIDE", "COLLAPSE", "ATE_MARGIN", "N_BOOT"), (float(x) for x in m.group(1).split(","))))


def wp2_points():
    """{(scene, arm, kind): raw cell text} of WP2's '(b) PSNR -1 dB' column, aligned score (as results_check.py reads it)"""
    t = rd(WP2_DOC)
    out = {}
    for sc, sec in (("fr1", "### 4.1"), ("fr3", "### 4.3")):
        i = t.index(sec)
        j = t.find("\n### ", i + len(sec))
        for l in t[i:j].splitlines():
            c = [x.strip() for x in l.strip("|").split("|")]
            if len(c) > 9 and c[2] == "对齐":
                out[(sc, c[0], c[1])] = c[8]
    return out


def wp2_point_value(raw):
    """('value', x) | ('not_exceeded', l_tol) | ('smallest_level', None)"""
    if raw.startswith("未超过"):
        return "not_exceeded", float(re.search(r"ℓ_tol (\d+(?:\.\d+)?)", raw).group(1))
    if raw.startswith("最小档已 > 1 dB"):
        return "smallest_level", None
    return "value", float(re.match(r"(\d+(?:\.\d+)?)", raw).group(1))


def wp2_so3_fr1_pose_trans_L5():
    """(level text, so3 loss at fr1 L5) from data/wp2_window_table.md, pose_trans section"""
    t = rd(ROOT / "data" / "wp2_window_table.md")
    sec = t[t.index("## pose_trans"):]
    sec = sec[: sec.find("\n## ", 5)]
    row = next(l for l in sec.splitlines() if l.startswith("| **L5** |"))
    c = [x.strip() for x in row.strip("|").split("|")]
    return c[1], float(c[3])


def crosshost_band():
    m = re.search(r"±(\d+\.\d+)–(\d+\.\d+) dB", rd(ROOT / "refine-logs" / "orchestration" / "s03_report.md"))
    return float(m.group(1)), float(m.group(2))


def plan_blur_ratio():
    return float(re.search(r"train × (\d+(?:\.\d+)?)\)", rd(ROOT / "refine-logs" / "orchestration" / "s04_report.md")).group(1))


def report_table(section):
    t = rd(REP / "report.md")
    i = t.index(section)
    j = t.find("\n## ", i + len(section))
    rows = [l for l in t[i: j if j >= 0 else len(t)].splitlines() if l.startswith("|")]
    return [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows[2:]]


def s06_tables():
    return json.loads(rd(ROOT / "refine-logs" / "orchestration" / "s06_tables.json"))


# ------------------------------------------------------------------ helpers
def m2(xs):
    """mean over seeds within a scene, then over scenes: xs = {(scene, k): value}"""
    by = defaultdict(list)
    for (sc, _), v in xs.items():
        by[sc].append(v)
    return stt.mean(stt.mean(v) for v in by.values())


def per_pair(C, cell, a, b, col="localw_psnr"):
    A, B = C[cell][a], C[cell][b]
    return {key: A[key][col] - B[key][col] for key in sorted(set(A) & set(B))}


def cellname(cell):
    return cell[0] if cell[0] == "clean" else "%s L%d" % cell


def ties_of(note):
    for n in note.split("; "):
        if n.startswith("tie: "):
            return n[5:]
    return ""


def fmt_level(kind, v):
    s = ("%g" % v)
    return s + ("" if kind == "stride" else (" " + UNIT[kind] if UNIT[kind] in ("cm", "s", "EV", "DN", "%", "°/m") else UNIT[kind]))


def scat(ax, x, y, gid, m, filled=True, size=22, z=3, marker=None, edge=None):
    c = COLOR[m]
    return ax.scatter([x], [y], s=size, marker=marker or MARK[m], gid=gid, zorder=z, linewidths=0.9,
                      facecolors=c if filled else "white", edgecolors=edge or c)


def color_hex(c):
    return matplotlib.colors.to_hex(c, keep_alpha=False)


def marker_name(coll):
    """the marker of a scatter collection, by matching its path with the marker styles used here ("?" if none)"""
    v = coll.get_paths()[0].vertices
    for name in ("o", "s", "D", "^", "v", "P", "*", "|"):
        ms = MarkerStyle(name)
        ref = ms.get_path().transformed(ms.get_transform()).vertices
        if ref.shape == v.shape and abs(ref - v).max() < 1e-9:
            return name
    return "?"


def dump(fig):
    """everything drawn, read back after drawing: elements with a gid (data coordinates, or the transform named in
    "coords"), axes limits/scales/labels, the visible tick labels, every legend, and every other text of the figure"""
    fig.canvas.draw()
    out = {}

    def put(g, v):
        assert g not in out, "duplicate gid %s" % g
        out[g] = v

    tick_ids = set()
    for i, ax in enumerate(fig.axes):
        x0, x1 = sorted(ax.get_xlim())
        y0, y1 = sorted(ax.get_ylim())
        put("axes|%d" % i, {"type": "axes", "xlim": [float(x0), float(x1)], "ylim": [float(y0), float(y1)],
                            "xscale": ax.get_xscale(), "yscale": ax.get_yscale(), "xlabel": ax.get_xlabel(),
                            "ylabel": ax.get_ylabel(), "title": ax.get_title()})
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
                continue
            if isinstance(a, Line2D):
                put(g, {"type": "line", "x": [float(v) for v in a.get_xdata()], "y": [float(v) for v in a.get_ydata()],
                        "color": color_hex(a.get_color())})
            elif isinstance(a, PathCollection):
                put(g, {"type": "points", "xy": [[float(p[0]), float(p[1])] for p in a.get_offsets()],
                        "edge": color_hex(a.get_edgecolor()[0]), "face": color_hex(a.get_facecolor()[0]),
                        "marker": marker_name(a)})
            elif isinstance(a, LineCollection):
                put(g, {"type": "segments", "segs": [[[float(p[0]), float(p[1])] for p in s] for s in a.get_segments()]})
            elif isinstance(a, Rectangle):
                put(g, {"type": "rect", "x": float(a.get_x()), "y": float(a.get_y()), "w": float(a.get_width()),
                        "h": float(a.get_height()), "face": color_hex(a.get_facecolor()), "hatch": a.get_hatch() or "",
                        "dashed": a.get_linestyle() not in ("-", "solid")})
            elif isinstance(a, Text):
                tr = a.get_transform()
                put(g, {"type": "text", "text": a.get_text(), "x": float(a.get_position()[0]), "y": float(a.get_position()[1]),
                        "coords": "data" if tr == ax.transData else "axes" if tr == ax.transAxes else "other"})
    legs = list(fig.legends) + [ax.get_legend() for ax in fig.axes if ax.get_legend()]
    for i, lg in enumerate(legs):
        put("legend|%d" % i, {"type": "legend", "labels": [t.get_text() for t in lg.get_texts()],
                              "markers": [h.get_marker() if isinstance(h, Line2D) else "patch" for h in lg.legend_handles]})
    texts = sorted({t.get_text() for t in fig.findobj(Text) if t.get_visible() and t.get_text().strip() and id(t) not in tick_ids})
    put("alltext", {"type": "alltext", "texts": texts})
    return out


def method_legend(ax_or_fig, methods, extra=(), loc="upper center", anchor=(0.5, 0.0), ncol=None, fig=True):
    h = [Line2D([], [], color=COLOR[m], marker=MARK[m], ls="-", lw=1.2, ms=5, label=SHORT[m]) for m in methods]
    h += list(extra)
    kw = dict(handles=h, loc=loc, bbox_to_anchor=anchor, ncol=ncol or min(len(h), 4), frameon=False,
              handlelength=1.8, columnspacing=1.2)
    return (ax_or_fig.legend(**kw) if fig else ax_or_fig.legend(**kw))


# ------------------------------------------------------------------ figures
def fig_winners(D):
    C, W = D["C"], D["W"]
    fig, ax = plt.subplots(figsize=(7.0, 5.6))
    n = len(W)
    for i, w in enumerate(W):
        cell = (w["kind"], w["level"])
        y = n - 1 - i
        win, gain = w["winner"], float(w["gain_over_fixed"])
        tie = ties_of(w["note"])
        one = int(w["seeds"]) == 1
        b = ax.barh([y], [gain], height=0.62, color=COLOR[win], alpha=0.35 if tie else 0.8,
                    hatch="////" if tie else None, edgecolor=COLOR[win], linewidth=0.8, linestyle="--" if one else "-")[0]
        b.set_gid("bar|%s" % cellname(cell))
        ax.hlines([y], float(w["ci_low"]), float(w["ci_high"]), color="0.25", lw=1.0, gid="ci|%s" % cellname(cell), zorder=4)
        for (sc, k), v in per_pair(C, cell, win, "fixed").items():
            dy = (-0.13 if sc == "fr1" else 0.13)
            ax.scatter([v], [y + dy], s=14, marker=SCENE_MARK[sc], gid="pt|%s|%s|k%d" % (cellname(cell), sc, k), zorder=5,
                       facecolors="0.15" if k == 0 else "white", edgecolors="0.15", linewidths=0.7)
        if win != w["best"]:
            assert w["best"] == MAIN
            ax.scatter([m2(per_pair(C, cell, MAIN, "fixed"))], [y], s=34, marker="D", gid="best|%s" % cellname(cell), zorder=6,
                       facecolors="white", edgecolors=COLOR[MAIN], linewidths=1.3)
        lab = []
        if tie:
            lab.append("tie: " + tie)
        if one:
            lab.append("1 seed")
        if lab:
            xr = max(float(w["ci_high"]), max(per_pair(C, cell, win, "fixed").values()))
            ax.text(xr + 0.15, y, "; ".join(lab), va="center", ha="left", fontsize=7, gid="label|%s" % cellname(cell))
    ax.set_yticks(range(n))
    ax.set_yticklabels([cellname((w["kind"], w["level"])) for w in reversed(W)])
    ax.set_xlabel("localw PSNR gain of the winner over fixed (dB)")
    ax.axvline(0, color="0.5", lw=0.6)
    ax.set_xlim(0, 10.6)
    ax.set_ylim(-0.7, n - 0.3)
    win_methods = [m for m in METHODS if any(w["winner"] == m for w in W)]
    extra = [Patch(facecolor="white", edgecolor="0.3", hatch="////", label="tie (simplest method shown)"),
             Line2D([], [], color="0.25", lw=1.0, label="95% bootstrap interval"),
             Line2D([], [], ls="", marker="o", mfc="0.15", mec="0.15", ms=4, label="fr1 k0 (open: k1)"),
             Line2D([], [], ls="", marker="s", mfc="0.15", mec="0.15", ms=4, label="fr3 k0 (open: k1)"),
             Line2D([], [], ls="", marker="D", mfc="white", mec=COLOR[MAIN], mew=1.3, ms=5, label="so3hi+exp (best mean), if not the bar"),
             Patch(facecolor="white", edgecolor="0.3", linestyle="--", label="1 seed (k0 only)")]
    h = [Patch(facecolor=COLOR[m], edgecolor=COLOR[m], alpha=0.8, label="winner: " + SHORT[m]) for m in win_methods]
    fig.legend(handles=h + extra, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=3, frameon=False, fontsize=7.5)
    return fig


def fig_loss(D, kind):
    C, L, P, dec = D["C"], D["levels"], D["wp2"], D["dec"]
    cells = sorted([c for c in C if c[0] == kind], key=lambda c: c[1])
    methods = [m for m in METHODS if all(m in C[c] for c in cells)]
    # small multiplicative x offset per method (log axis) so that near-equal markers stay visible; lines stay at the level
    dodge = {m: 10 ** (0.016 * (i - (len(methods) - 1) / 2)) for i, m in enumerate(methods)}
    D.setdefault("dodge", {})[kind] = dodge
    one_seed = all(k == 0 for c in cells for m in methods for (_, k) in C[c][m])
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.0), sharey=True)
    xs_all = [L[(sc, kind, c[1])] for sc in SCENES for c in cells]
    wp2x = []
    for sc in SCENES:
        for arm in ("fixed", "so3"):
            if (sc, arm, kind) in P:
                t, v = wp2_point_value(P[(sc, arm, kind)])
                if v is not None:
                    wp2x.append(v)
    lo, hi = min(xs_all + wp2x), max(xs_all + wp2x)
    xl = (lo / 1.6, hi * 1.6)
    for ax, sc in zip(axes, SCENES):
        for m in methods:
            clean = stt.mean(v["localw_psnr"] for (s, k), v in C[("clean", 0)][m].items() if s == sc)
            xs, ys = [], []
            for c in cells:
                x = L[(sc, kind, c[1])]
                runs = {k: v["localw_psnr"] for (s, k), v in C[c][m].items() if s == sc}
                for k, v in sorted(runs.items()):
                    scat(ax, x * dodge[m], clean - v, "pt|%s|%s|L%d|k%d" % (sc, m, c[1], k), m, filled=(k == 0),
                         size=42 if m == "fixed" else 20, z=2.5 if m == "fixed" else 3)      # fixed larger, drawn below
                xs.append(x)
                ys.append(clean - stt.mean(runs.values()))
            ax.plot(xs, ys, color=COLOR[m], lw=1.2, gid="mean|%s|%s" % (sc, m), zorder=2)
        ax.axhline(dec["COLLAPSE"], color="0.35", ls="--", lw=0.8, gid="collapse|%s" % sc, zorder=1)
        ax.axhline(0, color="0.75", lw=0.6, zorder=0)
        notes = []
        for arm, col in (("fixed", COLOR["fixed"]), ("so3", COLOR["so3"])):
            if (sc, arm, kind) not in P:
                continue
            t, v = wp2_point_value(P[(sc, arm, kind)])
            if t == "value":
                ax.scatter([v], [dec["COLLAPSE"]], s=90, marker="*", gid="wp2|%s|%s" % (sc, arm), zorder=7,
                           facecolors=col, edgecolors="black", linewidths=0.6)
                notes.append("%s %s" % (arm, fmt_level(kind, v)))
            elif t == "not_exceeded":
                notes.append("%s: not reached up to %s" % (arm, fmt_level(kind, v)))
            else:
                notes.append("%s: smallest level already > 1 dB" % arm)
        txt = "WP2 1 dB points (aligned score):\n" + "; ".join(notes)
        if kind == "pose_trans" and sc == "fr1":
            lv, loss = D["wp2_ptL5"]
            txt += ("\nso3 %s lies just above L5 = %s,\nbut the coarse interval is L4–L5 (so3 loss at L5 %.2f dB)"
                    % (fmt_level(kind, wp2_point_value(P[("fr1", "so3", kind)])[1]), lv, loss))
        ax.text(0.02, 0.97, txt, transform=ax.transAxes, va="top", fontsize=6.3, gid="wp2note|%s" % sc,
                bbox=dict(facecolor="white", edgecolor="0.8", boxstyle="round,pad=0.25", lw=0.5))
        ax.set_xscale("log")
        ax.set_xlim(*xl)
        ax.set_xticks([L[(sc, kind, c[1])] for c in cells])
        ax.set_xticklabels(["L%d\n%s" % (c[1], fmt_level(kind, L[(sc, kind, c[1])])) for c in cells])
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_xlabel(XLABEL[kind] + ", log scale", fontsize=8)
        ax.set_title(SCENE_LONG[sc], fontsize=8.5)
    axes[0].set_ylabel("loss from own clean,\nlocalw PSNR (dB)")
    ymin, ymax = axes[0].get_ylim()
    lo_, hi_ = min(ymin, -0.3), max(ymax, dec["COLLAPSE"] + 0.6)
    axes[0].set_ylim(lo_, hi_ + (0.75 if kind == "pose_trans" else 0.45) * (hi_ - lo_))     # headroom for the WP2 box
    extra = [Line2D([], [], color="0.35", ls="--", lw=0.8, label="1 dB (COLLAPSE)"),
             Line2D([], [], ls="", marker="o", mfc="0.3", mec="0.3", ms=4, label="k0 only (one seed)" if one_seed else "k0 (open: k1)")]
    if any((sc, a, kind) in P and wp2_point_value(P[(sc, a, kind)])[0] == "value" for sc in SCENES for a in ("fixed", "so3")):
        extra.append(Line2D([], [], ls="", marker="*", mfc=COLOR["fixed"], mec="black", ms=8, label="WP2 fixed 1 dB point (aligned)"))
    if any((sc, "so3", kind) in P for sc in SCENES):
        extra.append(Line2D([], [], ls="", marker="*", mfc=COLOR["so3"], mec="black", ms=8, label="WP2 so3 1 dB point (aligned)"))
    method_legend(fig, methods, extra, ncol=4, anchor=(0.5, 0.0))
    fig.tight_layout(w_pad=2.5)
    return fig


def fig_ties(D):
    C, dec = D["C"], D["dec"]
    lo_b, hi_b = D["band"]
    pairs = []
    for cell in D["cells"]:
        ms = sorted(m for m in METHODS if m in C[cell])
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                per = per_pair(C, cell, a, b)
                if len(per) != 4:
                    continue
                dk = [stt.mean(per[(sc, k)] for sc in SCENES) for k in (0, 1)]
                if abs(stt.mean(dk)) < 0.3:
                    pairs.append((cell, a, b, dk))
    pairs.sort(key=lambda p: (p[0][0], p[0][1], p[1], p[2]))
    fig, ax = plt.subplots(figsize=(7.0, 6.2))
    n = len(pairs)
    ax.add_patch(Rectangle((-hi_b, -1), 2 * hi_b, n + 1, facecolor="0.88", edgecolor="none", zorder=0, gid="band|outer"))
    ax.add_patch(Rectangle((-lo_b, -1), 2 * lo_b, n + 1, facecolor="0.78", edgecolor="none", zorder=0, gid="band|inner"))
    ax.vlines([-dec["MIN_ADV"], dec["MIN_ADV"]], -1, n, colors="0.2", linestyles="--", lw=0.8, gid="minadv", zorder=1)
    ax.vlines([-0.3, 0.3], -1, n, colors="0.5", linestyles=":", lw=0.8, gid="list_limit", zorder=1)
    ax.axvline(0, color="0.5", lw=0.5, zorder=1)
    labels = []
    for i, (cell, a, b, dk) in enumerate(pairs):
        y = n - 1 - i
        key = "%s|%s-%s" % (cellname(cell), SHORT[a], SHORT[b])
        ax.plot(dk, [y, y], color="0.6", lw=0.8, zorder=2)
        ax.scatter([dk[0]], [y], s=22, marker="o", gid="pair|%s|k0" % key, facecolors="#0072B2", edgecolors="#0072B2", zorder=4)
        ax.scatter([dk[1]], [y], s=22, marker="s", gid="pair|%s|k1" % key, facecolors="white", edgecolors="#E69F00",
                   linewidths=1.2, zorder=4)
        ax.scatter([stt.mean(dk)], [y], s=30, marker="|", gid="pair|%s|mean" % key, color="black", linewidths=1.5, zorder=5)
        labels.append("%s: %s − %s" % (cellname(cell), SHORT[a], SHORT[b]))
    ax.set_yticks(range(n))
    ax.set_yticklabels(list(reversed(labels)), fontsize=7)
    ax.set_ylim(-0.7, n - 0.3)
    ax.set_xlim(-0.48, 0.48)
    ax.set_xlabel("A − B, localw PSNR (dB), mean over the two scenes")
    h = [Line2D([], [], ls="", marker="o", mfc="#0072B2", mec="#0072B2", ms=5, label="k0"),
         Line2D([], [], ls="", marker="s", mfc="white", mec="#E69F00", mew=1.2, ms=5, label="k1"),
         Line2D([], [], ls="", marker="|", color="black", mew=1.5, ms=7, label="mean of k0, k1"),
         Line2D([], [], color="0.2", ls="--", lw=0.8, label="±%g dB (MIN_ADV)" % dec["MIN_ADV"]),
         Line2D([], [], color="0.5", ls=":", lw=0.8, label="±0.3 dB (listing limit)"),
         Patch(facecolor="0.78", label="±%g dB" % lo_b), Patch(facecolor="0.88", label="±%g dB: cross-host noise band (s03)" % hi_b)]
    fig.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=4, frameon=False, fontsize=7.5)
    return fig


def fig_drift(D):
    C, dec = D["C"], D["dec"]
    cells = [c for c in D["cells"] if c[0].startswith("drift")]
    methods = ["so3", MAIN]
    fig, axes = plt.subplots(1, 4, figsize=(7.2, 2.6), sharex=True, sharey=True)
    for ax, cell in zip(axes, cells):
        ax.axvspan(dec["ATE_MARGIN"], 3.0, color="0.92", zorder=0)
        ax.axvline(dec["ATE_MARGIN"], color="0.35", ls="--", lw=0.8, gid="margin|%s" % cellname(cell), zorder=1)
        ax.axvline(0, color="0.6", lw=0.5, zorder=1)
        ax.axhline(0, color="0.6", lw=0.5, zorder=1)
        for m in methods:
            da = {key: C[cell][m][key]["ate_cm"] - C[cell]["fixed"][key]["ate_cm"] for key in sorted(C[cell][m])}
            dp = per_pair(C, cell, m, "fixed")
            for key in sorted(da):
                sc, k = key
                ax.scatter([da[key]], [dp[key]], s=16, marker=SCENE_MARK[sc], gid="pt|%s|%s|%s|k%d" % (cellname(cell), m, sc, k),
                           facecolors=COLOR[m] if k == 0 else "white", edgecolors=COLOR[m], linewidths=0.9, zorder=3)
            ax.scatter([m2(da)], [m2(dp)], s=70, marker=MARK[m], gid="mean|%s|%s" % (cellname(cell), m), facecolors=COLOR[m],
                       edgecolors="black", linewidths=0.8, zorder=4)
        ax.set_title(cellname(cell), fontsize=8.5)
        ax.set_xlabel("ATE − fixed's ATE (cm)", fontsize=8)
        ax.text(0.97, 0.10, "map better,\ntrajectory worse", transform=ax.transAxes, ha="right", va="bottom", fontsize=6.3,
                color="0.3")
    axes[0].set_ylabel("localw PSNR gain\nover fixed (dB)")
    axes[0].set_xlim(-0.8, 2.6)
    axes[0].set_ylim(-0.1, 2.0)
    extra = [Line2D([], [], color="0.35", ls="--", lw=0.8, label="ATE_MARGIN %g cm" % dec["ATE_MARGIN"]),
             Line2D([], [], ls="", marker="o", mfc="0.3", mec="0.3", ms=4, label="fr1 k0 (open: k1)"),
             Line2D([], [], ls="", marker="s", mfc="0.3", mec="0.3", ms=4, label="fr3 k0 (open: k1)")]
    h = [Line2D([], [], ls="", marker=MARK[m], mfc=COLOR[m], mec="black", ms=7, label=SHORT[m] + " (mean)") for m in methods]
    fig.legend(handles=h + extra, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=5, frameon=False, fontsize=7.5)
    fig.tight_layout()
    return fig


def fig_blur(D):
    C = D["C"]
    cells = [("clean", 0), ("blur", 5), ("blur", 6)]
    xt = ["clean", "blur L5", "blur L6"]
    sharp = {(r[0], LONG[r[1]]): r for r in D["sharp"]}
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 5.0))
    (a, b), (c, d) = axes
    off = {"fixed": -0.25, MAIN: 0.0, BLUR: 0.25}
    for m in ("fixed", MAIN, BLUR):
        ys = []
        for i, cell in enumerate(cells):
            runs = C[cell][m]
            for (sc, k), v in sorted(runs.items()):
                a.scatter([i + off[m] + (-0.05 if sc == "fr1" else 0.05)], [v["local_lpips"]], s=14, marker=SCENE_MARK[sc],
                          gid="lpips|%s|%s|%s|k%d" % (m, cellname(cell), sc, k), facecolors=COLOR[m] if k == 0 else "white",
                          edgecolors=COLOR[m], linewidths=0.8, zorder=3)
            ys.append(m2({key: v["local_lpips"] for key, v in runs.items()}))
        a.plot([i + off[m] for i in range(3)], ys, color=COLOR[m], lw=1.2, marker=MARK[m], ms=4, gid="lpipsmean|%s" % m, zorder=2)
    a.set_ylabel("LPIPS (local), all held-out views\n(lower is better)")
    for m, dx in ((MAIN, -0.18), (BLUR, 0.18)):
        for i, cell in enumerate(cells):
            per = per_pair(C, cell, m, "fixed")
            b.bar([i + dx], [m2(per)], width=0.34, color=COLOR[m], alpha=0.8, gid="gain|%s|%s" % (m, cellname(cell)))
            for (sc, k), v in sorted(per.items()):
                b.scatter([i + dx + (-0.07 if sc == "fr1" else 0.07)], [v], s=12, marker=SCENE_MARK[sc], zorder=3,
                          gid="gainpt|%s|%s|%s|k%d" % (m, cellname(cell), sc, k), facecolors="0.15" if k == 0 else "white",
                          edgecolors="0.15", linewidths=0.7)
            c.bar([i + dx], [float(sharp[(xt[i], m)][3])], width=0.34, color=COLOR[m], alpha=0.8,
                  gid="sharp_lpips|%s|%s" % (m, cellname(cell)))
            d.bar([i + dx], [float(sharp[(xt[i], m)][2])], width=0.34, color=COLOR[m], alpha=0.8,
                  gid="sharp_psnr|%s|%s" % (m, cellname(cell)))
    b.set_ylabel("localw PSNR gain over fixed (dB),\nall held-out views")
    c.set_ylabel("local LPIPS − fixed,\nsharpest third (lower is better)")
    d.set_ylabel("local PSNR gain over fixed (dB),\nsharpest third")
    for ax, lab in zip((a, b, c, d), "abcd"):
        ax.set_xticks(range(3))
        ax.set_xticklabels(xt)
        ax.axhline(0, color="0.6", lw=0.5)
        ax.text(-0.02, 1.02, "(%s)" % lab, transform=ax.transAxes, fontsize=8.5, ha="right", va="bottom")
    h = [Line2D([], [], color=COLOR[m], marker=MARK[m], ls="-", lw=1.2, ms=5, label=SHORT[m]) for m in ("fixed",)] + \
        [Patch(facecolor=COLOR[m], alpha=0.8, label=SHORT[m]) for m in (MAIN, BLUR)] + \
        [Line2D([], [], ls="", marker="o", mfc="0.3", mec="0.3", ms=4, label="fr1 k0 (open: k1)"),
         Line2D([], [], ls="", marker="s", mfc="0.3", mec="0.3", ms=4, label="fr3 k0 (open: k1)")]
    fig.tight_layout()
    fig.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=5, frameon=False, fontsize=7.5)
    return fig


def fig_cost(D):
    T = D["s06"]
    cost, params = T["cost"], T["params"]
    ms = [m for m in METHODS if m in cost]
    x = {m: i + (0.6 if m == BLUR else 0) for i, m in enumerate(ms)}
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 3.0))
    a, b, c = axes
    for m in ms:
        e = cost[m]
        hatch = "////" if m == BLUR else None
        a.bar([x[m]], [e["train_s_mean"] / 60], width=0.7, color=COLOR[m], alpha=0.85, hatch=hatch, edgecolor="white" if hatch else None,
              gid="train|%s" % m)
        a.vlines([x[m]], e["train_s_min"] / 60, e["train_s_max"] / 60, color="0.2", lw=1.0, gid="range|%s" % m)
        b.bar([x[m] - 0.18], [e["peak_res_mb_max"]], width=0.36, color=COLOR[m], alpha=0.85, hatch=hatch,
              edgecolor="white" if hatch else None, gid="res|%s" % m)
        b.bar([x[m] + 0.18], [e["peak_alloc_mb_max"]], width=0.36, color=COLOR[m], alpha=0.4, hatch=hatch,
              edgecolor="white" if hatch else None, gid="alloc|%s" % m)
        c.bar([x[m]], [e["gaussians_mean"] / 1e3], width=0.7, color=COLOR[m], alpha=0.85, hatch=hatch,
              edgecolor="white" if hatch else None, gid="gauss|%s" % m)
    main = cost[MAIN]["train_s_mean"] / 60
    xb = x[BLUR]
    a.hlines([main * D["plan_ratio"]], xb - 0.45, xb + 0.45, colors="0.2", linestyles="--", lw=1.0, gid="plan_ratio")
    a.text(xb - 0.5, main * D["plan_ratio"], "plan %g×" % D["plan_ratio"], ha="right", va="center", fontsize=6.5, gid="plan_label")
    a.text(xb - 0.5, cost[BLUR]["train_s_mean"] / 60, "measured %.2f×" % cost["blur_over_main_train"], ha="right", va="center",
           fontsize=6.5, gid="ratio_label")
    a.set_ylabel("training time per run (min)\nmean; line = min–max")
    b.set_ylabel("peak GPU memory (MB), max\nsolid: reserved, light: allocated")
    c.set_ylabel("Gaussians (k), mean (n_gaussians)")
    for ax in axes:
        ax.set_xticks([x[m] for m in ms])
        ax.set_xticklabels(["%s (n=%d)" % (SHORT[m], cost[m]["n"]) for m in ms], rotation=40, ha="right", fontsize=7,
                           rotation_mode="anchor")
    a.set_ylim(0, 21)
    fig.tight_layout(w_pad=2.0)
    return fig


FIGS = ["fig_winners"] + ["fig_loss_vs_clean_%s" % k for k in KINDS] + ["fig_ties", "fig_drift", "fig_blur", "fig_cost"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    C = load_cells()
    W = load_winners()
    cells = [(w["kind"], w["level"]) for w in W]
    D = {"C": C, "W": W, "cells": cells, "levels": load_levels(), "wp2": wp2_points(), "dec": decision(),
         "wp2_ptL5": wp2_so3_fr1_pose_trans_L5(), "band": crosshost_band(), "plan_ratio": plan_blur_ratio(),
         "sharp": report_table("## Blur, sharpest third"), "s06": s06_tables()}
    FIG.mkdir(exist_ok=True)
    (FIG / "data").mkdir(exist_ok=True)
    jpath = FIG / "data" / "figure_numbers.json"
    J = json.loads(jpath.read_text()) if (a.only and jpath.exists()) else {"figures": {}}
    for name in FIGS:
        if a.only and name not in a.only:
            continue
        fig = fig_loss(D, name[len("fig_loss_vs_clean_"):]) if name.startswith("fig_loss_vs_clean_") else globals()[name](D)
        el = dump(fig)
        p = FIG / (name + ".png")
        fig.savefig(p, metadata={"Software": None})
        plt.close(fig)
        J["figures"][name] = {"png": "figures/%s.png" % name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                              "n_elements": len(el), "elements": el}
        print("wrote %s (%d plotted elements)" % (p.relative_to(ROOT), len(el)))
    J["legend"] = {"color": {m: COLOR[m] for m in METHODS}, "marker": MARK, "short": SHORT}
    if "dodge" in D:
        J.setdefault("dodge", {}).update(D["dodge"])
    J["inputs_sha256"] = dict(sorted(INPUTS.items()))
    J["matplotlib"] = matplotlib.__version__
    J["python"] = sys.version.split()[0]
    jpath.write_text(json.dumps(J, indent=1, ensure_ascii=False) + "\n")
    print("wrote", jpath.relative_to(ROOT))


if __name__ == "__main__":
    main()
