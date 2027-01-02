#!/usr/bin/env python3
"""The conditions of the final experiment (FROZEN_RULES_v4_pose.md section 23.3) and their phases (23.9), in one place for
the generator, solve and training drivers.  Pure data plus the WP2 naming rule (v2_common.cond_name, copied; the
driver checks every name against the generated folder).

Condition ids: 'clean'; '<kind><level>' with kind rot / trans / mix / yaw / dtr / exp / blur ('mix5' = rot5 + trans5);
combinations joined by '+' ('mix5+yaw5', 'rot5+trans3'); 'show4' = mix4 + dtr4 + exp4 + blur4.
"""
from __future__ import annotations

import numpy as np

SCENES = ("fr1", "fr3")
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
SEEDS = (4, 5, 6)
# Levels: WP2 levels.json (L3 / L4 / L5 = index 2 / 3 / 4, blur L6 = index 5); drift_trans: 18.1 (L4) and
# outputs/drift_trans_v23/calibration_L3_L5.json (L3, L5; 23.3).  Blur L3 (index 2) only for the no-amplification
# follow-up (23.18).
LV = {"fr1": {"rot": {3: 0.439, 4: 1.8, 5: 7.34}, "trans": {3: 0.406, 4: 1.74, 5: 7.46},
              "yaw": {3: 0.0398, 4: 0.165, 5: 0.683}, "dtr": {3: 0.461, 4: 1.98, 5: 8.37},
              "dsc": {3: 0.366, 4: 1.62, 5: 7.21},                                  # 23.45
              "exp": {3: 0.129, 4: 0.406, 5: 1.27}, "blur": {3: 0.00438, 4: 0.00851, 6: 0.032}},
      "fr3": {"rot": {3: 0.241, 4: 1.04, 5: 4.44}, "trans": {3: 0.683, 4: 2.93, 5: 12.6},
              "yaw": {3: 0.0237, 4: 0.0981, 5: 0.406}, "dtr": {3: 0.762, 4: 3.25, 5: 13.6},
              "dsc": {3: 0.259, 4: 1.15, 5: 5.10},                                  # 23.45
              "exp": {3: 0.105, 4: 0.354, 5: 1.19}, "blur": {3: 0.00486, 4: 0.00913, 6: 0.0321}}}
KIND = {"rot": "pose_rot", "trans": "pose_trans", "yaw": "drift_yaw", "dtr": "drift_trans", "dsc": "drift_scale", "exp": "exposure",
        "blur": "blur"}
# WP2 naming (v2_common: STACK_ORDER, UNIT, RANDOM_KINDS)
STACK_ORDER = ("stride", "blur", "exposure", "noise", "pose_rot", "pose_trans", "drift_scale", "drift_yaw", "drift_trans")
UNIT = {"pose_rot": "deg", "pose_trans": "cm", "drift_scale": "pct", "drift_yaw": "degpm", "blur": "s", "exposure": "ev",
        "noise": "dn", "stride": "", "drift_trans": "cm"}
RANDOM_KINDS = ("pose_rot", "pose_trans", "exposure", "noise", "drift_trans")

