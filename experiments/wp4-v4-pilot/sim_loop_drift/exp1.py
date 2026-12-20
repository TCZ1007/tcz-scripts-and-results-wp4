"""Experiment 1 (REAL edges, no loops): prior sweep and gauge anchors for every input type."""
import sys, json, time
import numpy as np
from common import *
import fastpg as F
from robust3dgs.v3 import pose_graph as PG

PRIOR_SCALES = (0.25, 1.0, 4.0, 16.0)
K_ANCHOR = 20


def load_edges(sc, k, kind):
    z = np.load(HERE / f"edges_{sc}_k{k}.npz")
    return [(int(i), int(j), Z) for (i, j), Z in zip(z[kind + "_pairs"], z[kind + "_Z"])]


def run_setting(X, E, G, setting, Y_free_cache=None):
    """setting: ('prior', scale) | ('first',) | ('mean',) | ('firstK',) -> Y"""
    n = len(X)
    if setting[0] == "prior":
        Y, rec = F.solve(X, E, priors=[(i, X[i], F.PRIOR_SIGMA * setting[1]) for i in range(n)])
        return Y, rec
    if Y_free_cache.get("Y") is None:
        Y, rec = F.solve(X, E, priors=(), fixed=(0,), max_iters=100)
        Y_free_cache["Y"], Y_free_cache["rec"] = Y, rec
    Y, rec = Y_free_cache["Y"], Y_free_cache["rec"]
    if setting[0] == "first":
        return Y, rec
    if setting[0] == "mean":
        return F.align_se3(Y, X)[0], rec
    if setting[0] == "firstK":
        return F.align_se3(Y, X, frames=np.arange(K_ANCHOR))[0], rec
    raise ValueError(setting)


SETTINGS = [("prior", s) for s in PRIOR_SCALES] + [("first",), ("mean",), ("firstK",)]
SNAME = ["prior x%g" % s for s in PRIOR_SCALES] + ["no prior, Y0=X0", "no prior, mean anchor", "no prior, first-%d anchor" % K_ANCHOR]

if __name__ == "__main__":
    ks = [int(x) for x in sys.argv[1:]] or [3]
    res = {}
    for k in ks:
        for sc in ("fr1", "fr3"):
            S = load_scene(sc)
            G = S["G"]
            inputs = make_inputs(sc, G, k)
            comp = PG.components(len(G), [(i, j) for i, j, _ in load_edges(sc, k, "kabsch")])
            print(sc, "k", k, "components", comp["n_components"], "isolated", comp["isolated_frames"], flush=True)
            for kind in ("kabsch", "reproj"):
                E = load_edges(sc, k, kind)
                Yclean = {}
                for nm, X in inputs.items():
                    cache = {}
                    cin, rin = F.metrics(X, G)
                    row = {"input": [cin, rin]}
                    for st, sn in zip(SETTINGS, SNAME):
                        Y, rec = run_setting(X, E, G, st, cache)
                        c, r = F.metrics(Y, G)
                        row[sn] = [c, r, rec["end_state"], rec["iterations"]]
                        if nm == "Clean":
                            Yclean[sn] = Y
                        else:                       # fraction of the input perturbation (centres) that passes to the output
                            dX = (X[:, :3, 3] - G[:, :3, 3]).ravel()
                            dY = (Y[:, :3, 3] - Yclean[sn][:, :3, 3]).ravel()
                            row[sn].append(float(dX @ dY / (dX @ dX)))
                    res["%s|k%d|%s|%s" % (sc, k, kind, nm)] = row
                    print("%s k%d %-7s %-17s in %5.2f/%4.2f | " % (sc, k, kind, nm, cin, rin) +
                          " | ".join("%5.2f/%4.2f%s" % (row[sn][0], row[sn][1], "" if row[sn][2] == "converged" else "*") for sn in SNAME), flush=True)
    json.dump({"settings": SNAME, "rows": res}, open(HERE / ("out_exp1_k%s.json" % "".join(map(str, ks))), "w"), indent=1)
