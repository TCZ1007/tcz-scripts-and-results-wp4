#!/usr/bin/env python
"""WP2 result figures (s09; EXPERIMENT_PLAN §7.2, §9, §11 s09 row; DECISIONS O5, O11, S09-*). CPU only, no rendering.

Reads only existing run files (cwd = /home/ryan/ws/vamr/wp2):
  logs/train/<run>/summary.json (43 runs: E0, rot_*, trn_*, init_*), logs/train/E0/e0_vs_b0.json (B0 values),
  outputs/<run>/fixed_views/<view>_{render,depth_err}.png (exported by 50_fixed_views.py; used unchanged).
Writes docs/figures/:
  fig1_main_rot_trn.png      one column per family (rotation deg | translation cm), rows PSNR / SSIM / depth L1;
                             x = nominal level (log); per level mean marker + min-max bar (n = 3 filled circle,
                             n = 1 open diamond, no bar); thin line joining the means (no fit); E0 dashed line, B0
                             dotted line; grey band from the smallest plotted level to l_tol (§7.2), vertical line at
                             l_tol; PSNR row: E0 - 1.0 dB line and the interpolated 1-dB crossing (dashed, "interpolated").
  fig2a_grid_render.png      3 fixed views x 7 conditions, exported render PNGs pasted pixel for pixel (figimage, no
  fig2b_grid_depth_err.png   resampling); depth-error tiles likewise + viridis colour bar 0-0.5 m (as exported).
  fig3_dpx_aux.png           derived axis d_px (mean over draws, log) vs mean dPSNR with min-max bar, both families.
  fig4_init_pairs.png        INIT run vs the clean draws of the same level (PSNR, depth L1), one column per family.
  data/figure_numbers.json   every plotted value READ BACK FROM THE MATPLOTLIB ARTISTS after drawing (not the input
                             arrays), plus tile manifest (source path, sha256, pixel box) and the PIL read-back check.
l_tol, L_hi, the crossing and the grid conditions are the frozen values of DECISIONS O11 (passed as constants and
re-derived here from the means; the script stops if they disagree).
Usage: python scripts/90_figures.py    (env nerfstudio_wp2, stdin </dev/null)
"""
import hashlib, json, math, os, re, sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import cm, colors  # noqa: E402
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator  # noqa: E402
from PIL import Image  # noqa: E402

WS = os.getcwd()
TR = os.path.join(WS, "logs", "train")
OUT = os.path.join(WS, "docs", "figures")
RUN_RE = re.compile(r"^(?:(init)_)?(rot|trn)_(\d+(?:p\d+)?)(deg|cm)_d(\d)$")
O11 = {"rot": {"l_tol": 0.25, "L_hi": 1.0, "max": 4.0, "interp": 0.3227}, "trn": {"l_tol": 0.5, "L_hi": 4.0, "max": 16.0, "interp": 0.8311}}
TOL_DB = 1.0
FAM = {"rot": {"name": "Rotation", "unit": "°", "xunit": "deg", "color": "#2a78d6"},
       "trn": {"name": "Translation", "unit": " cm", "xunit": "cm", "color": "#eb6834"}}
METRICS = [("PSNR", "unified_PSNR", "PSNR (dB)"), ("SSIM", "unified_SSIM", "SSIM"), ("L1", "depth_L1", "depth L1 (m)")]
VIEWS = [("V-mid", 7), ("V-near", 12), ("V-far", 1)]
SHADE = "#d9d9d9"
INK = "#333333"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def metric(s, key):
    return s["depth"]["frame_mean_L1"] if key == "depth_L1" else s[key]


def lvname(fam, l):
    return ("%g" % l) + FAM[fam]["unit"]


# ------------------------------------------------------------------ data
runs = {}
for n in sorted(os.listdir(TR)):
    p = os.path.join(TR, n, "summary.json")
    if os.path.isfile(p) and (n == "E0" or RUN_RE.match(n)):
        runs[n] = json.load(open(p))
