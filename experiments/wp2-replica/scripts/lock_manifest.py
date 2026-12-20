#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2 only: PLANNED_STEPS = ("s05",) — the one campaign run list
outputs/queue/runlist_s05.json with the 164 planned runs (EXPERIMENT_PLAN §9 P2-1, X23) — and the q_low kind sets of
this plan (4 kinds fixed, 2 pose kinds so3)). Original docstring:
WP2 v2 val freeze + manifest lock (EXPERIMENT_PLAN §6.5, §6.8, §11; s04, 2026-12-02). CPU only. Runs on the hub
host (va) after every host's run records were copied there (s04_72_push_results.sh, sealed/ excluded).
  freeze-val [--ws W]     q_low per (scene, arm, kind, score type) = min q over the final val run set (§6.2), the final val
                          verdict tables, onset/collapse, (b), (c), interaction_val.csv sha256 -> outputs/val_frozen.json;
                          the final val tables are written to outputs/<scene>/report_val_frozen/ (their sha256 are in
                          val_frozen.json); a later s04_60_report.py --split val reproduces them with the frozen q_low
  lock [--ws W]           every planned run (outputs/queue/runlist_s05.json in wp2-replica) has a final ok attempt or a failures.csv
                          row; -> outputs/manifest.lock.json (run id, attempt, status, host, val metrics sha256, sealed
                          sha256 as recorded by the evaluator, input hash, slim sha256; calibration.lock + val_frozen
                          sha256), outputs/manifest/{runs.csv, runs.json, checkpoints.json}. Read-only, refuses to overwrite.
