"""Experiment 4 (REAL edges, no new edges): (i) input used relatively (between-factors on consecutive inputs + anchor),
(ii) low-dimensional drift model (scale, yaw rate) of X against the edge-only solution, (iii) jitter-vs-drift statistics and
an automatic choice.  usage: exp4.py [k]"""
import sys, json, math
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges
import v2_pert as VP, v2_common as V

BETWEEN = {"20cm/10deg": F.PRIOR_SIGMA, "5cm/3deg": F.EDGE_SIGMA, "1cm/0.5deg": np.array([0.01] * 3 + [math.radians(0.5)] * 3)}


def between_edges(X, sigma):
    return [(i, i + 1, F.inv(X[i + 1]) @ X[i], sigma) for i in range(len(X) - 1)]


def med_edge_resid(P, E, gap=1):
    Es = [(i, j, Z) for i, j, Z in E if j - i == gap]
    ii = np.array([e[0] for e in Es]); jj = np.array([e[1] for e in Es]); Z = np.array([e[2] for e in Es])
    D = F.inv(Z) @ F.inv(P[jj]) @ P[ii]
    return float(np.median(np.linalg.norm(D[:, :3, 3], axis=1)) * 100), float(np.median(F.rot_angle_deg(D[:, :3, :3])))


def drift_model(X, Ye):
    """scale and yaw rate of X relative to the edge-only solution Ye (no reference used)."""
    u = VP.up_axis(X[:, :3, :3])
    s = VP.path_length(X[:, :3, 3])
    kap, psi = VP.recover_yaw(Ye[:, :3, :3], X[:, :3, :3], u, s)          # deg per metre, least squares through the origin
    Xy = VP.perturb_poses("drift_yaw", -kap, X)[0]                         # undo the yaw model (exact inverse of the generator)
    c, _, _ = V.umeyama(Ye[:, :3, 3], Xy[:, :3, 3], with_scale=True)        # src = edge-only, dst = input: scale of the input
    Xc = Xy.copy()
    Xc[:, :3, 3] = Xy[0, :3, 3] + (Xy[:, :3, 3] - Xy[0, :3, 3]) / c
    return Xc, 100.0 * (c - 1.0), kap


def stats_vs_edge_only(X, Ye):
    Ya = F.align_se3(Ye, X)[0]
    D = X[:, :3, 3] - Ya[:, :3, 3]
    D = D - D.mean(0)
    rms = float(np.sqrt((D ** 2).sum(1).mean()) * 100)
    ac1 = float((D[1:] * D[:-1]).sum() / (D * D).sum())
    return rms, ac1


if __name__ == "__main__":
    k = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    res = {}
    for sc in ("fr1", "fr3"):
        S = load_scene(sc); G = S["G"]
        inputs = make_inputs(sc, G, k)
        rot_cell = {"fr1": "fr1_pose_rot_7p34deg", "fr3": "fr3_pose_rot_4p44deg"}[sc]
        inputs["RotL5"] = load_cell_X(sc, "%s_k%d" % (rot_cell, k))
        inputs["Mixed"] = load_cell_X(sc, "%s_pose_rot_2deg__pose_trans_3cm_k%d" % (sc, k))
        for kind in ("kabsch", "reproj"):
            E = load_edges(sc, k, kind)
            for nm, X in inputs.items():
                n = len(X)
                row = {"input": list(F.metrics(X, G))}
                # edge-only solution (gauge: first frame) - used by (ii), (iii)
                Ye, rec_e = F.solve(X, E, priors=(), fixed=(0,), max_iters=100)
                # reference settings
                for s in (0.25, 1.0):
                    Y, rec = F.solve(X, E, priors=[(i, X[i], F.PRIOR_SIGMA * s) for i in range(n)])
                    row["prior x%g" % s] = list(F.metrics(Y, G)) + [rec["end_state"]]
                    if s == 1.0:
                        Y1 = Y
                row["none first20"] = list(F.metrics(F.align_se3(Ye, X, frames=np.arange(20))[0], G))
                # (i) between factors on consecutive inputs
                for bn, sig in BETWEEN.items():
                    Yb, recb = F.solve(X, E + between_edges(X, sig), priors=(), fixed=(0,), max_iters=100)
                    row["between %s Y0=X0" % bn] = list(F.metrics(Yb, G)) + [recb["end_state"]]
                    row["between %s mean" % bn] = list(F.metrics(F.align_se3(Yb, X)[0], G))
                    row["between %s first20" % bn] = list(F.metrics(F.align_se3(Yb, X, frames=np.arange(20))[0], G))
                # (ii) drift model
                Xc, eps, kap = drift_model(X, Ye)
                row["drift_model"] = {"scale_pct": eps, "yaw_deg_per_m": kap}
                row["Xcorr as output"] = list(F.metrics(Xc, G))
                Yc, recc = F.solve(Xc, E, priors=[(i, Xc[i], F.PRIOR_SIGMA) for i in range(n)])
                row["Xcorr + prior x1"] = list(F.metrics(Yc, G)) + [recc["end_state"]]
                # (iii) statistics (no reference): gap-1 edge residual of X vs of the edge-only solution / the prior-x1 solution
                rX, rY, r1 = med_edge_resid(X, E), med_edge_resid(Ye, E), med_edge_resid(Y1, E)
                rms, ac1 = stats_vs_edge_only(X, Ye)
                jitter = (rX[0] > 2.0 * rY[0]) or (rX[1] > 2.0 * rY[1])
                row["stats"] = {"gap1_resid_X_cm_deg": rX, "gap1_resid_edgeonly_cm_deg": rY, "gap1_resid_priorx1_cm_deg": r1,
                                "ratio_trans": rX[0] / rY[0], "ratio_rot": rX[1] / rY[1], "X_minus_edgeonly_rms_cm": rms, "lag1_autocorr": ac1,
                                "decision": "jitter" if jitter else "locally consistent"}
                row["auto"] = (row["prior x1"][:2] if jitter else row["input"]) + ["prior x1" if jitter else "keep X"]
                row["auto2"] = (row["prior x1"][:2] if jitter else row["prior x0.25"][:2]) + ["prior x1" if jitter else "prior x0.25"]
                res["%s|k%d|%s|%s" % (sc, k, kind, nm)] = row
                print(sc, kind, nm, json.dumps({a: (b if not isinstance(b, list) else [round(x, 2) if isinstance(x, float) else x for x in b]) for a, b in row.items() if a != "stats"}), flush=True)
                print("    stats", json.dumps(row["stats"]), flush=True)
    json.dump(res, open(HERE / ("out_exp4_k%d.json" % k), "w"), indent=1)