assert len(runs) == 43 and all(s["all_checks_pass"] for s in runs.values()), len(runs)
E0 = runs["E0"]
EB = json.load(open(os.path.join(TR, "E0", "e0_vs_b0.json")))
B0 = {"PSNR": EB["gated"]["PSNR_dB"]["B0"], "SSIM": EB["gated"]["SSIM"]["B0"], "L1": EB["gated"]["depth_L1_m"]["B0"]}
assert EB["gated"]["PSNR_dB"]["E0"] == E0["unified_PSNR"]
groups = {}
for n, s in runs.items():
    if n == "E0":
        continue
    init, fam, lv, unit, draw = RUN_RE.match(n).groups()
    groups.setdefault((fam, bool(init), float(lv.replace("p", "."))), []).append(n)
for k in groups:
    groups[k].sort(key=lambda n: int(n[-1]))


def vals(fam, init, l, short):
    key = dict((a, b) for a, b, _ in METRICS)[short] if short in ("PSNR", "SSIM", "L1") else short
    return [metric(runs[n], key) for n in groups[(fam, init, l)]]


def dpsnr(n):
    return E0["unified_PSNR"] - runs[n]["unified_PSNR"]


LV = {f: sorted(l for (ff, i, l) in groups if ff == f and not i) for f in FAM}
for f in FAM:   # re-derive l_tol / crossing (§7.2) and compare with O11
    mean = [sum(dpsnr(n) for n in groups[(f, False, l)]) / len(groups[(f, False, l)]) for l in LV[f]]
    t = None
    for l, m in zip(LV[f], mean):
        if m <= TOL_DB:
            t = l
        else:
            break
    i = LV[f].index(t)
    x = math.exp(math.log(LV[f][i]) + (TOL_DB - mean[i]) / (mean[i + 1] - mean[i]) * (math.log(LV[f][i + 1]) - math.log(LV[f][i])))
    assert t == O11[f]["l_tol"] and abs(x - O11[f]["interp"]) < 1e-4 and LV[f][-1] == O11[f]["max"], (f, t, x)
    O11[f]["interp_exact"] = x
os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#888888", "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "font.family": "DejaVu Sans"})


def logx(ax, f):
    ax.set_xscale("log")
    ticks = [0.125, 0.25, 0.5, 1, 2, 4] if f == "rot" else [0.5, 1, 2, 4, 8, 16]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FixedFormatter(["%g" % t for t in ticks]))
    ax.xaxis.set_minor_locator(NullLocator())
    lo, hi = LV[f][0], LV[f][-1]
    ax.set_xlim(lo / 1.25, hi * 1.25)


def seg_list(lc):
    return [[[float(a) for a in p] for p in s] for s in lc.get_segments()]


def line_xy(ln):
    return [[float(x), float(y)] for x, y in zip(ln.get_xdata(), ln.get_ydata())]


def readback(ax):
    """the drawn data of every artist with a gid, read from the artists"""
    out = {"xscale": ax.get_xscale(), "xlabel": ax.get_xlabel(), "ylabel": ax.get_ylabel(), "title": ax.get_title(),
           "xticks": [float(t) for t in ax.get_xticks()]}
    for a in ax.get_children():
        g = a.get_gid()
        if not g:
            continue
        if isinstance(a, matplotlib.lines.Line2D):
            out[g] = {"xy": line_xy(a), "marker": a.get_marker(), "fillstyle": a.get_fillstyle(),
                      "markerfacecolor": colors.to_hex(a.get_markerfacecolor(), keep_alpha=False) if a.get_marker() not in ("None", None, "") else None,
                      "linestyle": a.get_linestyle()}
        elif isinstance(a, matplotlib.collections.LineCollection):
            out[g] = {"segments": seg_list(a)}
        elif isinstance(a, matplotlib.patches.Polygon):
            xs = [float(p[0]) for p in a.get_xy()]
            out[g] = {"x0": min(xs), "x1": max(xs), "facecolor": colors.to_hex(a.get_facecolor(), keep_alpha=False)}
    return out


