#!/usr/bin/env python3
"""Level calibration of drift_trans at L3 and L5 (FROZEN_RULES_v4_pose.md 23.3, rule of 18.1), before any such data exists.

Target per scene and level index: mean of WP2's d_bar (mean reprojection displacement over all training frames, as
pert_stats.json d_bar_px_all_train) of the scene's two WP2 drifts (drift_scale, drift_yaw) at that level.  Only the L4
drift conditions exist locally, so the targets are computed with the generator itself (both drifts are deterministic);
the script first checks that this computation reproduces the stored L4 pert_stats values and the L4 levels fixed in
18.1 (fr1 1.98 cm, fr3 3.25 cm).  d_bar_1 = mean d_bar of the 16 calibration draws (k = 100..115, used nowhere else) at
1 cm; level = round3(target / d_bar_1); the mean d_bar at that level must be within 2 % of the target.
Uses only clean poses, depths and the generator (no method, no reference poses beyond the clean trajectory itself).

    cd ~/wp2_local && <wp2-replica-cpu python> drift_trans_calibrate_v23.py --out <json>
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

L4_STORED = {"fr1": ("fr1_desk/v4p/fr1_drift_scale_1p62pct", "fr1_desk/conditions/fr1_drift_yaw_0p165degpm"),
             "fr3": ("fr3_long_office_household/v4p/fr3_drift_scale_1p15pct",
                     "fr3_long_office_household/v4p/fr3_drift_yaw_0p0981degpm")}
L4_FIXED_CM = {"fr1": 1.98, "fr3": 3.25}                     # 18.1 / EXPERIMENTS.md drift-trans-screen-k3
LEVEL_INDEX = {"L3": 2, "L4": 3, "L5": 4}                     # WP2 levels.json: L1 = index 0
CAL_K = tuple(range(100, 116))
TOL = 0.02


def dbar(ctx, depths, c2w_in):
    db = VP.dbar_frames(depths, ctx["c2w_train"], c2w_in, ctx["intr"], strict=False)
    return float(db["d_bar_px"]), int(db["n_frames_nan"])


def dbar_trans(scene, ctx, depths, level, k):
    z = V.draw_pose_z(scene, "drift_trans", k, ctx["n_train"])
    c2w_in, per = VP.perturb_poses("drift_trans", level, ctx["c2w_train"], z)
    d, nn = dbar(ctx, depths, c2w_in)
    return d, float(per["a"]), nn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = {"rule": "FROZEN_RULES_v4_pose.md 23.3 (18.1)", "calibration_k": list(CAL_K), "tolerance": TOL, "scenes": {}}
    ok_all = True
    for scene in ("fr1", "fr3"):
        t0 = time.time()
        ctx = VC.scene_context(scene)
        n = ctx["n_train"]
        L = V.load_levels(scene)
        depths = [VC.clean_depth_u16(scene, ctx["train"][p]).astype(np.float64) / V.DEPTH_PNG_PER_METRE for p in range(n)]
        sc = {"n_train": n, "levels": {}}
        # reproduction check: generator d_bar of the stored L4 drift conditions
        repro = []
        for c in L4_STORED[scene]:
            st = json.load(open(os.path.join(V.DATA, c, "pert_stats.json")))
            (kind, rec), = st["components"].items()
            c2w_in, _ = VP.perturb_poses(kind, rec["request"], ctx["c2w_train"], None)
            d, _ = dbar(ctx, depths, c2w_in)
            good = abs(d - rec["d_bar_px_all_train"]) <= 1e-9 * max(1.0, abs(d))
            repro.append({"condition": c, "kind": kind, "level": rec["request"], "stored": rec["d_bar_px_all_train"],
                          "recomputed": d, "equal": bool(good)})
            ok_all &= good
        sc["l4_reproduction"] = repro
        d1 = [dbar_trans(scene, ctx, depths, 1.0, k) for k in CAL_K]
        dbar1 = float(np.mean([x[0] for x in d1]))
        sc["d_bar_at_1cm_mean"], sc["d_bar_at_1cm"] = dbar1, [x[0] for x in d1]
        for lname, idx in LEVEL_INDEX.items():
            tg = []
            for kind in ("drift_scale", "drift_yaw"):
                lv = float(L["kinds"][kind]["levels"][idx])
                c2w_in, _ = VP.perturb_poses(kind, lv, ctx["c2w_train"], None)
                d, nn = dbar(ctx, depths, c2w_in)
                tg.append({"kind": kind, "level": lv, "d_bar_px": d, "n_frames_nan": nn})
            target = float(np.mean([x["d_bar_px"] for x in tg]))
            level = float(V.round3(target / dbar1))
            dl = [dbar_trans(scene, ctx, depths, level, k) for k in CAL_K]
            mean_l = float(np.mean([x[0] for x in dl]))
            within = abs(mean_l - target) / target <= TOL
            rec = {"targets": tg, "target_d_bar_px": target, "level_cm": level, "d_bar_at_level_mean": mean_l,
                   "d_bar_at_level": [x[0] for x in dl], "walk_amplitude_at_level": [x[1] for x in dl],
                   "n_frames_nan": [x[2] for x in dl], "within_tolerance": bool(within)}
            if lname == "L4":
                rec["equals_fixed_L4"] = level == L4_FIXED_CM[scene]
                ok_all &= rec["equals_fixed_L4"]
            ok_all &= within
            sc["levels"][lname] = rec
            print("%s %s: target d_bar %.3f px (scale %.3f, yaw %.3f); d_bar(1 cm) %.3f px -> level %s cm; "
                  "d_bar(level) %.3f px (%+.2f %%) %s%s" % (
                      scene, lname, target, tg[0]["d_bar_px"], tg[1]["d_bar_px"], dbar1, level, mean_l,
                      100 * (mean_l - target) / target, "OK" if within else "OUT OF TOLERANCE",
                      ("; equals 18.1 L4: %s" % rec["equals_fixed_L4"]) if lname == "L4" else ""), flush=True)
        print("%s: L4 reproduction %s" % (scene, [(r["kind"], r["equal"]) for r in repro]), flush=True)
        sc["wall_s"] = round(time.time() - t0, 1)
        out["scenes"][scene] = sc
    out["ok"] = bool(ok_all)
    json.dump(out, open(a.out, "w"), indent=1)
    print("ALL OK" if ok_all else "FAILED")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
