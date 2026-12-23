#!/usr/bin/env python3
"""Diagnosis only (post hoc, reads the reference poses): how far does a scene point land from where the true relative pose puts it
in the training frame g frames later?  Final training poses of each run, sensor depth of the first frame, pixels on a 40 px grid;
total error and the parts caused by the rotation error and by the translation error alone.  Explains why Method A renders sharp
images from wrong poses: the two parts cancel.  Used in the report, never for a choice.
    python diag_relative_px.py > ../outputs/diagnostics/relative_px.txt        (WSL, any environment with numpy and OpenCV)"""
import json, numpy as np, cv2; from pathlib import Path; from concurrent.futures import ThreadPoolExecutor
W = Path.home() / "wp4v4p"; O = W / "outputs"; key = lambda n: "/".join(str(n).split("/")[-2:]); inv = np.linalg.inv
C = {"rot5": {"fr1": "pose_rot_7p34deg", "fr3": "pose_rot_4p44deg"}, "mix5": {"fr1": "pose_rot_7p34deg__pose_trans_7p46cm", "fr3": "pose_rot_4p44deg__pose_trans_12p6cm"}}
def load(s, r):
    z = np.load(O / s / "runs" / r / "delivery/cameras_final.npz", allow_pickle=False); n = [key(x) for x in z["names"]]; o = np.argsort(n); return z["c2w_metric_cv"].astype(float)[o], [n[i] for i in o]
D = {}
for s in ("fr1", "fr3"):
    t = json.load(open(W / "data/pkg" / s / (s + "_clean") / "train/transforms.json")); K = [t["fl_x"], t["fl_y"], t["cx"], t["cy"]]
    G, names = load(s, s + "_clean_k4_frozen"); base = W / "data/pkg" / s / (s + "_clean") / "train"
    dep = {key(f["file_path"]): (base / f["depth_file_path"]).resolve() for f in t["frames"]}
    u, v = np.meshgrid(np.arange(20, 640, 40), np.arange(20, 480, 40)); u, v = u.ravel(), v.ravel()
    with ThreadPoolExecutor(8) as ex: Z = np.array(list(ex.map(lambda n: cv2.imread(str(dep[n]), -1)[v, u] / 5000.0, names)))
    X = np.stack([(u - K[2]) / K[0] * Z, (v - K[3]) / K[1] * Z, Z], -1); D[s] = (G, X, Z, K)
def px(P, G, X, Z, K, g):
    A, B = inv(P[g:]) @ P[:-g], inv(G[g:]) @ G[:-g]; out, ro, to = [], [], []
    def pr(T, x): y = np.einsum("nij,nmj->nmi", T[:, :3, :3], x) + T[:, None, :3, 3]; return y[..., :2] / np.maximum(y[..., 2:], .05) * np.array(K[:2]), y[..., 2]
    x = X[:-g]; a, za = pr(A, x); b, zb = pr(B, x); R = B.copy(); R[:, :3, :3] = A[:, :3, :3]; Tt = B.copy(); Tt[:, :3, 3] = A[:, :3, 3]
    ok = (Z[:-g] > .3) & (za > .2) & (zb > .2) & (np.abs(b) < 400).all(-1)
    f = lambda q: float(np.median(np.linalg.norm(q - b, axis=-1)[ok])); return f(a), f(pr(R, x)[0]), f(pr(Tt, x)[0])
print("median displacement in px of a scene point in the frame g later (k4-k6 medians): total | from the rotation error alone | from the translation error alone")
for cid in C:
    for s in ("fr1", "fr3"):
        G, X, Z, K = D[s]
        for cfg in ("frozen", "nf", "ext", "e1s"):
            r = [np.median([px(load(s, "%s_%s_k%d_%s" % (s, C[cid][s], k, cfg))[0], G, X, Z, K, g) for k in (4, 5, 6)], axis=0) for g in (1, 10)]
            print("%-5s %-4s %-7s next frame %5.1f | %5.1f | %5.1f     10 frames later %5.1f | %5.1f | %5.1f" % (cid, s, cfg, *r[0], *r[1]))
