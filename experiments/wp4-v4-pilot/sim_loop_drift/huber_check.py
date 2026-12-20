"""REAL data: how often is the Huber kernel active (normalised residual > 1) at the prior-x1 solution?  + chain model for N = 186."""
import json, math
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges
from derive import laplacian
out = {}
for sc in ("fr1", "fr3"):
    S = load_scene(sc); G = S["G"]; n = len(G)
    inputs = make_inputs(sc, G, 3)
    E = load_edges(sc, 3, "kabsch")
    for nm in ("Clean", "TransL5", "ScaleL4", "YawL4", "ScaleL5", "YawL5"):
        X = inputs[nm]
        pri = [(i, X[i], F.PRIOR_SIGMA) for i in range(n)]
        P = F.Problem(n, E, pri)
        Y, rec = F.solve(X, E, priors=pri)
        ee, ep = P.residuals(Y)
        re, rp = np.linalg.norm(ee, axis=1), np.linalg.norm(ep, axis=1)
        gap = P.ej - P.ei
        out[f"{sc}|{nm}"] = {"edges_r_gt1": float((re > 1).mean()), "gap10_edges_r_gt1": float((re[gap == 10] > 1).mean()),
                             "priors_r_gt1": float((rp > 1).mean()), "prior_r_median": float(np.median(rp)), "edge_r_median": float(np.median(re)),
                             "cost_edges": float(P._rho_w(re)[0].sum()), "cost_priors": float(P._rho_w(rp)[0].sum())}
        print(sc, nm, out[f"{sc}|{nm}"])
for N in (215, 186):
    L = laplacian(N)
    for rho in (16.0, 100 / 9):
        H = np.linalg.inv(np.eye(N) + rho * L)
        lam = np.linalg.eigvalsh(L)
        h = 1 / (1 + rho * np.clip(lam, 0, None))
        print("N", N, "rho %.1f" % rho, "h_k[0..5]", h[:6].round(3), "white RMS kept %.4f" % math.sqrt(np.trace(H @ H) / N))
        out["chain_N%d_rho%.1f" % (N, rho)] = {"h": h[:8].tolist(), "white_rms_kept": math.sqrt(np.trace(H @ H) / N)}
json.dump(out, open(HERE / "out_huber_check.json", "w"), indent=1)
