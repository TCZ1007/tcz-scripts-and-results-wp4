#!/usr/bin/env python
"""s07 common-region depth for the screening comparisons (plan §5 R7: "for every paired comparison (X vs H, X vs fixed,
X+E vs X, ...) MAE and RMSE on the common support (per-view intersection)").  s06 did the confirmation pairs
(outputs/checks/s06_common_depth.json); this does fr1 k0 screening:
  - X vs H      for X in L, S, D, HE, LE, SE, DE on the core five, and DOFrot / DOFtrans on Rotation L5 / Translation L5;
  - X vs fixed  for X in H, L, S, D, HE, LE, SE, DE (core five) and the 4 DOF runs; fixed = WP2's fr1 k0 `fixed` model,
                re-scored by the v2 scorer in s05 (outputs/e1/fr1/<cond>_k0_fixed/eval_v2);
  - X+E vs X    for X in H, L, S, D on the core five.
Input: each model's eval_v2/val_depth_P00.npz (abs_err_m, support; global-registration cameras), read only.  Metric: the
bundle's own robust3dgs.v2.geometry.common_support_depth (per-view intersection, view means, empty -> NaN).  CPU only.
Writes only logs/env/s07_common_depth.json (not outputs/).
Usage on tool (env nerfstudio_wp2, PYTHONPATH = REPO):  python s07_depth.py"""
import hashlib
import json
import os
import sys

import numpy as np

W = "/home/ryan/ws/vamr/wp4v2"
OUT = W + "/outputs"
DST = W + "/logs/env/s07_common_depth.json"
sys.path.insert(0, os.environ["REPO"])
from robust3dgs.v2.geometry import common_support_depth  # noqa: E402

CORE = {"clean": "fr1_clean", "rot": "fr1_pose_rot_7p34deg", "trans": "fr1_pose_trans_7p46cm",
        "scale": "fr1_drift_scale_1p62pct", "yaw": "fr1_drift_yaw_0p165degpm"}
METHODS = ["H", "L", "S", "D", "HE", "LE", "SE", "DE"]
DOF = {"rot": ["DOFrot", "DOFtrans"], "trans": ["DOFrot", "DOFtrans"]}


def run_dir(cond, m):
    if m == "fixed":
        return "e1/fr1/%s_k0_fixed" % CORE[cond]
    return "fr1/runs/%s_k0_%s" % (CORE[cond], m)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


cache = {}


def load(rel):
    if rel not in cache:
        p = os.path.join(OUT, rel, "eval_v2", "val_depth_P00.npz")
        z = np.load(p)
        cache[rel] = (z["abs_err_m"], z["support"], sha(p))
    return cache[rel]


pairs = []
for c in CORE:
    for m in METHODS:
        if m != "H":
            pairs.append((c, m, "H"))
        pairs.append((c, m, "fixed"))
    for x in ("H", "L", "S", "D"):
        pairs.append((c, x + "E", x))
    for m in DOF.get(c, []):
        pairs.append((c, m, "H"))
        pairs.append((c, m, "fixed"))

res = {"source": "eval_v2/val_depth_P00.npz (abs_err_m, support), robust3dgs.v2.geometry.common_support_depth",
       "repo": os.environ["REPO"], "pairs": {}, "inputs_sha256": {}}
for c, a, b in pairs:
    ra, rb = run_dir(c, a), run_dir(c, b)
    A, B = load(ra), load(rb)
    d = common_support_depth(A[0], A[1], B[0], B[1])
    d.update(a=ra, b=rb)
    res["pairs"]["%s|%s|%s" % (c, a, b)] = d
for rel, v in sorted(cache.items()):
    res["inputs_sha256"][rel] = v[2]
res["n_pairs"] = len(res["pairs"])
res["n_models"] = len(cache)
json.dump(res, open(DST, "w"), indent=1)
print("pairs %d, models %d -> %s" % (res["n_pairs"], res["n_models"], DST))
bad = [k for k, v in res["pairs"].items() if not v["n_views"]]
print("pairs with empty common support: %d %s" % (len(bad), bad))
