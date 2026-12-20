#!/usr/bin/env python3
"""DIAGNOSTIC (reads the reference): do image+depth relative poses and the motion-capture reference disagree in scale,
and is the disagreement lateral (focal length) or along the optical axis (depth scale)?

For every edge (gap 1/3/10 and loops) compare its translation t_e (camera frame of frame j, from Z_{j<-i}) with the
reference relative translation t_g = (G_j^-1 G_i)[:3, 3]: per axis, the least-squares slope of t_e on t_g.
Also: drift-model fit (kappa, omega) on the Clean input with different edge sets, and Sim(3) vs SE(3) aligned errors.

    python s05_scale_check.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s04_backends as B  # noqa: E402

F = B.F


def sim3_rmse_cm(P, G, with_scale=True):
    a, b = P[:, :3, 3], G[:, :3, 3]
    ca, cb = a.mean(0), b.mean(0)
    A, Bc = a - ca, b - cb
    U, S, Vt = np.linalg.svd(A.T @ Bc)
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    s = (S * np.diag(D)).sum() / (A ** 2).sum() if with_scale else 1.0
    return float(np.sqrt(((s * A @ R.T + cb - b) ** 2).sum(1).mean()) * 100.0), float(s)


def slopes(E, G):
    ii = np.array([e[0] for e in E]); jj = np.array([e[1] for e in E]); Z = np.array([e[2] for e in E])
    te = Z[:, :3, 3]
    tg = (F.inv(G[jj]) @ G[ii])[:, :3, 3]
    out = {}
    for a, nm in enumerate("xyz"):
        x, y = tg[:, a], te[:, a]
        out[nm] = float((x * y).sum() / (x * x).sum())
    nrm_g, nrm_e = np.linalg.norm(tg, axis=1), np.linalg.norm(te, axis=1)
    out["norm_ratio_median"] = float(np.median(nrm_e[nrm_g > 0.05] / nrm_g[nrm_g > 0.05]))
    out["n"] = int(len(E))
    return out


def main():
    res = {}
    for scene in B.SCENES:
        G = np.asarray(np.load(str(B.ROOT / "data/pkg" / scene / ("%s_clean" % scene) / "score/heldout.npz"))["G_train"], dtype=np.float64)
        for k in (3,):
            E, L = B.load_edges(scene, k)
            r = {}
            for nm, es in (("kabsch gap", E["kabsch"]), ("reproj_all gap", E["reproj_all"]),
                           ("reproj_all gap10", [e for e in E["reproj_all"] if e[1] - e[0] == 10]), ("loops", L)):
                r["slopes " + nm] = slopes(es, G)
            for nm, es in (("kabsch+loops", E["kabsch"] + L), ("reproj_all+loops", E["reproj_all"] + L),
                           ("reproj_all only", E["reproj_all"]), ("kabsch only", E["kabsch"])):
                th, Xd = B.fit_drift_to_edges(G.copy(), es)
                r["driftfit on Clean, " + nm] = {"kappa_pct": float(th[0] * 100), "omega_deg": np.degrees(th[1:]).round(3).tolist(),
                                                 "centre_cm": F.metrics(Xd, G)[0], "se3_aligned_cm": sim3_rmse_cm(Xd, G, False)[0],
                                                 "sim3_aligned_cm": sim3_rmse_cm(Xd, G, True)[0]}
            Y1, _ = F.solve(G.copy(), E["reproj_all"], priors=B.priors_to(G))
            Ye, _ = F.solve(G.copy(), E["reproj_all"] + L, priors=(), fixed=(0,), max_iters=100)
            for nm, P in (("B1 on Clean", Y1), ("edges+loops, no prior, frame 0 fixed", Ye)):
                se3, _ = sim3_rmse_cm(P, G, False)
                s3, sc = sim3_rmse_cm(P, G, True)
                r[nm] = {"centre_cm": F.metrics(P, G)[0], "se3_aligned_cm": se3, "sim3_aligned_cm": s3, "sim3_scale": sc}
            res["%s k%d" % (scene, k)] = r
            print("==", scene, "k%d" % k)
            for a, b in r.items():
                print("  %-45s %s" % (a, json.dumps(b)))
    json.dump(res, open(B.OUT / "scale_check.json", "w"), indent=1)


if __name__ == "__main__":
    main()
