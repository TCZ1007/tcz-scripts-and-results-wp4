#!/usr/bin/env python3
"""Level calibration of the WP2 kind drift_trans (FROZEN_RULES_v4_pose.md 18.1), before any drift_trans data exists.

Target per scene: mean of WP2's d_bar (mean reprojection displacement over the training frames, pert_stats.json
d_bar_px_all_train) of the scene's two L4 drift conditions (drift_scale, drift_yaw).  d_bar_1 = mean d_bar of 16
calibration draws (k = 100..115, used nowhere else) at level 1 cm; level = round3(target / d_bar_1); the mean d_bar at
that level must be within 2 % of the target.  Uses only clean poses, depths and the generator (no method).

    cd ~/wp2_local && <wp2-replica-cpu python> drift_trans_calibrate.py --out <json>
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.expanduser("~/wp2_local/scripts_v4p"))
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402
import v2_pert as VP  # noqa: E402

L4 = {"fr1": ("fr1_desk/v4p/fr1_drift_scale_1p62pct", "fr1_desk/conditions/fr1_drift_yaw_0p165degpm"),
      "fr3": ("fr3_long_office_household/v4p/fr3_drift_scale_1p15pct", "fr3_long_office_household/v4p/fr3_drift_yaw_0p0981degpm")}
CAL_K = tuple(range(100, 116))
TOL = 0.02


def dbar_of(scene, ctx, depths, level, k):
    z = V.draw_pose_z(scene, "drift_trans", k, ctx["n_train"])
    c2w_in, per = VP.perturb_poses("drift_trans", level, ctx["c2w_train"], z)
    db = VP.dbar_frames(depths, ctx["c2w_train"], c2w_in, ctx["intr"], strict=False)
    return float(db["d_bar_px"]), float(per["a"]), int(db["n_frames_nan"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = {"rule": "FROZEN_RULES_v4_pose.md 18.1", "calibration_k": list(CAL_K), "tolerance": TOL, "scenes": {}}
    for scene, conds in L4.items():
        t0 = time.time()
        tg = []
        for c in conds:
            st = json.load(open(os.path.join(V.DATA, c, "pert_stats.json")))
            (kind, rec), = st["components"].items()
            tg.append({"condition": c, "kind": kind, "d_bar_px": rec["d_bar_px_all_train"]})
        target = float(np.mean([x["d_bar_px"] for x in tg]))
        ctx = VC.scene_context(scene)
        n = ctx["n_train"]
        depths = [VC.clean_depth_u16(scene, ctx["train"][p]).astype(np.float64) / V.DEPTH_PNG_PER_METRE for p in range(n)]
        d1 = [dbar_of(scene, ctx, depths, 1.0, k) for k in CAL_K]
        dbar1 = float(np.mean([x[0] for x in d1]))
        level = float(V.round3(target / dbar1))
        dl = [dbar_of(scene, ctx, depths, level, k) for k in CAL_K]
        mean_l = float(np.mean([x[0] for x in dl]))
        ok = abs(mean_l - target) / target <= TOL
        out["scenes"][scene] = {"targets": tg, "target_d_bar_px": target, "d_bar_at_1cm_mean": dbar1,
                                "d_bar_at_1cm": [x[0] for x in d1], "level_cm": level, "d_bar_at_level_mean": mean_l,
                                "d_bar_at_level": [x[0] for x in dl], "walk_amplitude_at_level": [x[1] for x in dl],
                                "n_frames_nan": [x[2] for x in dl], "within_tolerance": bool(ok), "n_train": n,
                                "wall_s": round(time.time() - t0, 1)}
        print("%s: target d_bar %.3f px; d_bar(1 cm) %.3f px -> level %s cm; d_bar(level) %.3f px (%+.2f %%) %s" % (
            scene, target, dbar1, level, mean_l, 100 * (mean_l - target) / target, "OK" if ok else "OUT OF TOLERANCE"),
            flush=True)
    json.dump(out, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