Never opens sealed/ (the sealed sha256 values come from eval/eval_record.json).
"""
import argparse
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402

PLANNED_STEPS = ("s05",)                     # wp2-replica: one campaign run list (plan §9, X23)


def completion(ws):
    """every step s06-s10 has a run list (outputs/queue/runlist_<step>.json; a step cut by the orchestrator under plan
    §9 has a run list with "runs": [] and a "cut" reason) and every planned run has a final ok attempt or a
    failures.csv row -> (planned run ids, missing run ids)"""
    planned, absent = [], []
    for st in PLANNED_STEPS:
        p = RS.outp(ws, "queue", "runlist_%s.json" % st)
        if not os.path.exists(p):
            absent.append(st)
            continue
        d = V.read_json(p)
        if not d["runs"] and not d.get("cut"):
            absent.append(st + " (empty without a cut reason)")
        planned += [r["run_id"] for r in d["runs"]]
    if absent:
        raise SystemExit("REFUSED: run lists missing for %s" % absent)
    import v2_queue as Q                                   # C7: the run list must be exactly the frozen 164-run set
    frozen = Q.runlist("s05", ws)
    if len(planned) != len(set(planned)) or sorted(planned) != sorted(frozen):
        raise SystemExit("REFUSED: runlist_s05.json is not the frozen 164-run set (n=%d unique=%d; missing %s; extra %s)" % (
            len(planned), len(set(planned)), sorted(set(frozen) - set(planned))[:10], sorted(set(planned) - set(frozen))[:10]))
    fails = failures(ws)
    missing = [r for r in planned if RS.final_attempt(R.parse_run_id(r), ws) is None and r not in fails]
    if missing:
        raise SystemExit("REFUSED: planned runs without a final ok attempt or failures.csv row: %s" % missing[:10])
    return planned


def run_set(ws, planned):
    """exact frozen run set: every planned run with its final attempt (None if failed) and status -> (list, sha256)"""
    fails = failures(ws)
    rows = []
    for rid in sorted(set(planned) | set(RS.all_run_ids(ws))):
        att = RS.final_attempt(R.parse_run_id(rid), ws)
        rows.append([rid, att, "ok" if att is not None else ("failed" if rid in fails else "missing"), rid in planned])
    return rows, V.sha256_bytes(V.canon_json(rows).encode())


def cmd_freeze(a):
    ws = a.ws
    p = RS.outp(ws, "val_frozen.json")
    if os.path.exists(p):
        raise SystemExit("REFUSED: val_frozen.json exists")
    planned = completion(ws)
    rset, rset_sha = run_set(ws, planned)                 # computed once (K8 re2 optional)
    rep = importlib.import_module("s04_60_report")
    cal = RS.load_calibration(ws)
    out = {"rule": "plan §6.2 q_low = min q over the final val run set; §6.5", "calibration_sha256": cal["_sha256"],
           "n_planned_runs": len(planned), "run_set": rset, "run_set_sha256": rset_sha,
           "q_low": {}, "scenes": {}, "created": V.now_iso(), "scripts_sha256": V.script_hashes()}
    for scene in R.SCENE_SHORT:
        sc = rep.score_scene(scene, "val", ws, cal, vf={})          # vf={} -> no q_low yet (poor pending)
        ql = {}
        for rid, r in sc["runs"].items():
            spec = R.parse_run_id(rid)
            if spec["is_clean"] or len(spec["kinds"]) != 1:
                continue
            for st, v in r["verdict"].items():
                cur = ql.setdefault(spec["arm"], {}).setdefault(spec["kind"], {}).get(st)
                ql[spec["arm"]][spec["kind"]][st] = v["q"] if cur is None else min(cur, v["q"])
        for arm in R.ARMS:                                    # every cell explicit: None = no successful repeat
            for kind in (V.SO3_KINDS if arm == "so3" else V.REPLICA_KINDS):      # wp2-replica kind sets (D1)
                for st in RS.SCORE_TYPES:
                    ql.setdefault(arm, {}).setdefault(kind, {}).setdefault(st, None)
        out["q_low"][scene] = ql
    for scene in R.SCENE_SHORT:                                      # final val tables with q_low
        sc = rep.score_scene(scene, "val", ws, cal, vf=out)
        d = rep.write_report(scene, "val", sc, ws, subdir="report_val_frozen")   # snapshot whose hashes val_frozen holds
        files = {f: V.sha256_file(os.path.join(d, f)) for f in sorted(os.listdir(d))}
        out["scenes"][scene] = {"onset_collapse": sc["onset_collapse"], "psnr_b": sc["psnr_b"], "levels": sc["levels"],
                                "report_val_sha256": files, "interaction": sc.get("interaction"),
                                "interaction_val_csv_sha256": files.get("interaction.csv")}
    sha = V.write_json(p, out, readonly=True)
    RS.append_decision({"type": "val_frozen", "sha256": sha}, ws)
    print("VAL FROZEN sha256 %s" % sha)


def planned_runs(ws):
    runs = []
    for st in PLANNED_STEPS:
        p = RS.outp(ws, "queue", "runlist_%s.json" % st)
        if os.path.exists(p):
            runs += [r["run_id"] for r in V.read_json(p)["runs"]]
    return runs


def failures(ws):
    """union of outputs/failures_<host>.csv (tool's copied to va by s04_72_push_results.sh)"""
    import v2_queue as Q
    return Q.failed_runs(ws)


def cmd_lock(a):
    ws = a.ws
    lp = RS.outp(ws, "manifest.lock.json")
    if os.path.exists(lp):
        raise SystemExit("REFUSED: manifest.lock.json exists")
    vfp = RS.outp(ws, "val_frozen.json")
    if not os.path.exists(vfp):
        raise SystemExit("REFUSED: val_frozen.json missing (freeze-val first)")
    if R.test_is_open(ws) or os.path.exists(RS.outp(ws, "test_opened.json")):
        raise SystemExit("REFUSED: test already opened")
    cal = RS.load_calibration(ws)
    vf = V.read_json(vfp)
    if vf.get("calibration_sha256") != cal["_sha256"]:
        raise SystemExit("REFUSED: val_frozen.json was made with another calibration")
    fails = failures(ws)
    planned = completion(ws)
    if run_set(ws, planned)[1] != vf.get("run_set_sha256"):
        raise SystemExit("REFUSED: the run set (ids, final attempts, statuses, plan) changed since val_frozen.json")
    for scene, d in vf["scenes"].items():                # the frozen report tables are unchanged
        rd = RS.outp(ws, scene, "report_val_frozen")
        for f, sha in d["report_val_sha256"].items():
            if not os.path.exists(os.path.join(rd, f)) or V.sha256_file(os.path.join(rd, f)) != sha:
                raise SystemExit("REFUSED: %s/report_val_frozen/%s changed since val_frozen.json" % (scene, f))
    rows, missing = [], []
    for rid in sorted(set(planned) | set(RS.all_run_ids(ws))):
        spec = R.parse_run_id(rid)
        att = RS.final_attempt(spec, ws)
        if att is None:
            if rid in planned and rid not in fails:
                missing.append(rid)
            rows.append({"run_id": rid, "status": "failed" if rid in fails else "missing", "attempt": None})
            continue
        rdir = R.run_dir(spec, att, ws)
        er = V.read_json(os.path.join(rdir, "eval", "eval_record.json"))
        if er.get("ok") is not True or R.TEST_METRICS_KEY not in (er.get("sealed_sha256") or {}):
            raise SystemExit("REFUSED: %s attempt %d: evaluator record not ok or no test-metrics hash" % (rid, att))
        meta = V.read_json(os.path.join(rdir, "run_meta.json"))
        ck = V.read_json(os.path.join(rdir, "checkpoints.json"))
        rows.append({"run_id": rid, "attempt": att, "status": "ok", "planned": rid in planned, "role": spec["role"],
                     "host": meta.get("host_key"), "slot": meta.get("slot"), "input_hash": meta.get("input_hash"),
                     "val_metrics_sha256": V.sha256_file(os.path.join(rdir, "eval", "val_metrics.json")),
                     "sealed_sha256": er.get("sealed_sha256"), "slim_sha256": ck["slim"]["sha256"],
                     "slim_path": ck["slim"]["path"]})
    if missing:
        raise SystemExit("REFUSED: planned runs without a final attempt or failures.csv row: %s" % missing[:10])
    man = {"runs": rows, "calibration_lock_sha256": V.sha256_file(RS.cal_paths(ws)[1]), "calibration_sha256": cal["_sha256"],
           "val_frozen_sha256": V.sha256_file(vfp), "rules_sha256": V.sha256_file(RS.outp(ws, "rules.json")),
           "host": V.host(), "created": V.now_iso(), "created_ns": time.time_ns()}
    md = RS.outp(ws, "manifest")
    os.makedirs(md, exist_ok=True)
    V.write_json(os.path.join(md, "runs.json"), rows)
    RS.write_csv(os.path.join(md, "runs.csv"), rows, ["run_id", "attempt", "status", "role", "host", "slot", "input_hash",
                                                      "val_metrics_sha256", "slim_sha256", "slim_path"])
    V.write_json(os.path.join(md, "checkpoints.json"), [{k: r.get(k) for k in ("run_id", "attempt", "slim_path", "slim_sha256")}
                                                        for r in rows if r["status"] == "ok"])
    sha = V.write_json(lp, man, readonly=True)
    RS.append_decision({"type": "manifest_lock", "sha256": sha, "n_runs": len(rows)}, ws)
    print("MANIFEST LOCKED %d runs sha256 %s" % (len(rows), sha))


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
