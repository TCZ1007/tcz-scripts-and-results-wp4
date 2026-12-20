"""Experiment 3e (SIMULATED loops): the textbook formulation for a locally consistent input - the input used as odometry
(between-factors on consecutive inputs, 1 cm / 0.5 deg) + loop edges + one anchor, no absolute prior.
A = real Kabsch edges + between + loops;  B = between + loops only (no image-based odometry edges)."""
import json, math
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges
from exp3 import candidates, gap10_errors, make_loops, score, SID
from exp4 import between_edges

SIG_B = np.array([0.01] * 3 + [math.radians(0.5)] * 3)
res = {}
for sc in ("fr1", "fr3"):
    S = load_scene(sc); G = S["G"]
    ci, cj = candidates(sc, G)
    inputs = make_inputs(sc, G, 3)
    E = load_edges(sc, 3, "kabsch")
    Eerr = gap10_errors(E, G)
    for nm in ("Clean", "ScaleL4", "YawL4", "ScaleL5", "YawL5", "TransL5"):
        X = inputs[nm]
        B = between_edges(X, SIG_B)
        for n in (0, 10, 30, 100, "all"):
            for seed in ((0, 1, 2) if n not in (0, "all") else (0,)):
                rng = np.random.default_rng([20261220, SID[sc], seed, 0 if n == "all" else n, 0])
                loops = make_loops(G, ci, cj, Eerr, n, 0.0, rng)[0] if n != 0 else []
                row = {}
                for tag, edges in (("A", E + B + loops), ("B", B + loops)):
                    Y, rec = F.solve(X, edges, priors=(), fixed=(0,), max_iters=100)
                    row[tag + " Y0=X0"] = score(Y, G, rec)
                    row[tag + " mean"] = score(F.align_se3(Y, X)[0], G, rec)
                    row[tag + " first20"] = score(F.align_se3(Y, X, frames=np.arange(20))[0], G, rec)
                res["%s|%s|%s|%d" % (sc, nm, n, seed)] = row
            print(sc, nm, n, {k: v[0] for k, v in row.items()}, flush=True)
    json.dump(res, open(HERE / "out_exp3e.json", "w"), indent=1)
