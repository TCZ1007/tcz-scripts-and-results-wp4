#!/usr/bin/env python3
"""Figures, tables and numbers of the WP4 results, all from the scoring data; run it again after every new scoring:

    python make_results.py            (needs numpy, matplotlib and pillow, no GPU; e.g. the WSL environment r3dgs-sfw)

Reads   ../../experiments/wp4-v4-pilot/outputs/final_v23/final_v23.json   (validation; per run PSNR etc.)
        ../../experiments/wp4-v4-pilot/outputs/diagnostics/*.json*        (decisions of Method B, for the table of the appendix)
        ../data/renders/                                                  (written once by export_examples.sh from finished runs)
Writes  wp4_relative / wp4_levels / wp4_errors / wp4_examples .{svg,pdf,png} next to this script.
The functions table_* return the tables, and spec() the numbers that the sentences of the report quote; the scripts that put them
into the report text are not in the repository, because the text is not.  A value is given only when all three seeds exist in the
scene; otherwise the cell is marked as pending, and the level figure draws a dotted placeholder.
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT.parent / "experiments" / "wp4-v4-pilot" / "outputs" / "final_v23" / "final_v23.json"
SEEDS, SCENES, NAME = (4, 5, 6), ("fr1", "fr3"), {"fr1": "desk", "fr3": "office"}
INK, INK2, GRID, SURF = "#191919", "#666666", "#e4e4e4", "#ffffff"
STYLE = {"frozen": ("Frozen", "#7d7d7d", "D", 4.6), "nf": ("Method A", "#f47230", "o", 5.6),
         "ext": ("ORB-SLAM3", "#00b894", "^", 6.0), "e1h": ("Method B", "#257de0", "s", 5.2)}
# Method B is configuration e1h (rule 23.25). Its finished runs were trained as e1s, whose output is the same there, so the
# stored poses and the renders in ../data/ keep that name.
B_RUN = "e1s"
CFG_NAME = {"frozen": "Frozen", "nf": "Method&nbsp;A (H)", "nf_depth_e": "Method&nbsp;A (H+Depth+E)", "ext": "ORB-SLAM3",
            "e1h": "Method&nbsp;B", "robust": "Robust"}
COND = {"clean": "Clean", "rot3": "Rotation L3", "rot4": "Rotation L4", "rot5": "Rotation L5", "trans5": "Translation L5",
        "mix5": "Mixed L5", "yaw3": "Heading drift L3", "yaw4": "Heading drift L4", "yaw5": "Heading drift L5",
        "dtr3": "Translation drift L3", "dtr4": "Translation drift L4", "dtr5": "Translation drift L5"}
plt.rcParams.update({"font.family": "cmss10", "mathtext.fontset": "cm", "axes.unicode_minus": False, "font.size": 8.5,
                     "axes.formatter.use_mathtext": True, "svg.fonttype": "path", "svg.hashsalt": "wp4", "pdf.fonttype": 42, "axes.edgecolor": "#9a9a9a",
                     "axes.linewidth": 0.6, "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2})

doc = json.load(open(DATA, encoding="utf-8"))
M = {tuple(k.split("|")): v for k, v in doc["metrics"].items()}
TEST = DATA.with_name("final_v23_test.json")               # the test views, scored once at the very end; until then their cells are pending
MT = {tuple(k.split("|")): v for k, v in json.load(open(TEST, encoding="utf-8"))["metrics"].items()} if TEST.exists() else {}
OPT = {(t["cid"], t["config"], t["scene"], t["k"]): t for t in doc["tto"]}      # PSNR before and after the pose of every evaluation view is optimised


# ---------------------------------------------------------------------------------------------------------------- data access
def val(cid, cfg, s, k, key="psnr"):
    v = M.get((cid, cfg, s, str(k)))
    return None if v is None else v.get(key)


def med(cid, cfg, s, key="psnr"):
    v = [val(cid, cfg, s, k, key) for k in SEEDS]
    return None if any(x is None for x in v) else st.median(v)


def diffs(cid, a, b, s, key="psnr", cid_b=None):
    """paired differences of the three seeds, or None"""
    v = [(val(cid, a, s, k, key), val(cid_b or cid, b, s, k, key)) for k in SEEDS]
    return None if any(x is None or y is None for x, y in v) else [x - y for x, y in v]


def mdiff(*a, **k):
    d = diffs(*a, **k)
    return None if d is None else st.median(d)


def opt(cid, cfg, s, k, when="after"):
    t = OPT.get((cid, cfg, s, k))
    return None if t is None else t[when]["psnr"]


def median_or_none(v):
    v = list(v)
    return None if any(x is None for x in v) else st.median(v)


def omed(cid, cfg, s):                     # median PSNR after the optimisation of the evaluation poses
    return median_or_none(opt(cid, cfg, s, k) for k in SEEDS)


def odiff(cid, a, b, s):                   # median paired difference a - b after it
    v = [(opt(cid, a, s, k), opt(cid, b, s, k)) for k in SEEDS]
    return median_or_none(None if x is None or y is None else x - y for x, y in v)


def ogain(cid, cfg, s):                    # median paired gain from it
    v = [(opt(cid, cfg, s, k), opt(cid, cfg, s, k, "before")) for k in SEEDS]
    return median_or_none(None if x is None or y is None else x - y for x, y in v)


def on_test(f, *a, **k):                    # the same function on the test views
    global M
    keep, M = M, MT
    try:
        return f(*a, **k)
    finally:
        M = keep


def rel(cid, cfg, s):                      # paired with the map trained on the accurate poses, same scene and seed
    return diffs(cid, cfg, "frozen", s, cid_b="clean")


# -------------------------------------------------------------------------------------------------------------------- figures
def save(fig, name):
    for ext, no_date in (("svg", {"Date": None}), ("pdf", {"CreationDate": None}), ("png", None)):      # the same data give the same file
        fig.savefig(HERE / ("%s.%s" % (name, ext)), dpi=200 if ext == "png" else None, facecolor=SURF, metadata=no_date)
    plt.close(fig)


def minus(x, nd=1):
    return ("%.*f" % (nd, x)).replace("-", "\u2212")


def tick(x, _=None):
    return ("%g" % x).replace("-", "\u2212")


def text_minus(s):                         # cmss10 has no U+2212: draw the minus with mathtext
    return s.replace("\u2212", "$-$")


def letter(fig, x, y, s):                  # bold panel letters
    fig.text(x, y, r"$\mathbf{%s}$" % s, fontsize=11.5, ha="left", va="top")


def fig_relative():
    """one row per condition; small dots = the three seeds, large marker = median, pale band = gain of Method B over Frozen"""
    rows = ["clean", "rot5", "trans5", "mix5", "yaw4", "yaw5", "dtr4", "dtr5"]
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.85), sharey=True)
    fig.subplots_adjust(left=0.165, right=0.985, top=0.915, bottom=0.205, wspace=0.07)
    off = {"frozen": -0.33, "nf": -0.15, "ext": 0.03, "e1h": 0.29}
    for ax, s, lt in zip(axes, SCENES, "ab"):
        ax.axhspan(0.5, 3.5, color="#f5f6f8", lw=0, zorder=0)
        for i, cid in enumerate(rows):
            for cfg, (_, col, mk, ms) in STYLE.items():
                d = rel(cid, cfg, s)
                if d is None:
                    continue
                y, m = i + off[cfg], st.median(d)
                if cfg == "e1h" and cid != "clean":
                    f = st.median(rel(cid, "frozen", s))
                    ax.plot([f, m], [y, y], color=col, lw=8.5, alpha=0.17, solid_capstyle="butt", zorder=2)
                    g = mdiff(cid, "e1h", "frozen", s)
                    lab = "+%.1f" % g if g > 0 else text_minus(minus(g))
                    if m - f > 2.4:                                             # inside the band where it is wide enough
                        ax.text((m + f) / 2, y, lab, fontsize=7.5, color=INK, va="center", ha="center", zorder=6)
                    else:
                        ax.text(max(d) + 0.4, y, lab, fontsize=7.5, color=INK, va="center", ha="left", zorder=6)
                ax.plot(d, [y] * 3, "o", ms=2.7, color=col, alpha=0.6, mew=0, zorder=4)
                ax.plot([m], [y], mk, ms=ms + 0.4, color=col, mec=SURF, mew=0.9, zorder=5)
        ax.axvline(0, color=INK2, lw=1.0, ls=(0, (5, 3)), zorder=1)
        ax.set_xlim(-14.4, 1.0)
        ax.set_xticks([-12, -9, -6, -3, 0])
        ax.xaxis.set_major_formatter(lambda x, p: text_minus(tick(x)))
        ax.grid(axis="x", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_title("%s scene" % NAME[s], fontsize=9, pad=5)
        ax.tick_params(length=0)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        letter(fig, ax.get_position().x0 - 0.004, 0.985, lt)
    axes[0].set_yticks(range(len(rows)), [COND[c] for c in rows])
    axes[0].tick_params(axis="y", labelcolor=INK)
    axes[0].set_ylim(len(rows) - 0.45, -0.55)
    fig.text(0.575, 0.105, "PSNR relative to the map trained on accurate poses [dB]", ha="center", fontsize=8.5)
    h = [Line2D([], [], color=c, marker=m, ms=z + 0.4, mec=SURF, mew=0.9, lw=0, label=n) for n, c, m, z in STYLE.values()]
    h.append(matplotlib.patches.Patch(facecolor=STYLE["e1h"][1], alpha=0.2, lw=0, label="gain of Method B"))
    fig.legend(handles=h, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.55, -0.005), handlelength=1.6, columnspacing=1.7, handletextpad=0.5)
    save(fig, "wp4_relative")


def fig_levels():
    """median lines with the range of the seeds as a band; dotted lines on grey = placeholder until the data exist"""
    kinds = [("rot", "Rotation"), ("trans", "Translation"), ("mix", "Mixed"), ("yaw", "Heading drift"), ("dtr", "Translation drift")]
    fig, axes = plt.subplots(2, 5, figsize=(6.8, 3.55), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.085, right=0.965, top=0.915, bottom=0.18, wspace=0.09, hspace=0.13)
    pending = 0
    for r, s in enumerate(SCENES):
        for c, (kd, title) in enumerate(kinds):
            ax = axes[r, c]
            cids = ["clean"] + ["%s%d" % (kd, lv) for lv in (3, 4, 5)]
            have = [rel(x, "e1h", s) is not None and rel(x, "frozen", s) is not None for x in cids]
            miss = [i for i, ok in enumerate(have) if not ok]
            pending += len(miss)
            for i in miss:
                ax.axvspan(i - 0.5, i + 0.5, color="#f1f2f4", lw=0, zorder=0)
            if miss:
                ax.text(st.mean(miss), -13.7, "pending", ha="center", va="bottom", fontsize=7, color=INK2, zorder=6)
            for cfg in ("frozen", "nf", "e1h"):
                _, col, mk, ms = STYLE[cfg]
                pts = [(i, d) for i, d in ((i, rel(x, cfg, s)) for i, x in enumerate(cids)) if d is not None]
                if len(pts) < 2:
                    continue
                for (i, a), (j, b) in zip(pts, pts[1:]):
                    if j == i + 1:
                        ax.fill_between([i, j], [min(a), min(b)], [max(a), max(b)], color=col, alpha=0.16, lw=0, zorder=2)
                        ax.plot([i, j], [st.median(a), st.median(b)], color=col, lw=1.7, solid_capstyle="round", zorder=3)
                    else:
                        ax.plot([i, j], [st.median(a), st.median(b)], color=col, lw=1.1, ls=(0, (1, 2.2)), alpha=0.75, zorder=3)
                for i, d in pts:
                    ax.plot([i, i], [min(d), max(d)], color=col, lw=1.0, alpha=0.8, zorder=3)
                    ax.plot([i], [st.median(d)], mk, ms=ms * 0.9, color=col, mec=SURF, mew=0.8, zorder=4)
            ax.set_xlim(-0.4, 3.4)
            ax.set_ylim(-14.2, 1.0)
            ax.set_yticks([-12, -9, -6, -3, 0])
            ax.yaxis.set_major_formatter(lambda x, p: text_minus(tick(x)))
            ax.set_xticks(range(4), ["Clean", "L3", "L4", "L5"], fontsize=7.5)
            ax.grid(axis="y", color=GRID, lw=0.6)
            ax.set_axisbelow(True)
            ax.tick_params(length=0)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            if r == 0:
                ax.set_title(title, fontsize=8.5, pad=4)
            if c == 4:
                ax.text(1.06, 0.5, "%s scene" % NAME[s], ha="left", va="center", rotation=270, fontsize=8.5, transform=ax.transAxes)
        letter(fig, 0.047, axes[r, 0].get_position().y1 + 0.052, "ab"[r])
    fig.text(0.012, 0.52, "PSNR relative to Clean [dB]", rotation=90, va="center", fontsize=8.5)
    h = [Line2D([], [], color=STYLE[c][1], marker=STYLE[c][2], ms=STYLE[c][3], mec=SURF, mew=0.8, lw=1.7, label=STYLE[c][0]) for c in ("frozen", "nf", "e1h")]
    if pending:
        h.append(Line2D([], [], color=INK2, lw=1.2, ls=(0, (1, 2.2)), label="placeholder, no data yet"))
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.53, -0.01), handlelength=2.2, columnspacing=2.0)
    save(fig, "wp4_levels")
    return pending


def scale_bar(ax, x, y, length, text, size=7.5):
    ax.plot([x, x + length], [y, y], color=INK, lw=2.0, solid_capstyle="butt", zorder=8)
    ax.annotate(text, (x + length / 2, y), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=size, zorder=8)


def fig_errors():
    """both error components of the training poses before and after the correction: the origin is exact, every arrow leads from the input to the result"""
    conds = ("rot5", "trans5", "mix5", "clean")
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.15), sharey=True)
    fig.subplots_adjust(left=0.07, right=0.995, top=0.905, bottom=0.225, wspace=0.04)
    for ax, s, lt in zip(axes, SCENES, "ab"):
        pt = lambda c, q: (med(c, q, s, "centre_rmse_cm"), med(c, q, s, "rot_rms_deg"))
        ax.axhline(0, color="#b9bec4", lw=0.8, zorder=1), ax.axvline(0, color="#b9bec4", lw=0.8, zorder=1)
        for c in conds:
            a = pt(c, "frozen")
            for q in ("nf", "e1h"):
                b, (_, col, mk, ms) = pt(c, q), STYLE[q]
                if max(abs(a[0] - b[0]), abs(a[1] - b[1])) > 0.05:
                    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>,head_width=0.16,head_length=0.34", color=col, lw=1.3, shrinkA=3.5, shrinkB=3.6), zorder=3)
                    ax.plot(*b, mk, ms=ms + 0.6, color=col, mec=SURF, mew=0.8, zorder=5)
            ax.plot(*a, "D", ms=5.4, color=STYLE["frozen"][1], mec=SURF, mew=0.8, zorder=6)
        ax.plot(0, 0, "s", ms=11, mfc="none", mec=STYLE["e1h"][1], mew=1.2, zorder=4)            # Clean: Method B returns the input
        assert max(pt("clean", "e1h")[0], pt("clean", "e1h")[1] - pt("clean", "frozen")[1]) < 0.01
        for c, (dx, dy), ha in (("rot5", (7, 2), "left"), ("trans5", (12, -13.5), "right"), ("mix5", (12, 6), "right")):
            ax.annotate(COND[c], pt(c, "frozen"), xytext=(dx, dy), textcoords="offset points", ha=ha, fontsize=8, color=INK)
        ax.annotate("Clean, exact poses", (0, 0), xytext=(4, -13.5), textcoords="offset points", ha="left", fontsize=8, color=INK)
        ax.set_xlim(-0.75, 13.4), ax.set_ylim(-0.95, 8.3)
        ax.set_xticks([0, 3, 6, 9, 12]), ax.set_yticks([0, 2, 4, 6, 8])
        ax.grid(color=GRID, lw=0.5), ax.set_axisbelow(True), ax.tick_params(length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_title("%s scene" % NAME[s], fontsize=9, pad=4)
        ax.set_xlabel("error of the camera centres [cm]", labelpad=3)
        letter(fig, ax.get_position().x0 - 0.004, 0.985, lt)
    axes[0].set_ylabel(r"rotation error [$^\circ$]", labelpad=4)
    h = [Line2D([], [], color=STYLE["frozen"][1], marker="D", ms=5.4, mec=SURF, lw=0, label="input poses")]
    h += [Line2D([], [], color=STYLE[q][1], marker=STYLE[q][2], ms=STYLE[q][3] + 0.6, mec=SURF, mew=0.8, lw=1.3, label="after " + STYLE[q][0]) for q in ("nf", "e1h")]
    fig.legend(handles=h, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.53, -0.012), handlelength=2.4, columnspacing=2.2)
    save(fig, "wp4_errors")


def fig_trajectory():
    """not in the report since 2026-12-23 (replaced by fig_errors, which shows both components); run with --trajectory to draw it.
    camera centres from above, coloured by how far Method A moved them; the inset enlarges the stretch with the largest displacement"""
    from matplotlib.colors import LinearSegmentedColormap

    def load(s, run):
        return np.load(DATA.parent / "runs" / s / run / "poses.npz")["c2w"][:, :, 3].astype(float)

    T = {}
    for s, rot in (("fr1", "pose_rot_7p34deg"), ("fr3", "pose_rot_4p44deg")):
        ref = load(s, "%s_clean_k4_frozen" % s)
        T[s] = {"reference": ref, "runs": {}}
        for q in ("frozen", "nf", B_RUN):
            for k in SEEDS:
                c = load(s, "%s_%s_k%d_%s" % (s, rot, k, q))
                T[s]["runs"]["rot5|%s|%d" % (q, k)] = {"centres": c, "centre_rmse_cm": 100 * float(np.sqrt(((c - ref) ** 2).sum(1).mean()))}
    cmap = LinearSegmentedColormap.from_list("o", ["#fbd0b8", "#f47230", "#a83808", "#571a00"])
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.15), gridspec_kw={"width_ratios": [1, 1]})
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.2, wspace=0.03)
    used, vmax = {}, 16
    place = {"fr1": ([0.27, 0.50, 0.40, 0.47], 0.5, "50 cm", (0.62, 0.05)), "fr3": ([0.285, 0.355, 0.36, 0.315], 1.0, "1 m", (0.74, 0.04))}
    for ax, s, lt in zip(axes, SCENES, "ab"):
        R = np.array(T[s]["reference"])
        runs = {k: T[s]["runs"]["rot5|nf|%d" % k] for k in SEEDS}
        k = sorted(SEEDS, key=lambda q: runs[q]["centre_rmse_cm"])[1]          # the seed with the median error
        A = np.array(runs[k]["centres"])
        used[s] = (k, runs[k]["centre_rmse_cm"], max(T[s]["runs"]["rot5|%s|%d" % (B_RUN, k)]["centre_rmse_cm"], T[s]["runs"]["rot5|frozen|%d" % k]["centre_rmse_cm"]))
        d = np.linalg.norm(A - R, axis=1) * 100
        dxy = np.linalg.norm((A - R)[:, :2], axis=1)
        n = 9
        i0 = int(np.argmax(np.convolve(dxy, np.ones(n) / n, mode="valid")))     # nine consecutive frames with the largest mean displacement
        box, bar, bt, (bx, by) = place[s]
        ins = ax.inset_axes(box)
        for a, big in ((ax, False), (ins, True)):
            a.plot(R[:, 0], R[:, 1], "-", color="#8d949c", lw=1.0 if not big else 1.3, zorder=2)
            a.plot(R[:, 0], R[:, 1], "o", color="#5d646c", ms=1.3 if not big else 3.6, mew=0, zorder=3)
            if big:
                for p, q in zip(R, A):
                    a.annotate("", q[:2], p[:2], arrowprops=dict(arrowstyle="-", color="#5d646c", lw=0.8, shrinkA=0, shrinkB=0), zorder=3)
            sc = a.scatter(A[:, 0], A[:, 1], c=d, cmap=cmap, vmin=0, vmax=vmax, s=7 if not big else 34, linewidths=0.25 if not big else 0.7, edgecolors=SURF, zorder=4)
            a.set_aspect("equal", adjustable="datalim" if not big else "box")
            a.set_xticks([]), a.set_yticks([])
        ax.margins(0.04)
        for sp in ax.spines.values():
            sp.set_visible(False)
        W = np.vstack([R[i0:i0 + n, :2], A[i0:i0 + n, :2]])
        c, half = (W.min(0) + W.max(0)) / 2, (W.max(0) - W.min(0)) / 2
        fw, fh = box[2] * ax.get_position().width * 6.8, box[3] * ax.get_position().height * 3.15
        h = max(half[1] * 1.22, half[0] * 1.15 * fh / fw)
        ins.set_xlim(c[0] - h * fw / fh, c[0] + h * fw / fh), ins.set_ylim(c[1] - h, c[1] + h)
        ins.set_facecolor("#fbfbfc")
        for sp in ins.spines.values():
            sp.set_color("#6b7280"), sp.set_linewidth(0.8)
        ax.apply_aspect()
        ax.indicate_inset_zoom(ins, edgecolor="#6b7280", lw=0.8, alpha=1)
        xl, yl = ax.get_xlim(), ax.get_ylim()
        scale_bar(ax, xl[0] + bx * (xl[1] - xl[0]), yl[0] + by * (yl[1] - yl[0]), bar, bt)
        ix, iy = ins.get_xlim(), ins.get_ylim()
        scale_bar(ins, ix[0] + (0.05 if s == "fr1" else 0.13) * (ix[1] - ix[0]), iy[0] + (0.07 if s == "fr1" else 0.74) * (iy[1] - iy[0]), 0.1, "10 cm", 7)
        ax.set_title("%s scene, seed k%d, centre error %.1f cm" % (NAME[s], k, runs[k]["centre_rmse_cm"]), fontsize=8.5, pad=4)
        letter(fig, ax.get_position().x0 + 0.004, 0.985, lt)
    cax = fig.add_axes([0.655, 0.115, 0.27, 0.026])
    cb = fig.colorbar(sc, cax=cax, orientation="horizontal", ticks=[0, 4, 8, 12, 16])
    cb.outline.set_visible(False)
    cb.ax.tick_params(length=0, labelsize=7.5, pad=2)
    fig.text(0.79, 0.012, "displacement by Method A [cm]", ha="center", fontsize=8)
    h = [Line2D([], [], color="#8d949c", marker="o", mfc="#5d646c", mec="#5d646c", ms=3, lw=1.1, label="reference, input and Method B (identical)"),
         Line2D([], [], color="#f47230", marker="o", ms=5, mec=SURF, lw=0, label="Method A")]
    fig.legend(handles=h, loc="lower left", ncol=2, frameon=False, bbox_to_anchor=(0.01, 0.02), handlelength=1.8, columnspacing=1.5)
    save(fig, "wp4_trajectory")
    assert all(u[2] < 0.01 for u in used.values()), "input / Method B centres are not exact on Rotation L5"
    return used


def fig_examples():
    """renderings of one view per scene, with an enlarged part; the cross marks the same pixel in every image of a row"""
    from matplotlib.patches import Rectangle
    from PIL import Image

    D = ROOT / "data" / "renders"
    idx = json.load(open(D / "index.json"))
    cols = [("image", "camera image"), ("frozen", "Frozen"), ("nf", "Method A"), ("ext", "ORB-SLAM3"), (B_RUN, "Method B")]
    rows = [("fr1", "rot5", (274, 257), (190, 193)), ("fr3", "mix5", (491, 197), (405, 135))]      # landmark pixel, corner of the 160 x 120 crop
    FW, L, gap, w = 6.8, 0.036, 0.006, (0.998 - 0.036 - 4 * 0.006) / 5
    hi = w * FW * 0.75
    FH = 0.2 + 2 * (2 * hi + 0.045) + 0.13
    fig = plt.figure(figsize=(FW, FH))
    y = 1 - 0.2 / FH
    for r, (s, cid, (px, py), (x0, y0)) in enumerate(rows):
        for c, (cfg, title) in enumerate(cols):
            e = next(x for x in idx if x["scene"] == s and x["cid"] == cid and x["config"] == cfg)
            im = np.array(Image.open(D / e["file"]))
            a = fig.add_axes([L + c * (w + gap), y - hi / FH, w, hi / FH])
            b = fig.add_axes([L + c * (w + gap), y - (2 * hi + 0.045) / FH, w, hi / FH])
            a.imshow(im, interpolation="antialiased")
            a.add_patch(Rectangle((x0, y0), 160, 120, fill=False, ec="white", lw=1.6)), a.add_patch(Rectangle((x0, y0), 160, 120, fill=False, ec=INK, lw=0.7))
            b.imshow(im[y0:y0 + 120, x0:x0 + 160], interpolation="bicubic")
            for col, lw in (("white", 1.7), ("#d6006c", 0.8)):
                b.axvline(px - x0, color=col, lw=lw), b.axhline(py - y0, color=col, lw=lw)
            b.set_xlim(-0.5, 159.5), b.set_ylim(119.5, -0.5)
            for q in (a, b):
                q.set_xticks([]), q.set_yticks([])
                for sp in q.spines.values():
                    sp.set_visible(False)
            if r == 0:
                a.set_title(title, fontsize=8.5, pad=3)
            if e["psnr"] is not None:
                a.text(0.97, 0.05, "%.1f dB" % e["psnr"], transform=a.transAxes, ha="right", va="bottom", fontsize=7.5, color="white",
                       bbox=dict(boxstyle="round,pad=0.22", fc=(0, 0, 0, 0.62), ec="none"))
            if c == 0:
                fig.text(0.021, y - (hi + 0.0225) / FH, "%s, %s" % (NAME[s], COND[cid]), rotation=90, ha="center", va="center", fontsize=8)
                letter(fig, 0.004, y + 0.03 / FH, "ab"[r])
        y -= (2 * hi + 0.045 + 0.13) / FH
    save(fig, "wp4_examples")


# --------------------------------------------------------------------------------------------------------------------- tables
PEND = '<td class="pend">–</td>'
num = lambda x, nd: ("%.*f" % (nd, x)).replace("-", "−")
sgn = lambda x, nd: ("+" if round(x, nd) > 0 else "") + num(x if round(x, nd) else 0.0, nd)


def cell(x, f, best=False):
    return PEND if x is None else "<td%s>%s</td>" % (' class="best"' if best else "", f(x))


def table_quality():
    cols = [("PSNR ↑", "psnr", lambda x: num(x, 2), 1), ("Gain ↑", None, lambda x: sgn(x, 2), 1), ("SSIM ↑", "ssim", lambda x: num(x, 3), 1),
            ("LPIPS ↓", "lpips", lambda x: num(x, 3), -1), ("Depth ↓", "depth_mae_m", lambda x: num(100 * x, 1), -1)]
    cfgs = ["frozen", "nf", "nf_depth_e", "ext", "e1h"]
    H = ['<table class="booktabs">', "<thead>", '<tr><th></th><th colspan="5" class="span">desk scene</th><th colspan="5" class="span">office scene</th></tr>',
         "<tr><th>Configuration</th>%s</tr>" % ("".join("<th>%s</th>" % c[0] for c in cols) * 2), "</thead>", "<tbody>"]
    for cid in ("clean", "rot5", "trans5", "mix5"):
        H.append('<tr class="grp"><th colspan="11">%s</th></tr>' % COND[cid])
        V = {(cfg, s, h): (med(cid, cfg, s, key) if key else (mdiff(cid, cfg, "frozen", s) if cfg != "frozen" else 0.0))
             for cfg in cfgs for s in SCENES for h, key, _, _ in cols}
        for cfg in cfgs:
            tds = []
            for s in SCENES:
                for h, key, f, up in cols:
                    x = V[(cfg, s, h)]
                    pool = [V[(q, s, h)] for q in cfgs if V[(q, s, h)] is not None]
                    top = max(pool) if up > 0 else min(pool)
                    if h == "Gain ↑" and cfg == "frozen":
                        tds.append("<td></td>")
                    else:
                        tds.append(cell(x, f, x is not None and f(x) == f(top) and h != "Gain ↑"))
            H.append("<tr><td>%s</td>%s</tr>" % (CFG_NAME[cfg], "".join(tds)))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_variants():
    """appendix: the additional losses with fixed poses and with optimised poses"""
    rows = [("frozen", "Frozen"), ("frozen_depth", "Frozen+Depth"), ("nf", "H"), ("nf_e", "H+E"), ("nf_depth", "H+Depth"), ("nf_depth_e", "H+Depth+E")]
    cols = [("PSNR ↑", "psnr", lambda x: num(x, 2), max), ("LPIPS ↓", "lpips", lambda x: num(x, 3), min), ("Depth ↓", "depth_mae_m", lambda x: num(100 * x, 1), min)]
    cids = (("clean", "Clean"), ("rot5", "Rot."), ("trans5", "Trans."), ("mix5", "Mixed"))
    H = ['<table class="booktabs">', "<thead>", "<tr><th></th>%s</tr>" % "".join('<th colspan="4" class="span">%s</th>' % c[0] for c in cols),
         "<tr><th>Configuration</th>%s</tr>" % ("".join("<th>%s</th>" % n for _, n in cids) * 3), "</thead>", "<tbody>"]
    for s in SCENES:
        H.append('<tr class="grp"><th colspan="13">%s scene</th></tr>' % NAME[s])
        V = {(q, key, c): med(c, q, s, key) for q, _ in rows for _, key, _, _ in cols for c, _ in cids}
        for q, name in rows:
            H.append("<tr><td>%s</td>%s</tr>" % (name, "".join(
                cell(V[q, key, c], f, V[q, key, c] is not None and f(V[q, key, c]) == f(top(v for r, _ in rows if (v := V[r, key, c]) is not None)))
                for _, key, f, top in cols for c, _ in cids)))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_opt():
    """appendix: PSNR at the reference pose of the evaluation views and after the pose of every view is optimised against its image"""
    H = ['<table class="booktabs">', "<thead>", '<tr><th></th><th colspan="2" class="span">desk scene</th><th colspan="2" class="span">office scene</th></tr>',
         "<tr><th>Configuration</th>%s</tr>" % ("<th>Reference</th><th>Optimised</th>" * 2), "</thead>", "<tbody>"]
    for cid in ("clean", "rot5", "trans5", "mix5", "yaw4", "dtr4"):
        H.append('<tr class="grp"><th colspan="5">%s</th></tr>' % COND[cid])
        cfgs = [q for q in ("frozen", "nf", "nf_depth_e", "ext", "e1h") if all(omed(cid, q, s) is not None for s in SCENES)]
        cols = [[(med if which == "ref" else omed)(cid, q, s) for q in cfgs] for s in SCENES for which in ("ref", "opt")]
        for i, q in enumerate(cfgs):
            H.append("<tr><td>%s</td>%s</tr>" % (CFG_NAME[q], "".join(cell(c[i], lambda x: num(x, 2), num(c[i], 2) == num(max(c), 2)) for c in cols)))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_trajectory():
    cols = [("Centre ↓", "centre_rmse_cm", 1), ("Rotation ↓", "rot_rms_deg", 2), ("Aligned ↓", "ate_se3_cm", 1)]
    cfgs = ["frozen", "nf", "nf_depth_e", "ext", "e1h"]
    H = ['<table class="booktabs">', "<thead>", '<tr><th></th><th colspan="3" class="span">desk scene</th><th colspan="3" class="span">office scene</th></tr>',
         "<tr><th>Configuration</th>%s</tr>" % ("".join("<th>%s</th>" % c[0] for c in cols) * 2), "</thead>", "<tbody>"]
    for cid in ("clean", "rot5", "trans5", "mix5"):
        H.append('<tr class="grp"><th colspan="7">%s</th></tr>' % COND[cid])
        V = {(cfg, s, key): med(cid, cfg, s, key) for cfg in cfgs for s in SCENES for _, key, _ in cols}
        for cfg in cfgs:
            tds = []
            for s in SCENES:
                for _, key, nd in cols:
                    x = V[(cfg, s, key)]
                    top = min(v for q in cfgs if (v := V[(q, s, key)]) is not None)
                    tds.append(cell(x, lambda y: num(y, nd), x is not None and num(x, nd) == num(top, nd)))
            H.append("<tr><td>%s</td>%s</tr>" % (CFG_NAME[cfg] if cfg != "frozen" else "Frozen (the input poses)", "".join(tds)))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_jitter():
    """appendix: Method A (H) and Method B above Frozen at every level of the jitter, and the errors before and after Method B"""
    H = ['<table class="booktabs">', "<thead>", '<tr><th></th><th colspan="5" class="span">desk scene</th><th colspan="5" class="span">office scene</th></tr>',
         "<tr><th>Level</th>%s</tr>" % ("<th>Frozen</th><th>Gain A ↑</th><th>Gain B ↑</th><th>Centre [cm]</th><th>Rotation [°]</th>" * 2), "</thead>", "<tbody>"]
    for title, kind in (("Rotation", "rot"), ("Translation", "trans"), ("Mixed", "mix")):
        H.append('<tr class="grp"><th colspan="11">%s</th></tr>' % title)
        for level in "345":
            cid, tds = kind + level, []
            for s in SCENES:
                tds += [cell(med(cid, "frozen", s), lambda x: num(x, 2))] + [cell(mdiff(cid, m, "frozen", s), lambda x: sgn(x, 2)) for m in ("nf", "e1h")]
                for key, nd in (("centre_rmse_cm", 1), ("rot_rms_deg", 2)):
                    x, y = med(cid, "frozen", s, key), med(cid, "e1h", s, key)
                    tds.append(PEND if x is None or y is None else "<td>%s → %s</td>" % (num(x, nd), num(y, nd)))
            H.append("<tr><td>L%s</td>%s</tr>" % (level, "".join(tds)))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_a_levels():
    """appendix: gain over Frozen at every level of the jitter, Method A with and without the additional losses and Method B (rule 23.17)"""
    cfgs = (("nf", "H"), ("nf_e", "H+E"), ("nf_depth", "H+Depth"), ("nf_depth_e", "H+Depth+E"), ("e1h", "Method&nbsp;B"))
    H = ['<table class="booktabs">', "<thead>", '<tr><th></th><th colspan="5" class="span">desk scene</th><th colspan="5" class="span">office scene</th></tr>',
         "<tr><th>Level</th>%s</tr>" % ("".join("<th>%s</th>" % n for _, n in cfgs) * 2), "</thead>", "<tbody>"]
    f = lambda x: sgn(x, 2)
    for title, kind in (("Rotation", "rot"), ("Translation", "trans"), ("Mixed", "mix")):
        H.append('<tr class="grp"><th colspan="11">%s</th></tr>' % title)
        for level in "345":
            tds = []
            for s in SCENES:
                v = [mdiff(kind + level, q, "frozen", s) for q, _ in cfgs]
                full = None not in v
                tds += [cell(x, f, full and f(x) == f(max(v))) for x in v]
            H.append("<tr><td>L%s</td>%s</tr>" % (level, "".join(tds)))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_schedules():
    """appendix: the four learning rate schedules of Method A, all with both additional losses (rule 23.16)"""
    rows = (("nf_depth_e", "H"), ("nfL_depth_e", "L"), ("nfS_depth_e", "S"), ("nfD_depth_e", "D"))
    cols = (("PSNR ↑", "psnr", 2, max), ("Centre ↓", "centre_rmse_cm", 1, min), ("Rotation ↓", "rot_rms_deg", 2, min))
    cids = (("clean", "Clean"), ("rot5", "Rot."), ("trans5", "Trans."), ("mix5", "Mixed"))
    H = ['<table class="booktabs">', "<thead>", "<tr><th></th>%s</tr>" % "".join('<th colspan="4" class="span">%s</th>' % c[0] for c in cols),
         "<tr><th>Schedule</th>%s</tr>" % ("".join("<th>%s</th>" % n for _, n in cids) * 3), "</thead>", "<tbody>"]
    for s in SCENES:
        H.append('<tr class="grp"><th colspan="13">%s scene</th></tr>' % NAME[s])
        V = {(q, key, c): med(c, q, s, key) for q, _ in rows for _, key, _, _ in cols for c, _ in cids}
        for q, name in rows:
            tds = []
            for _, key, nd, top in cols:
                for c, _ in cids:
                    x, all4 = V[q, key, c], [V[r, key, c] for r, _ in rows]
                    tds.append(cell(x, lambda y: num(y, nd), None not in all4 and num(x, nd) == num(top(all4), nd)))
            H.append("<tr><td>%s</td>%s</tr>" % (name, "".join(tds)))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_drift():
    head = ["Level", "Scene", "Frozen", "Gain ↑", "Gap", "Centre [cm]", "Rotation [°]"]
    H = ['<table class="booktabs">', "<thead>", "<tr>%s</tr>" % "".join("<th>%s</th>" % c for c in head), "</thead>", "<tbody>"]
    for cid in ("yaw3", "yaw4", "yaw5", "dtr3", "dtr4", "dtr5"):
        if cid[-1] == "3":
            H.append('<tr class="grp"><th colspan="7">%s</th></tr>' % COND[cid].rsplit(" ", 1)[0])
        for s in SCENES:
            gap = rel(cid, "e1h", s)
            tds = [cell(med(cid, "frozen", s), lambda x: num(x, 2)), cell(mdiff(cid, "e1h", "frozen", s), lambda x: sgn(x, 2)),
                   cell(None if gap is None else st.median(gap), lambda x: sgn(x, 2))]
            for key, nd in (("centre_rmse_cm", 1), ("rot_rms_deg", 2)):
                x, y = med(cid, "frozen", s, key), med(cid, "e1h", s, key)
                tds.append(PEND if x is None or y is None else "<td>%s → %s</td>" % (num(x, nd), num(y, nd)))
            H.append("<tr><td>%s</td><td>%s</td>%s</tr>" % (COND[cid].rsplit(" ", 1)[1] if s == "fr1" else "", NAME[s], "".join(tds)))
    return "\n".join(H + ["</tbody>", "</table>"])


# the levels L3 and L4: pose with pose error always, pose with image degradation for the combinations that miss a limit at L5 (rule 23.18)
COMBINED = tuple(("Mixed L" + q, (("alone", "mix" + q), ("with exposure L" + q, "mix%s+exp%s" % (q, q)), ("with blur L" + b, "mix%s+blur%s" % (q, b)),
                                  ("with heading drift L" + q, "mix%s+yaw%s" % (q, q)), ("with translation drift L" + q, "mix%s+dtr%s" % (q, q))))
                 for q, b in (("3", "3"), ("4", "4"), ("5", "6"))) + (
            ("Heading drift L3", (("alone", "yaw3"), ("with exposure L3", "yaw3+exp3"))), ("Heading drift L4", (("alone", "yaw4"), ("with exposure L4", "yaw4+exp4"))),
            ("Heading drift L5", (("alone", "yaw5"), ("with exposure L5", "yaw5+exp5"), ("with blur L6", "yaw5+blur6"))),
            ("Four degradations at L4", (("Mixed, translation drift, exposure, blur", "show4"),)),
            ("Jitter of two levels", (("Rotation L5, translation L3", "rot5+trans3"), ("Rotation L3, translation L5", "rot3+trans5"))))


def table_combined():
    """appendix: Method B on the combined conditions; the first row of the first two groups is the pose error on its own"""
    H = ['<table class="booktabs">', "<thead>", '<tr><th></th><th colspan="4" class="span">desk scene</th><th colspan="4" class="span">office scene</th></tr>',
         "<tr><th>Condition</th>%s</tr>" % ("<th>Frozen</th><th>Gain ↑</th><th>Centre [cm]</th><th>Rotation [°]</th>" * 2), "</thead>", "<tbody>"]
    for title, rows in COMBINED:
        H.append('<tr class="grp"><th colspan="9">%s</th></tr>' % title)
        for name, cid in rows:
            tds = []
            for s in SCENES:
                tds += [cell(med(cid, "frozen", s), lambda x: num(x, 2)), cell(mdiff(cid, "e1h", "frozen", s), lambda x: sgn(x, 2))]
                for key, nd in (("centre_rmse_cm", 1), ("rot_rms_deg", 2)):
                    x, y = med(cid, "frozen", s, key), med(cid, "e1h", s, key)
                    tds.append(PEND if x is None or y is None else "<td>%s → %s</td>" % (num(x, nd), num(y, nd)))
            H.append("<tr><td>%s</td>%s</tr>" % (name, "".join(tds)))
    return "\n".join(H + ["</tbody>", "</table>"])


TEST_ROWS = (("Method&nbsp;B above Frozen", "e1h", "frozen", ("rot5", "trans5", "mix5", "yaw4", "yaw5", "dtr4", "dtr5")),
             ("Method&nbsp;B above Method&nbsp;A (H)", "e1h", "nf", ("clean", "rot5", "trans5", "mix5")),
             ("Method&nbsp;B above Method&nbsp;A (H+Depth+E)", "e1h", "nf_depth_e", ("clean", "rot5", "trans5", "mix5")),
             ("Method&nbsp;B above ORB-SLAM3", "e1h", "ext", ("clean", "rot5", "trans5", "mix5", "yaw4", "dtr4")),
             ("Frozen above Plain", "frozen", "plain", ("clean", "exp3", "exp4", "exp5")))


def table_test():
    """appendix: the comparisons of the main text on the validation views and on the test views"""
    H = ['<table class="booktabs">', "<thead>", '<tr><th></th><th colspan="2" class="span">desk scene</th><th colspan="2" class="span">office scene</th></tr>',
         "<tr><th>Condition</th>%s</tr>" % ("<th>Validation</th><th>Test</th>" * 2), "</thead>", "<tbody>"]
    for title, a, b, cids in TEST_ROWS:
        H.append('<tr class="grp"><th colspan="5">%s</th></tr>' % title)
        for cid in cids:
            name = COND.get(cid) or "Exposure L" + cid[-1]
            H.append("<tr><td>%s</td>%s</tr>" % (name, "".join(cell(f(mdiff, cid, a, b, s), lambda x: sgn(x, 2)) for s in SCENES for f in (lambda g, *q: g(*q), on_test))))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_ablation():
    rows = [("Method&nbsp;B above the simplified pose graph", [(c, "e1h", "robust") for c in ("clean", "rot5", "trans5", "mix5")]),
            ("Pose correction alone, without the exposure gain", [(c, "e1s_plain", "plain") for c in ("rot5", "trans5", "mix5")]),
            ("Separate priors above one prior on the whole pose", [(c, "e1h", "b3") for c in ("rot3", "rot4", "rot5")]),
            ("Drift fit added after the jitter correction", [(c, "e1hqs", "e1h") for c in ("rot5", "trans5", "mix5", "mix5+yaw5", "mix5+dtr5")])]
    nm = dict(COND, **{"mix5+yaw5": "Mixed L5 with heading drift L5", "mix5+dtr5": "Mixed L5 with translation drift L5"})
    H = ['<table class="booktabs">', "<thead>", "<tr><th>Condition</th><th>desk [dB]</th><th>office [dB]</th></tr>", "</thead>", "<tbody>"]
    for title, items in rows:
        H.append('<tr class="grp"><th colspan="3">%s</th></tr>' % title)
        for cid, a, b in items:
            H.append("<tr><td>%s</td>%s</tr>" % (nm[cid], "".join(cell(mdiff(cid, a, b, s), lambda x: sgn(x, 2)) for s in SCENES)))
    return "\n".join(H + ["</tbody>", "</table>"])


DECISION_ROWS = (("rot", "Rotation jitter", 0.25), ("pos", "Position jitter", 0.25), ("yaw", "Heading drift", 0.15), ("dtr", "Translation drift", 0.15))


def decision_data():
    """rule 23.24: eta (share by which the disagreement of the unused loop closures falls) of every checked input, recordings with at least ten
    loop closures, three seeds.  Returns {(set, recording, kind, level, seed): (eta orientation, eta position, eta drift)}; set "dev" = the ten
    recordings on which the thresholds were chosen, "eval" = the seven others; kind clean, rot, trans, mix, yaw or dtr (level 0 = clean)"""
    D = DATA.parent.parent / "diagnostics"
    read = lambda f: [json.loads(x) for x in open(D / f, encoding="utf-8") if x.strip()]
    long = {"clean": "clean", "rotation jitter": "rot", "position jitter": "trans", "mixed jitter": "mix", "heading drift": "yaw", "translation drift": "dtr"}
    size = {"fr1": {"rot": "7p34deg", "trans": "7p46cm", "yaw4": "0p165degpm", "yaw5": "0p683degpm", "dtr4": "1p98cm", "dtr5": "8p37cm"},
            "fr3": {"rot": "4p44deg", "trans": "12p6cm", "yaw4": "0p0981degpm", "yaw5": "0p406degpm", "dtr4": "3p25cm", "dtr5": "13p6cm"}}
    short = {}                                                 # names of the conditions of the two scenes with L4 or L5
    for s, z in size.items():
        r, x = "pose_rot_" + z["rot"], "pose_trans_" + z["trans"]
        short.update({(s, "clean"): "clean", (s, r): "rot5", (s, x): "trans5", (s, r + "__" + x): "mix5"})
        short.update({(s, "drift_%s_%s" % (a, z[b + l])): b + l for a, b in (("yaw", "yaw"), ("trans", "dtr")) for l in "45"})
    out = {}

    def put(group, rec, c, k, v):
        kind, level = (c, 0) if c == "clean" else (c[:-1], int(c[-1]))
        if kind in long.values():
            out[(group, rec, kind, level, k)] = v

    for r in read("adaptive_checks.jsonl"):
        v = (r.get("jit_rot"), r.get("jit_pos"), max(r["rot"]["top"], r["joint"]["top"]) if "rot" in r and "joint" in r else None)
        if r["kind"] == "new":
            put("dev", r["name"], long[r["c"]] + ("" if r["c"] == "clean" else str(r["l"])), r["k"], v)
        else:
            c = short.get((r["s"], re.sub(r"_k\d$", "", r["name"])[4:]))
            if c:
                put("dev", r["s"], c, r["k"], v)
    for r in read("same_decision.jsonl"):
        if "+" not in r["cond"] and "jitter_rot" in r:
            put("dev", r["scene"], r["cond"], r["k"], (r["jitter_rot"], r["jitter_pos"], max(r["drift_rot"], r["drift_joint"])))
    for r in read("heldout_test.jsonl"):
        if r["loops"] >= 10:
            h = r["heldout"]
            put("eval", r["name"], long[r["cond"]] + ("" if r["cond"] == "clean" else str(r["level"])), r["k"],
                (h["jitter_rot"], h["jitter_pos"], max(h["drift_rot"], h["drift_joint"])))
    assert all(None not in v for v in out.values())
    n = {g: len({q[1] for q in out if q[0] == g}) for g in ("dev", "eval")}
    assert n == {"dev": 10, "eval": 7} and all(sum(q[0] == g for q in out) == 3 * 16 * n[g] for g in n), n
    return out


def etas(group, row, level):
    """eta values: row rot, pos (its component, mixed jitter included), jitter (both), other (a component without jitter), yaw, dtr, drift (both)"""
    R = {q: v for q, v in decision_data().items() if group in (q[0], "all")}
    if row == "other":
        return [x for q, v in R.items() for i, x in enumerate(v[:2]) if q[2] in ("clean", "yaw", "dtr") or (q[2], i) in (("rot", 1), ("trans", 0))]
    if row in ("yaw", "dtr", "drift"):
        kinds = ("clean",) if level == 0 else ("yaw", "dtr") if row == "drift" else (row,)
        return [v[2] for q, v in R.items() if q[2] in kinds and q[3] == level]
    parts = {"rot": [(0, "rot")], "pos": [(1, "trans")], "jitter": [(0, "rot"), (1, "trans")]}[row]
    return [v[i] for q, v in R.items() for i, kind in parts if q[3] == level and q[2] in (("clean",) if level == 0 else (kind, "mix"))]


def decision_cells():
    """[(group title, [(row name, threshold, [(min, max, reached, number)] for no error, L3, L4, L5)])], values in %"""
    out = []
    for g, title in (("dev", "Ten recordings on which the thresholds were chosen"), ("eval", "Seven other recordings")):
        rows = []
        for row, name, lim in DECISION_ROWS:
            c = [etas(g, row, l) for l in (0, 3, 4, 5)]
            rows.append((name, lim, [(100 * min(v), 100 * max(v), sum(x >= lim for x in v), len(v)) for v in c]))
        out.append((title, rows))
    return out


def table_decision():
    H = ['<table class="booktabs">', "<thead>", "<tr><th>Error</th><th>Threshold</th><th>none</th><th>L3</th><th>L4</th><th>L5</th></tr>", "</thead>", "<tbody>"]
    for title, rows in decision_cells():
        H.append('<tr class="grp"><th colspan="6">%s</th></tr>' % title)
        for name, lim, cells in rows:
            H.append("<tr><td>%s</td><td>%.0f&nbsp;%%</td>%s</tr>" % (name, 100 * lim, "".join(
                "<td>%s to %s (%d/%d)</td>" % (num(a, 1), num(b, 1), n, N) for a, b, n, N in cells)))
    return "\n".join(H + ["</tbody>", "</table>"])


EXPO_ROWS = (("Uncorrected input poses (Frozen)", "frozen", "plain", ("clean", "exp3", "exp4", "exp5", "rot5", "trans5", "mix5", "mix5+exp5", "yaw5+exp5")),
             ("Poses corrected by Method&nbsp;B", "e1h", "e1s_plain", ("rot5", "trans5", "mix5")),
             ("Poses of the simplified pose graph", "robust", "robust_plain", ("clean", "rot5", "trans5", "mix5")))


def table_exposure():
    """appendix: training with the exposure gain (P) minus training without it (neutral rendering), and how many of the six runs are better with it"""
    nm = dict(COND, **{"exp3": "Exposure L3", "exp4": "Exposure L4", "exp5": "Exposure L5", "mix5+exp5": "Mixed L5 with exposure L5",
                       "yaw5+exp5": "Heading drift L5 with exposure L5"})
    H = ['<table class="booktabs">', "<thead>", "<tr><th>Condition</th><th>desk [dB]</th><th>office [dB]</th><th>better runs</th></tr>", "</thead>", "<tbody>"]
    for title, a, b, cids in EXPO_ROWS:
        H.append('<tr class="grp"><th colspan="4">%s</th></tr>' % title)
        for cid in cids:
            d = [diffs(cid, a, b, s) for s in SCENES]
            H.append("<tr><td>%s</td>%s%s</tr>" % (nm[cid], "".join(cell(None if x is None else st.median(x), lambda x: sgn(x, 2)) for x in d),
                                                   PEND if None in d else "<td>%d of 6</td>" % sum(x > 0 for y in d for x in y)))
    return "\n".join(H + ["</tbody>", "</table>"])


def table_recordings():
    """rule 23.22: Method B on nine TUM recordings that were not used for its development (median of the three seeds, which agree); below them
    the repeat of the three fr2 recordings with corrected depth (post hoc)"""
    D = DATA.parent.parent / "diagnostics"
    rows = [("", json.load(open(D / "threshold_new_scenes.json", encoding="utf-8"))["sequences"])]
    if (D / "threshold_fr2_depth.json").exists():
        rows.append(("Repeated with the depth of fr2 shortened by 4&nbsp;%", json.load(open(D / "threshold_fr2_depth.json", encoding="utf-8"))["sequences"]))
    H = ['<table class="booktabs">', "<thead>", '<tr><th></th><th></th><th>jitter</th><th colspan="2" class="span">fitted drift</th>'
         '<th colspan="2" class="span">exact poses moved</th><th colspan="2" class="span">improved at L5</th></tr>',
         "<tr><th>Recording</th><th>Loops</th><th>ratio</th><th>[°]</th><th>[cm]</th><th>[cm]</th><th>[°]</th><th>jitter</th><th>drift</th></tr>", "</thead>", "<tbody>"]
    for title, S in rows:
        if title:
            H.append('<tr class="grp"><th colspan="9">%s</th></tr>' % title)
        for n, s in S.items():
            cam, name = n.split("_", 1)
            r = max(st.median(s["clean_ratio_trans"]), st.median(s["clean_ratio_rot"]))
            fit = ["–" if any(x is None for x in s[q]) else num(st.median(s[q]), 2) for q in ("clean_w_deg", "clean_v_cm")]
            ch = [st.median(x[h] for x in s["clean_after"]) for h in ("pos", "rot")]
            kept = s["clean_unchanged"] == 3
            assert s["clean_unchanged"] in (0, 3)
            up = [[v for c, v in s["levels"].items() if c.endswith("L5") and ("drift" in c) == dr] for dr in (False, True)]
            H.append("<tr><td>%s/%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>%s<td>%d of %d</td><td>%d of %d</td></tr>" % (
                cam, name.replace("_", " "), "–" if min(s["loops"]) < 0 else "%d" % st.median(s["loops"]), "∞" if r > 1e6 else num(r, 1), *fit,
                "<td><b>0</b></td><td><b>0</b></td>" if kept else "<td>%s</td><td>%s</td>" % (num(ch[0], 1), num(ch[1], 2)),
                *[f(v[q] for v in u) for u in up for f, q in ((sum, "better"), (sum, "of"))]))
    return "\n".join(H + ["</tbody>", "</table>"])


# --------------------------------------------------------------------------------------------------------- numbers for the sentences
def spec(q):
    """SPEC -> list of values, or None when a seed is missing"""
    p = q.split("|")
    kind = p[0]
    if kind == "d":                                            # d|cid|a|b|scene[|key]   median paired difference a - b
        v = [mdiff(p[1], p[2], p[3], p[4], p[5] if len(p) > 5 else "psnr")]
    elif kind in ("dr", "mx", "ma"):                           # dr|cids|a|b[|scenes[|key]]    range of these medians (b may be a list); mx: the largest; ma: the largest size
        v = [mdiff(c, p[2], b, s, p[5] if len(p) > 5 else "psnr") for c in p[1].split(",") for b in p[3].split(",") for s in (p[4].split(",") if len(p) > 4 else SCENES)]
        if kind != "dr" and all(x is not None for x in v):
            v = [max(v) if kind == "mx" else max(abs(x) for x in v)]
    elif kind == "dp":                                         # dp|cid:scene,..|a|b      range of these medians over the listed pairs of condition and scene
        v = [mdiff(c, p[2], p[3], s) for c, s in (x.split(":") for x in p[1].split(","))]
    elif kind == "ag":                                         # ag|cids|a|b             in how many cases of condition and scene all seeds agree on the sign of a - b
        d = [diffs(c, p[2], p[3], s) for c in p[1].split(",") for s in SCENES]
        v = [None] if any(x is None for x in d) else [sum(min(x) > 0 or max(x) < 0 for x in d)]
    elif kind == "rr":                                         # rr|cid|a|b              range over the single runs in which a and b differ
        d = [diffs(p[1], p[2], p[3], s) for s in SCENES]
        v = [None] if any(x is None for x in d) else [x for y in d for x in y if x != 0]
    elif kind == "g":                                          # g|cid|cfg|scene         relative to Clean
        x = rel(p[1], p[2], p[3])
        v = [None if x is None else st.median(x)]
    elif kind == "gr":                                         # gr|cids|cfgs            range relative to Clean
        x = [rel(c, q, s) for c in p[1].split(",") for q in p[2].split(",") for s in SCENES]
        v = [None if y is None else st.median(y) for y in x]
    elif kind == "m":                                          # m|cid|cfg|scene|key     median of a metric
        v = [med(p[1], p[2], p[3], p[4])]
    elif kind in ("mr", "mm"):                                 # mr|cids|cfgs|key[|scenes]    range of medians; mm: the largest
        v = [med(c, q, s, p[3]) for c in p[1].split(",") for q in p[2].split(",") for s in (p[4].split(",") if len(p) > 4 else SCENES)]
        v = v if kind == "mr" or any(x is None for x in v) else [max(v)]
    elif kind in ("o", "on"):                                  # o|cids|a|b[|scenes]     as dr, after the evaluation poses are optimised; on: how many are above zero
        v = [odiff(c, p[2], p[3], s) for c in p[1].split(",") for s in (p[4].split(",") if len(p) > 4 else SCENES)]
        v = v if kind == "o" or any(x is None for x in v) else [sum(x > 0 for x in v)]
    elif kind == "of":                                         # of|cids|as|b             range over several configurations, both scenes
        v = [odiff(c, a, p[3], s) for c in p[1].split(",") for a in p[2].split(",") for s in SCENES]
    elif kind == "og":                                         # og|cids|cfgs            range of the gains from this optimisation
        v = [ogain(c, q, s) for c in p[1].split(",") for q in p[2].split(",") for s in SCENES]
    elif kind == "pg":                                         # pg|cid|input or O+E|scene    centre error in cm of a pose graph with loop closures (O+E), or of its input
        v = [st.median(r["m"][p[2]][0] for r in map(json.loads, open(DATA.parent.parent / "diagnostics" / "odometry_graph.jsonl", encoding="utf-8"))
                       if r["cid"] == p[1] and r["scene"] == p[3])]
    elif kind == "sr":                                         # sr|cids|a|b|scene|k     range over conditions, one seed
        v = [None if val(c, p[2], p[4], p[5]) is None or val(c, p[3], p[4], p[5]) is None else val(c, p[2], p[4], p[5]) - val(c, p[3], p[4], p[5])
             for c in p[1].split(",")]
    elif kind == "t":                                          # t|stage                 median wall time in s
        v = [doc["timing"].get(p[1], {}).get("median_s")]
    elif kind == "eta":                                        # eta|set|row|level|max, n or N   eta in %, checks that reach the threshold, checks
        x = etas(p[1], p[2], int(p[3]))
        v = [{"max": lambda: 100 * max(x), "n": lambda: sum(y >= (0.15 if p[2] in ("yaw", "dtr", "drift") else 0.25) for y in x), "N": lambda: len(x)}[p[4]]()]
    else:
        raise SystemExit("unknown number spec %r" % q)
    return None if any(x is None for x in v) else v


if __name__ == "__main__":
    fig_relative()
    p = fig_levels()
    fig_errors()
    used = fig_trajectory() if "--trajectory" in sys.argv else {}
    fig_examples()
    print("figures written; placeholder cells in the level figure: %d; trajectory seeds %s" % (p, {s: "k%d %.1f cm" % u[:2] for s, u in used.items()}))
