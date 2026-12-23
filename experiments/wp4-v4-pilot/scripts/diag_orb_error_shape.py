#!/usr/bin/env python3
"""Diagnosis only (post hoc, reads the reference poses): shape of the error of the external ORB-SLAM3 trajectories on Clean, tracked
frames only.  Is it a drift (growing along the path), one fixed rotation of the whole map, or one fixed tilt of the camera?"""
import numpy as np; from pathlib import Path
O = Path.home() / "wp4v4p/outputs"; key = lambda n: "/".join(str(n).split("/")[-2:])
def load(s, r):
    z = np.load(O / s / "runs" / r / "delivery/cameras_final.npz", allow_pickle=False); n = [key(x) for x in z["names"]]; o = np.argsort(n); return z["c2w_metric_cv"].astype(float)[o], [n[i] for i in o]
ang = lambda R: np.degrees(np.arccos(np.clip((np.trace(R, axis1=-2, axis2=-1) - 1) / 2, -1, 1))); rms = lambda x: float(np.sqrt((np.asarray(x) ** 2).mean()))
def common(P, G, left):
    M = np.einsum("nij,nkj->ik", G[:, :3, :3], P[:, :3, :3]) if left else np.einsum("nji,njk->ik", P[:, :3, :3], G[:, :3, :3]); U, _, V = np.linalg.svd(M); return U @ np.diag([1, 1, np.linalg.det(U @ V)]) @ V
for s in ("fr1", "fr3"):
    G, names = load(s, s + "_clean_k4_frozen"); t = np.array([float(Path(n).stem) for n in names])
    for k in (4, 5, 6):
        P, _ = load(s, "%s_clean_k%d_ext" % (s, k)); tr = np.array(sorted({round(float(l.split()[0]), 4) for l in open(O / "ext" / s / ("ext_orbslam3_k%d" % k) / "result/CameraTrajectory.txt") if l.strip() and l[0] != "#"}))
        ok = np.array([abs(tr - x).min() < 2e-3 for x in t]); p, g = P[ok], G[ok]; e = ang(np.einsum("nji,njk->nik", g[:, :3, :3], p[:, :3, :3])); c = np.linalg.norm(p[:, :3, 3] - g[:, :3, 3], axis=1) * 100
        W = common(p, g, True); B = common(p, g, False); ew = ang(np.einsum("nji,jk,nkl->nil", g[:, :3, :3], W, p[:, :3, :3])); eb = ang(np.einsum("nji,njk,kl->nil", g[:, :3, :3], p[:, :3, :3], B))
        q = np.array_split(np.arange(len(e)), 4)
        print("%s k%d tracked: %.1f cm, %.2f deg | one fixed rotation of the map %.2f deg, left after it %.2f | one fixed camera tilt %.2f deg, left %.2f | deg by quarter of the path: %s | cm by quarter: %s" % (
            s, k, rms(c), rms(e), ang(W), rms(ew), ang(B), rms(eb), " ".join("%.1f" % rms(e[i]) for i in q), " ".join("%.1f" % rms(c[i]) for i in q)))
