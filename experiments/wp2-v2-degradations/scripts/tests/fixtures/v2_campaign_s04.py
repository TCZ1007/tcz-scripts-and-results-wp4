#!/usr/bin/env python
"""WP2 v2 GPU campaign (EXPERIMENT_PLAN §15 revision V1, DECISIONS O5; s04, 2026-12-02): one continuous s06-s10 campaign
with a dynamic pull queue. CPU logic only (the GPU work is s04_10_run.sh, called through v2_queue.process_run).

Global state lives on va (the scoring hub) in outputs/campaign/state.json, changed only under the flock
outputs/campaign/.state.lock. va's slots claim locally; tool claims and reports over ssh (s04_71_campaign.py claim/complete;
va cannot reach tool). Every claim is appended to outputs/queue/queue_campaign.json (order, slot, time).
  todo     {run_id: {stage, added, reason, va_only}}      stage: 0 clean refs (+ tool cross-host refs), 1 coarse grid,
                                                          2 densify / so3 pairs, 3 fr1 joint
  claimed  {run_id: {slot, host, claim_ns, claim_time}}
  done     {run_id: {outcome, slot, detail, time}}        outcome: ok | failed (after its retry) | skip | stop
  fired    feeder bookkeeping (calibration, crosshost per scene, densify per scene/kind, so3 pairs, joint)
  stop     null | {reason, time}                          no new claims; running runs finish
Claim rule (V1 items 1-2): the slot takes the first eligible todo run by (stage, run_id); va ties: the drivers poll va_gpu6
before va_gpu7. Eligibility = plan §8.1 (i)-(iii): calibration clean refs, every so3 run and its fixed coarse partner only on
va; tool only the __xhost refs and unpaired main runs of a scene whose cross-host check PASSED; runs sent back after a tool
OOM are va-only. Tool tail rule: tool takes a run that va could also run only if
(va-eligible todo runs left after the claim) x t_va / 2 >= t_tool.
Feeder (va driver, V1 item 4): 20 va clean refs ok -> check-clean -> calibrate (lock) -> coarse grid; tool's 5 cross-host refs
of a scene ok and calibration locked -> crosshost -> PASS/FAIL flag; a pose-kind coarse fixed partner ok -> its so3 pair;
a (scene, kind)'s 12 coarse runs final -> plan_densify for that kind -> its runs; the fr1 coarse runs of the joint-axis kinds
final -> plan_joint -> 24 joint runs. Each advance -> decisions.jsonl + outputs/campaign/progress.txt (+ run lists
outputs/queue/runlist_s06..s10.json for lock_manifest).
Stops (V1 item 5): clean check fails / a clean ref fails after its retry; a run fails a config/seed/input-hash check
(category check); more than 3 runs failing after their retry; disk running gate; cut gate (> 34 h, refused at init unless
the orchestrator's decision file is given); va unreachable from tool (tool stops itself).
"""
import json
import os
import threading
import time

import v2_common as V
import v2_queue as Q
import v2_results as RS
import v2_runs as R

STAGE = {"clean": 0, "coarse": 1, "densify": 2, "so3": 2, "joint": 3}
MAX_FINAL_FAILURES = 3                 # V1 item 5: stop when MORE than 3 runs still fail after their retry
JOINT_AXIS_KINDS = tuple(sorted({k for p in V.JOINT_PAIRS for k in p}))


def cdir(ws=None):
    return RS.outp(ws, "campaign")


def state_path(ws=None):
    return os.path.join(cdir(ws), "state.json")


class State:
    """context manager: flock + read state.json; write back on exit (atomic) if changed"""

    def __init__(self, ws=None):
        self.ws = ws
        self.lk = Q.FileLock(os.path.join(cdir(ws), ".state.lock"))

    def __enter__(self):
        self.lk.acquire(blocking=True)
        self.s = V.read_json(state_path(self.ws))
        self._orig = json.dumps(self.s, sort_keys=True)
        return self.s

    def __exit__(self, *exc):
        try:
            if exc[0] is None and json.dumps(self.s, sort_keys=True) != self._orig:
                V.write_json(state_path(self.ws), self.s)
        finally:
            self.lk.release()
        return False


def run_times(ws=None):
    """t_va (mean of va fixed and so3) and t_tool (tool fixed) in s from docs/timing.json (s05), else plan §9"""
    d, src = Q.run_seconds(ws)
    return {"va": (float(d["va"]["fixed"]) + float(d["va"]["so3"])) / 2.0, "tool": float(d["tool"]["fixed"]), "source": src}


