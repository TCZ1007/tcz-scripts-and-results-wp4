#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2 only: scene choices room0/office0, EXPERIMENT_PLAN §9). In wp2-replica
the scenes are room0/office0, production kinds are pose_rot/pose_trans/blur/exposure and joint conditions are refused
(v2_cond); the fr1/fr3 and joint lines below are the unchanged v2 text. Original docstring:
Build one WP2 v2 condition (plan §2.4-§2.6, §4, §7.4) with v2_cond.build_condition. CPU only.
  python scripts/s03_60_make_condition.py fr3 --clean                                  -> data/<scene>/conditions/fr3_clean
  python scripts/s03_60_make_condition.py fr3 --comp pose_rot=0.25 --k 0 [--group G]  -> data/<scene>/<G>/<name>
  python scripts/s03_60_make_condition.py fr1 --comp pose_rot=0.1 --comp blur=0.01 --k 1   (fr1 joint pair)
Production group 'conditions' needs levels.lock.json (except the clean condition). Hooks (--hook ply_poses=clean,
--hook allow_zero=1) are refused outside selftest_* groups (negative controls / known answers only).
Refuses to overwrite. Prints the directory and the fixed-arm input hash for seeds (k, k).
"""
import argparse
import os
import sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=list(V.SCENES))
    ap.add_argument("--clean", action="store_true")
    ap.add_argument("--comp", action="append", default=[], metavar="KIND=LEVEL")
    ap.add_argument("--k", type=int, default=0)
    ap.add_argument("--group", default="conditions")
    ap.add_argument("--hook", action="append", default=[], metavar="KEY=VALUE")
    a = ap.parse_args()
    comps = []
    for c in a.comp:
        kind, lv = c.split("=", 1)
        comps.append((kind, float(lv)))
    if a.clean == bool(comps):
        ap.error("give --clean or at least one --comp")
    hooks = {}
    for h in a.hook:
        key, val = h.split("=", 1)
        hooks[key] = True if val in ("1", "true", "True") else val
    out, man = VC.build_condition(a.scene, comps, a.k, group=a.group, hooks=hooks or None)
    ih, _ = V.input_hash(out, "fixed", a.k, a.k)
    print("CONDITION %s input_hash(fixed, seeds %d,%d) = %s" % (out, a.k, a.k, ih))


if __name__ == "__main__":
    main()
