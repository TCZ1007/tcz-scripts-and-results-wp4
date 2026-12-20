#!/usr/bin/env python
"""Build one condition with three degradations at once, with WP2's own functions.  Run from the WP4 workspace (its data/
and scripts/ point at WP2's):     python make_joint.py fr1 --comp pose_trans=1.74 --comp exposure=1.27 --comp blur=0.032 --k 0

WP2's script refuses combinations that are not in WP2's plan (pairs, fr1 only).  Everything else is unchanged: the same
generators, seeds, stacking order and file layout.  WP2's files are not touched.
"""
import argparse
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.getcwd(), "scripts"))
import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402

single = VC.normalize_comps


def normalize_comps(comps):
    """WP2's checks, component by component"""
    out = sorted((single([c])[0] for c in comps), key=lambda c: V.STACK_ORDER.index(c[0]))
    if len({c[0] for c in out}) != len(out) or len(out) < 3:
        raise ValueError("three different kinds expected: %s" % (comps,))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=["fr1", "fr3"])
    ap.add_argument("--comp", action="append", required=True)
    ap.add_argument("--k", type=int, default=0)
    a = ap.parse_args()
    VC.normalize_comps = normalize_comps
    comps = [(c.split("=", 1)[0], float(c.split("=", 1)[1])) for c in a.comp]
    out, _ = VC.build_condition(a.scene, comps, a.k)
    ih, _ = V.input_hash(out, "fixed", a.k, a.k)
    print("CONDITION %s input_hash(fixed, seeds %d,%d) = %s" % (out, a.k, a.k, ih))


if __name__ == "__main__":
    main()