def log(ws, msg):
    p = os.path.join(cdir(ws), "progress.txt")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write("%s %s\n" % (V.now_iso(), msg))


def _add(s, rid, stage, reason, va_only=False):
    if rid in s["todo"] or rid in s["claimed"] or rid in s["done"]:
        return False
    R.parse_run_id(rid)
    s["todo"][rid] = {"stage": STAGE[stage], "stage_name": stage, "added": V.now_iso(), "reason": reason,
                      "va_only": bool(va_only)}
    return True


def write_runlist(ws, step, rids, extra=None):
    p = os.path.join(Q.qdir(ws), "runlist_%s.json" % step)
    old = V.read_json(p)["runs"] if os.path.exists(p) else []
    have = {r["run_id"] for r in old}
    new = old + [{"run_id": r} for r in rids if r not in have]
    V.write_json(p, dict({"step": step, "runs": new, "source": "campaign (plan revision V1)"}, **(extra or {})))


# ======================================================================================== init
S05_RUNS = (("fr1", "fixed", "smoke_tool"), ("fr1", "so3", "smoke_tool"), ("fr1", "fixed", "smoke_va"),
            ("fr1", "so3", "smoke_va"), ("fr1", "fixed", "timing_va"), ("fr1", "so3", "timing_va"),
            ("fr1", "fixed", "timing_tool"))


def s05_gate(ws=None):
    """V1 item 4: the campaign starts only after s05 passed -> list of missing items (empty = pass): every smoke/timing
    run successful (tool's records pushed to va), docs/timing.json, the reference config, the va JIT records, the
    cross-host determinism verdict"""
    w = ws or V.WS
    miss = []
    for sc, arm, role in S05_RUNS:
        sp = R.make_spec(sc, [], 0, arm, role)
        if RS.final_attempt(sp, ws) is None:
            miss.append("s05 run %s has no successful attempt here" % sp["run_id"])
    for rel in ("docs/timing.json", "outputs/reference/env_trainer_config_clean_s0.yml", "logs/env/jit_va_gpu6.json",
                "logs/env/jit_va_gpu7.json"):
        if not os.path.exists(os.path.join(w, rel)):
            miss.append("missing %s" % rel)
    det = os.path.join(w, "logs", "env", "crosshost_determinism.json")        # copied from tool in s05 (runbook 2.2)
    if not os.path.exists(det) or V.read_json(det).get("verdict") not in ("IDENTICAL", "DIFFERENT"):
        miss.append("cross-host determinism verdict (logs/env/crosshost_determinism.json) missing or invalid")
    return miss


def init(ws=None, cut_decision=None, xhost=True, require_s05=True):
    """create the campaign state with the s06 runs (20 va clean refs + 10 tool cross-host refs). Refuses if a state exists,
    if s05 did not pass (s05_gate), or if the s05 projection reached the cut gate without an orchestrator decision
    (plan §9)."""
    if os.path.exists(state_path(ws)):
        raise RuntimeError("campaign state exists: %s" % state_path(ws))
    if require_s05:
        miss = s05_gate(ws)
        if miss:
            raise RuntimeError("s05 not passed: %s" % miss)
    tp = os.path.join(ws or V.WS, "docs", "timing.json")
    if os.path.exists(tp) and V.read_json(tp).get("projection", {}).get("cut_gate_reached") and not cut_decision:
        raise RuntimeError("s05 projection > 34 h (cut gate): the orchestrator decides (pass --cut-decision FILE)")
    s = {"version": 1, "created": V.now_iso(), "t": run_times(ws), "todo": {}, "claimed": {}, "done": {}, "claims": [],
         "fired": {"calibration": False, "crosshost": {sc: None for sc in R.SCENE_SHORT}, "densify": {}, "so3": [],
                   "joint": False}, "stop": None, "ended": False, "cut_decision": cut_decision, "tool_seen_ns": None,
         "created_ns": time.time_ns()}
    s06 = []
    for sc in R.SCENE_SHORT:
        for k in range(5):
            for rid in (R.make_run_id(sc, [], k, "fixed"), R.make_run_id(sc, [], k, "so3")) + \
                    ((R.make_run_id(sc, [], k, "fixed", "xhost"),) if xhost else ()):
                _add(s, rid, "clean", "s06 clean references (V1: tool cross-host refs in parallel)")
                s06.append(rid)
    os.makedirs(cdir(ws), exist_ok=True)
    V.write_json(state_path(ws), s)
    write_runlist(ws, "s06", s06)
    for st in ("s07", "s08", "s09", "s10"):
        write_runlist(ws, st, [])
    RS.append_decision({"type": "campaign_init", "runs": s06, "t": s["t"]}, ws)
    log(ws, "INIT campaign: %d s06 runs, t_va %.0f s, t_tool %.0f s (%s)" % (len(s06), s["t"]["va"], s["t"]["tool"],
                                                                           s["t"]["source"]))
    return s


