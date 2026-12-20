#!/usr/bin/env python
"""WP2 v2 verifiers with exit codes (EXPERIMENT_PLAN §4.7 #4, §6.5, §10 s04 negative controls; s04, 2026-12-02). CPU only.
  scores  <scores.json> [--ws W | --calibration C --lock L]   thresholds used = calibration.json values (never recomputed on
                                                              test), classes consistent with q and q_min, poor rule
  calibration [--ws W | --calibration C --lock L]             calibration.json matches its lock (one changed bit -> exit 1);
                                                              with --ws also rules.json; --calibration/--lock = fixture mode
                                                              (negative controls), calibration vs lock only
  argv    --run R --attempt N --scale S -- <ns-train argv>    config whitelist on the command line (+ seeds = k)
  config  --run R --attempt N --scale S <config.yml> [--reference REF]   config.yml checks (seeds, arm, data, options)
  sampler --slot S -- <nvidia-smi argv>                       VRAM sampler queries the slot's physical GPU
  quartet <cells.json> --m-range X                            interaction on quartets (clean seed != k -> exit 1)
Exit 0 = passes, 1 = detected violation, 2 = usage error.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402
import v2_score as SC  # noqa: E402


def scores_errors(scores, cal, ws=None, workspace=True):
    """every threshold used equals the locked calibration's value; each run's class follows q >= q_min; poor <=> degraded
    and m <= c_poor and q <= q_low + w with q_low = val_frozen's value (both directions); with rescore and a workspace,
    q and m are recomputed from the run's metric table (val: eval/val_metrics.json; test: authenticated opened copy)"""
    errs = []
    vf = None
    if workspace:
        try:
            vf, vsha = RS.load_val_frozen(ws)
        except RuntimeError as e:
            errs.append(str(e))
            vsha = None
        if scores.get("val_frozen_sha256") != vsha:           # None before the freeze on both sides
            errs.append("scores used val_frozen %s, current is %s" % (scores.get("val_frozen_sha256"), vsha))
        # completeness: every successful main-role run of the scene, both score types, every arm/score-type group
        want_runs = {it["spec"]["run_id"] for it in RS.collect(ws, scores["scene"], role="main") if it["final"] is not None}
        if set(scores["runs"]) != want_runs:
            errs.append("scored run set differs: missing %s, extra %s" % (sorted(want_runs - set(scores["runs"]))[:5],
                                                                         sorted(set(scores["runs"]) - want_runs)[:5]))
        want_groups = {"%s/%s" % (arm, st) for arm in R.ARMS for st in RS.SCORE_TYPES}
        if set(scores["thresholds_used"]) != want_groups:
            errs.append("threshold groups %s != %s" % (sorted(scores["thresholds_used"]), sorted(want_groups)))
        for rid, r in scores["runs"].items():
            if set(r["verdict"]) != set(RS.SCORE_TYPES):
                errs.append("%s score types %s" % (rid, sorted(r["verdict"])))
            sp = R.parse_run_id(rid)
            if r.get("run_id") != rid or r.get("arm") != sp["arm"] or r.get("attempt") != RS.final_attempt(sp, ws):
                errs.append("%s record identity/attempt (%r, %r, a%r) != key / arm / final attempt a%r" % (
                    rid, r.get("run_id"), r.get("arm"), r.get("attempt"), RS.final_attempt(sp, ws)))
    for key, used in scores["thresholds_used"].items():
        if set(used) != set(SC.GLOBAL_THRESHOLDS):
            errs.append("%s threshold keys %s" % (key, sorted(used)))
    if scores.get("calibration_sha256") != cal["_sha256"]:
        errs.append("scores computed with calibration %s, locked is %s" % (scores.get("calibration_sha256"), cal["_sha256"]))
    scene = scores["scene"]
    for key, used in scores["thresholds_used"].items():
        arm, st = key.split("/")
        ref = RS.thresholds(cal, scene, arm, st)
        for k in SC.GLOBAL_THRESHOLDS:
            if used.get(k) != ref.get(k):
                errs.append("%s %s used %r != calibration %r" % (key, k, used.get(k), ref.get(k)))
    for rid, r in scores["runs"].items():
        for st, v in r["verdict"].items():
            ref = RS.thresholds(cal, scene, r["arm"], st)
            if set(v["thresholds_used"]) != set(SC.GLOBAL_THRESHOLDS):
                errs.append("%s/%s threshold keys %s" % (rid, st, sorted(v["thresholds_used"])))
            for k in SC.GLOBAL_THRESHOLDS:
                if v["thresholds_used"].get(k) != ref.get(k):
                    errs.append("%s/%s threshold %s %r != calibration %r" % (rid, st, k, v["thresholds_used"].get(k), ref.get(k)))
            want = "stable" if v["q"] >= ref["q_min"] else "degraded"
            if v["class"] != want:
                errs.append("%s/%s class %s, q=%r vs q_min=%r -> %s" % (rid, st, v["class"], v["q"], ref["q_min"], want))
            if workspace:                                  # q_low must be val_frozen's value (or None before the freeze)
                spec = R.parse_run_id(rid)
                ql = None
                if vf is not None and len(spec["kinds"]) == 1 and not spec["is_clean"]:
                    ql = (((vf.get("q_low") or {}).get(scene) or {}).get(r["arm"]) or {}).get(spec["kind"], {}).get(st)
            else:                                          # stand-alone file check (negative controls): rule only
                ql = v.get("q_low_used")
            if v.get("q_low_used") != ql and not v.get("loo"):
                errs.append("%s/%s q_low_used %r != val_frozen %r" % (rid, st, v.get("q_low_used"), ql))
            if v.get("loo"):
                want_poor = None
            elif v["class"] == "stable":
                want_poor = False
            elif ql is None:
                want_poor = None
            else:
                want_poor = bool(v["m_ssim"] <= ref["c_poor"] and v["q"] <= ql + ref["w"])
            if v["poor"] != want_poor:
                errs.append("%s/%s poor %r, rule gives %r" % (rid, st, v["poor"], want_poor))
    if workspace:
        errs += rescore_errors(scores, cal, ws)
    return errs


