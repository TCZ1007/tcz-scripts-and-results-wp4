"""1) fast solver == bundle pose_graph.solve == stored Y.npz on Clean (and one noisy cell); 2) generated drift inputs vs round-3 input errors."""
import time, json
import numpy as np
from common import *
import fastpg as F
from robust3dgs.v3 import pose_graph as PG, proto as PR, exp1_math as M

res = {}
for sc in ("fr1", "fr3"):
    S = load_scene(sc)
    G = S["G"]
    for cell, traj in ((f"{sc}_clean", f"{sc}_clean_k3_robust"), (TRANS_CELL[sc] + "_k3", TRANS_CELL[sc] + "_k3_robust")):
        X = load_cell_X(sc, cell)
        E = stored_edges(sc, traj)
        Ys = stored_Y(sc, traj)
        t0 = time.time()
        Yf, rec = F.solve(X, E, priors=[(i, X[i], F.PRIOR_SIGMA) for i in range(len(X))])
        tf = time.time() - t0
        d = PR.pose_diff(Yf, Ys)
        row = {"fast_vs_stored": d, "fast_s": round(tf, 2), "end": rec["end_state"], "it": rec["iterations"],
               "fast_metrics": F.metrics(Yf, G), "stored_metrics": F.metrics(Ys, G), "n_edges": len(E)}
        if cell.endswith("clean"):
            t0 = time.time()
            Yb, rb = PG.solve(X, E)
            row.update(bundle_s=round(time.time() - t0, 1), bundle_vs_stored=PR.pose_diff(Yb, Ys), bundle_end=rb["end_state"], bundle_it=rb["iterations"])
        res[cell] = row
        print(cell, json.dumps(row), flush=True)
    # drift inputs
    inp = make_inputs(sc, G)
    for nm, Xd in inp.items():
        c, r = F.metrics(Xd, G)
        print("  input %-18s centre RMSE %.3f cm, rot RMS %.3f deg, first-frame err %.2e" % (nm, c, r, np.abs(Xd[0] - G[0]).max()))
        res["input_%s_%s" % (sc, nm)] = [c, r]
json.dump(res, open(HERE / "out_check_solver.json", "w"), indent=1)
