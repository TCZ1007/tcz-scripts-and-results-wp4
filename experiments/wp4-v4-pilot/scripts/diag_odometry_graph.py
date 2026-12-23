#!/usr/bin/env python3
"""Diagnosis only (post hoc, 2026-12-23; the scoring part reads the reference poses): what would the usual back end of a SLAM
system that is given external odometry (the scheme of RTAB-Map) do with the drifted inputs, compared with Method B (e1s)?
  O    neighbouring input poses as relative constraints (1 cm / 0.5 deg) + loop closures, first frame fixed
  O+E  O plus the image edges of gaps 1, 3, 10           (= setting B6 of section 3, screened on k3 at L4 only)
  I    image edges of gap 1 instead of the input (neighbour links refined from the images) + loop closures, first frame fixed
Same accepted loop closures and image edges as Method B (saved with the Clean e1s solves: drift does not change the images).
    python diag_odometry_graph.py <scene> <k>      one JSON line per condition"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

from robust3dgs.v4p import fastpg as F

OUT, PKG = Path(os.environ["OUT"]), Path(os.environ["PKG"])
s, k = sys.argv[1], int(sys.argv[2])
C = {"fr1": {"clean": "fr1_clean", "yaw4": "fr1_drift_yaw_0p165degpm", "yaw5": "fr1_drift_yaw_0p683degpm", "dtr4": "fr1_drift_trans_1p98cm_k%d", "dtr5": "fr1_drift_trans_8p37cm_k%d"},
     "fr3": {"clean": "fr3_clean", "yaw4": "fr3_drift_yaw_0p0981degpm", "yaw5": "fr3_drift_yaw_0p406degpm", "dtr4": "fr3_drift_trans_3p25cm_k%d", "dtr5": "fr3_drift_trans_13p6cm_k%d"}}
SIG = np.array([0.01] * 3 + [math.radians(0.5)] * 3)
z = np.load(OUT / s / "traj" / ("%s_clean_k%d_e1s" % (s, k)) / "edges_v4p.npz", allow_pickle=False)
E = [(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(z["gap_pairs"], z["gap_Z"])]
L = [(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(z["loop_pairs"], z["loop_Z"])]
if len(L) == 0:
    raise SystemExit("%s k%d: no loops stored" % (s, k))
X0 = np.load(PKG / s / ("%s_clean" % s) / "train" / "X.npz", allow_pickle=False)["X"].astype(float)          # Clean = the reference
for cid, name in C[s].items():
    n = name % k if "%d" in name else name
    X = np.load(PKG / s / n / "train" / "X.npz", allow_pickle=False)["X"].astype(float)
    base = n if n.endswith("_k%d" % k) else "%s_k%d" % (n, k)
    Y = np.load(OUT / s / "traj" / ("%s_e1s" % base) / "Y.npz", allow_pickle=False)["Y"].astype(float)
    odo = [(i, i + 1, F.inv(X[i + 1]) @ X[i], SIG) for i in range(len(X) - 1)]
    g1 = [e for e in E if abs(e[0] - e[1]) == 1]
    r = {"input": X, "B": Y}
    for v, ed in (("O", L + odo), ("O+E", E + L + odo), ("I", g1 + L)):
        r[v] = F.solve(X, ed, priors=(), fixed=(0,), max_iters=60)[0]
    m = {v: [float(np.sqrt((np.linalg.norm(P[:, :3, 3] - X0[:, :3, 3], axis=1) ** 2).mean())) * 100,
             float(np.sqrt((np.degrees(np.arccos(np.clip((np.einsum("nji,nji->n", X0[:, :3, :3], P[:, :3, :3]) - 1) / 2, -1, 1))) ** 2).mean()))] for v, P in r.items()}
    print(json.dumps({"scene": s, "k": k, "cid": cid, "loops": len(L), "m": m}), flush=True)
