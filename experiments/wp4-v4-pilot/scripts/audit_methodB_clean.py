#!/usr/bin/env python3
"""Audit (user, 2026-12-23): does Method B leave Clean alone because it knows the label or the reference, or only from the input
poses and the images?  The decision of Method B is called here as a plain function of arrays: input poses X, image edges, loop
closures.  No name, no path, no condition, no reference pose is passed to it.
  same      its output on Clean and on five other conditions equals the output stored by the real runs, bit for bit
  dose      Clean plus white jitter or drift of growing size: ratio of the jitter test, fitted drift, and what it decides
    python audit_methodB_clean.py <scene> <k>        JSON lines (WSL, bundle environment)"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

from robust3dgs.v4p import backend as BE
from robust3dgs.v4p import drift_t as DT
from robust3dgs.v4p import fastpg as F
from robust3dgs.v4p import splitprior as SP


def decide(X, gap, loops, solve=True):
    """Method B (mode e1s, solve_v4p.cmd_solve) on arrays only -> (decision, Y or None, numbers)"""
    jt = BE.jitter_test(X, gap)
    r = {"ratio_trans": jt["ratio_trans"], "ratio_rot": jt["ratio_rot"]}
    if jt["jitter"]:
        return "corrects jitter", (SP.b1s(X, gap, jt)[0] if solve else None), r
    if len(loops) < BE.MIN_LOOPS:
        return "returns the input", X.copy(), r
    Y, d = DT.c1g(X, gap + loops)
    r.update(w_deg=d["w_e1_norm_deg"], v_cm=d["v_norm_cm"])
    return ("returns the input" if d["branch"] == "input" else "corrects drift"), Y, r


if __name__ == "__main__":
    s, k, what = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    OUT, PKG = Path(os.environ["OUT"]), Path(os.environ["PKG"])
    z = np.load(OUT / s / "traj" / ("%s_clean_k%d_e1s" % (s, k)) / "edges_v4p.npz", allow_pickle=False)
    gap = [(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(z["gap_pairs"], z["gap_Z"])]
    loops = [(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(z["loop_pairs"], z["loop_Z"])]
    X0 = np.load(PKG / s / ("%s_clean" % s) / "train/X.npz", allow_pickle=False)["X"].astype(float)
    if what == "same":
        C = {"fr1": ["clean", "pose_trans_7p46cm", "drift_yaw_0p165degpm", "drift_yaw_0p683degpm", "drift_trans_1p98cm", "drift_trans_8p37cm"],
             "fr3": ["clean", "pose_trans_12p6cm", "drift_yaw_0p0981degpm", "drift_yaw_0p406degpm", "drift_trans_3p25cm", "drift_trans_13p6cm"]}[s]
        for c in C:
            base = "%s_%s_k%d" % (s, c, k)
            n = base if (PKG / s / base).exists() else "%s_%s" % (s, c)
            X = np.load(PKG / s / n / "train/X.npz", allow_pickle=False)["X"].astype(float)
            Ys = np.load(OUT / s / "traj" / (base + "_e1s") / "Y.npz", allow_pickle=False)["Y"].astype(float)
            dec, Y, r = decide(X, gap, loops)
            print(json.dumps({"what": what, "s": s, "k": k, "c": c, "decision": dec, "same_as_stored": bool(np.array_equal(Y, Ys)), "max_diff": float(np.abs(Y - Ys).max()),
                              "output_equals_input": bool(np.array_equal(Y, X)), **r}), flush=True)
    else:
        rng = np.random.default_rng([k, 0 if s == "fr1" else 1, 20261223])
        n = len(X0)
        ut, ur = rng.standard_normal((n, 3)), rng.standard_normal((n, 3))
        ut, ur = ut / math.sqrt((ut ** 2).sum(1).mean()), ur / math.sqrt((ur ** 2).sum(1).mean())      # RMS length 1
        path = BE.path_s(X0)
        for kind, amps in (("position jitter cm", [0, .1, .2, .3, .4, .5, .7, 1, 1.5, 2, 4]), ("rotation jitter deg", [.05, .1, .2, .3, .4, .5, .7, 1, 2, 4]),
                           ("heading drift, total deg", [.1, .2, .3, .5, .7, 1, 2, 4])):
            for a in amps:
                X = X0.copy()
                if kind.startswith("position"):
                    X[:, :3, 3] += ut * a / 100
                elif kind.startswith("rotation"):
                    X[:, :3, :3] = X[:, :3, :3] @ np.array([F.so3_exp(v) for v in np.radians(ur * a)])
                else:
                    X = BE.apply_drift(X0, np.array([0, 0, 0, math.radians(a)]), path)
                dec, _, r = decide(X, gap, loops, solve=False)
                print(json.dumps({"what": what, "s": s, "k": k, "kind": kind, "size": a, "decision": dec, **r}), flush=True)