# ======================================================================================= claim rule
def va_eligible(spec, entry):
    return spec["role"] == "main"


def tool_eligible(spec, entry, s):
    """plan §8.1 (i)-(iii) + V1 item 3"""
    if spec["role"] == "xhost":
        return True
    if spec["role"] != "main" or entry.get("va_only") or spec["is_clean"] or spec["arm"] != "fixed":
        return False
    if Q.is_pair_partner(spec):
        return False
    return s["fired"]["crosshost"].get(spec["scene"]) is True


def eligible(spec, entry, slot, s):
    host = R.SLOTS[slot]["host"]
    return va_eligible(spec, entry) if host == "va" else tool_eligible(spec, entry, s)


def tail_ok(s, rid):
    """V1 item 2: tool takes a run that va could also run only if (va-eligible todo left after the claim) x t_va / 2 >=
    t_tool. Runs only tool can run (__xhost) are not subject to it."""
    n_va = sum(1 for r, e in s["todo"].items() if r != rid and va_eligible(R.parse_run_id(r), e))
    return n_va * s["t"]["va"] / 2.0 >= s["t"]["tool"], n_va


def claim(slot, ws=None, host=None):
    """atomic claim -> (run_id | None, why)"""
    host = host or R.SLOTS[slot]["host"]
    if R.slot_violations(slot, host):
        raise RuntimeError("bad slot %s for host %s" % (slot, host))
    with State(ws) as s:
        if host == "tool":
            s["tool_seen_ns"] = time.time_ns()            # heartbeat for the stall rule (feed)
        if s["stop"]:
            return None, "stopped: %s" % s["stop"]["reason"]
        if s["ended"]:
            return None, "ended"
        cands = sorted(s["todo"].items(), key=lambda kv: (kv[1]["stage"], kv[0]))
        for rid, e in cands:
            spec = R.parse_run_id(rid)
            if not eligible(spec, e, slot, s):
                continue
            tail = None
            if host == "tool" and va_eligible(spec, e):
                ok, n_va = tail_ok(s, rid)
                tail = {"n_va_after": n_va, "t_va": s["t"]["va"], "t_tool": s["t"]["tool"]}
                if not ok:
                    continue
            del s["todo"][rid]
            rec = {"run_id": rid, "slot": slot, "host": host, "claim_ns": time.time_ns(), "claim_time": V.now_iso(),
                   "stage": e["stage_name"], "stage_num": e["stage"], "va_only": e.get("va_only", False), "tail_rule": tail}
            s["claimed"][rid] = rec
            s["claims"].append(rec)
            V.write_json(os.path.join(Q.qdir(ws), "queue_campaign.json"),
                         {"note": "actual claim order (plan revision V1)", "claims": s["claims"]})
            return rid, "claimed"
        return None, "idle"


