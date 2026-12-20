"""Experiment 3c (SIMULATED loops): fill the curve between 100 loops and all candidates (n = 300, 1000), no outliers."""
import json, sys
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges
from exp3 import candidates, gap10_errors, make_loops, solve_all, SID

res = {}
for sc in ("fr1", "fr3"):
    S = load_scene(sc); G = S["G"]
    ci, cj = candidates(sc, G)
    inputs = make_inputs(sc, G, 3)
    for kind in ("kabsch", "reproj"):
        E = load_edges(sc, 3, kind)
        Eerr = gap10_errors(E, G)
        for nm in ("Clean", "TransL5", "ScaleL5"):
            for n in (300, 1000):
                if n >= len(ci):
                    continue
                for seed in (0, 1, 2):
                    rng = np.random.default_rng([20261220, SID[sc], seed, n, 0])
                    loops, is_out = make_loops(G, ci, cj, Eerr, n, 0.0, rng)
                    res["%s|%s|%s|%d|%d" % (sc, kind, nm, n, seed)] = solve_all(inputs[nm], E, loops, G, is_out, False)
                print(sc, kind, nm, n, flush=True)
        json.dump(res, open(HERE / "out_exp3c.json", "w"), indent=1)
