#!/usr/bin/env python3
"""Size of the differences found by check_repro.py (offline): Mixed k3 input X vs round 3; gap match cache arrays by kind
(match indices / pixels / depths / ratios) vs round 3; loop match pairs and pixels vs the pilot CPU (Windows) run.

    source formal_v4p/env.sh; $PY check_repro_detail.py --pilot <experiments/wp4-v4-pilot>
"""
import argparse
import os
from collections import defaultdict
from pathlib import Path

import numpy as np

TOOL_CACHE = {"fr1": "c2692fe9aeec9c24ead207a474dad963a8fc678105611262d0ad8cbebd2ff5f3",
              "fr3": "ed8506754cbaf13152364f0993f09092a25f7feba33aab3d90e86c6a54c69a97"}


def by_kind(za, zb):
    out = defaultdict(lambda: {"n": 0, "n_differ": 0, "n_shape": 0, "max_abs": 0.0})
    for k in sorted(set(za.files) & set(zb.files)):
        kind = k.split("_")[0] if "_" in k else k
        a, b = za[k], zb[k]
        d = out[kind]
        d["n"] += 1
        if a.shape != b.shape:
            d["n_shape"] += 1
            d["n_differ"] += 1
            continue
        if not np.array_equal(a, b):
            d["n_differ"] += 1
            if a.dtype.kind in "fiu":
                d["max_abs"] = max(d["max_abs"], float(np.abs(a.astype(np.float64) - b.astype(np.float64)).max()))
    return dict(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", type=Path, required=True)
    a = ap.parse_args()
    from robust3dgs.v3 import match_v3 as MV
    from robust3dgs.v4p import solve_v4p as V4

    pkg, out, tool = Path(os.environ["PKG"]), Path(os.environ["OUT"]), a.pilot / "data" / "tool"
    for s in ("fr1", "fr3"):
        name = "%s_pose_rot_2deg__pose_trans_3cm_k3" % s
        xl = np.load(str(pkg / s / name / "train" / "X.npz"))["X"]
        xt = np.load(str(tool / "data" / "pkg" / s / name / "train" / "X.npz"))["X"]
        print("%s Mixed X: max |local - tool| = %.3g (translations %.3g m, rotations %.3g)" % (
            s, np.abs(xl - xt).max(), np.abs(xl[:, :3, 3] - xt[:, :3, 3]).max(), np.abs(xl[:, :3, :3] - xt[:, :3, :3]).max()))
        train, pool = pkg / s / ("%s_clean" % s) / "train", pkg / s / "frames_train"
        key = MV.cache_key(MV.cache_inputs(train, pool, s))
        g = by_kind(np.load(str(out / "match_cache_v3" / key / "matches.npz")),
                    np.load(str(tool / "outputs" / "match_cache_v3" / TOOL_CACHE[s] / "matches.npz")))
        print("%s gap cache vs round 3, by array kind:" % s, {k: v for k, v in g.items() if v["n_differ"]})
        lkey = MV.cache_key(V4.loop_cache_inputs(train, pool, s))
        zl = np.load(str(out / "loop_cache_v4p" / lkey / "loop_matches.npz"))
        zc = np.load(str(a.pilot / "outputs" / "loops" / ("match_%s.npz" % s)))
        pl = {tuple(r[:2]) for r in zl["pairs"]}
        pc = {tuple(r[:2]) for r in zc["pairs"]}
        print("%s loop pairs: local %d, pilot CPU %d, common %d" % (s, len(pl), len(pc), len(pl & pc)))
        print("%s loop cache vs pilot CPU, by array kind:" % s, {k: v for k, v in by_kind(zl, zc).items() if v["n_differ"]})


if __name__ == "__main__":
    main()
