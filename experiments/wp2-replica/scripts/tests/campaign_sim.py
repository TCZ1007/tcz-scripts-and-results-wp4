#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2: va-only campaign of plan §7/§10 — no tool slot, cross-host,
densify or joint; the oracle and invariants check the 164-run campaign: clean refs -> calibration -> coarse grid -> so3
pairs after their partners, one run list s05 (X23)). Original docstring:
WP2 v2 campaign dry run on synthetic metrics (plan revision V1; s04, 2026-12-02). CPU only, temp workspace.
Used by tests/test_offline_b.py and `s04_71_campaign.py simulate`. The real feeder rules run (check-clean, calibrate,
crosshost, plan_densify per kind, plan_joint) on synthetic run records; runs take 360 (va) / 600 (tool) time units.
Synthetic SSIM: clean refs 0.85 + 0.002 * ((view + k) % 3) (cross-host refs (view + 2k) % 3); single-kind runs clean-like
below coarse index 2.5 (log-interpolated for densify levels), else 0.84 - 0.02 * index; joint runs 0.80.
run_simulation() returns the event log, the final state and the invariant checks.
"""
import math
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import numpy as np  # noqa: E402

import v2_campaign as C  # noqa: E402
import v2_common as V  # noqa: E402
import v2_queue as Q  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402

DUR = {"va": 360.0}
_VIEWS = {}


def views(sc):
    if sc not in _VIEWS:
        _VIEWS[sc] = [f["rgb"] for f in V.load_scene(sc)["by_split"]["val"]]
    return _VIEWS[sc]


def level_index(sc, kind, lv):
    L = [float(x) for x in V.load_levels(sc)["kinds"][kind]["levels"]]
    if lv <= L[0]:
        return 0.0
    for j in range(5):
        if L[j] <= lv <= L[j + 1]:
            return j + (math.log(lv) - math.log(L[j])) / (math.log(L[j + 1]) - math.log(L[j]))
    return 5.0


def ssim_fn(spec):
    k = spec["k"]
    if spec["is_clean"]:
        if spec["role"] == "xhost":
            return lambda i: 0.85 + 0.002 * ((i + 2 * k) % 3)
        return lambda i: 0.85 + 0.002 * ((i + k) % 3)
    if len(spec["kinds"]) == 2:
        return lambda i: 0.80
    kind, lv = spec["comps"][0]
    j = level_index(spec["scene"], kind, float(lv))
    if j < 2.5:
        return lambda i: 0.85 + 0.002 * ((i + k) % 3)
    return lambda i: 0.84 - 0.02 * j


def write_run(ws, rid, host, ok=True, cat=None):
    sp = R.parse_run_id(rid)
    att = (max(R.attempts(sp, ws)) + 1) if R.attempts(sp, ws) else 1
    d = R.run_dir(sp, att, ws)
    os.makedirs(os.path.join(d, "eval"), exist_ok=True)
    f = ssim_fn(sp)
    vs = views(sp["scene"])
    tab = {v: {"ssim": f(i), "psnr": 10 + 20 * f(i), "lpips": 1 - f(i), "mae": 0.1 + (0.9 - f(i)), "rmse": 0.15,
               "absrel": 0.05, "cov": 0.9} for i, v in enumerate(vs)}
    summ = {"psnr_mean": float(np.mean([tab[v]["psnr"] for v in vs])), "cov_mean": 0.9, "rgb_shift_median_px": 0.5,
            "depth_ratio_median_pooled": 1.01, "nonfinite": {"ssim": 0, "psnr": 0, "lpips": 0}}
    V.write_json(os.path.join(d, "eval", "val_metrics.json"),
                 {"views": vs, "score_types": {"aligned": tab, "unaligned": "same as aligned (A = I exactly)"},
                  "aligned_is_unaligned": True, "summary": {"aligned": summ}})
    V.write_json(os.path.join(d, "eval", "eval_record.json"), {"ok": ok, "sealed_sha256": {R.TEST_METRICS_KEY: "x"}})
    V.write_json(os.path.join(d, "checkpoints.json"), {"slim": {"sha256": "s", "path": "p"}})
    V.write_json(os.path.join(d, "status.json"), {"ok": ok, "failure_category": cat})
    real = {kd: {"request": lv, "l_hat": lv * 1.05} for kd, lv in sp["comps"]}
    V.write_json(os.path.join(d, "run_meta.json"), {"seeds": sp["seeds"], "host_key": host, "levels_realized": real,
                                                    "input_hash": "h_" + rid, "post": {"n_gaussians": 100000}})
    return att


_COARSE = {}


def _coarse(sc, kind):
    if (sc, kind) not in _COARSE:                       # read levels.json directly (independent of v2_queue's cache)
        _COARSE[(sc, kind)] = [float(x) for x in V.read_json(V.P(sc, "levels.json"))["kinds"][kind]["levels"]]
    return _COARSE[(sc, kind)]


def sem_stage(rid):
    """C9a: the stage from the run's own semantics (plan §7: clean refs > coarse fixed > so3 pairs), never from the
    production todo metadata -> (number, name)"""
    sp = R.parse_run_id(rid)
    if sp["is_clean"]:
        return 0, "clean"
    return (1, "coarse") if sp["arm"] == "fixed" else (2, "so3")


def oracle(state, slot):
    """independent re-implementation of the claim rule (va only): the todo run with the smallest (semantic stage,
    run_id)"""
    if state["stop"] or state["ended"]:
        return None
    cands = [(sem_stage(rid)[0], rid) for rid in state["todo"] if R.parse_run_id(rid)["role"] == "main"]
    return min(cands)[1] if cands else None


def run_simulation(fail_runs=(), check_fail_run=None, keep=False, clean_check_fail=False, stop_run=None):
    ws = tempfile.mkdtemp(prefix="v2_campaign_sim_")
    os.makedirs(os.path.join(ws, "outputs"))
    try:
        C.init(ws, require_s05=False)                 # s05 gate tested separately (t32)

        def run_fn(rid, slot):
            host = R.SLOTS[slot]["host"]
            sp = R.parse_run_id(rid)
            if rid == stop_run:                                  # the REAL process_run with a full disk (running gate)
                hooks_ = {"make": lambda sp_: (True, ""), "input_hash": lambda sp_: None, "known_hashes": lambda sp_: {},
                          "free": lambda: 10.0, "run": None, "partner_ok": lambda sp_: True}
                return Q.process_run(rid, slot, host, hooks_, ws)
            if rid == check_fail_run:
                write_run(ws, rid, host, ok=False, cat="check")
                return ("stop", "check failure in attempt 1 (plan §8.5: stop and report)")
            if rid in fail_runs:
                write_run(ws, rid, host, ok=False, cat="other")
                write_run(ws, rid, host, ok=False, cat="other")
                Q.append_failure({"run_id": rid, "attempts": 2, "categories": ["other", "other"], "host": host,
                                  "slot": slot, "time": V.now_iso()}, ws)
                return ("failed", ["other", "other"])
            write_run(ws, rid, host)
            return ("ok", "attempt 1")

        hooks = C.real_feed_hooks(ws)
        if clean_check_fail:
            hooks["check_clean"] = lambda: False
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            ev = C.simulate(ws, run_fn, DUR, hooks, oracle=oracle)
        state = V.read_json(C.state_path(ws))
        inv = invariants(ev, state, ws)
        summary = {"n_claims": len(state["claims"]), "n_done": len(state["done"]), "todo": len(state["todo"]),
                   "ended": state["ended"], "stop": state["stop"], "tool_claims": sum(1 for c in state["claims"]
                                                                                      if c["host"] != "va"),
                   "sim_time_units": max([e[1] for e in ev if e[0] == "complete"] or [0]), "invariants": inv,
                   "invariants_ok": all(v is True for v in inv.values()), "workspace": ws if keep else None}
        return {"events": ev, "state": state, "summary": summary, "ws": ws}
    finally:
        if not keep:
            V.make_writable_tree(ws)
            shutil.rmtree(ws, ignore_errors=True)


def invariants(ev, s, ws):
    claims = [e for e in ev if e[0] == "claim"]
    comps = {e[3]: e for e in ev if e[0] == "complete"}
    feeds = [e for e in ev if e[0] == "feed"]
    t_cal = min([e[1] for e in feeds if "calibration" in e[2]] or [float("inf")])
    inv = {}
    mm = [e for e in ev if e[0] == "oracle_mismatch"]
    inv["every_claim_matches_independent_oracle"] = not mm or mm[:3]
    inv["va_slots_only"] = all(e[2] in ("va_gpu6", "va_gpu7") for e in claims) and all(c["host"] == "va" for c in s["claims"])
    first_claim = {}
    for e in claims:
        first_claim.setdefault(e[3], e[1])
    inv["stage_membership_semantic"] = [c["run_id"] for c in s["claims"] if c["stage"] != sem_stage(c["run_id"])[1]] or True
    inv["coarse_after_calibration"] = all(first_claim[c["run_id"]] >= t_cal for c in s["claims"] if c["stage"] == "coarse")
    so3_bad = []
    for e in claims:
        sp = R.parse_run_id(e[3])
        if sp["arm"] == "so3" and not sp["is_clean"]:
            partner = R.make_run_id(sp["scene"], sp["comps"], sp["k"], "fixed")
            if partner not in comps or comps[partner][1] > e[1] or comps[partner][4] != "ok":
                so3_bad.append(e[3])
    inv["so3_after_partner"] = not so3_bad or so3_bad
    clean_ids = [r for r in Q.runlist("s05") if R.parse_run_id(r)["is_clean"]]
    va_first = [e for e in claims if e[1] == 0.0]
    inv["first_claim_va_gpu6_min_key"] = bool(va_first) and va_first[0][2] == "va_gpu6" and va_first[0][3] == min(clean_ids)
    import json as _json
    dec = [_json.loads(l) for l in open(RS.outp(ws, "decisions.jsonl"))] if os.path.exists(RS.outp(ws, "decisions.jsonl")) else []

    def final_dir(r):                                  # independent of v2_results/v2_campaign: list attempts directly
        sp = R.parse_run_id(r)
        base = os.path.join(ws, "outputs", sp["scene"], "runs", r)
        atts = sorted((int(x[1:]) for x in os.listdir(base) if x.startswith("a")), reverse=True) if os.path.isdir(base) else []
        for a in atts:
            st = os.path.join(base, "a%d" % a, "status.json")
            if os.path.exists(st) and _json.load(open(st)).get("ok") is True:
                return os.path.join(base, "a%d" % a)
        return None

    def vsha(r):
        d = final_dir(r)
        return V.sha256_bytes(open(os.path.join(d, "eval", "val_metrics.json"), "rb").read()) if d else None

    def ihash(r):
        d = final_dir(r)
        return _json.load(open(os.path.join(d, "run_meta.json")))["input_hash"] if d else None

    def fsha(p):
        return V.sha256_bytes(open(p, "rb").read()) if p and os.path.exists(p) else None

    # independent expected coarse / so3 lists (levels.json read directly, plan §10)
    exp_coarse = sorted(R.make_run_id(sc, [(kd, lv)], k, "fixed") for sc in R.SCENE_SHORT for kd in V.REPLICA_KINDS
                        for lv in _coarse(sc, kd) for k in (0, 1))
    exp_so3 = sorted(R.make_run_id(sc, [(kd, lv)], k, "so3") for sc in R.SCENE_SHORT for kd in V.SO3_KINDS
                     for lv in _coarse(sc, kd) for k in (0, 1))
    if s["fired"]["calibration"]:
        cal = [d for d in dec if d["type"] == "campaign_calibration_locked"]
        refs = [R.make_run_id(sc, [], k, arm) for sc in R.SCENE_SHORT for k in range(5) for arm in R.ARMS]
        cp, lp = RS.cal_paths(ws)
        inv["audit_calibration"] = len(cal) == 1 and cal[0]["inputs"] == {r: vsha(r) for r in refs} and \
            all(cal[0]["inputs"].values()) and cal[0]["calibration_sha256"] == fsha(cp) and \
            cal[0]["calibration_lock_sha256"] == fsha(lp) and sorted(cal[0]["coarse_runs"]) == exp_coarse
        so3d = [d for d in dec if d["type"] == "campaign_so3_pairs"]
        so3_runs = [r for d in so3d for r in d["runs"]]
        inv["audit_so3"] = sorted(so3_runs) == sorted(s["fired"]["so3"]) and len(so3_runs) == len(set(so3_runs)) and all(
            d["inputs"] == {p_: ihash(p_) for p_ in (R.make_run_id(R.parse_run_id(r)["scene"], R.parse_run_id(r)["comps"],
                                                                 R.parse_run_id(r)["k"], "fixed") for r in d["runs"])}
            and all(d["inputs"].values()) for d in so3d)
        inv["no_densify_joint_crosshost_decisions"] = not [d for d in dec if d["type"] in (
            "campaign_densify_enqueued", "campaign_joint_enqueued", "campaign_crosshost")]
        prog = open(os.path.join(C.cdir(ws), "progress.txt")).read()
        need = ["INIT campaign", "FEED calibration locked"] + (["END campaign"] if s["ended"] else [])
        inv["audit_progress_log"] = all(x in prog for x in need) and prog.count("so3 pair run(s) enqueued") == len(so3d) \
            and "densify" not in prog and "cross-host" not in prog and "joint" not in prog
    if not s["stop"]:
        rl = os.path.join(Q.qdir(ws), "runlist_s05.json")
        rl_runs = [x["run_id"] for x in _json.load(open(rl))["runs"]] if os.path.exists(rl) else []
        inv["expected_counts_164"] = len(s["done"]) == 164 and sorted(s["fired"]["so3"]) == exp_so3
        inv["all_runs_final"] = s["ended"] and not s["todo"] and not s["claimed"] and len(s["done"]) == 164
        inv["runlist_s05_164"] = len(rl_runs) == 164 and len(set(rl_runs)) == 164 and \
            sorted(rl_runs) == sorted(clean_ids + exp_coarse + exp_so3)
        inv["only_runlist_s05"] = sorted(f for f in os.listdir(Q.qdir(ws)) if f.startswith("runlist_")) == ["runlist_s05.json"]
    return inv
