#!/usr/bin/env python
"""wp2-replica s13 (2026-12-07): plan revision V2 §6 steps 2-3 (validation freeze and lock of the fine round). CPU only.
  python scripts/s13_60_lock_v2.py freeze-val [--ws W]
        needs: the ctl gate (outputs/ctl_check_v2.json ok, hashes current), runlist_s14_ctl.json + runlist_s14.json, every
        planned V2 run with a final ok attempt or a failures row; writes the V2 validation tables of both scenes
        (s13_50_report_v2, outputs/<scene>/report_val_v2/) and outputs/val_frozen_v2.json (read-only, refuses to overwrite):
        V2 run set (ids, final attempts, statuses) + sha256, sha256 of every V2 report file, of calibration.json and of
        the coarse val_frozen.json (q_low reused, never recomputed)
  python scripts/s13_60_lock_v2.py lock [--ws W]
        needs val_frozen_v2.json with an unchanged run set and unchanged report_val_v2 files, the coarse
        manifest.lock.json; refuses once test_opened_v2.json exists; writes outputs/manifest_v2.lock.json (read-only): one
        row per planned V2 run (attempt, status, role, host, slot, input hash, val metrics sha256, the evaluator record's
        test-metrics sha256, slim sha256) + sha256 of calibration, its lock, val_frozen_v2, manifest.lock; created_ns.
The coarse val_frozen.json, manifest.lock.json, test_opened.json and their folders are only read.
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_queue as Q  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402

V2_STEPS = ("s14_ctl", "s14")
REPORT_FILES = ("scores_val.json", "levels.csv", "per_view.csv", "onset_collapse.csv", "onset_collapse.md",
                "trajectory.csv", "summary.md")


def planned_v2(ws):
    out = []
    for st in V2_STEPS:
        p = RS.outp(ws, "queue", "runlist_%s.json" % st)
        if not os.path.exists(p):
            raise SystemExit("REFUSED: outputs/queue/runlist_%s.json missing" % st)
        ids = [r["run_id"] for r in V.read_json(p)["runs"]]
        if sorted(ids) != sorted(Q.runlist(st, ws)):
            raise SystemExit("REFUSED: runlist_%s.json is not the planned V2 list" % st)
        out += ids
    return out


def run_set(ws, planned):
    fails = Q.failed_runs(ws)
    rows, missing = [], []
    for rid in sorted(planned):
        att = RS.final_attempt(R.parse_run_id(rid), ws)
        st = "ok" if att is not None else ("failed" if rid in fails else "missing")
        if st == "missing":
            missing.append(rid)
        rows.append([rid, att, st])
    return rows, V.sha256_bytes(V.canon_json(rows).encode()), missing


def report_hashes(ws, scene):
    d = RS.outp(ws, scene, V.REPORT_V2_SUBDIR % "val")
    return {f: V.sha256_file(os.path.join(d, f)) for f in REPORT_FILES if os.path.exists(os.path.join(d, f))}


def cmd_freeze(a):
    ws = a.ws
    p = RS.outp(ws, V.VAL_FROZEN_V2)
    if os.path.exists(p):
        raise SystemExit("REFUSED: %s exists" % V.VAL_FROZEN_V2)
    if os.path.exists(RS.outp(ws, V.TEST_OPENED_V2)):
        raise SystemExit("REFUSED: V2 test already opened")
    ok, why = Q.v2_ctl_gate(ws)
    if not ok:
        raise SystemExit("REFUSED: ctl gate: %s" % why)
    planned = planned_v2(ws)
    rows, rsha, missing = run_set(ws, planned)
    if missing:
        raise SystemExit("REFUSED: planned V2 runs without a final ok attempt or failures row: %s" % missing[:10])
    vf, vf_sha = RS.load_val_frozen(ws, require=True)
    cal = RS.load_calibration(ws)
    import s13_50_report_v2 as RV
    scenes = {}
    for scene in R.SCENE_SHORT:
        d, n_v2, n_other = RV.make_report(scene, "val", ws, from_freeze=True)
        files = report_hashes(ws, scene)
        if sorted(files) != sorted(REPORT_FILES):
            raise SystemExit("REFUSED: %s report files %s" % (scene, sorted(files)))
        scenes[scene] = {"report_val_v2_sha256": files, "n_v2_runs_scored": n_v2, "n_coarse_runs_scored": n_other}
    out = {"rule": "plan revision V2 §5, §6 step 2: merged-grid validation tables; calibration and q_low reused",
           "n_planned_runs": len(planned), "run_set": rows, "run_set_sha256": rsha, "scenes": scenes,
           "calibration_sha256": cal["_sha256"], "val_frozen_sha256": vf_sha,
           "ctl_check_v2_sha256": V.sha256_file(RS.outp(ws, V.CTL_CHECK_V2)), "created": V.now_iso(),
           "scripts_sha256": V.script_hashes()}
    try:
        sha = V.write_json_new(p, out)
    except FileExistsError:
        raise SystemExit("REFUSED: %s exists" % V.VAL_FROZEN_V2)
    RS.append_decision({"type": "val_frozen_v2", "sha256": sha}, ws)
    print("V2 VAL FROZEN sha256 %s" % sha)


def cmd_lock(a):
    ws = a.ws
    lp = RS.outp(ws, V.MANIFEST_V2_LOCK)
    if os.path.exists(lp):
        raise SystemExit("REFUSED: %s exists" % V.MANIFEST_V2_LOCK)
    if os.path.exists(RS.outp(ws, V.TEST_OPENED_V2)):
        raise SystemExit("REFUSED: V2 test already opened")
    vfp = RS.outp(ws, V.VAL_FROZEN_V2)
    if not os.path.exists(vfp):
        raise SystemExit("REFUSED: %s missing (freeze-val first)" % V.VAL_FROZEN_V2)
    mlp = RS.outp(ws, "manifest.lock.json")
    if not os.path.exists(mlp):
        raise SystemExit("REFUSED: coarse manifest.lock.json missing")
    vf = V.read_json(vfp)
    cal = RS.load_calibration(ws)
    if vf.get("calibration_sha256") != cal["_sha256"]:
        raise SystemExit("REFUSED: val_frozen_v2.json was made with another calibration")
    if vf.get("val_frozen_sha256") != V.sha256_file(RS.outp(ws, "val_frozen.json")):
        raise SystemExit("REFUSED: the coarse val_frozen.json changed since val_frozen_v2.json")
    planned = planned_v2(ws)
    rows0, rsha, missing = run_set(ws, planned)
    if missing or rsha != vf.get("run_set_sha256"):
        raise SystemExit("REFUSED: the V2 run set changed since val_frozen_v2.json")
    for scene, d in vf["scenes"].items():
        if report_hashes(ws, scene) != d["report_val_v2_sha256"]:
            raise SystemExit("REFUSED: %s/%s changed since val_frozen_v2.json" % (scene, V.REPORT_V2_SUBDIR % "val"))
    import importlib                                   # V2 §6 step 3: static scan for test-store reads, 0 findings
    findings, allowed = importlib.import_module(R.SCAN_MODULE).scan(HERE)
    if findings:
        raise SystemExit("REFUSED: test-store scan has %d finding(s): %s" % (len(findings), findings[:3]))
    rows = []
    for rid, att, st in rows0:
        spec = R.parse_run_id(rid)
        if not R.is_v2_spec(spec):
            raise SystemExit("REFUSED: %s is not a V2 run" % rid)
        if st != "ok":
            rows.append({"run_id": rid, "status": st, "attempt": None, "role": spec["role"]})
            continue
        rdir = R.run_dir(spec, att, ws)
        er = V.read_json(os.path.join(rdir, "eval", "eval_record.json"))
        if er.get("ok") is not True or R.TEST_METRICS_KEY not in (er.get("sealed_sha256") or {}):
            raise SystemExit("REFUSED: %s attempt %d: evaluator record not ok or no test-metrics hash" % (rid, att))
        meta = V.read_json(os.path.join(rdir, "run_meta.json"))
        ck = V.read_json(os.path.join(rdir, "checkpoints.json"))
        rows.append({"run_id": rid, "attempt": att, "status": "ok", "planned": True, "role": spec["role"],
                     "host": meta.get("host_key"), "slot": meta.get("slot"), "input_hash": meta.get("input_hash"),
                     "val_metrics_sha256": V.sha256_file(os.path.join(rdir, "eval", "val_metrics.json")),
                     "sealed_sha256": er.get("sealed_sha256"), "slim_sha256": ck["slim"]["sha256"],
                     "slim_path": ck["slim"]["path"]})
    man = {"runs": rows, "rule": "plan revision V2 §6 step 3", "calibration_sha256": cal["_sha256"],
           "calibration_lock_sha256": V.sha256_file(RS.cal_paths(ws)[1]), "val_frozen_v2_sha256": V.sha256_file(vfp),
           "manifest_lock_sha256": V.sha256_file(mlp), "scan": {"findings": 0, "allowed_mentions": len(allowed)},
           "host": V.host(), "created": V.now_iso(), "created_ns": time.time_ns()}
    try:
        sha = V.write_json_new(lp, man)
    except FileExistsError:
        raise SystemExit("REFUSED: %s exists" % V.MANIFEST_V2_LOCK)
    RS.append_decision({"type": "manifest_v2_lock", "sha256": sha, "n_runs": len(rows)}, ws)
    print("V2 MANIFEST LOCKED %d runs sha256 %s" % (len(rows), sha))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("freeze-val", "lock"):
        p = sub.add_parser(n)
        p.add_argument("--ws")
    a = ap.parse_args()
    {"freeze-val": cmd_freeze, "lock": cmd_lock}[a.cmd](a)


if __name__ == "__main__":
    main()
