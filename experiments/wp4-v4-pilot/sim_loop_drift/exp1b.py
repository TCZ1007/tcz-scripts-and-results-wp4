"""REAL edges (kabsch, k3): how much of the input perturbation dX = X - G passes to the output, dY = Y(X) - Y(G):
projection gain <dY,dX>/<dX,dX> and RMS gain |dY|/|dX| (centres), per prior scale; compared with the scalar chain model.
Also: split of each input's centre error into the part a rigid alignment removes (gauge) and the rest (shape)."""
import json, math
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges
from exp3 import aligned_rmse
from derive import laplacian

res = {}
N = 215
Lc = laplacian(N)
for sc in ("fr1", "fr3"):
    S = load_scene(sc); G = S["G"]; n = len(G)
    inputs = make_inputs(sc, G, 3)
    E = load_edges(sc, 3, "kabsch")
    for nm, X in inputs.items():
        if nm != "Clean":
            res["%s|%s|input_split" % (sc, nm)] = {"unaligned_cm": F.metrics(X, G)[0], "se3_aligned_cm": aligned_rmse(X, G)}
    for s in (0.25, 1.0, 4.0, 16.0):
        pri = lambda X: [(i, X[i], F.PRIOR_SIGMA * s) for i in range(n)]
        Y0 = F.solve(G, E, priors=pri(G))[0]
        H = np.linalg.inv(np.eye(N) + 16.0 * s * s * Lc)
        ramp = np.arange(N, dtype=float)
        model = {"white_proj": float(np.trace(H) / N), "white_rms": float(math.sqrt(np.trace(H @ H) / N)),
                 "ramp_proj": float(ramp @ H @ ramp / (ramp @ ramp)), "ramp_rms": float(np.linalg.norm(H @ ramp) / np.linalg.norm(ramp))}
        row = {"model_chain_N215": model}
        for nm in ("TransL5", "ScaleL4", "YawL4", "ScaleL5", "YawL5"):
            X = inputs[nm]
            Y = F.solve(X, E, priors=pri(X))[0]
            dX = (X[:, :3, 3] - G[:, :3, 3]).ravel(); dY = (Y[:, :3, 3] - Y0[:, :3, 3]).ravel()
            row[nm] = {"proj": float(dX @ dY / (dX @ dX)), "rms": float(np.linalg.norm(dY) / np.linalg.norm(dX)),
                       "out_unaligned_cm": F.metrics(Y, G)[0], "out_se3_aligned_cm": aligned_rmse(Y, G)}
        row["Clean_out"] = {"out_unaligned_cm": F.metrics(Y0, G)[0], "out_se3_aligned_cm": aligned_rmse(Y0, G)}
        res["%s|prior x%g" % (sc, s)] = row
        print(sc, s, json.dumps(row), flush=True)
for k, v in res.items():
    if "input_split" in k:
        print(k, v)
json.dump(res, open(HERE / "out_exp1b.json", "w"), indent=1)