# ------------------------------------------------------------------ fig1 main
def draw_family_metric(ax, f, short, label):
    col = FAM[f]["color"]
    lv = LV[f]
    means, n3, n1, segs = [], [], [], []
    for l in lv:
        v = vals(f, False, l, short)
        m = sum(v) / len(v)
        means.append(m)
        (n3 if len(v) == 3 else n1).append((l, m))
        if len(v) > 1:
            segs.append([(l, min(v)), (l, max(v))])
        assert len(v) in (1, 3)
    e0 = {"PSNR": E0["unified_PSNR"], "SSIM": E0["unified_SSIM"], "L1": E0["depth"]["frame_mean_L1"]}[short]
    ax.axvspan(lv[0], O11[f]["l_tol"], color=SHADE, alpha=1.0, lw=0, zorder=0, gid="shade")
    ax.axvline(O11[f]["l_tol"], color="#777777", lw=0.9, zorder=1, gid="ltol_line")
    ax.axhline(e0, color=INK, ls="--", lw=1.0, zorder=1, gid="e0")
    ax.axhline(B0[short], color="#999999", ls=":", lw=1.0, zorder=1, gid="b0")
    ax.plot(lv, means, color=col, lw=1.2, zorder=2, gid="mean_line")
    ax.vlines([s[0][0] for s in segs], [s[0][1] for s in segs], [s[1][1] for s in segs], color=col, lw=1.6, zorder=3, gid="range")
    ax.plot([p[0] for p in n3], [p[1] for p in n3], ls="none", marker="o", ms=6, mfc=col, mec="white", mew=0.8, zorder=4, gid="mean_n3")
    ax.plot([p[0] for p in n1], [p[1] for p in n1], ls="none", marker="D", ms=6, mfc="white", mec=col, mew=1.5, zorder=4, gid="mean_n1")
    if short == "PSNR":
        ax.axhline(e0 - TOL_DB, color="#777777", ls="-.", lw=0.9, zorder=1, gid="e0_minus_1dB")
        ax.axvline(O11[f]["interp_exact"], color="#777777", ls=(0, (4, 2)), lw=0.9, zorder=1, gid="interp")
        ax.text(O11[f]["interp_exact"] * 1.06, 0.04, "1-dB crossing\n%.3f%s (interpolated)" % (O11[f]["interp_exact"], FAM[f]["unit"]),
                transform=ax.get_xaxis_transform(), fontsize=7.5, color="#555555", va="bottom")
    logx(ax, f)
    ax.set_ylabel(label)
    ax.grid(axis="y", color="#eeeeee", lw=0.6)


fig, axes = plt.subplots(3, 2, figsize=(10, 9.6), dpi=200)
for c, f in enumerate(FAM):
    for r, (short, key, label) in enumerate(METRICS):
        ax = axes[r, c]
        draw_family_metric(ax, f, short, label)
        if r == 0:
            ax.set_title("%s family (ℓ in %s)" % (FAM[f]["name"], FAM[f]["xunit"]), fontsize=10, color=INK)
        if r == 2:
            ax.set_xlabel("nominal RMS perturbation ℓ (%s, log scale)" % FAM[f]["xunit"])
        ax.set_gid("%s_%s" % (f, short))
# shared legend (generic handles)
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
H = [Line2D([], [], color="#555555", marker="o", ms=6, mfc="#555555", mec="white", lw=1.6, label="mean of 3 draws, bar = min–max"),
     Line2D([], [], color="none", marker="D", ms=6, mfc="white", mec="#555555", mew=1.5, label="n = 1 (draw 0 only)"),
     Line2D([], [], color=INK, ls="--", lw=1.0, label="E0 (zero perturbation)"),
     Line2D([], [], color="#999999", ls=":", lw=1.0, label="B0 (WP1 baseline)"),
     Patch(color=SHADE, label="smallest level … ℓ_tol (mean ΔPSNR ≤ 1.0 dB, plan §7.2)"),
     Line2D([], [], color="#777777", lw=0.9, label="ℓ_tol"),
     Line2D([], [], color="#777777", ls="-.", lw=0.9, label="E0 − 1.0 dB"),
     Line2D([], [], color="#777777", ls=(0, (4, 2)), lw=0.9, label="1-dB crossing (interpolated)")]
