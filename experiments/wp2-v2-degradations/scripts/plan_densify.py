#!/usr/bin/env python
"""WP2 v2 densify round planner (EXPERIMENT_PLAN §7.2, S02-3; s04, 2026-12-02). CPU only.
  python scripts/plan_densify.py --scene fr3 [--kind K] [--ws W] [--dry-run]   (--kind: one kind, campaign mode V1 ->
                                                       outputs/<scene>/densify/densify_plan_<scene>_<kind>.json)
From the coarse grid (6 levels x k in {0, 1}, fixed arm, primary score = aligned) scored on val with the LOCKED
calibration (§6.3 votes), compute per kind the frozen pseudocode (v2_score.densify_kind) and write
outputs/<scene>/densify_plan_<scene>.json + one decisions.jsonl line per kind. Only coarse repeats k 0/1 enter the
verdicts; (level, k) dedupe against every existing run directory of the kind; input-hash dedupe where the condition exists
(otherwise the queue refuses identical inputs at run time). <= 6 runs per kind. Refuses to overwrite.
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


def coarse_verdicts(scene, kind, ws, cal, arm="fixed", st=RS.PRIMARY, ks=(0, 1)):
    """-> levels, verdicts (6), realized lists, k-lists; votes over the successful coarse repeats k in ks"""
    lv = [float(x) for x in V.load_levels(scene)["kinds"][kind]["levels"]]
    thr = RS.thresholds(cal, scene, arm, st)
    clean = RS.clean_tables_from_cal(cal, scene, arm, st)
    views = thr["views"]
    verdicts, realized, ok_k = [], [], []
    for level in lv:
        classes, real, kk = [], [], []
        for k in ks:
            spec = R.make_spec(scene, [(kind, level)], k, arm)
            att = RS.final_attempt(spec, ws)
            if att is None:
                continue
            tab = RS.val_tables(spec, att, ws)[0][st]
            v = SC.run_verdict(tab, clean, views, thr)
            classes.append(v["class"])
            real.append(RS.realized_of(RS.run_meta(spec, att, ws), kind))
            kk.append(k)
        verdicts.append(SC.vote(classes)["verdict"])
        realized.append(real)
        ok_k.append(kk)
    return lv, verdicts, realized, ok_k


def existing_lk(scene, kind, ws, arm="fixed"):
    done = set()
    for it in RS.collect(ws, scene, role="main"):
        s = it["spec"]
        if s["arm"] == arm and s["kinds"] == [kind] and it["attempts"]:
            done.add((float(s["comps"][0][1]), s["k"]))
    return done


def hash_fn(scene, kind, ws=None, arm="fixed"):
    """input hash of (level, k): the hash RECORDED in the run's run_meta.json when the run exists (any attempt, in the
    results workspace ws), else computed from the condition files (always data/ of this workspace) when every file
    exists, else None (the queue refuses identical inputs again at run time, plan §7.1)"""
    def h(level, k):
        spec = R.make_spec(scene, [(kind, level)], k, arm)
        for att in reversed(R.attempts(spec, ws)):
            p = os.path.join(R.run_dir(spec, att, ws), "run_meta.json")
            if os.path.exists(p) and V.read_json(p).get("input_hash"):
                return V.read_json(p)["input_hash"]
        cond = os.path.join(V.WS, spec["cond_rel"])
        if not os.path.exists(os.path.join(cond, "CONDITION_MANIFEST.json")):
            return None
        try:
            return V.input_hash(cond, arm, k, k)[0]
        except (OSError, KeyError, ValueError):
            return None                                     # e.g. image-kind training images pruned (plan §8.4)
    return h


def plan_kind(scene, kind, ws=None, cal=None):
    """plan §7.2 for one kind (plan revision V1: run as soon as the kind's 12 coarse runs are final) -> plan dict"""
    cal = cal or RS.load_calibration(ws)
    L = V.load_levels(scene)
    lv, verdicts, realized, ok_k = coarse_verdicts(scene, kind, ws, cal)
    l0 = float(L["kinds"][kind]["l0"])
    d = SC.densify_kind(kind, lv, verdicts, realized, l0, done=existing_lk(scene, kind, ws),
                        input_hash=hash_fn(scene, kind, ws))
    d.update(levels=lv, realized=realized, k_ok=ok_k, l0=l0)
    return {"scene": scene, "kind": kind, "rule": "EXPERIMENT_PLAN §7.2 (fixed arm, primary score aligned, coarse k 0/1)",
            "calibration_sha256": cal["_sha256"], "plan": d,
            "runs": [R.make_run_id(scene, [(kind, level)], k, "fixed") for level, k in d["runs"]],
            "created": V.now_iso(), "scripts_sha256": V.script_hashes()}


def write_kind_plan(res, ws=None):
    """outputs/<scene>/densify/densify_plan_<scene>_<kind>.json (read-only, once) + decisions.jsonl line -> sha256"""
    p = RS.outp(ws, res["scene"], "densify", "densify_plan_%s_%s.json" % (res["scene"], res["kind"]))
    if os.path.exists(p):
        raise RuntimeError("%s exists" % p)
    sha = V.write_json(p, res, readonly=True)
    d = res["plan"]
    RS.append_decision({"type": "densify", "scene": res["scene"], "kind": res["kind"], "V": d["V"], "jS": d["jS"],
                        "jD": d["jD"], "mid": d["mid"], "mid_reason": d["mid_reason"], "runs": d["runs"],
                        "stop": d["stop"], "dropped": d["dropped"], "plan_sha256": sha}, ws)
    return sha


def plan_scene(scene, ws=None, cal=None):
    cal = cal or RS.load_calibration(ws)
    L = V.load_levels(scene)
    res = {"scene": scene, "rule": "EXPERIMENT_PLAN §7.2 (fixed arm, primary score aligned, coarse k 0/1)",
           "calibration_sha256": cal["_sha256"], "kinds": {}, "runs": [], "created": V.now_iso(),
           "scripts_sha256": V.script_hashes()}
    for kind in V.KINDS:
        lv, verdicts, realized, ok_k = coarse_verdicts(scene, kind, ws, cal)
        l0 = float(L["kinds"][kind]["l0"])
        d = SC.densify_kind(kind, lv, verdicts, realized, l0, done=existing_lk(scene, kind, ws),
                            input_hash=hash_fn(scene, kind, ws))
        d.update(levels=lv, realized=realized, k_ok=ok_k, l0=l0)
        res["kinds"][kind] = d
        for level, k in d["runs"]:
            res["runs"].append(R.make_run_id(scene, [(kind, level)], k, "fixed"))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", choices=R.SCENE_SHORT, required=True)
    ap.add_argument("--kind", choices=V.KINDS, help="one kind (campaign mode, plan revision V1)")
    ap.add_argument("--ws")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.kind:
        res = plan_kind(a.scene, a.kind, a.ws)
        d = res["plan"]
        print("%-12s V=%s jS=%s jD=%s mid=%s runs=%s | %s" % (a.kind, d["V"], d["jS"], d["jD"], d["mid"], d["runs"], d["stop"]))
        if not a.dry_run:
            print("written sha256 %s" % write_kind_plan(res, a.ws))
        return
    res = plan_scene(a.scene, a.ws)
    for kind, d in res["kinds"].items():
        print("%-12s V=%s jS=%s jD=%s mid=%s runs=%s | %s" % (kind, d["V"], d["jS"], d["jD"], d["mid"], d["runs"], d["stop"]))
    print("total densify runs: %d" % len(res["runs"]))
    if a.dry_run:
        return
    p = RS.outp(a.ws, a.scene, "densify_plan_%s.json" % a.scene)
    if os.path.exists(p):
        raise SystemExit("REFUSED: %s exists" % p)
    sha = V.write_json(p, res, readonly=True)
    for kind, d in res["kinds"].items():
        RS.append_decision({"type": "densify", "scene": a.scene, "kind": kind, "V": d["V"], "jS": d["jS"], "jD": d["jD"],
                            "mid": d["mid"], "mid_reason": d["mid_reason"], "runs": d["runs"], "stop": d["stop"],
                            "dropped": d["dropped"], "plan_sha256": sha}, a.ws)
    print("written %s sha256 %s" % (p, sha))


if __name__ == "__main__":
    main()