# 23.9: phase 1 = strongest level (drift also L4); 1a single conditions, 1c combinations / staggered; 2 = L3, L4; 3 = show
PHASES = {
    "1a": ["clean", "rot5", "trans5", "mix5", "yaw4", "yaw5", "dtr4", "dtr5", "exp5", "blur6"],
    "1c": ["mix5+exp5", "mix5+blur6", "yaw5+exp5", "yaw5+blur6", "mix5+yaw5", "mix5+dtr5", "rot5+trans3", "rot3+trans5"],
    "2": ["rot3", "rot4", "trans3", "trans4", "mix3", "mix4", "exp3", "exp4", "yaw3", "dtr3",
          "mix3+yaw3", "mix4+yaw4", "mix3+dtr3", "mix4+dtr4"],
    "3": ["show4"],
}
TRAJ_ONLY = ["rot3+trans4", "rot4+trans3", "rot4+trans5", "rot5+trans4"]   # 23.3: CPU-only part of the staggered 3 x 3
ALL33 = PHASES["1a"] + PHASES["1c"] + PHASES["2"] + PHASES["3"]
assert len(ALL33) == 33 and len(set(ALL33)) == 33
# 23.45 (2026-12-28, user): scale drift, the same cells as translation drift; added after the main text was scored on the
# test split, Method B unchanged, reported separately (never part of the 33 conditions above)
SCALE = ["dsc3", "dsc4", "dsc5", "mix3+dsc3", "mix4+dsc4", "mix5+dsc5"]
# 23.46 (2026-12-30, user): Method A under drift, added after every test scoring; reported separately as well
A_DRIFT = ["yaw3", "yaw4", "yaw5", "dtr3", "dtr4", "dtr5"]
A_DRIFT_CONFIGS = ["nf_depth_e"]                                # L + Depth + E: cancelled on 2026-12-30 (user), 5 of 36 runs trained, not used
# 23.47 (2026-12-31): ORB-SLAM3 with the depth loss.  Its map is the same in every condition (23.41), so only Clean is trained; the
# other conditions are rendered from it (scripts/explore/orb_depth_levels.py).  Validation only, reported separately
EXT_DEPTH = ["clean"]
# 23.4 configuration sets (condition ids)
L5_JITTER = ["rot5", "trans5", "mix5"]
A_SET = ["clean"] + L5_JITTER                                   # A, A+D, Frozen+D, Robust
EXT_SET = A_SET + ["yaw4", "dtr4"]                              # external pipeline, TTO
PLAIN_SET = A_SET + ["exp5"]                                    # plain, e1s_plain (= B without gain, 23.25), robust_plain
PLAIN_FROZEN_EXTRA = ["mix5+exp5", "yaw5+exp5"]                 # plain only
PLAIN_EXPO_EXTRA = ["exp3", "exp4"]                             # plain only, phase 2 (23.12)
B3_SET = ["rot3", "rot4", "rot5"]
# 23.16: Method A variants on A_SET (H+E, H+Depth+E, L / S / D + Depth + E); +E needs the epipolar match cache
A_VARIANTS = ["nf_e", "nf_depth_e", "nfL_depth_e", "nfS_depth_e", "nfD_depth_e"]
EPI_CONFIGS = set(A_VARIANTS)
# 23.17: phase 4 (at the very end): the 2 x 2 on H at L3 / L4 jitter
A_L34 = ["rot3", "rot4", "trans3", "trans4", "mix3", "mix4"]
A_L34_CONFIGS = ["nf", "nf_depth", "nf_e", "nf_depth_e"]
# queue order (user 2026-12-22 17:00): in 1b, configuration by configuration (both scenes, all seeds), external comparison
# first, so that each comparison is complete as early as possible; configurations not listed keep their plan order
CONFIG_MAJOR = {"1b": ["ext", "nf", "nf_depth_e", "nf_depth", "frozen_depth", "nf_e", "robust",
                       "nfL_depth_e", "nfS_depth_e", "nfD_depth_e"]}
