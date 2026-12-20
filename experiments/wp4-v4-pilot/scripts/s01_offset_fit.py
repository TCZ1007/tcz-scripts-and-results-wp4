#!/usr/bin/env python3
"""Is the pose error against the reference a constant camera-frame offset and/or a time offset?  (DIAGNOSTIC, reads G.)

For a pose set P and the reference G, E_i = G_i^-1 P_i with rotation vector w_i and translation t_i (camera frame).
If P_i is the true pose at time ts_i + dt, then w_i ~ dt * omega_i and t_i ~ dt * v_i, with omega_i, v_i the angular and
linear velocity of the reference in its own camera frame (central difference over the neighbouring training frames).
Fits  w_i = c_w + dt_w * omega_i  and  t_i = c_t + dt_t * v_i  by least squares and reports what each part explains.

    python s01_offset_fit.py --root data/tool --diag outputs
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np


def so3_log(R):
    v = 0.5 * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    s = float(np.linalg.norm(v))
    th = math.atan2(s, (np.trace(R) - 1.0) / 2.0)
    return v if s < 1e-12 else v * (th / s)


def inv(M):
    out = np.eye(4)
    out[:3, :3] = M[:3, :3].T
    out[:3, 3] = -M[:3, :3].T @ M[:3, 3]
    return out


def fit(y, x):
    """y_i = c + d * x_i (3-vectors, shared scalar d).  Returns c, d, se(d), fractions of sum|y|^2 explained."""
    n = len(y)
    xm, ym = x.mean(0), y.mean(0)
    sxx = float(((x - xm) ** 2).sum())
    d = float(((x - xm) * (y - ym)).sum() / sxx)
    c = ym - d * xm
    res = y - c - d * x
    tot = float((y ** 2).sum())
    se = math.sqrt(float((res ** 2).sum()) / (3 * n - 4) / sxx)
    only_c = 1.0 - float(((y - ym) ** 2).sum()) / tot
    return c, d, se, only_c, 1.0 - float((res ** 2).sum()) / tot, float(np.sqrt((res ** 2).sum(1).mean()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--diag", required=True, type=Path, help="folder with Y_<variant>_<cell>_k<k>.npz from s00_diag.py")
    a = ap.parse_args()
    out = {}
    print("%-22s | rot RMS deg | const (deg, cam x y z)     | dt_w ms (se) | expl. const / +dt | left deg || trans RMS cm | const cm (x y z)      | dt_t ms (se) | expl. const / +dt | left cm"
          % "poses")
    for scene in ("fr1", "fr3"):
        pkg = a.root / "data/pkg" / scene / ("%s_clean" % scene)
        nx = np.load(str(pkg / "train/X.npz"), allow_pickle=False)
        ts = np.asarray(nx["timestamps"], dtype=np.float64)
        G = np.asarray(np.load(str(pkg / "score/heldout.npz"), allow_pickle=False)["G_train"], dtype=np.float64)
        n = len(G)
        om, v = np.zeros((n, 3)), np.zeros((n, 3))
        for i in range(n):
            lo, hi = max(i - 1, 0), min(i + 1, n - 1)
            D = inv(G[lo]) @ G[hi]
            Rl = G[i][:3, :3].T @ G[lo][:3, :3]                      # express the motion in frame i
            om[i] = Rl @ so3_log(D[:3, :3]) / (ts[hi] - ts[lo])
            v[i] = Rl @ D[:3, 3] / (ts[hi] - ts[lo])
        print("%s: %d frames, median frame spacing %.3f s, reference speed median %.1f deg/s, %.2f m/s" % (
            scene, n, float(np.median(np.diff(ts))), float(np.degrees(np.median(np.linalg.norm(om, axis=1)))),
            float(np.median(np.linalg.norm(v, axis=1)))))
        for k in (3, 4, 5):
            sets = {"Robust": a.root / "outputs" / scene / "traj" / ("%s_clean_k%d_robust" % (scene, k)) / "Y.npz",
                    "reproj": a.diag / ("Y_reproj_%s_clean_k%d.npz" % (scene, k)),
                    "reproj_all": a.diag / ("Y_reproj_all_%s_clean_k%d.npz" % (scene, k)),
                    "NF": a.root / "outputs" / scene / "runs" / ("%s_clean_k%d_nf" % (scene, k)) / "delivery/cameras_final.npz"}
            for name, p in sets.items():
                if not p.exists():
                    continue
                z = np.load(str(p), allow_pickle=False)
                P = np.asarray(z["Y"] if "Y" in z.files else z["c2w_metric_cv"], dtype=np.float64)
                E = [inv(g) @ q for g, q in zip(G, P)]
                w = np.array([so3_log(e[:3, :3]) for e in E])
                t = np.array([e[:3, 3] for e in E])
                cw, dw, sew, ec_w, ea_w, left_w = fit(w, om)
                ct, dt, set_, ec_t, ea_t, left_t = fit(t, v)
                tag = "%s k%d %s" % (scene, k, name)
                out[tag] = {"rot_rms_deg": float(np.degrees(np.sqrt((w ** 2).sum(1).mean()))), "const_rot_deg": np.degrees(cw).tolist(),
                            "dt_rot_ms": dw * 1e3, "dt_rot_se_ms": sew * 1e3, "explained_const_rot": ec_w, "explained_const_dt_rot": ea_w,
                            "rot_left_rms_deg": float(np.degrees(left_w)), "trans_rms_cm": float(np.sqrt((t ** 2).sum(1).mean()) * 100),
                            "const_trans_cm": (ct * 100).tolist(), "dt_trans_ms": dt * 1e3, "dt_trans_se_ms": set_ * 1e3,
                            "explained_const_trans": ec_t, "explained_const_dt_trans": ea_t, "trans_left_rms_cm": left_t * 100}
                o = out[tag]
                print("%-22s | %5.2f       | %+.2f %+.2f %+.2f          | %+6.1f (%.1f) | %3.0f %% / %3.0f %%      | %.2f     || %5.2f        | %+.2f %+.2f %+.2f     | %+6.1f (%.1f) | %3.0f %% / %3.0f %%      | %.2f" % (
                    tag, o["rot_rms_deg"], *o["const_rot_deg"], o["dt_rot_ms"], o["dt_rot_se_ms"], 100 * ec_w, 100 * ea_w, o["rot_left_rms_deg"],
                    o["trans_rms_cm"], *o["const_trans_cm"], o["dt_trans_ms"], o["dt_trans_se_ms"], 100 * ec_t, 100 * ea_t, o["trans_left_rms_cm"]))
    json.dump(out, open(a.diag / "offset_fit.json", "w"), indent=1)


if __name__ == "__main__":
    main()
