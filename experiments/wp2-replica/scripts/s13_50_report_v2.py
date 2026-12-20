#!/usr/bin/env python
"""wp2-replica s13 (2026-12-07): merged-grid report tables of plan revision V2 §5. CPU only.
  python scripts/s13_50_report_v2.py --scene room0 --split val  [--ws W]
  python scripts/s13_50_report_v2.py --scene room0 --split test [--ws W]     (only after test_opened_v2.json, V2 §6)
Scores with the reviewed s04_60_report.score_scene (every main-role run of the scene merged with the coarse levels; locked
calibration; q_low from val_frozen.json, never recomputed) and writes ONLY outputs/<scene>/report_<split>_v2/ with
s04_60_report.write_report(subdir=...). Gates before writing:
  - the scored V2 runs (v2_runs.is_v2_spec) = the runs of outputs/queue/runlist_s14.json of this scene with a final ok
    attempt (v2_results.collect skips unparsable run ids silently; this catches a whitelist error), and every other scored
    run is in outputs/queue/runlist_s05.json (the coarse campaign);
  - outputs/queue/runlist_s14.json equals v2_queue.runlist("s14") (the locked levels_v2.json);
  - the merged level set of every fixed-arm kind = coarse levels + V.REPLICA_LEVELS_V2[kind] and of every so3 kind = the
    coarse levels (s04_60_report merges only levels that have a run folder; a V2 level without any run folder would
    silently change adjacency, so the report is refused instead and the orchestrator decides);
  - s04_62_verify.scores_errors in workspace mode (thresholds = locked calibration, completeness, attempts, rescore).
--split val is refused once outputs/val_frozen_v2.json exists (the frozen V2 tables are only written by s13_60 freeze-val).
The coarse report folders (report_val, report_val_frozen, report_test) are never written by this script.
"""
import argparse
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_queue as Q  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402

COARSE_REPORT_DIRS = ("report_val", "report_val_frozen", "report_test")


def subdir(split):
    d = V.REPORT_V2_SUBDIR % split
    if d in COARSE_REPORT_DIRS:                                 # never possible with the constant; kept as a guard
        raise RuntimeError("V2 report folder %s is a coarse report folder" % d)
    return d


def runlist_ids(ws, step):
    p = RS.outp(ws, "queue", "runlist_%s.json" % step)
    if not os.path.exists(p):
        raise SystemExit("REFUSED: outputs/queue/runlist_%s.json missing" % step)
    return {r["run_id"] for r in V.read_json(p)["runs"]}


def run_set_errors(sc, scene, ws):
    if sorted(runlist_ids(ws, "s14")) != sorted(Q.runlist("s14", ws)):
        return ["outputs/queue/runlist_s14.json differs from the planned V2 list"], 0, 0
    v2_plan = {r for r in runlist_ids(ws, "s14") if r.startswith(scene + "_")}
    coarse_plan = runlist_ids(ws, "s05")
    want = {r for r in v2_plan if RS.final_attempt(R.parse_run_id(r), ws) is not None}
    scored_v2 = {r for r in sc["runs"] if R.is_v2_spec(R.parse_run_id(r))}
    other = set(sc["runs"]) - scored_v2
    errs = []
    if scored_v2 != want:
        errs.append("scored V2 runs != ok runs of runlist_s14 (missing %s, extra %s)" % (
            sorted(want - scored_v2)[:5], sorted(scored_v2 - want)[:5]))
    if not other <= coarse_plan:
        errs.append("scored non-V2 runs outside runlist_s05: %s" % sorted(other - coarse_plan)[:5])
    return errs, len(scored_v2), len(other)


def level_set_errors(sc, scene):
    errs = []
    coarse = {k: [float(x) for x in V.load_levels(scene)["kinds"][k]["levels"]] for k in V.REPLICA_KINDS}
    for arm in R.ARMS:
        for kind in (V.SO3_KINDS if arm == "so3" else V.REPLICA_KINDS):
            want = sorted(set(coarse[kind]) | (set(V.REPLICA_LEVELS_V2[kind]) if arm == V.V2_ARM else set()))
            for st in RS.SCORE_TYPES:
                got = sorted(r["level"] for r in sc["levels"] if (r["arm"], r["kind"], r["score_type"]) == (arm, kind, st))
                if got != want:
                    errs.append("%s %s %s levels %s != %s" % (arm, kind, st, got, want))
    return errs


def make_report(scene, split, ws=None, from_freeze=False):
    rep = importlib.import_module("s04_60_report")
    verify = importlib.import_module("s04_62_verify")
    if split == "test" and not R.test_is_open_v2(ws):
        raise SystemExit("REFUSED: V2 test tables only after manifest_v2.lock.json + test_opened_v2.json (V2 §6)")
    if split == "val" and not from_freeze and os.path.exists(RS.outp(ws, V.VAL_FROZEN_V2)):
        raise SystemExit("REFUSED: %s exists; the frozen V2 validation tables are not rewritten" % V.VAL_FROZEN_V2)
    sc = rep.score_scene(scene, split, ws)
    errs, n_v2, n_other = run_set_errors(sc, scene, ws)
    errs += level_set_errors(sc, scene)
    cal = RS.load_calibration(ws)
    errs += verify.scores_errors({k: sc[k] for k in ("scene", "split", "calibration_sha256", "val_frozen_sha256",
                                                      "thresholds_used", "runs")}, cal, ws=ws, workspace=True)
    if errs:
        raise SystemExit("REFUSED: %s" % errs[:5])
    d = rep.write_report(scene, split, sc, ws, subdir=subdir(split))
    return d, n_v2, n_other


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", choices=R.SCENE_SHORT, required=True)
    ap.add_argument("--split", choices=("val", "test"), required=True)
    ap.add_argument("--ws")
    a = ap.parse_args()
    d, n_v2, n_other = make_report(a.scene, a.split, a.ws)
    print("V2 REPORT %s %s -> %s (%d V2 runs + %d coarse runs)" % (a.scene, a.split, d, n_v2, n_other))


if __name__ == "__main__":
    main()