# 23.27: order of the trainings left on 2026-12-24 (user: what only goes into the appendix comes later).  A stage is a list of
# (sub-phase, configurations); together the stages hold every row of the sub-phases exactly once.  Which rows exist, how they are
# trained and how they are scored does not change.  A third entry limits a pair to these conditions.
# 23.42 (2026-12-26): b6 = Method B.  On inputs without drift it gives the poses of e1h bit for bit (its rows count the e1h runs);
# the trainings with drift are its own.  e1h rows with drift that were not trained by then, and e1hqs with drift, are dropped.
STAGES = {
    "robust": [("1a", ["frozen", "e1s", "e1h"]), ("1b", ["ext", "nf", "nf_depth_e", "nf_depth", "frozen_depth", "nf_e", "robust"])],
    "combined": [("1c", ["frozen", "e1h"])],                        # main text: combined degradations
    "exposure": [("1c", ["plain"]), ("2", ["plain"])],              # main text: WP4-A (Plain at k6, L3, L4), no-amplification test
    "levels": [("2", ["frozen", "e1h"])],                           # main text: L3 and L4 (e1h: without drift, = b6)
    "b6_strong": [("1a", ["b6"], [c for c in PHASES["1a"] if c not in ("yaw4", "dtr4")]), ("1c", ["b6"])],    # 23.42, main text
    "b6_levels": [("1a", ["b6"], ["yaw4", "dtr4"]), ("2", ["b6"])],                                           # 23.42, main text
    "followup": [("2x", ["frozen", "e1h", "b6"])],                  # 23.18
    "a_levels": [("4", ["nf"])],                                    # main text: Method A at L3 and L4
    "ablation": [("1c", ["e1s_plain"]), ("1d", ["e1hqs", "b3"]), ("2", ["e1hqs", "b3"])],
    "show": [("3", ["frozen", "b6"])],
    "a_variants": [("4", ["nf_depth_e", "nf_depth", "nf_e"])],
    "schedules": [("1b", ["nfL_depth_e", "nfS_depth_e", "nfD_depth_e"])],
    "scale": [("5", ["frozen", "b6"])],                             # 23.45, scale drift
    "a_drift_H": [("6", ["nf_depth_e"])],                           # 23.46, Method A under drift
    "ext_depth": [("7", ["ext_depth"])],                            # 23.47, ORB-SLAM3 with the depth loss
    "robust_plain": [("1c", ["robust_plain"])],                     # not used in the report
}
# 23.7 item 6: the four L5 combinations of the no-amplification test (combination, pose-only, photometric-only);
# 23.18: a combination judged "amplified" is followed up at L3 and L4, both parts at the same level, Frozen and B
NOAMP = [("mix5+exp5", "mix5", "exp5"), ("mix5+blur6", "mix5", "blur6"), ("yaw5+exp5", "yaw5", "exp5"),
         ("yaw5+blur6", "yaw5", "blur6")]


def noamp_followup(combo: str):
    """23.18: combination -> [(follow-up condition, pose-only condition, photometric-only condition)] at L3, L4"""
    _, pose, photo = next(r for r in NOAMP if r[0] == combo)
    p, q = pose.rstrip("0123456789"), photo.rstrip("0123456789")
    return [("%s%d+%s%d" % (p, lv, q, lv), "%s%d" % (p, lv), "%s%d" % (q, lv)) for lv in (3, 4)]


def comps(scene: str, cid: str):
    """condition id -> [(WP2 kind, level)] (unsorted)"""
    if cid == "clean":
        return []
    if cid == "show4":
        cid = "mix4+dtr4+exp4+blur4"
    out = []
    for part in cid.split("+"):
        kind, lvl = part.rstrip("0123456789"), int(part[len(part.rstrip("0123456789")):])
        if kind == "mix":
            out += [(KIND["rot"], LV[scene]["rot"][lvl]), (KIND["trans"], LV[scene]["trans"][lvl])]
        else:
            out.append((KIND[kind], LV[scene][kind][lvl]))
    kinds = [c[0] for c in out]
    assert len(set(kinds)) == len(kinds), cid
    return out


def has_jitter(cid: str) -> bool:
    return any(c[0] in ("pose_rot", "pose_trans") for c in comps("fr1", cid))


def has_drift(cid: str) -> bool:
    return any(c[0] in ("drift_yaw", "drift_trans", "drift_scale") for c in comps("fr1", cid))


def is_random(scene: str, cid: str) -> bool:
    return any(c[0] in RANDOM_KINDS for c in comps(scene, cid))


def level_token(level) -> str:
    return np.format_float_positional(float(level), trim="-").replace(".", "p")


def cond_name(scene: str, cid: str, k: int) -> str:
    """v2_common.cond_name: k only when a random kind is present"""
    cs = comps(scene, cid)
    if not cs:
        return "%s_clean" % scene
    parts = ["%s_%s%s" % (kind, level_token(lv), UNIT[kind]) for kind, lv in sorted(cs, key=lambda c: STACK_ORDER.index(c[0]))]
    name = scene + "_" + "__".join(parts)
    if any(kind in RANDOM_KINDS for kind, _ in cs):
        name += "_k%d" % int(k)
    return name


def phase_of(cid: str) -> str:
    for p, ids in PHASES.items():
        if cid in ids:
            return p
    return "traj"


if __name__ == "__main__":
    for p, ids in list(PHASES.items()) + [("traj", TRAJ_ONLY)]:
        for cid in ids:
            print(p, cid, cond_name("fr1", cid, 4), cond_name("fr3", cid, 4))