def complete(rid, slot, outcome, detail=None, ws=None):
    """record a finished claim. outcome: ok | skip | failed | retry_va | stop"""
    with State(ws) as s:
        c = s["claimed"].get(rid)
        if outcome == "retry_va" and s.get("retried", {}).get(rid, {}).get("slot") == slot and \
                (c is None or c["slot"] != slot):
            return s["stop"]                              # idempotent retry_va (receipt), whatever va did since
        if c is None and s["done"].get(rid, {}).get("slot") == slot and s["done"][rid]["outcome"] == outcome:
            return s["stop"]                              # idempotent: the same completion was already recorded
        if c is None or c["slot"] != slot:
            raise RuntimeError("%s is not claimed by %s" % (rid, slot))
        del s["claimed"][rid]
        if outcome == "retry_va":                     # back to the todo list, va only, same stage (plan §8.5)
            s["todo"][rid] = {"stage": c["stage_num"], "stage_name": c["stage"], "added": V.now_iso(),
                              "reason": "OOM on tool -> retry on va (plan §8.5)", "va_only": True}
            s.setdefault("retried", {})[rid] = {"slot": slot, "time": V.now_iso(), "detail": detail}
        else:
            s["done"][rid] = {"outcome": outcome, "slot": slot, "detail": detail, "time": V.now_iso()}
        if outcome == "stop" and not s["stop"]:
            s["stop"] = {"reason": "%s: %s" % (rid, detail), "time": V.now_iso()}
        nfail = sum(1 for d in s["done"].values() if d["outcome"] == "failed")
        if nfail > MAX_FINAL_FAILURES and not s["stop"]:
            s["stop"] = {"reason": "%d runs still failing after their retry (> %d)" % (nfail, MAX_FINAL_FAILURES),
                         "time": V.now_iso()}
        stop = s["stop"]
    log(ws, "DONE %s on %s: %s %s" % (rid, slot, outcome, "" if detail is None else str(detail)[:200]))
    if stop and outcome in ("stop", "failed"):
        log(ws, "STOP %s" % stop["reason"])
    return stop


def pair_rerun(so3_run_id, reason, ws=None):
    """plan §8.5 pair re-run inside the campaign (orchestrator decision, only while no driver runs: needs the va host
    lock): both members' current attempts are excluded (v2_queue.pair_rerun), the fixed member goes back to the todo list
    and the so3 member is re-fed by the normal rule after the fixed member succeeds again"""
    hl = Q.FileLock(Q.host_lock_path("va", ws))
    if not hl.acquire():
        raise RuntimeError("a va driver/runner is active: stop it before a pair re-run")
    try:
        fx, so3 = Q.pair_rerun(so3_run_id, ws, reason)
        with State(ws) as s:
            for r in (fx, so3):
                if r in s["claimed"] or r in s["todo"]:
                    raise RuntimeError("%s is claimed or queued" % r)
                s["done"].pop(r, None)
            if so3 in s["fired"]["so3"]:
                s["fired"]["so3"].remove(so3)
            _add(s, fx, "coarse", "pair re-run (plan §8.5): %s" % reason)
    finally:
        hl.release()
    log(ws, "PAIR RE-RUN %s + %s: %s" % (fx, so3, reason))
    return fx, so3


def recover(host, ws=None):
    """at driver start (one driver per host, host lock held): claims of this host left by a crashed driver go back to the
    todo list; their attempt directories stay and are judged by process_run (an attempt without status.json counts as a
    check failure -> the run stops the campaign for the orchestrator, plan §8.5)"""
    back = []
    with State(ws) as s:
        for rid, c in list(s["claimed"].items()):
            if c["host"] == host:
                del s["claimed"][rid]
                s["todo"][rid] = {"stage": c["stage_num"], "stage_name": c["stage"], "added": V.now_iso(),
                                  "reason": "recovered dangling claim of %s" % c["slot"], "va_only": c.get("va_only", False)}
                back.append(rid)
    if back:
        log(ws, "RECOVER %d dangling claim(s) of %s: %s" % (len(back), host, back))
    return back


LEASE_FACTOR, LEASE_MIN_S = 4.0, 3600.0               # a claim older than max(4 x t_host, 1 h) is reported
TOOL_SILENT_S = 7200.0                                # tool-only work pending and no tool claim for 2 h -> report


def stall_check(s, now_ns=None):
    """-> reason or None: dangling claims beyond their lease, or tool-only runs pending while tool is silent"""
    now = now_ns or time.time_ns()
    for rid, c in s["claimed"].items():
        lease = max(LEASE_FACTOR * s["t"][c["host"]], LEASE_MIN_S)
        if (now - c["claim_ns"]) / 1e9 > lease:
            return "claim of %s on %s older than its lease (%.0f s): driver dead? (orchestrator decides)" % (
                rid, c["slot"], lease)
    tool_only = [r for r in s["todo"] if R.parse_run_id(r)["role"] == "xhost"]
    if tool_only:
        seen = s.get("tool_seen_ns") or s.get("created_ns") or now
        if (now - seen) / 1e9 > TOOL_SILENT_S:
            return "tool silent for > %.0f s with %d tool-only cross-host run(s) pending (orchestrator decides)" % (
                TOOL_SILENT_S, len(tool_only))
    return None