fig.legend(handles=H, loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, 0.0))
fig.tight_layout(rect=(0, 0.075, 1, 1))
p1 = os.path.join(OUT, "fig1_main_rot_trn.png")
fig.savefig(p1, dpi=200, facecolor="white")
F1 = {"%s_%s" % (f, s): readback(axes[r, c]) for c, f in enumerate(FAM) for r, (s, _, _) in enumerate(METRICS)}
plt.close(fig)

# ------------------------------------------------------------------ fig2 grid (pixel-exact tiles)
COLS = [("E0", "E0", "E0")]
for f in FAM:
    for tag, l in (("ℓ_tol", O11[f]["l_tol"]), ("L_hi", O11[f]["L_hi"]), ("max", O11[f]["max"])):
        n = groups[(f, False, l)][0]
        assert n.endswith("_d0")
        COLS.append((n, "%s %s" % (f, lvname(f, l)), tag))
TW, TH, GAP, LM, TM, BM = 640, 480, 12, 300, 170, 40


def grid(kind, path):
    RM = 420 if kind == "depth_err" else 40
    W = LM + len(COLS) * TW + (len(COLS) - 1) * GAP + RM
    Hh = TM + len(VIEWS) * TH + (len(VIEWS) - 1) * GAP + BM
    W, Hh = -(-W // 100) * 100, -(-Hh // 100) * 100          # whole inches at dpi 100: canvas size exact
    fig = plt.figure(figsize=(W / 100, Hh / 100), dpi=100)
    tiles = []
    for r, (v, idx) in enumerate(VIEWS):
        for c, (run, lab, tag) in enumerate(COLS):
            src = os.path.join(WS, "outputs", run, "fixed_views", "%s_%s.png" % (v, kind))
            arr = np.array(Image.open(src).convert("RGB"))
            assert arr.shape == (TH, TW, 3)
            x0, y0 = LM + c * (TW + GAP), TM + r * (TH + GAP)          # top-left, pixels from the image's top-left
            fig.figimage(arr, xo=x0, yo=Hh - y0 - TH, origin="upper", zorder=1, resize=False)
            tiles.append({"row": r, "col": c, "view": v, "view_index": idx, "run": run, "label": lab, "role": tag,
                          "source": os.path.relpath(src, WS), "source_sha256": sha(src), "box_xywh": [x0, y0, TW, TH]})
    for c, (run, lab, tag) in enumerate(COLS):
        xc = (LM + c * (TW + GAP) + TW / 2) / W
        fig.text(xc, 1 - 60 / Hh, lab if run == "E0" else "%s (%s)" % (lab, tag), ha="center", va="center", fontsize=30, color=INK)
        fig.text(xc, 1 - 120 / Hh, run, ha="center", va="center", fontsize=22, color="#666666", family="DejaVu Sans Mono")
    for r, (v, idx) in enumerate(VIEWS):
        yc = 1 - (TM + r * (TH + GAP) + TH / 2) / Hh
        fig.text(20 / W, yc, "%s\n(test idx %d)" % (v, idx), ha="left", va="center", fontsize=28, color=INK)
    if kind == "depth_err":
        cax = fig.add_axes([(W - RM + 60) / W, (BM + 40) / Hh, 50 / W, (Hh - TM - BM - 80) / Hh])
        cb = fig.colorbar(cm.ScalarMappable(norm=colors.Normalize(0.0, 0.5), cmap="viridis"), cax=cax, extend="max")
        cb.set_label("|depth error| (m); > 0.5 m saturates; grey = invalid", fontsize=24)
        cb.ax.tick_params(labelsize=22)
        cb.ax.set_gid("colorbar")
    fig.savefig(path, dpi=100, facecolor="white")
    plt.close(fig)
    out = np.array(Image.open(path).convert("RGB"))
    assert out.shape[:2] == (Hh, W), (out.shape, Hh, W)
    for t in tiles:
        x0, y0, w, h = t["box_xywh"]
        src = np.array(Image.open(os.path.join(WS, t["source"])).convert("RGB"))
        t["pixel_identical_readback"] = bool(np.array_equal(out[y0:y0 + h, x0:x0 + w], src))
    assert all(t["pixel_identical_readback"] for t in tiles), [t for t in tiles if not t["pixel_identical_readback"]]
    res = {"size_wh": [W, Hh], "tiles": tiles, "png_sha256": sha(path)}
    if kind == "depth_err":
        res["colorbar"] = {"vmin": 0.0, "vmax": 0.5, "cmap": "viridis", "extend": "max"}
    return res


p2a = os.path.join(OUT, "fig2a_grid_render.png")
p2b = os.path.join(OUT, "fig2b_grid_depth_err.png")
F2 = {"render": grid("render", p2a), "depth_err": grid("depth_err", p2b)}

# ------------------------------------------------------------------ fig3 d_px auxiliary
fig, ax = plt.subplots(figsize=(7, 4.6), dpi=200)
F3 = {}
ax.axhline(TOL_DB, color="#777777", ls=(0, (1, 2)), lw=0.9, gid="tol_1dB")
for f in FAM:
    col = FAM[f]["color"]
    n3, n1, segs, line = [], [], [], []
    for l in LV[f]:
        rs = groups[(f, False, l)]
        x = sum(runs[n]["noise_measured"]["d_px"]["d_px_mean"] for n in rs) / len(rs)
        d = [dpsnr(n) for n in rs]
        m = sum(d) / len(d)
        line.append((x, m))
        (n3 if len(rs) == 3 else n1).append((x, m))
        if len(rs) > 1:
            segs.append(((x, min(d)), (x, max(d))))
    ax.plot([p[0] for p in line], [p[1] for p in line], color=col, lw=1.2, gid="%s_mean_line" % f)
    ax.vlines([s[0][0] for s in segs], [s[0][1] for s in segs], [s[1][1] for s in segs], color=col, lw=1.6, gid="%s_range" % f)
    ax.plot([p[0] for p in n3], [p[1] for p in n3], ls="none", marker="o", ms=6, mfc=col, mec="white", mew=0.8, gid="%s_mean_n3" % f)
    ax.plot([p[0] for p in n1], [p[1] for p in n1], ls="none", marker="D", ms=6, mfc="white", mec=col, mew=1.5, gid="%s_mean_n1" % f)
    lx, ly = line[-1]
    ax.annotate(FAM[f]["name"], (lx, ly), xytext=(6, -10 if f == "rot" else 4), textcoords="offset points", fontsize=8.5, color=INK)
ax.set_xscale("log")
ax.xaxis.set_major_locator(FixedLocator([1, 2, 5, 10, 20, 50]))
ax.xaxis.set_major_formatter(FixedFormatter(["1", "2", "5", "10", "20", "50"]))
ax.xaxis.set_minor_locator(NullLocator())
ax.set_xlabel("d_px: mean pixel displacement of the training rays (derived, plan §2.4; mean over draws)")
ax.set_ylabel("ΔPSNR = PSNR(E0) − PSNR(run) (dB)")
ax.grid(axis="y", color="#eeeeee", lw=0.6)
H3 = [Line2D([], [], color=FAM["rot"]["color"], marker="o", mfc=FAM["rot"]["color"], mec="white", lw=1.2, label="rotation family"),
      Line2D([], [], color=FAM["trn"]["color"], marker="o", mfc=FAM["trn"]["color"], mec="white", lw=1.2, label="translation family"),
      Line2D([], [], color="none", marker="D", mfc="white", mec="#555555", mew=1.5, label="n = 1 (draw 0 only)"),
      Line2D([], [], color="#555555", lw=1.6, label="min–max over 3 draws"),
      Line2D([], [], color="#777777", ls=(0, (1, 2)), lw=0.9, label="1.0 dB")]
ax.legend(handles=H3, fontsize=8, frameon=False, loc="upper left")
fig.tight_layout()
p3 = os.path.join(OUT, "fig3_dpx_aux.png")
fig.savefig(p3, dpi=200, facecolor="white")
F3 = readback(ax)
plt.close(fig)

# ------------------------------------------------------------------ fig4 INIT pairs
fig, axes = plt.subplots(2, 2, figsize=(8, 6.4), dpi=200)
F4 = {}
for c, f in enumerate(FAM):
    col = FAM[f]["color"]
    lvls = sorted(l for (ff, i, l) in groups if ff == f and i)
    for r, (short, label) in enumerate((("PSNR", "PSNR (dB)"), ("L1", "depth L1 (m)"))):
        ax = axes[r, c]
        cl_pts, d0_pts, init_pts, segs = [], [], [], []
        for k, l in enumerate(lvls):
            v = vals(f, False, l, short)
            cl_pts += [(k - 0.12, y) for y in v[1:]]
            d0_pts.append((k - 0.12, v[0]))
            if len(v) > 1:
                segs.append(((k - 0.12, min(v)), (k - 0.12, max(v))))
            init_pts.append((k + 0.12, vals(f, True, l, short)[0]))
        ax.vlines([s[0][0] for s in segs], [s[0][1] for s in segs], [s[1][1] for s in segs], color=col, lw=1.6, gid="clean_range")
        ax.plot([p[0] for p in cl_pts], [p[1] for p in cl_pts], ls="none", marker="o", ms=5, mfc="white", mec=col, mew=1.2, gid="clean_d12")
        ax.plot([p[0] for p in d0_pts], [p[1] for p in d0_pts], ls="none", marker="o", ms=6, mfc=col, mec="white", mew=0.8, gid="clean_d0")
        ax.plot([p[0] for p in init_pts], [p[1] for p in init_pts], ls="none", marker="X", ms=8, mfc=INK, mec="white", mew=0.6, gid="init_d0")
        ax.set_xticks(range(len(lvls)))
        ax.set_xticklabels(["%s\n(n = %d clean)" % (lvname(f, l), len(groups[(f, False, l)])) for l in lvls])
        ax.set_xlim(-0.6, len(lvls) - 0.4)
        ax.set_ylabel(label)
        ax.grid(axis="y", color="#eeeeee", lw=0.6)
        if r == 0:
            ax.set_title("%s family" % FAM[f]["name"], fontsize=10, color=INK)
        F4["%s_%s" % (f, short)] = dict(readback(ax), levels=lvls, xticklabels=[t.get_text() for t in ax.get_xticklabels()])
H4 = [Line2D([], [], color="none", marker="o", ms=6, mfc="#555555", mec="white", label="clean cloud, draw 0 (pair of the INIT run)"),
      Line2D([], [], color="none", marker="o", ms=5, mfc="white", mec="#555555", mew=1.2, label="clean cloud, draws 1–2"),
      Line2D([], [], color="#555555", lw=1.6, label="clean min–max (n = 3)"),
      Line2D([], [], color="none", marker="X", ms=8, mfc=INK, mec="white", label="INIT (cloud from perturbed poses), draw 0")]
fig.legend(handles=H4, loc="lower center", ncol=2, frameon=False, fontsize=8)
fig.tight_layout(rect=(0, 0.08, 1, 1))
p4 = os.path.join(OUT, "fig4_init_pairs.png")
fig.savefig(p4, dpi=200, facecolor="white")
plt.close(fig)

FN = {"generator": "scripts/90_figures.py", "note": "values read back from the matplotlib artists after drawing",
      "constants": {"O11": {f: {k: v for k, v in O11[f].items()} for f in O11}, "tol_dB": TOL_DB, "B0": B0,
                    "E0": {"PSNR": E0["unified_PSNR"], "SSIM": E0["unified_SSIM"], "L1": E0["depth"]["frame_mean_L1"]}},
      "files": {os.path.basename(p): sha(p) for p in (p1, p2a, p2b, p3, p4)},
      "fig1": F1, "fig2": F2, "fig3": F3, "fig4": F4}
json.dump(FN, open(os.path.join(OUT, "data", "figure_numbers.json"), "w"), indent=1, ensure_ascii=False)
print("wrote", sorted(FN["files"]), "tiles pixel-identical:", sum(t["pixel_identical_readback"] for k in F2 for t in F2[k]["tiles"]))
