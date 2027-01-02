"""Post hoc, explanation only: from when to when ORB-SLAM3 had no pose on the desk, against the turning speed of the reference."""
import numpy as np, glob, re
from pathlib import Path
import importlib.util, io, contextlib
H = Path.home(); d = H / "ext/raw/rgbd_dataset_freiburg1_desk"
rgb = np.array([float(l.split()[0]) for l in open(d / "rgb.txt") if l[0] != "#"])
G = np.array([[float(x) for x in l.split()] for l in open(d / "groundtruth.txt") if l[0] != "#" and l.strip()])
def R(q):
    x, y, z, w = q / np.linalg.norm(q); return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
def near(t): return G[np.argmin(abs(G[:, 0] - t))]
t = rgb[(rgb >= G[0, 0]) & (rgb <= G[-1, 0])]; Rs = [R(near(x)[4:8]) for x in t]
w = np.array([np.degrees(np.arccos(np.clip((np.trace(Rs[i].T @ Rs[i+1]) - 1) / 2, -1, 1))) / (t[i+1] - t[i]) for i in range(len(t) - 1)]); tm = t[:-1] - rgb[0]
w3 = np.convolve(w, np.ones(3) / 3, "same")
cands = [p for p in H.glob("wp4v4p/outputs/**/*.txt") if re.search(r"(?i)(traj|euroc|f_|keyframe)", p.name) and "orb" in str(p).lower()]
print(len(cands), "trajectory files"); 
for p in sorted(cands)[:40]: print("  ", str(p).replace(str(H), "~"))
for p in sorted(cands):
    try: a = np.loadtxt(p, comments="#")
    except Exception as e: continue
    if a.ndim != 2 or a.shape[1] < 8 or len(a) < 100: continue
    s = a[:, 0] * (1e-9 if a[0, 0] > 1e12 else 1); s = np.unique(s)
    if abs(s[0] - rgb[0]) > 60: continue
    g = np.diff(s); k = np.argmax(g); x0, x1 = s[k] - rgb[0], s[k+1] - rgb[0]
    m = (tm >= x0 - .5) & (tm <= x0 + .8)
    print("%-95s poses %d  largest gap %.2f s, from %.2f to %.2f s after the first video frame" % (str(p).replace(str(H), "~"), len(s), g[k], x0, x1))
    if g[k] > 1: print("      turning speed (mean of 3 frame steps, deg/s) every frame from %.1f s: %s" % (x0 - .5, " ".join("%d" % v for v in w3[m])))
i = np.argsort(-w3)[:3]; print("fastest turns of the recording:", [(round(float(tm[j]), 2), round(float(w3[j]))) for j in i])
