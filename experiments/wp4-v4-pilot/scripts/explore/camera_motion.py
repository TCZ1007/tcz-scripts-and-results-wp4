"""Post hoc, explanation only (reads the reference poses): how fast the camera moves in the two recordings, over the part that the
experiment uses, and in the 2.9 s in which ORB-SLAM3 lost the camera on the desk (k4 and k6, about 6.2 to 9.1 s after the start)."""
import numpy as np
from pathlib import Path
H = Path.home()
C = [H / "ext/raw", H / "Towards_Robuster_3DGS/data/raw/tum", Path("/raw")]
def find(n):
    for c in C:
        if (c / n / "groundtruth.txt").exists(): return c / n
def load(p): return np.array([[float(x) for x in l.split()] for l in open(p) if l[0] != "#" and l.strip()])
def quat2R(q):
    x, y, z, w = (q / np.linalg.norm(q, axis=1, keepdims=True)).T
    return np.stack([np.stack([1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], -1), np.stack([2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], -1), np.stack([2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)], -1)], 1)
ang = lambda R: np.degrees(np.arccos(np.clip((np.trace(R, axis1=1, axis2=2) - 1) / 2, -1, 1)))
for name, n, f in (("desk", "rgbd_dataset_freiburg1_desk", 547), ("office", "rgbd_dataset_freiburg3_long_office_household", 535)):
    d = find(n)
    if d is None: print(name, "not found"); continue
    G = load(d / "groundtruth.txt"); rgb = np.array([float(l.split()[0]) for l in open(d / "rgb.txt") if l[0] != "#"])
    t = rgb[(rgb >= G[0, 0]) & (rgb <= G[-1, 0])]
    i = np.clip(np.searchsorted(G[:, 0], t), 1, len(G) - 1); i -= (t - G[i - 1, 0] < G[i, 0] - t)
    P, R = G[i, 1:4], quat2R(G[i, 4:8]); k = 3                                        # speed over 3 frames, 0.1 s
    dt = t[k:] - t[:-k]; v = np.linalg.norm(P[k:] - P[:-k], axis=1) / dt; w = ang(np.einsum("nji,njk->nik", R[:-k], R[k:])) / dt; tm = (t[k:] + t[:-k]) / 2 - rgb[0]
    px = np.radians(w) * f / 30                                                        # shift of the image centre from one video frame to the next
    print("%s  %s  %d video frames, %.0f s, path %.1f m" % (name, d, len(rgb), rgb[-1] - rgb[0], np.linalg.norm(np.diff(P, axis=0), axis=1).sum()))
    print("   speed m/s   median %.2f  mean %.2f  95%% %.2f  max %.2f" % (np.median(v), v.mean(), np.quantile(v, .95), v.max()))
    print("   turning deg/s median %.0f  mean %.0f  95%% %.0f  max %.0f   share above 40 deg/s %.0f %%" % (np.median(w), w.mean(), np.quantile(w, .95), w.max(), 100 * (w > 40).mean()))
    print("   image shift by turning, px per video frame  median %.1f  95%% %.1f  max %.1f" % (np.median(px), np.quantile(px, .95), px.max()))
    if name == "desk":
        for a, b in ((5.2, 6.2), (6.2, 9.1), (6.2, 7.2)):
            s = (tm >= a) & (tm <= b); print("   %.1f to %.1f s  turning median %.0f max %.0f deg/s | speed median %.2f max %.2f m/s" % (a, b, np.median(w[s]), w[s].max(), np.median(v[s]), v[s].max()))
        r = lambda x: (x < np.quantile(w, .9)).mean(); print("   90%% quantile of turning %.0f deg/s; time of the five fastest turns (s):" % np.quantile(w, .9), np.round(tm[np.argsort(-w)[:5]], 1))
