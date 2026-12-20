#!/usr/bin/env python3
"""Reproduction checks: local pilot data (WSL) against round 3's tool data and the pilot's CPU outputs.

OFFLINE CHECK (scorer side; reads only files that already exist, writes one JSON):
  1. input poses X of the local Clean and Mixed k3 packages = round 3's tool packages, bitwise
  2. local gap match cache of the clean pool = round 3's cache: same key, every array equal
  3. local loop-match cache of the clean pool = the pilot's CPU loop matches (outputs/loops/match_<scene>.npz)
  4. local Robust trajectory (Mixed k3, k=3) vs round 3's Y.npz: max abs difference (round 3 code, local SIFT / CPU)

    source formal_v4p/env.sh; $PY check_repro.py --pilot <experiments/wp4-v4-pilot> [--out <json>]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

TOOL_CACHE = {"fr1": "c2692fe9aeec9c24ead207a474dad963a8fc678105611262d0ad8cbebd2ff5f3",
              "fr3": "ed8506754cbaf13152364f0993f09092a25f7feba33aab3d90e86c6a54c69a97"}
MIXED = "%s_pose_rot_2deg__pose_trans_3cm_k3"


def npz_equal(a: Path, b: Path):
    za, zb = np.load(str(a), allow_pickle=False), np.load(str(b), allow_pickle=False)
    ka, kb = set(za.files), set(zb.files)
    diff = [k for k in sorted(ka & kb) if not np.array_equal(za[k], zb[k])]
    return {"same_keys": ka == kb, "n_keys": len(ka), "only_local": sorted(ka - kb)[:5], "only_ref": sorted(kb - ka)[:5],
            "n_arrays_differ": len(diff), "first_differ": diff[:5], "equal": ka == kb and not diff}


def main() -> int:
    import os

    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    from robust3dgs.v3 import match_v3 as MV
    from robust3dgs.v4p import solve_v4p as V4

    pkg, out = Path(os.environ["PKG"]), Path(os.environ["OUT"])
    tool = a.pilot / "data" / "tool"
    res = {}
    for s in ("fr1", "fr3"):
        r = {}
        for name in ("%s_clean" % s, MIXED % s):
            xl = np.load(str(pkg / s / name / "train" / "X.npz"))["X"]
            xt = np.load(str(tool / "data" / "pkg" / s / name / "train" / "X.npz"))["X"]
            r["X_bitwise_" + name] = bool(np.array_equal(xl, xt))
        train, pool = pkg / s / ("%s_clean" % s) / "train", pkg / s / "frames_train"
        key = MV.cache_key(MV.cache_inputs(train, pool, s))
        r["gap_cache_key_equals_tool"] = key == TOOL_CACHE[s]
        r["gap_cache_npz"] = npz_equal(out / "match_cache_v3" / key / "matches.npz",
                                       tool / "outputs" / "match_cache_v3" / TOOL_CACHE[s] / "matches.npz")
        lkey = MV.cache_key(V4.loop_cache_inputs(train, pool, s))
        r["loop_cache_npz_vs_pilot_cpu"] = npz_equal(out / "loop_cache_v4p" / lkey / "loop_matches.npz",
                                                     a.pilot / "outputs" / "loops" / ("match_%s.npz" % s))
        yl = np.load(str(out / s / "traj" / ((MIXED % s) + "_robust") / "Y.npz"))["Y"]
        yt = np.load(str(tool / "outputs" / s / "traj" / ((MIXED % s) + "_robust") / "Y.npz"))["Y"]
        r["robust_Y_max_abs_diff"] = float(np.abs(yl - yt).max())
        res[s] = r
        print(s, json.dumps(r, indent=1), flush=True)
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
