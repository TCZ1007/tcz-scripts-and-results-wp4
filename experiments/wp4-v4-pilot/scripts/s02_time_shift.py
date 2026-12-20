#!/usr/bin/env python3
"""Per-pixel placement error after shifting a trajectory in time.  (DIAGNOSTIC, reads G.)

P'_i = P_i Exp(shift * xi_i), xi_i = (v_i, omega_i) the body-frame velocity of the reference at frame i (central difference
over the neighbouring training frames).  If the poses a method estimates from the images belong to a slightly different
time than the reference poses, one shift should lower the placement error of every image-based method.
Placement error of a pixel with depth: distance in pixels between where the reference pose and where the pose under test
put it, seen from the reference camera (as part E of s00_diag.py).

    python s02_time_shift.py --root data/tool --diag outputs --bundle ../wp4-v3-direct/code/wp4v3_bundle_20261216d
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

SHIFTS_MS = (-10, 0, 5, 10, 15, 20, 25, 30)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--diag", required=True, type=Path)
    ap.add_argument("--bundle", required=True, type=Path)
    ap.add_argument("--stride", type=int, default=8)
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(a.bundle / "Towards_Robuster_3DGS"))
    import s00_diag as D
    from robust3dgs.v3 import proto as PR

    out = {}
    for scene in ("fr1", "fr3"):
        pkg = a.root / "data/pkg" / scene
        nx = np.load(str(pkg / ("%s_clean" % scene) / "train/X.npz"), allow_pickle=False)
        ts, names = np.asarray(nx["timestamps"], dtype=np.float64), [str(x) for x in nx["names"]]
        G = np.asarray(np.load(str(pkg / ("%s_clean" % scene) / "score/heldout.npz"), allow_pickle=False)["G_train"], dtype=np.float64)
        n = len(G)
        tf = json.load(open(pkg / ("%s_clean" % scene) / "train/transforms.json"))
        K = np.array([[tf["fl_x"], 0, tf["cx"]], [0, tf["fl_y"], tf["cy"]], [0, 0, 1.0]])
        depths = D.load_depths(pkg / "frames_train", names)
        h, w = depths[0].shape
        vv, uu = np.mgrid[0:h:a.stride, 0:w:a.stride]
        uv = np.stack([uu.ravel(), vv.ravel()], 1).astype(np.float64)
        pts = []
        for d in depths:
            dm = d[::a.stride, ::a.stride].ravel().astype(np.float64) / 5000.0
            m = (dm >= 0.1) & (dm <= 5.0)
            pts.append((uv[m], D.backproject(uv[m], dm[m], K)))
        xi = np.zeros((n, 6))
        for i in range(n):
            lo, hi = max(i - 1, 0), min(i + 1, n - 1)
            Dl = D.inv(G[lo]) @ G[hi]
            Rl = G[i][:3, :3].T @ G[lo][:3, :3]
            xi[i, :3] = Rl @ Dl[:3, 3] / (ts[hi] - ts[lo])
            xi[i, 3:] = Rl @ PR.so3_log(Dl[:3, :3]) / (ts[hi] - ts[lo])
        print("== %s (reference speed median %.1f deg/s)" % (scene, float(np.degrees(np.median(np.linalg.norm(xi[:, 3:], axis=1))))))
        print("%-18s" % "poses" + "".join("%9s" % ("%+d ms" % s) for s in SHIFTS_MS) + "   (median px | share below 3 px)")
        for k in (3, 4, 5):
            sets = {"Robust": a.root / "outputs" / scene / "traj" / ("%s_clean_k%d_robust" % (scene, k)) / "Y.npz",
                    "reproj_all": a.diag / ("Y_reproj_all_%s_clean_k%d.npz" % (scene, k)),
                    "NF": a.root / "outputs" / scene / "runs" / ("%s_clean_k%d_nf" % (scene, k)) / "delivery/cameras_final.npz"}
            for name, p in sets.items():
                if not p.exists():
                    continue
                z = np.load(str(p), allow_pickle=False)
                P = np.asarray(z["Y"] if "Y" in z.files else z["c2w_metric_cv"], dtype=np.float64)
                med, frac = [], []
                for s in SHIFTS_MS:
                    dd = []
                    for i in range(n):
                        E = D.inv(G[i]) @ P[i] @ PR.se3_exp(s * 1e-3 * xi[i])
                        u, p3 = pts[i]
                        dd.append(np.linalg.norm(D.proj(K, p3 @ E[:3, :3].T + E[:3, 3]) - u, axis=1))
                    dd = np.concatenate(dd)
                    med.append(float(np.median(dd)))
                    frac.append(float((dd < 3.0).mean()))
                out["%s k%d %s" % (scene, k, name)] = {"shift_ms": list(SHIFTS_MS), "median_px": med, "fraction_below_3px": frac}
                print("%-18s" % ("k%d %s" % (k, name)) + "".join("%9.2f" % m for m in med))
                print("%-18s" % "" + "".join("%8.0f%%" % (100 * f) for f in frac))
    json.dump(out, open(a.diag / "time_shift.json", "w"), indent=1)


if __name__ == "__main__":
    main()
