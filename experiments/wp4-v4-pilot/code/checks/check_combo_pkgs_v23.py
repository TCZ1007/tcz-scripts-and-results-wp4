#!/usr/bin/env python3
"""Final experiment (FROZEN_RULES_v4_pose.md 23.3, check 3 at the package level): every pose x photometric combination's
N package must be the pose-only cell's package with the photometric-only cell's images, namely
  X.npz (X, names, timestamps)  bitwise equal to the pose-only cell's,
  its image pool's RGB          bitwise equal (sha256 per file) to the photometric-only cell's pool,
  its depth                     the scene pool's (as for every image-kind cell).
Reads packages only (no reference pose).  Run inside WSL with the bundle on PYTHONPATH:
    python check_combo_pkgs_v23.py --pkg-root ~/wp4v4p/data/pkg --spec-dir <code dir> [--seeds 4,5,6]
Exit 0 when every combination present passes; combinations not packaged yet are listed and skipped."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-root", required=True, type=Path)
    ap.add_argument("--spec-dir", required=True, type=Path)
    ap.add_argument("--seeds", default="4,5,6")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    sys.path.insert(0, str(a.spec_dir))
    import v23_spec as SP

    combos = [c for c in SP.ALL33 if "+" in c and any(p.startswith(("exp", "blur")) for p in c.split("+"))
              and any(not p.startswith(("exp", "blur")) for p in c.split("+"))]
    rows, bad, missing = [], 0, []
    for s in SP.SCENES:
        for k in [int(x) for x in a.seeds.split(",")]:
            for cid in combos:
                parts = cid.split("+")
                photo = [p for p in parts if p.startswith(("exp", "blur"))]
                pose = [p for p in parts if not p.startswith(("exp", "blur"))]
                if cid == "show4":
                    continue
                c_name, p_name, q_name = (SP.cond_name(s, cid, k), SP.cond_name(s, "+".join(pose), k),
                                          SP.cond_name(s, "+".join(photo), k))
                pc, pp, pq = (a.pkg_root / s / n / "train" for n in (c_name, p_name, q_name))
                if not all((d / "PKG_MANIFEST.json").exists() for d in (pc, pp, pq)):
                    missing.append(c_name)
                    continue
                xc, xp = (np.load(str(d / "X.npz"), allow_pickle=False) for d in (pc, pp))
                x_ok = all(np.array_equal(xc[f], xp[f]) for f in ("X", "names", "timestamps"))
                mc, mq = (json.load(open(d / "PKG_MANIFEST.json")) for d in (pc, pq))
                poolc, poolq = (json.load(open(a.pkg_root / s / m["pool"] / "POOL_MANIFEST.json")) for m in (mc, mq))
                rgb_ok = [r["rgb_sha256"] for r in poolc["frames"]] == [r["rgb_sha256"] for r in poolq["frames"]]
                dep_ok = [r["depth_sha256"] for r in poolc["frames"]] == [r["depth_sha256"] for r in poolq["frames"]]
                ok = x_ok and rgb_ok and dep_ok and mc["pool"] != "frames_train"
                bad += not ok
                rows.append({"cell": c_name, "pose_cell": p_name, "photo_cell": q_name, "X_equal": x_ok,
                             "rgb_equal": rgb_ok, "depth_equal": dep_ok, "own_pool": mc["pool"], "ok": ok})
                print("%-62s X %-5s rgb %-5s depth %-5s %s" % (c_name, x_ok, rgb_ok, dep_ok, "OK" if ok else "FAIL"))
    print("combinations checked %d, failed %d, not packaged yet %d" % (len(rows), bad, len(missing)))
    if a.out:
        json.dump({"rows": rows, "not_packaged": missing, "failed": bad}, open(a.out, "w"), indent=1)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
