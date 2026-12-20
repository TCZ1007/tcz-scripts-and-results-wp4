#!/usr/bin/env python
"""WP2 v2 fr1 joint-axes planner (EXPERIMENT_PLAN §7.4, S02-16; s04, 2026-12-02). CPU only.
  python scripts/plan_joint.py [--ws W] [--dry-run]
For each axis kind of the three pairs (pose_rot x blur, pose_trans x blur, exposure x noise), the fr1 fixed-arm COARSE
verdicts (primary score, locked calibration, coarse k 0/1) give (low, high) by v2_score.joint_axis: (l[jS], l[jD]) /
(l[jD-1], l[jD]) flagged 'no tolerated level' (jD = 0 -> l[0], l[1]) / (l[4], l[5]) flagged 'no degraded level'.
-> outputs/fr1/joint_axes.json: axes, the 24 joint runs (3 pairs x 2x2 x k 0/1), and per quartet whether its single
coarse runs exist (a missing single run makes that k's quartet incomplete; no run is added). decisions.jsonl line.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402
import v2_score as SC  # noqa: E402
from plan_densify import coarse_verdicts  # noqa: E402


def plan(ws=None, cal=None):
    cal = cal or RS.load_calibration(ws)
    axes = {}
    for kind in sorted({k for p in V.JOINT_PAIRS for k in p}):
        lv, verdicts, realized, ok_k = coarse_verdicts("fr1", kind, ws, cal)
        lo, hi, flag = SC.joint_axis(lv, verdicts)
        axes[kind] = {"low": lo, "high": hi, "flag": flag, "coarse_verdicts": verdicts, "levels": lv, "k_ok": ok_k}
    pairs, runs = [], []
    for A, B in V.JOINT_PAIRS:
        quart = {}
        for ia in ("low", "high"):
            for ib in ("low", "high"):
                la, lb = axes[A][ia], axes[B][ib]
                for k in (0, 1):
                    rid = R.make_run_id("fr1", [(A, la), (B, lb)], k, "fixed")
                    runs.append(rid)
                    singles = {x: RS.final_attempt(R.make_spec("fr1", [(x, l)], k, "fixed"), ws) is not None
                               for x, l in ((A, la), (B, lb))}
                    clean = RS.final_attempt(R.make_spec("fr1", [], k, "fixed"), ws) is not None
                    quart["%s_%s_k%d" % (ia, ib, k)] = {"joint_run": rid, "singles_ok": singles, "clean_ok": clean,
                                                        "complete_inputs": all(singles.values()) and clean}
        pairs.append({"kinds": [A, B], "axes": {A: axes[A], B: axes[B]}, "quartets": quart})
    return {"scene": "fr1", "rule": "EXPERIMENT_PLAN §7.4 (coarse fixed-arm verdicts, primary score)",
            "calibration_sha256": cal["_sha256"], "axes": axes, "pairs": pairs, "runs": runs, "created": V.now_iso(),
            "scripts_sha256": V.script_hashes()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    res = plan(a.ws)
    for k, v in res["axes"].items():
        print("%-10s low=%s high=%s (%s) verdicts=%s" % (k, v["low"], v["high"], v["flag"], v["coarse_verdicts"]))
    print("joint runs: %d" % len(res["runs"]))
    if a.dry_run:
        return
    p = RS.outp(a.ws, "fr1", "joint_axes.json")
    if os.path.exists(p):
        raise SystemExit("REFUSED: %s exists" % p)
    sha = V.write_json(p, res, readonly=True)
    RS.append_decision({"type": "joint_axes", "axes": {k: [v["low"], v["high"], v["flag"], v["coarse_verdicts"]]
                                                       for k, v in res["axes"].items()},
                        "runs": res["runs"], "quartets_complete_inputs": {
                            "%s__%s" % tuple(p["kinds"]): {q: d["complete_inputs"] for q, d in p["quartets"].items()}
                            for p in res["pairs"]}, "sha256": sha}, a.ws)
    print("written %s sha256 %s" % (p, sha))


if __name__ == "__main__":
    main()
