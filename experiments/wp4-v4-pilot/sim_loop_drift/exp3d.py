"""Experiment 3d (SIMULATED loops, sensitivity): loop noise bootstrapped from the real gap-3 edge errors (optimistic) and
from the gap-10 errors scaled x2 (pessimistic), Kabsch odometry edges, no outliers, n = 30 / 100 / all."""
import json
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges
from exp3 import candidates, make_loops, solve_all, SID

res = {}
for sc in ("fr1", "fr3"):
    S = load_scene(sc); G = S["G"]
    ci, cj = candidates(sc, G)
    inputs = make_inputs(sc, G, 3)
    E = load_edges(sc, 3, "kabsch")
    def errs(gap, scale=1.0):
        Es = [(i, j, Z) for i, j, Z in E if j - i == gap]
        ii = np.array([e[0] for e in Es]); jj = np.array([e[1] for e in Es]); Z = np.array([e[2] for e in Es])
        Ee = F.inv(Z) @ (F.inv(G[jj]) @ G[ii])
        return F.se3_exp(scale * F.se3_log(Ee))
    for tag, Eerr in (("gap3", errs(3)), ("gap10x2", errs(10, 2.0))):
        info = {"rms_trans_cm": float(np.sqrt((Eerr[:, :3, 3] ** 2).sum(1).mean()) * 100), "rms_rot_deg": float(np.sqrt((F.rot_angle_deg(Eerr[:, :3, :3]) ** 2).mean()))}
        res["%s|%s|info" % (sc, tag)] = info
        for nm in ("Clean", "TransL5", "ScaleL5"):
            for n in (30, 100, "all"):
                for seed in ((0, 1, 2) if n != "all" else (0,)):
                    rng = np.random.default_rng([20261220, SID[sc], seed, 0 if n == "all" else n, 0])
                    loops, is_out = make_loops(G, ci, cj, Eerr, n, 0.0, rng)
                    res["%s|%s|%s|%s|%d" % (sc, tag, nm, n, seed)] = solve_all(inputs[nm], E, loops, G, is_out, False)
                print(sc, tag, nm, n, info, flush=True)
        json.dump(res, open(HERE / "out_exp3d.json", "w"), indent=1)