def rescore_errors(scores, cal, ws):
    """recompute q and mean SSIM of every run from its metric table and the stored clean tables (val) / authenticated
    opened clean copies (test) and compare with the scores file"""
    import importlib
    rep = importlib.import_module("s04_60_report")
    errs = []
    scene, split = scores["scene"], scores["split"]
    views = rep.split_views(scene, split)
    cache = {}
    for rid, r in scores["runs"].items():
        spec = R.parse_run_id(rid)
        tabs = rep.tables_for(spec, r["attempt"], split, ws)
        for st, v in r["verdict"].items():
            key = (r["arm"], st)
            if key not in cache:
                cache[key] = rep.clean_refs(cal, scene, r["arm"], st, split, ws)
            thr = RS.thresholds(cal, scene, r["arm"], st)
            w = (SC.clean_loo_verdict(tabs[st], cache[key], spec["k"], views, thr) if spec["is_clean"]
                 else SC.run_verdict(tabs[st], cache[key], views, thr))
            if abs(w["q"] - v["q"]) > 1e-12 or abs(w["m_ssim"] - v["m_ssim"]) > 1e-12:
                errs.append("%s/%s rescored q/m %r/%r != file %r/%r" % (rid, st, w["q"], w["m_ssim"], v["q"], v["m_ssim"]))
    return errs


def load_cal(a):
    if a.calibration:
        return RS.load_calibration(path=a.calibration, lock=a.lock)
    return RS.load_calibration(a.ws)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scores")
    p.add_argument("scores")
    for q in (p, sub.add_parser("calibration")):
        q.add_argument("--ws")
        q.add_argument("--calibration")
        q.add_argument("--lock")
    for name in ("argv", "config"):
        q = sub.add_parser(name)
        q.add_argument("--run", required=True)
        q.add_argument("--attempt", type=int, required=True)
        q.add_argument("--scale", type=float, required=True)
        if name == "config":
            q.add_argument("config")
            q.add_argument("--reference")
        else:
            q.add_argument("argv", nargs=argparse.REMAINDER)
    q = sub.add_parser("sampler")
    q.add_argument("--slot", required=True)
    q.add_argument("argv", nargs=argparse.REMAINDER)
    q = sub.add_parser("quartet")
    q.add_argument("cells")
    q.add_argument("--m-range", type=float, required=True)
    a = ap.parse_args()
    errs = []
    try:
        if a.cmd == "scores":
            errs = scores_errors(V.read_json(a.scores), load_cal(a), ws=a.ws, workspace=not a.calibration)
        elif a.cmd == "calibration":
            c = load_cal(a)
            print("calibration OK sha256=%s%s" % (c["_sha256"], " (fixture mode: calibration.json vs its lock only; "
                                                  "rules.json not verified)" if a.calibration else " (with rules.json)"))
        elif a.cmd == "argv":
            argv = a.argv[1:] if a.argv and a.argv[0] == "--" else a.argv
            errs = R.argv_violations(argv, R.parse_run_id(a.run), a.attempt, a.scale)
        elif a.cmd == "config":
            ref = R.load_config_yaml(a.reference) if a.reference else None
            errs, diff = R.config_violations(R.load_config_yaml(a.config), R.parse_run_id(a.run), a.attempt, a.scale, ref)
        elif a.cmd == "sampler":
            argv = a.argv[1:] if a.argv and a.argv[0] == "--" else a.argv
            errs = R.sampler_violations(argv, a.slot)
        elif a.cmd == "quartet":
            raw = V.read_json(a.cells)
            cells = {n: {int(k): {"clean": tuple(q["clean"]), "A": q["A"], "B": q["B"], "AB": q["AB"]} for k, q in c.items()}
                     for n, c in raw.items()}
            res = SC.interaction(cells, a.m_range)
            print(json.dumps(V._jsonable(res), indent=1))
    except (RuntimeError, SC.ScoringError, PermissionError, ValueError, KeyError) as e:
        errs = ["%s: %s" % (type(e).__name__, e)]
    if errs:
        print("VIOLATION (%d):\n  %s" % (len(errs), "\n  ".join(str(e) for e in errs[:20])))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
