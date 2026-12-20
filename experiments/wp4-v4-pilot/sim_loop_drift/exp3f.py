"""SIMULATED loops: can drift of a locally consistent input be DETECTED from loop-edge residuals of X (no reference, no solve)?
statistic: median translation (cm) / rotation (deg) residual of the loop edges evaluated at X, vs the same at the noise floor
(clean input = G; a method would compare with the residual at its own solution)."""
import json
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges
from exp3 import candidates, gap10_errors, make_loops, SID

res = {}
for sc in ("fr1", "fr3"):
    S = load_scene(sc); G = S["G"]
    ci, cj = candidates(sc, G)
    inputs = make_inputs(sc, G, 3)
    E = load_edges(sc, 3, "kabsch")
    Eerr = gap10_errors(E, G)
    for n in (10, 30, 100, "all"):
        for nm in ("Clean", "ScaleL4", "YawL4", "ScaleL5", "YawL5"):
            vals = []
            for seed in ((0, 1, 2, 3, 4, 5, 6, 7, 8, 9) if n != "all" else (0,)):
                rng = np.random.default_rng([20261220, SID[sc], seed, 0 if n == "all" else n, 0])
                loops, _ = make_loops(G, ci, cj, Eerr, n, 0.0, rng)
                ii = np.array([l[0] for l in loops]); jj = np.array([l[1] for l in loops]); Z = np.array([l[2] for l in loops])
                X = inputs[nm]
                D = F.inv(Z) @ F.inv(X[jj]) @ X[ii]
                vals.append([np.median(np.linalg.norm(D[:, :3, 3], axis=1)) * 100, np.median(F.rot_angle_deg(D[:, :3, :3]))])
            v = np.array(vals)
            res["%s|%s|%s" % (sc, n, nm)] = {"median_trans_cm": float(np.median(v[:, 0])), "min_max_trans_cm": [float(v[:, 0].min()), float(v[:, 0].max())],
                                            "median_rot_deg": float(np.median(v[:, 1])), "min_max_rot_deg": [float(v[:, 1].min()), float(v[:, 1].max())]}
            print(sc, n, nm, res["%s|%s|%s" % (sc, n, nm)], flush=True)
json.dump(res, open(HERE / "out_exp3f.json", "w"), indent=1)