def request_stop(reason, ws=None):
    with State(ws) as s:
        if not s["stop"]:
            s["stop"] = {"reason": reason, "time": V.now_iso()}
    log(ws, "STOP %s" % reason)


# ======================================================================================= feeder
def _final(s, rid):
    return rid in s["done"]


def _ok(s, rid):
    return s["done"].get(rid, {}).get("outcome") in ("ok", "skip") and RS.final_attempt(R.parse_run_id(rid), s.get("_ws"))


def _val_sha(rid, ws):
    """sha256 of the final attempt's eval/val_metrics.json (None if no successful attempt) — the inputs of a feed step"""
    sp = R.parse_run_id(rid)
    att = RS.final_attempt(sp, ws)
    if att is None:
        return None
    p = os.path.join(R.run_dir(sp, att, ws), "eval", "val_metrics.json")
    return V.sha256_file(p) if os.path.exists(p) else None


def _input_hash(rid, ws):
    sp = R.parse_run_id(rid)
    att = RS.final_attempt(sp, ws)
    return None if att is None else V.read_json(os.path.join(R.run_dir(sp, att, ws), "run_meta.json")).get("input_hash")


def feed(ws=None, hooks=None, now_ns=None):
    """one pass of the dependency rules (va). hooks: calibrate(), check_clean() -> bool, crosshost(scene) -> bool,
    plan_densify(scene, kind) -> run ids, plan_joint() -> run ids (default: the real scripts' functions). Returns events."""
    hooks = hooks or real_feed_hooks(ws)
    ev = []
    with State(ws) as s:
        snap = json.loads(json.dumps(s))
    if snap["stop"] or snap["ended"]:
        return ev
    why = stall_check(snap, now_ns)
    if why:
        request_stop(why, ws)
        return ev + ["stop"]
    snap["_ws"] = ws
    fired = snap["fired"]
    # 1 calibration
    if not fired["calibration"]:
        refs = [R.make_run_id(sc, [], k, arm) for sc in R.SCENE_SHORT for k in range(5) for arm in R.ARMS]
        if all(_final(snap, r) for r in refs):
            bad = [r for r in refs if not _ok(snap, r)]
            if bad:
                request_stop("clean reference(s) without a successful attempt: %s (plan §8.5: must be completed)" % bad, ws)
                return ev + ["stop"]
            if not hooks["check_clean"]():
                request_stop("clean check failed (plan §8.3); see outputs/check_clean/", ws)
                return ev + ["stop"]
            if not os.path.exists(RS.cal_paths(ws)[1]):  # restart-safe: an existing locked calibration is reused
                hooks["calibrate"]()
            RS.load_calibration(ws)                       # lock verified either way
            coarse = Q.runlist("s07", ws)
            write_runlist(ws, "s07", coarse)              # run list first, state commit last (re-firing is idempotent)
            with State(ws) as s:
                s["fired"]["calibration"] = True
                n = sum(_add(s, r, "coarse", "calibration locked -> coarse grid (V1 item 4)") for r in coarse)
            RS.append_decision({"type": "campaign_calibration_locked", "coarse_runs": coarse,
                                "calibration_sha256": V.sha256_file(RS.cal_paths(ws)[0]),
                                "calibration_lock_sha256": V.sha256_file(RS.cal_paths(ws)[1]),
                                "inputs": {r: _val_sha(r, ws) for r in refs}}, ws)
            log(ws, "FEED calibration locked; %d coarse runs enqueued" % n)
            ev.append("calibration")
            return ev                                     # next pass sees the new state
    # 2 cross-host per scene (non-blocking, V1 item 3)
    for sc in R.SCENE_SHORT:
        if fired["calibration"] and fired["crosshost"].get(sc) is None:      # scored with the va calibration
            xr = [R.make_run_id(sc, [], k, "fixed", "xhost") for k in range(5)]
            if all(_final(snap, r) for r in xr):
                cx = RS.outp(ws, "crosshost_%s.json" % sc)
                if os.path.exists(cx) and V.read_json(cx).get("calibration_sha256") == V.sha256_file(RS.cal_paths(ws)[0]):
                    verdict = bool(V.read_json(cx)["pass"])                # restart-safe reuse
                elif all(_ok(snap, r) for r in xr) and hooks["check_clean"]():
                    verdict = bool(hooks["crosshost"](sc))
                else:
                    verdict = False
                with State(ws) as s:
                    s["fired"]["crosshost"][sc] = verdict
                RS.append_decision({"type": "campaign_crosshost", "scene": sc, "pass": verdict,
                                    "effect": "tool joins the scene's unpaired runs" if verdict else "scene stays va-only",
                                    "inputs": {r: _val_sha(r, ws) for r in xr},
                                    "crosshost_sha256": V.sha256_file(cx) if os.path.exists(cx) else None,
                                    "calibration_sha256": V.sha256_file(RS.cal_paths(ws)[0])}, ws)
                log(ws, "FEED cross-host %s: %s" % (sc, "PASS -> tool joins" if verdict else "FAIL -> va only"))
                ev.append("crosshost_%s" % sc)
    # 3 so3 pairs after their fixed partner
    new_so3 = []
    for rid, d in snap["done"].items():
        sp = R.parse_run_id(rid)
        if Q.is_pair_partner(sp) and _ok(snap, rid):
            so3 = R.make_run_id(sp["scene"], sp["comps"], sp["k"], "so3")
            if so3 not in fired["so3"]:
                new_so3.append(so3)
    if new_so3:
        write_runlist(ws, "s09", sorted(new_so3))
        RS.append_decision({"type": "campaign_so3_pairs", "runs": sorted(new_so3), "inputs": {
            R.make_run_id(R.parse_run_id(r)["scene"], R.parse_run_id(r)["comps"], R.parse_run_id(r)["k"], "fixed"):
            _input_hash(R.make_run_id(R.parse_run_id(r)["scene"], R.parse_run_id(r)["comps"], R.parse_run_id(r)["k"],
                                      "fixed"), ws) for r in new_so3}}, ws)
        with State(ws) as s:
            for r in sorted(new_so3):
                _add(s, r, "so3", "fixed partner succeeded (plan §7.3, V1 item 4)")
                if r not in s["fired"]["so3"]:
                    s["fired"]["so3"].append(r)
        log(ws, "FEED %d so3 pair run(s) enqueued" % len(new_so3))
        ev.append("so3")
    if not fired["calibration"]:
        return ev
    # 4 densify per (scene, kind)
    for sc in R.SCENE_SHORT:
        for kind in V.KINDS:
            key = "%s/%s" % (sc, kind)
            if key in fired["densify"]:
                continue
            coarse = [R.make_run_id(sc, [(kind, lv)], k, "fixed") for lv in Q.coarse_levels(sc, kind) for k in (0, 1)]
            if all(_final(snap, r) for r in coarse):
                pp = RS.outp(ws, sc, "densify", "densify_plan_%s_%s.json" % (sc, kind))
                runs = V.read_json(pp)["runs"] if os.path.exists(pp) else hooks["plan_densify"](sc, kind)   # restart-safe
                write_runlist(ws, "s08", runs)
                RS.append_decision({"type": "campaign_densify_enqueued", "key": key, "runs": runs,
                                    "plan_sha256": V.sha256_file(pp) if os.path.exists(pp) else None,
                                    "inputs": {r: _val_sha(r, ws) for r in coarse}}, ws)
                with State(ws) as s:
                    for r in runs:
                        _add(s, r, "densify", "densify plan %s (plan §7.2, V1 item 4)" % key)
                    s["fired"]["densify"][key] = runs
                log(ws, "FEED densify %s: %d run(s)" % (key, len(runs)))
                ev.append("densify_%s" % key)
    # 5 joint (fr1)
    if not fired["joint"]:
        need = [R.make_run_id("fr1", [(kind, lv)], k, "fixed") for kind in JOINT_AXIS_KINDS
                for lv in Q.coarse_levels("fr1", kind) for k in (0, 1)]
        if all(_final(snap, r) for r in need):
            jp = RS.outp(ws, "fr1", "joint_axes.json")
            runs = V.read_json(jp)["runs"] if os.path.exists(jp) else hooks["plan_joint"]()            # restart-safe
            write_runlist(ws, "s10", runs)
            RS.append_decision({"type": "campaign_joint_enqueued", "runs": runs,
                                "joint_axes_sha256": V.sha256_file(jp) if os.path.exists(jp) else None,
                                "inputs": {r: _val_sha(r, ws) for r in need}}, ws)
            with State(ws) as s:
                for r in runs:
                    _add(s, r, "joint", "joint axes from fr1 coarse verdicts (plan §7.4, V1 item 4)")
                s["fired"]["joint"] = True
            log(ws, "FEED joint: %d run(s)" % len(runs))
            ev.append("joint")
    # 6 end
    with State(ws) as s:
        all_densify = len(s["fired"]["densify"]) == len(R.SCENE_SHORT) * len(V.KINDS)
        if (not s["todo"] and not s["claimed"] and s["fired"]["calibration"] and all_densify and s["fired"]["joint"]
                and not s["ended"]):
            s["ended"] = True
            ended = True
        else:
            ended = False
    if ended:
        RS.append_decision({"type": "campaign_end"}, ws)
        log(ws, "END campaign: all runs final")
        ev.append("end")
    return ev


