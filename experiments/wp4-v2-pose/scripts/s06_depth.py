#!/usr/bin/env python
"""s06 common-region depth (plan §5 R7): for every confirmation cell (scene, k, condition) the depth MAE / RMSE of each
pair (HE vs H, HE vs fixed, H vs fixed) on the per-view intersection of their supports, from the stored
eval_v2/val_depth_P00.npz (global-registration cameras), with the bundle's own robust3dgs.v2.geometry.common_support_depth.
CPU only.  Usage on tool (env nerfstudio_wp2, PYTHONPATH = REPO):  python s06_depth.py -> outputs/checks/s06_common_depth.json"""
import json, os, sys

import numpy as np

OUT = "/home/ryan/ws/vamr/wp4v2/outputs"
sys.path.insert(0, os.environ["REPO"])
from robust3dgs.v2.confirm import CONDS, SEEDS  # noqa: E402
from robust3dgs.v2.geometry import common_support_depth  # noqa: E402

CAND = json.load(open(os.path.join(OUT, "candidate.json")))["result"]["candidate"]
PAIRS = ((CAND, "H"), (CAND, "fixed"), ("H", "fixed"))
res = {"candidate": CAND, "source": "eval_v2/val_depth_P00.npz (abs_err_m, support)", "cells": {}}
for sc, conds in CONDS.items():
    for k in SEEDS:
        for c, base in conds.items():
            d = {}
            for a, b in PAIRS:
                ra, rb = ["%s/runs/%s_k%d_%s" % (sc, base, k, m) for m in (a, b)]
                A, B = [np.load(os.path.join(OUT, r, "eval_v2", "val_depth_P00.npz")) for r in (ra, rb)]
                d["%s_vs_%s" % (a, b)] = dict(common_support_depth(A["abs_err_m"], A["support"], B["abs_err_m"], B["support"]),
                                              a=ra, b=rb)
            res["cells"]["%s_k%d_%s" % (sc, k, c)] = d
            x = d["%s_vs_fixed" % CAND]
            print("%s k%d %-9s %s vs fixed: MAE %.4f / %.4f m (%d views)" % (sc, k, c, CAND, x["mae_a"], x["mae_b"], x["n_views"]))
json.dump(res, open(os.path.join(OUT, "checks", "s06_common_depth.json"), "w"), indent=1)
print("cells: %d" % len(res["cells"]))
