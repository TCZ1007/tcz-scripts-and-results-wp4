"""Three checks of agree_px.py.  1: joint optimisation without the depth loss and without matches.  2: the reference trajectory read dt earlier (time offset between motion
capture and images).  3: does the disagreement at revisits predict the PSNR after every validation view has been fitted to the map?"""
import numpy as np, json, os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import agree_px as Q
s = sys.argv[1]; K, M = Q.matches(s); ref, names = Q.load(s, f"{s}_clean_k4_frozen"); med = lambda P, k="revisits": float(np.median(Q.err(K, M[k], P)[1]))
print("==", s, "1. Clean, revisits px:", {q: [round(med(E[0]), 2) for k in (4, 5, 6) for E in [Q.load(s, f"{s}_clean_k{k}_{q}")] if E] for q in ("frozen", "nf", "nf_e", "nf_depth", "nf_depth_e", "nfL_depth_e", "nfS_depth_e", "ext")}, flush=True)
# 2
def mat(q):
    q = q / np.linalg.norm(q, axis=1, keepdims=True); x, y, z, w = q.T
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)
n = {"fr1": "rgbd_dataset_freiburg1_desk", "fr3": "rgbd_dataset_freiburg3_long_office_household"}[s]; H = os.path.expanduser("~")
d = next(p for p in (f"{H}/ext/raw/{n}", f"{H}/Towards_Robuster_3DGS/data/raw/tum/{n}") if os.path.exists(p + "/groundtruth.txt"))
g = np.loadtxt(d + "/groundtruth.txt"); g = g[np.argsort(g[:, 0], kind="stable")]
def at(t):
    k = np.clip(np.searchsorted(g[:, 0], t), 1, len(g) - 1); a, b = g[k - 1], g[k]; w = np.clip((t - a[:, 0]) / np.maximum(b[:, 0] - a[:, 0], 1e-9), 0, 1)[:, None]; qb = np.where((a[:, 4:8] * b[:, 4:8]).sum(1, keepdims=True) < 0, -b[:, 4:8], b[:, 4:8])
    return np.concatenate([mat((1 - w) * a[:, 4:8] + w * qb), ((1 - w) * a[:, 1:4] + w * b[:, 1:4])[:, :, None]], 2)
sel = json.load(open(next(p for p in (f"{H}/wp4v4p/odometry/{ {'fr1':'desk','fr3':'office'}[s]}/selection.json", f"{H}/wp4v4p/thr_heldout/ctl/{s}/selection.json", f"{H}/wp4v4p/thr_heldout/ctl/{s}/pkg/selection.json") if os.path.exists(p)))) if any(os.path.exists(p) for p in (f"{H}/wp4v4p/odometry/{ {'fr1':'desk','fr3':'office'}[s]}/selection.json", f"{H}/wp4v4p/thr_heldout/ctl/{s}/selection.json", f"{H}/wp4v4p/thr_heldout/ctl/{s}/pkg/selection.json")) else None
if sel:
    T = {os.path.basename(f["rgb"]): f["t"] for f in sel["frames"]}; t = np.array([T.get(x, np.nan) for x in names])
else:
    import re
    t = np.array([float(re.findall(r"\d+\.\d+", x)[0]) if re.findall(r"\d{9,}\.\d+", x) else np.nan for x in names])
print("   2. names", names[:2], "times known", int(np.isfinite(t).sum()), "of", len(t), flush=True)
if np.isfinite(t).all():
    dist = np.linalg.norm(at(t)[:, :, 3] - ref[:, :, 3], axis=1); print("      interpolated reference against the stored one: median %.4f m" % np.median(dist))
    print("      dt (ms): revisits px, neighbours 1 apart px", {x: (round(med(at(t + x / 1000)), 2), round(float(np.median(Q.err(K, M["neighbours"], at(t + x / 1000))[1])), 2)) for x in (-40, -30, -20, -14, -8, 0, 8, 16)}, flush=True)