def real_feed_hooks(ws=None):
    import argparse
    import importlib
    cal_mod = importlib.import_module("s04_50_calibrate")
    pd = importlib.import_module("plan_densify")
    pj = importlib.import_module("plan_joint")

    def check_clean():
        try:
            cal_mod.cmd_check_clean(argparse.Namespace(scene=None, ws=ws))
        except SystemExit as e:
            return e.code in (0, None)
        return True

    def calibrate():
        cal_mod.cmd_calibrate(argparse.Namespace(ws=ws))

    def crosshost(sc):
        cal_mod.cmd_crosshost(argparse.Namespace(scene=sc, ws=ws))
        return V.read_json(RS.outp(ws, "crosshost_%s.json" % sc))["pass"]

    def plan_densify(sc, kind):
        res = pd.plan_kind(sc, kind, ws)
        pd.write_kind_plan(res, ws)
        return res["runs"]

    def plan_joint():
        res = pj.plan(ws)
        p = RS.outp(ws, "fr1", "joint_axes.json")
        V.write_json(p, res, readonly=True)
        RS.append_decision({"type": "joint_axes", "axes": {k: [v["low"], v["high"], v["flag"]] for k, v in res["axes"].items()},
                            "runs": res["runs"], "sha256": V.sha256_file(p)}, ws)
        return res["runs"]

    return {"check_clean": check_clean, "calibrate": calibrate, "crosshost": crosshost, "plan_densify": plan_densify,
            "plan_joint": plan_joint}


