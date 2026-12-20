"""recompute the Kabsch and 'reproj' edges with the diagnostic's own functions (s00_diag.part_a) and cache them here."""
import sys, time, types, json
import numpy as np
from common import *
import s00_diag as D
from robust3dgs.v3 import proto as PR, ransac as RS, pose_graph as PG, exp1_math as M

for sc in ("fr1", "fr3"):
    S = load_scene(sc)
    z = np.load(ROOT / f"outputs/match_cache_v3/{CACHE[sc]}/matches.npz", allow_pickle=False)
    for k in (3, 4):
        t0 = time.time()
        a = types.SimpleNamespace(k=k, px=3.0)
        variants, rows, summ, zfeat = D.part_a(a, {"PR": PR, "RS": RS}, z, S["K"], S["G"], PR.SCENE_ID[sc])
        chk = D.check_stored_edges(variants, ROOT / f"outputs/{sc}/traj/{sc}_clean_k{k}_robust")
        out = {}
        for v in ("kabsch", "reproj"):
            keys = sorted(variants[v], key=lambda p: (p[1] - p[0], p[0]))
            out[v + "_pairs"] = np.array(keys, dtype=np.int64)
            out[v + "_Z"] = np.array([variants[v][p] for p in keys])
        np.savez(HERE / f"edges_{sc}_k{k}.npz", **out)
        print(sc, k, "reproduces stored:", chk["reproduces"], "n", len(variants["kabsch"]), "%.0f s" % (time.time() - t0),
              {v: {g: (round(summ[v][g]["rot_deg"]["median"], 3), round(summ[v][g]["trans_cm"]["median"], 2)) for g in ("1", "3", "10")} for v in ("kabsch", "reproj")}, flush=True)
