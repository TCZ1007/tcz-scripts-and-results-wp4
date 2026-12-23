"""WP4 report figure: the workflows of Methods A and B, drawn after Fig. 2 of Kerbl et al. 2023.  Method B corrects the
poses before mapping (top row) and maps with them fixed; Method A (dashed paths) maps from the input poses and passes the
gradient on to them.  Grey = the standard 3DGS pipeline, orange = added in WP4, white = data.
Writes wp4_pipeline.{pdf,svg,png} next to this file.

    python make_wp4_pipeline.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

OUT = Path(__file__).resolve().parent
plt.rcParams.update({"font.family": "cmss10", "mathtext.fontset": "cm", "axes.unicode_minus": False,
                     "font.size": 8, "svg.fonttype": "path", "svg.hashsalt": "wp4", "pdf.fonttype": 42})

GREY, OURS, DATA = "#e3e3e3", "#fbd9ae", "#ffffff"
EDGE, OP, GRAD = "#3a3a3a", "#1a1a1a", "#1f9ad6"
DASH = (0, (3.5, 2.2))
W, H = 7.9, 3.58

fig = plt.figure(figsize=(W, H))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")


def box(cx, cy, w, h, text, fill, size=8):
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, facecolor=fill, edgecolor=EDGE, linewidth=0.8, zorder=2))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=size, zorder=3, linespacing=1.15)
    return {"l": (cx - w / 2, cy), "r": (cx + w / 2, cy), "t": (cx, cy + h / 2), "b": (cx, cy - h / 2), "c": (cx, cy)}


def arrow(a, b, color=OP, rad=0.0, ls="-", lw=1.0, shrink=1.5):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=8, color=color, linewidth=lw, linestyle=ls,
                                 connectionstyle="arc3,rad=%g" % rad, shrinkA=shrink, shrinkB=shrink, zorder=4))


def line(xs, ys, color=OP, ls="-"):
    ax.plot(xs, ys, color=color, linewidth=1.0, linestyle=ls, zorder=4, solid_capstyle="butt")


def label(x, y, text, size=7, color="#333333", ha="center", **kw):
    ax.text(x, y, text, ha=ha, va="center", fontsize=size, color=color, zorder=5, **kw)


# ------------------------------------------------------------------ top row: Method B's pose correction before mapping
y1 = 2.91
rgbd = box(0.6, 3.19, 1.0, 0.32, "RGB-D frames", DATA)
xin = box(0.6, 2.53, 1.0, 0.32, "Input poses", DATA)
edges = box(2.0, 3.19, 1.24, 0.46, "Refined relative poses\nand loop closures", OURS, size=7.6)
gx, gw = 3.72, 1.62                                                            # the two corrections, both tried on the input poses
ax.add_patch(Rectangle((gx - gw / 2, 2.33), gw, 1.16, facecolor="#fdf6ea", edgecolor="#b8a88c", linewidth=0.7, zorder=1))
pg = box(gx, 3.24, 1.42, 0.38, "Jitter: pose graph\nwith separate priors", OURS, size=7.6)
drift = box(gx, 2.60, 1.42, 0.38, "Drift: smooth fit\nwith loop closures", OURS, size=7.6)
dec = box(5.46, y1, 1.24, 0.50, "Confirmed by unused\nloop closures?", OURS, size=7.6)
cor = box(6.98, y1, 0.92, 0.50, "Corrected\nposes", DATA)

arrow(rgbd["r"], edges["l"])
arrow(edges["r"], (gx - gw / 2, edges["r"][1]))
arrow(xin["r"], (gx - gw / 2, xin["r"][1]))
arrow(pg["b"], drift["t"], shrink=1.0)
label(gx + 0.07, 2.915, "if no jitter is found", size=6.3, style="italic", ha="left")
arrow((gx + gw / 2, y1), dec["l"])
arrow(dec["r"], cor["l"])
label(6.29, 3.0, "yes", size=6.8, style="italic")
label(dec["b"][0], 2.47, "if not, the input poses\nstay unchanged", size=6.5, style="italic", linespacing=1.15)

# ------------------------------------------------------------------ poses into the mapping row: Method B (solid), A (dashed)
ybus = 2.06
line([cor["b"][0], cor["b"][0]], [cor["b"][1] - 0.02, ybus])
line([0.6, cor["b"][0]], [ybus, ybus])
label(cor["b"][0] + 0.27, 2.30, "Method B", style="italic")
line([xin["b"][0], xin["b"][0]], [xin["b"][1] - 0.02, ybus + 0.01], ls=DASH)  # Method A maps from the input poses
label(0.88, 2.22, "Method A", style="italic")

# ------------------------------------------------------------------ bottom row: 3DGS mapping with exposure gains
y2 = 0.92
pc = box(0.6, y2, 1.0, 0.46, "Point cloud\nfrom depth", DATA)
init = box(1.75, y2, 0.95, 0.46, "Initialization", GREY)
gs = box(2.9, y2, 0.95, 0.46, "3D Gaussians", GREY)
proj = box(4.1, 1.24, 0.95, 0.36, "Projection", GREY)
cam = box(4.1, 1.74, 0.95, 0.26, "Camera poses", DATA, size=7.5)
adc = box(4.1, 0.48, 0.95, 0.46, "Adaptive density\ncontrol", GREY)
ras = box(5.3, y2, 0.98, 0.46, "Differentiable\nrasterizer", GREY)
gain = box(6.45, y2, 0.86, 0.46, "Exposure gain\nper frame", OURS)
img = box(7.47, y2, 0.56, 0.46, "Image", DATA)
heldout = box(6.45, 0.27, 1.62, 0.36, "Gain of an evaluation view\nfrom its rendered brightness", OURS, size=7.2)

arrow((0.6, ybus), pc["t"])                                     # poses into the initial point cloud (once)
label(0.86, 1.62, "initial", size=6.5, style="italic")
arrow((cam["t"][0], ybus), cam["t"])                            # poses into the camera poses of the training steps
arrow((cam["b"][0] - 0.16, cam["b"][1]), (proj["t"][0] - 0.16, proj["t"][1]))
arrow((proj["t"][0] + 0.2, proj["t"][1]), (cam["b"][0] + 0.2, cam["b"][1]), color=GRAD, ls=DASH)   # Method A: pose gradient
label(cam["r"][0] + 0.3, 1.49, "Method A", size=6.5, style="italic", color=GRAD)
arrow(pc["r"], init["l"])
arrow(init["r"], gs["l"])
arrow((gs["t"][0] + 0.05, gs["t"][1]), (proj["l"][0], proj["l"][1] + 0.08), rad=-0.35)
arrow(proj["r"], (ras["t"][0] - 0.2, ras["t"][1]), rad=-0.3)
arrow(ras["r"], gain["l"])
arrow(gain["r"], img["l"])
arrow(adc["l"], (gs["b"][0] + 0.15, gs["b"][1]), rad=-0.3)
arrow(heldout["t"], gain["b"])
label(6.83, 0.57, "evaluation", size=6.5, style="italic")
label(img["t"][0] - 0.06, img["t"][1] + 0.19, "loss with the\ntraining image", size=6.3, style="italic")
# gradient flow
arrow((img["l"][0], img["l"][1] - 0.1), (gain["r"][0], gain["r"][1] - 0.1), color=GRAD)
arrow((gain["l"][0], gain["l"][1] - 0.1), (ras["r"][0], ras["r"][1] - 0.1), color=GRAD)
arrow((ras["t"][0] - 0.36, ras["t"][1]), (proj["r"][0], proj["r"][1] - 0.08), color=GRAD, rad=0.3)
arrow((proj["l"][0], proj["l"][1] - 0.1), (gs["r"][0], gs["r"][1] + 0.12), color=GRAD, rad=0.2)
arrow((ras["b"][0] - 0.2, ras["b"][1]), adc["r"], color=GRAD, rad=-0.3)

# ------------------------------------------------------------------ legend (two rows, bottom left)
lx = 0.15
for y, items in ((0.29, (("arrow", OP, "-", "operation flow"), ("arrow", GRAD, "-", "gradient flow"))),
                 (0.08, (("line", OP, DASH, "Method A only"), ("box", DATA, None, "data"),
                         ("box", GREY, None, "standard 3DGS"), ("box", OURS, None, "added in WP4")))):
    x = lx
    for kind, col, ls, txt in items:
        if kind == "arrow":
            arrow((x, y), (x + 0.32, y), color=col, ls=ls)
            x += 0.38
        elif kind == "line":
            line([x, x + 0.32], [y, y], color=col, ls=ls)
            x += 0.38
        else:
            ax.add_patch(Rectangle((x, y - 0.08), 0.2, 0.16, facecolor=col, edgecolor=EDGE, linewidth=0.6))
            x += 0.27
        ax.text(x, y, txt, ha="left", va="center", fontsize=7)
        x += 0.056 * len(txt) + 0.22

for ext, no_date in (("pdf", {"CreationDate": None}), ("svg", {"Date": None}), ("png", None)):      # the same drawing gives the same file
    fig.savefig(OUT / ("wp4_pipeline.%s" % ext), dpi=220 if ext == "png" else None, metadata=no_date)
print("written", [str(OUT / ("wp4_pipeline.%s" % e)) for e in ("pdf", "svg", "png")])