def outcome_of(res):
    """v2_queue.process_run result -> (outcome, detail) for complete()"""
    r, det = res
    if r in ("ok", "skip", "failed", "retry_va", "stop"):
        return r, det
    return "stop", "unexpected result %r %r" % (r, det)


# ======================================================================================= simulation (dry run)
def simulate(ws, run_fn, durations, feed_hooks=None, max_events=5000, tool=True, oracle=None):
    """discrete-event dry run of the whole campaign on a synthetic workspace: slots claim in the order va_gpu6, va_gpu7,
    tool_gpu0 whenever free; run_fn(run_id, slot) writes the run's synthetic records and returns a process_run-style result;
    a run takes durations[host] time units; the feeder runs after every completion. -> event log"""
    slots = ["va_gpu6", "va_gpu7"] + (["tool_gpu0"] if tool else [])
    running = {}                                   # slot -> (t_end, rid)
    t, events = 0.0, []
    for _ in range(max_events):
        progressed = False
        for sl in slots:
            if sl in running:
                continue
            want = oracle(V.read_json(state_path(ws)), sl) if oracle else None
            rid, why = claim(sl, ws)
            if oracle and rid != want:
                events.append(("oracle_mismatch", t, sl, rid, want))
            if rid:
                running[sl] = (t + durations[R.SLOTS[sl]["host"]], rid)
                events.append(("claim", t, sl, rid))
                progressed = True
        if not running:
            ev = feed(ws, feed_hooks)
            events.append(("feed", t, ev))
            with State(ws) as s:
                done_ = s["ended"] or (s["stop"] and not s["claimed"])
                stuck = not s["todo"] and not ev
            if done_:
                break
            if stuck and not progressed:
                events.append(("stuck", t))
                break
            continue
        sl = min(running, key=lambda x: (running[x][0], slots.index(x)))
        t, rid = running.pop(sl)
        outcome, det = outcome_of(run_fn(rid, sl))
        complete(rid, sl, outcome, det, ws)
        events.append(("complete", t, sl, rid, outcome))
        ev = feed(ws, feed_hooks)
        if ev:
            events.append(("feed", t, ev))
    return events
