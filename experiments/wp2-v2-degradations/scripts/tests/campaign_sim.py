#!/usr/bin/env python
"""WP2 v2 campaign dry run on synthetic metrics (plan revision V1; s04, 2026-12-02). CPU only, temp workspace.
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

DUR = {"va": 360.0, "tool": 600.0}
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


def oracle(state, slot):
    """independent re-implementation of the V1 claim rule: which run SHOULD this slot get now?"""
    if state["stop"] or state["ended"]:
        return None
    host = "tool" if slot == "tool_gpu0" else "va"
    cands = []
    for rid, e in state["todo"].items():
        sp = R.parse_run_id(rid)
        partner = (sp["arm"] == "fixed" and sp["role"] == "main" and len(sp["kinds"]) == 1 and
                   sp["kinds"][0] in ("pose_rot", "pose_trans", "drift_scale", "drift_yaw") and sp["k"] in (0, 1) and
                   float(sp["comps"][0][1]) in _coarse(sp["scene"], sp["kinds"][0]))
        if host == "va":
            ok = sp["role"] == "main"
        else:
            ok = sp["role"] == "xhost" or (sp["role"] == "main" and not e["va_only"] and not sp["is_clean"] and
                                           sp["arm"] == "fixed" and not partner and
                                           state["fired"]["crosshost"].get(sp["scene"]) is True)
            if ok and sp["role"] == "main":
                n = sum(1 for r2 in state["todo"] if r2 != rid and R.parse_run_id(r2)["role"] == "main")
                ok = n * state["t"]["va"] / 2.0 >= state["t"]["tool"]
        if ok:
            cands.append((e["stage"], rid))
    return min(cands)[1] if cands else None


def run_simulation(tool_crosshost_pass=True, fail_runs=(), check_fail_run=None, keep=False, clean_check_fail=False,
                   stop_run=None):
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
        if not tool_crosshost_pass:                       # a FAIL verdict artifact as the real crosshost step writes it
            def xfail(sc):
                V.write_json(RS.outp(ws, "crosshost_%s.json" % sc), {"scene": sc, "pass": False, "fixture": "FAIL",
                                                                     "calibration_sha256": V.sha256_file(RS.cal_paths(ws)[0])})
                return False
            hooks["crosshost"] = xfail
        if clean_check_fail:
            hooks["check_clean"] = lambda: False
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            ev = C.simulate(ws, run_fn, DUR, hooks, oracle=oracle)
        state = V.read_json(C.state_path(ws))
        inv = invariants(ev, state, ws, tool_crosshost_pass)
        summary = {"n_claims": len(state["claims"]), "n_done": len(state["done"]), "todo": len(state["todo"]),
                   "ended": state["ended"], "stop": state["stop"], "tool_claims": sum(1 for c in state["claims"]
                                                                                      if c["host"] == "tool"),
                   "sim_time_units": max([e[1] for e in ev if e[0] == "complete"] or [0]), "invariants": inv,
                   "invariants_ok": all(v is True for v in inv.values()), "workspace": ws if keep else None}
        return {"events": ev, "state": state, "summary": summary, "ws": ws}
    finally:
        if not keep:
            V.make_writable_tree(ws)
            shutil.rmtree(ws, ignore_errors=True)


def invariants(ev, s, ws, xpass):
    claims = [e for e in ev if e[0] == "claim"]
    comps = {e[3]: e for e in ev if e[0] == "complete"}
    feeds = [e for e in ev if e[0] == "feed"]
    t_cal = min([e[1] for e in feeds if "calibration" in e[2]] or [float("inf")])
    t_x = {sc: min([e[1] for e in feeds if "crosshost_%s" % sc in e[2]] or [float("inf")]) for sc in R.SCENE_SHORT}
    inv = {}
    mm = [e for e in ev if e[0] == "oracle_mismatch"]
    inv["every_claim_matches_independent_oracle"] = not mm or mm[:3]
    first_claim = {}
    for e in claims:
        first_claim.setdefault(e[3], e[1])
    inv["coarse_after_calibration"] = all(first_claim[c["run_id"]] >= t_cal for c in s["claims"] if c["stage"] == "coarse")
    bad_tool = []
    for c in s["claims"]:
        if c["host"] != "tool":
            continue
        sp = R.parse_run_id(c["run_id"])
        if sp["role"] == "xhost":
            continue
        t_claim = first_claim[c["run_id"]]
        if sp["is_clean"] or sp["arm"] == "so3" or Q.is_pair_partner(sp) or c.get("va_only") or t_claim < t_x[sp["scene"]] \
                or not xpass:
            bad_tool.append(c["run_id"])
        tr = c.get("tail_rule")
        if not tr or tr["n_va_after"] * tr["t_va"] / 2.0 < tr["t_tool"]:
            bad_tool.append(c["run_id"] + " (tail rule)")
    inv["tool_eligibility_and_tail_rule"] = not bad_tool or bad_tool
    so3_bad = []
    for e in claims:
        sp = R.parse_run_id(e[3])
        if sp["arm"] == "so3" and not sp["is_clean"]:
            partner = R.make_run_id(sp["scene"], sp["comps"], sp["k"], "fixed")
            if partner not in comps or comps[partner][1] > e[1] or comps[partner][4] != "ok":
                so3_bad.append(e[3])
    inv["so3_after_partner"] = not so3_bad or so3_bad
    va_first = [e for e in claims if e[1] == 0.0]
    inv["first_claim_va_gpu6_min_key"] = bool(va_first) and va_first[0][2] == "va_gpu6" and \
        va_first[0][3] == min((C.STAGE["clean"], r) for r in Q.runlist("s06"))[1]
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

    def coarse_ids(sc, kind):
        return [R.make_run_id(sc, [(kind, lv)], k, "fixed") for lv in _coarse(sc, kind) for k in (0, 1)]
    if s["fired"]["calibration"]:
        cal = [d for d in dec if d["type"] == "campaign_calibration_locked"]
        refs = [R.make_run_id(sc, [], k, arm) for sc in R.SCENE_SHORT for k in range(5) for arm in R.ARMS]
        cp, lp = RS.cal_paths(ws)
        inv["audit_calibration"] = len(cal) == 1 and cal[0]["inputs"] == {r: vsha(r) for r in refs} and \
            all(cal[0]["inputs"].values()) and cal[0]["calibration_sha256"] == fsha(cp) and \
            cal[0]["calibration_lock_sha256"] == fsha(lp) and sorted(cal[0]["coarse_runs"]) == sorted(Q.runlist("s07"))
        cx = [d for d in dec if d["type"] == "campaign_crosshost"]
        inv["audit_crosshost"] = sorted(d["scene"] for d in cx) == sorted(R.SCENE_SHORT) and all(
            d["inputs"] == {r: vsha(r) for r in (R.make_run_id(d["scene"], [], k, "fixed", "xhost") for k in range(5))}
            and all(d["inputs"].values()) and d["calibration_sha256"] == fsha(cp) and
            d["pass"] == s["fired"]["crosshost"][d["scene"]] and d["crosshost_sha256"] is not None and
            d["crosshost_sha256"] == fsha(RS.outp(ws, "crosshost_%s.json" % d["scene"])) and
            _json.load(open(RS.outp(ws, "crosshost_%s.json" % d["scene"])))["pass"] == d["pass"] for d in cx)
        so3d = [d for d in dec if d["type"] == "campaign_so3_pairs"]
        so3_runs = [r for d in so3d for r in d["runs"]]
        inv["audit_so3"] = sorted(so3_runs) == sorted(s["fired"]["so3"]) and len(so3_runs) == len(set(so3_runs)) and all(
            d["inputs"] == {p_: ihash(p_) for p_ in (R.make_run_id(R.parse_run_id(r)["scene"], R.parse_run_id(r)["comps"],
                                                                 R.parse_run_id(r)["k"], "fixed") for r in d["runs"])}
            and all(d["inputs"].values()) for d in so3d)
        dd = [d for d in dec if d["type"] == "campaign_densify_enqueued"]
        inv["audit_densify"] = sorted(d["key"] for d in dd) == sorted(s["fired"]["densify"]) and all(
            d["plan_sha256"] == fsha(RS.outp(ws, d["key"].split("/")[0], "densify", "densify_plan_%s_%s.json" % (
                d["key"].split("/")[0], d["key"].split("/")[1]))) and d["runs"] == s["fired"]["densify"][d["key"]] and
            d["plan_sha256"] is not None and
            sorted(d["inputs"]) == sorted(coarse_ids(*d["key"].split("/"))) and
            d["inputs"] == {r: vsha(r) for r in coarse_ids(*d["key"].split("/"))} and all(d["inputs"].values()) for d in dd)
        jd = [d for d in dec if d["type"] == "campaign_joint_enqueued"]
        inv["audit_joint"] = (not s["fired"]["joint"] and not jd) or (
            len(jd) == 1 and jd[0]["joint_axes_sha256"] is not None and
            jd[0]["joint_axes_sha256"] == fsha(RS.outp(ws, "fr1", "joint_axes.json")) and
            len(jd[0]["inputs"]) == 60 and                  # plan §7.4 pairs: pose_rot, pose_trans, blur, exposure, noise
            sorted(jd[0]["inputs"]) == sorted(r for kd in ("pose_rot", "pose_trans", "blur", "exposure", "noise")
                                              for r in coarse_ids("fr1", kd)) and
            jd[0]["inputs"] == {r: vsha(r) for r in jd[0]["inputs"]} and all(jd[0]["inputs"].values()) and
            sorted(jd[0]["runs"]) == sorted(x["run_id"] for x in _json.load(open(os.path.join(Q.qdir(ws), "runlist_s10.json")))["runs"])
            and len(jd[0]["runs"]) == 24)
        prog = open(os.path.join(C.cdir(ws), "progress.txt")).read()
        need = ["INIT campaign", "FEED calibration locked"] + (["END campaign"] if s["ended"] else [])
        inv["audit_progress_log"] = all(x in prog for x in need) and prog.count("FEED cross-host") == len(cx) and \
            prog.count("FEED densify") == len(dd) and prog.count("FEED joint") == len(jd) and \
            prog.count("so3 pair run(s) enqueued") == len(so3d)
        if not s["stop"]:                                 # V1 item 3, PASS and FAIL: coarse starts at the calibration lock
            tc = [first_claim[c["run_id"]] for c in s["claims"] if c["stage"] == "coarse"]
            late = [sc for sc in R.SCENE_SHORT if t_x[sc] > t_cal]
            inv["coarse_before_crosshost"] = bool(tc) and min(tc) == t_cal and \
                all(any(x < t_x[sc] for x in tc) for sc in late)
    if not s["stop"]:
        n_dens = sum(len(v) for v in s["fired"]["densify"].values())
        inv["expected_counts_422_80"] = n_dens == 80 and len(s["done"]) == 422 and \
            all(len(v) == 5 for v in s["fired"]["densify"].values())          # synthetic: every kind is case A1 (5 runs)
        want = 30 + 192 + len(s["fired"]["so3"]) + n_dens + (24 if s["fired"]["joint"] else 0)
        inv["all_runs_final"] = s["ended"] and not s["todo"] and not s["claimed"] and len(s["done"]) == want
        inv["so3_pairs_96"] = len(s["fired"]["so3"]) == 96
        inv["densify_all_kinds"] = len(s["fired"]["densify"]) == 16 and all(len(v) <= 6 for v in s["fired"]["densify"].values())
        inv["runlists_written"] = all(os.path.exists(os.path.join(Q.qdir(ws), "runlist_%s.json" % st))
                                      for st in ("s06", "s07", "s08", "s09", "s10"))
    return inv
