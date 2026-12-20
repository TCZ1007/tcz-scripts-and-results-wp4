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
import re
import shutil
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
    """plan §8.1 (i)-(iii) + V1 item 3; S05-1b: never while tool is out (globally or for this stage)"""
    if tool_is_out(s, entry.get("stage")):
        return False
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


def tool_is_out(s, stage=None):
    """S05-1b / O7: tool marked unavailable for the whole campaign (s['tool_out']) or for one stage (s['tool_out_stages'])"""
    if s.get("tool_out"):
        return True
    return stage is not None and str(stage) in (s.get("tool_out_stages") or {})


TOOL_UNREACHABLE_S = 7200.0      # S05-8 (O13): tool out as a whole only after 2 h without any contact (auto re-admission)
DUP_AFTER_S = 1800.0             # S05-8 (O13): a tool run whose records are still pending after 30 min gets a va duplicate
DUP_ATTEMPT_BASE = 101           # S05-8: va duplicate attempts are numbered from 101 (never collide with tool's attempts)
TOOL_CONSEC_FAIL_OUT = 3         # S05-8 (O13): 3 consecutive training/check failures on tool -> tool out (orchestrator clears)
AUTO_READMIT_KINDS = ("unreachable", "disk")
READMIT_DISK_MARGIN_GB = 10.0


def _mark_tool_out(s, reason, stage=None, kind="manual"):
    """S05-1b / O7: tool unavailable (start gate of a stage, running gate, STOP_tool, silence, dead tool-only claim) never
    stops va: record it, and move every tool-only todo run (__xhost refs) that tool can no longer take to done with
    outcome 'skip' (its scene's cross-host verdict then becomes FAIL = scene va-only, plan §8.2). -> list of messages for
    progress.txt / decisions.jsonl (written by the caller outside the state lock)"""
    rec = {"reason": reason, "time": V.now_iso(), "kind": kind}
    if stage is None:
        if s.get("tool_out"):
            return []
        s["tool_out"] = rec                           # S05-8 (O13): tool-only runs stay queued (tool may come back)
        return [{"type": "campaign_tool_out", "scope": "all", "kind": kind, "reason": reason, "dropped_tool_only_runs": [],
                 "effect": "va continues; tool-only runs wait (re-admission: %s)" % (
                     "automatic" if kind in AUTO_READMIT_KINDS else "orchestrator")}]
    else:
        if str(stage) in (s.get("tool_out_stages") or {}):
            return []
        s.setdefault("tool_out_stages", {})[str(stage)] = rec
    dropped = []
    for rid, e in list(s["todo"].items()):
        if R.parse_run_id(rid)["role"] == "xhost" and tool_is_out(s, e.get("stage")):
            del s["todo"][rid]
            s["done"][rid] = {"outcome": "skip", "slot": "tool_gpu0", "time": V.now_iso(),
                              "detail": "tool unavailable: %s (scene va-only, S05-1b)" % reason}
            dropped.append(rid)
    return [{"type": "campaign_tool_out", "scope": "all" if stage is None else "stage %s" % stage, "reason": reason,
             "dropped_tool_only_runs": dropped, "effect": "va continues; scenes whose cross-host refs were dropped are "
                                                          "va-only"}]


def _emit(ws, msgs):
    for m in msgs:
        RS.append_decision(m, ws)
        log(ws, "TOOL OUT (%s): %s; dropped %d tool-only run(s) %s" % (m["scope"], m["reason"],
                                                                     len(m["dropped_tool_only_runs"]),
                                                                     m["dropped_tool_only_runs"]))


def _tool_stage_gate(s, stage, gate):
    """S05-1b / O7 (plan §8.4 literal "runs assigned to this host in this step"): when tool first claims from a stage,
    free >= n x footprint x 1.5 + 30 GB with n = tool-eligible todo runs of that stage. -> (ok, record)"""
    n = sum(1 for r, e in s["todo"].items() if e["stage"] == stage and tool_eligible(R.parse_run_id(r), e, s))
    ok, need = Q.start_gate("tool", n, float(gate["footprint"]), float(gate["free"]))
    rec = {"n": n, "footprint_gb": float(gate["footprint"]), "free_gb": float(gate["free"]), "need_gb": round(need, 1),
           "ok": bool(ok), "time": V.now_iso()}
    s.setdefault("tool_gate", {})[str(stage)] = rec
    return ok, rec


def claim(slot, ws=None, host=None, gate=None):
    """atomic claim -> (run_id | None, why). gate (tool only, S05-1b): {'free': GB free on tool, 'footprint': GB per run};
    the stage start gate is checked once per stage before tool's first claim from it"""
    host = host or R.SLOTS[slot]["host"]
    if R.slot_violations(slot, host):
        raise RuntimeError("bad slot %s for host %s" % (slot, host))
    msgs, notes = [], []
    with State(ws) as s:
        if host == "tool":
            s["tool_seen_ns"] = time.time_ns()            # heartbeat for the stall rule (feed)
        if s["stop"]:
            return None, "stopped: %s" % s["stop"]["reason"]
        if s["ended"]:
            return None, "ended"
        if host == "tool" and s.get("tool_out"):
            to = s["tool_out"]
            if to.get("kind") == "unreachable" or (to.get("kind") == "disk" and gate is not None and
                                                    Q.run_gate(float(gate["free"]))):
                s.setdefault("tool_readmits", []).append({"previous": to, "time": V.now_iso()})
                s["tool_out"] = None                  # S05-8 (O13): the reason cleared -> automatic re-admission
                notes.append("TOOL READMIT (automatic, %s cleared): %s" % (to.get("kind"), to.get("reason")))
            else:
                return None, "tool_out: %s" % to["reason"]
        cands = sorted(s["todo"].items(), key=lambda kv: (kv[1]["stage"], kv[0]))
        res = None, "idle"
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
            if host == "tool" and gate is not None and not (s.get("tool_gate") or {}).get(str(e["stage"]), {}).get("ok"):
                gok, grec = _tool_stage_gate(s, e["stage"], gate)
                if not gok:                               # S05-8 (O13): refused now, re-checked at the next claim
                    s.setdefault("tool_gate_refused", {})[str(e["stage"])] = grec
                    res = None, "start gate stage %s refused: free %.1f GB < %.1f GB (%d runs, plan §8.4)" % (
                        e["stage"], grec["free_gb"], grec["need_gb"], grec["n"])
                    break
            del s["todo"][rid]
            if host == "tool":                            # S05-8: a receipt of an earlier generation is never joined
                s.get("push_receipts", {}).pop(rid, None)
            cns = time.time_ns()
            rec = {"run_id": rid, "slot": slot, "host": host, "claim_ns": cns, "claim_time": V.now_iso(),
                   "token": "%s-%d" % (slot, cns),                  # S05-8: claim generation (jobs, receipts, reports)
                   "stage": e["stage_name"], "stage_num": e["stage"], "va_only": e.get("va_only", False), "tail_rule": tail,
                   "dup_of": e.get("dup_of")}
            s["claimed"][rid] = rec
            s["claims"].append(rec)
            V.write_json(os.path.join(Q.qdir(ws), "queue_campaign.json"),
                         {"note": "actual claim order (plan revision V1)", "claims": s["claims"]})
            res = rid, "claimed"
            break
    _emit(ws, msgs)
    for n in notes:
        log(ws, n)
    return res


def _count_tool_result(s, outcome):
    """S05-8 (O13): consecutive training/check failures on tool; 3 in a row -> tool out (orchestrator clears)"""
    if outcome in ("failed", "stop"):
        s["tool_consec_fail"] = int(s.get("tool_consec_fail") or 0) + 1
    elif outcome in ("ok", "skip"):
        s["tool_consec_fail"] = 0
    if int(s.get("tool_consec_fail") or 0) >= TOOL_CONSEC_FAIL_OUT:
        return _mark_tool_out(s, "%d consecutive training/check failures on tool" % s["tool_consec_fail"], kind="failures")
    return []


def _va_dup_attempts(rid, ws=None):
    sp = R.parse_run_id(rid)
    return [a for a in R.attempts(sp, ws) if a >= DUP_ATTEMPT_BASE]


def _finalize_tool(s, rid, p, notes, ws=None):
    """S05-8 (O13): tool's records for rid are on va (p = its pending record). ok/skip -> final now (a va duplicate still
    in the todo list is dropped; a running one has its attempt numbers excluded in advance, so no feed can ever read
    them). failed/stop while a va duplicate is active -> kept as a candidate until the duplicate ends; otherwise final."""
    dup_claimed = bool((s["claimed"].get(rid) or {}).get("dup_of"))
    dup_queued = bool((s["todo"].get(rid) or {}).get("dup_of"))
    if p["outcome"] in ("ok", "skip") or not (dup_claimed or dup_queued):
        s.get("pushing", {}).pop(rid, None)
        s["done"][rid] = {"outcome": p["outcome"], "slot": p["slot"], "detail": p["detail"], "time": V.now_iso(),
                          "pushed": True, "attempt": p.get("attempt"), "done_on_tool": p.get("since")}
        if p["outcome"] == "stop" and not s["stop"]:
            s["stop"] = {"reason": "%s: %s" % (rid, p["detail"]), "time": V.now_iso()}
        if dup_queued:
            del s["todo"][rid]
            notes.append("DUP %s dropped from the todo list: tool result final first" % rid)
        if dup_claimed:
            for a in range(DUP_ATTEMPT_BASE, DUP_ATTEMPT_BASE + Q.MAX_ATTEMPTS):
                Q.exclude_attempt(rid, a, "tool push latency: va duplicate, tool attempt used (O13)", ws)
            notes.append("DUP %s still running on va: its attempts %d+ excluded in advance (tool result used)" % (
                rid, DUP_ATTEMPT_BASE))
        notes.append("PUSHED %s from tool: %s (attempt %s) final" % (rid, p["outcome"], p.get("attempt")))
    else:
        p["records_placed"] = True
        notes.append("PUSHED %s from tool: %s kept as candidate while the va duplicate runs" % (rid, p["outcome"]))


def _check_failures_limit(s):
    nfail = sum(1 for d in s["done"].values() if d["outcome"] == "failed")
    if nfail > MAX_FINAL_FAILURES and not s["stop"]:
        s["stop"] = {"reason": "%d runs still failing after their retry (> %d)" % (nfail, MAX_FINAL_FAILURES),
                     "time": V.now_iso()}


def _complete_pending(s, rid, slot, outcome, detail, attempt, c, notes, ws=None, token=None):
    """S05-8 (O13): tool finished rid; its records follow asynchronously (or already landed: push receipt)"""
    if R.SLOTS[slot]["host"] != "tool":
        raise RuntimeError("pending push is a tool completion (%s on %s)" % (rid, slot))
    p, d = s.get("pushing", {}).get(rid), s["done"].get(rid)
    if c is None or c["slot"] != slot:
        if p is not None and p["slot"] == slot and p["outcome"] == outcome and p.get("attempt") == attempt:
            return "replay"
        if d is not None and d.get("slot") == slot and d.get("pushed") and d.get("attempt") == attempt and \
                d["outcome"] == outcome:
            return "replay"                           # finalized by its push in the meantime
        raise RuntimeError("%s is not claimed by %s" % (rid, slot))
    if c.get("token") != token:                           # S05-8: exact generation, no wildcard
        raise RuntimeError("%s: completion of another claim generation (%s != %s)" % (rid, token, c.get("token")))
    del s["claimed"][rid]
    rec = {"slot": slot, "outcome": outcome, "detail": detail, "attempt": attempt, "since": V.now_iso(),
           "since_ns": time.time_ns(), "stage_num": c["stage_num"], "stage": c["stage"], "va_only": bool(c.get("va_only")),
           "token": c.get("token")}
    s.setdefault("pushing", {})[rid] = rec
    receipt = s.get("push_receipts", {}).pop(rid, None)
    if receipt is not None and receipt.get("attempt") == attempt and receipt.get("token") == c.get("token"):
        # the push of this very claim landed before this report
        _finalize_tool(s, rid, rec, notes, ws)
    s["tool_seen_ns"] = time.time_ns()
    if outcome == "stop" and not s["stop"]:
        s["stop"] = {"reason": "%s: %s" % (rid, detail), "time": V.now_iso()}
    return _count_tool_result(s, outcome)


def _complete_dup(s, rid, slot, outcome, detail, notes, ws=None):
    """S05-8 (O13): a va duplicate of a tool run ended. The first result that passes is used; the other is recorded as
    an excluded duplicate ('tool push latency'); a check failure of the duplicate stops as usual (plan §8.5)"""
    del s["claimed"][rid]
    dup_atts = _va_dup_attempts(rid, ws)
    p = s.get("pushing", {}).get(rid)
    excl = lambda atts, why: [Q.exclude_attempt(rid, a, why, ws) for a in atts]
    if rid in s["done"]:                                  # tool's result is already final
        excl(dup_atts, "tool push latency: va duplicate, tool attempt used (O13)")
        notes.append("DUP %s on %s: %s; tool result final first -> va attempt(s) %s excluded" % (rid, slot, outcome,
                                                                                              dup_atts))
        if outcome == "stop" and not s["stop"]:
            s["stop"] = {"reason": "%s (va duplicate): %s" % (rid, detail), "time": V.now_iso()}
    elif outcome in ("ok", "skip", "stop") and (outcome == "stop" or RS.final_attempt(R.parse_run_id(rid), ws)):
        s.get("pushing", {}).pop(rid, None)
        s["done"][rid] = {"outcome": outcome, "slot": slot, "detail": detail, "time": V.now_iso(),
                          "duplicate_of_tool": p}
        s.setdefault("superseded", {})[rid] = {"tool": p, "time": V.now_iso(), "by": "va duplicate %s" % outcome}
        if p is not None and p.get("records_placed") and p.get("attempt") is not None:   # tool's candidate on va
            excl([p["attempt"]], "tool push latency: va duplicate used first (O13)")
        if outcome == "stop" and not s["stop"]:
            s["stop"] = {"reason": "%s (va duplicate): %s" % (rid, detail), "time": V.now_iso()}
        notes.append("DUP %s on %s: %s first -> used; tool attempt %s superseded" % (rid, slot, outcome,
                                                                                    (p or {}).get("attempt")))
    else:                                                 # the duplicate did not pass
        excl(dup_atts, "tool push latency: va duplicate %s (O13)" % outcome)
        if p is not None and p.get("records_placed"):    # tool's candidate (failed) becomes final
            _finalize_tool(s, rid, p, notes, ws)
            notes.append("DUP %s on %s: %s -> va attempt(s) %s excluded; tool result %s final" % (
                rid, slot, outcome, dup_atts, p["outcome"]))
        else:
            notes.append("DUP %s on %s: %s -> va attempt(s) %s excluded; tool records still pending" % (
                rid, slot, outcome, dup_atts))


def complete(rid, slot, outcome, detail=None, ws=None, pending=False, attempt=None, token=None):
    """record a finished claim. outcome: ok | skip | failed | retry_va | stop | tool_out (S05-1b: tool stopped before
    starting an attempt of this run - running gate or STOP_tool; the run goes back to the todo list, tool is out of kind
    'disk'/'manual', va continues). pending (S05-8, O13): tool finished, records follow asynchronously; a va duplicate's
    claim (dup_of) is resolved against tool's result."""
    msgs, notes = [], []
    with State(ws) as s:
        c = s["claimed"].get(rid)
        if pending:
            r = _complete_pending(s, rid, slot, outcome, detail, attempt, c, notes, ws, token)
            if r == "replay":
                return s["stop"]
            msgs = r
        elif c is not None and c.get("dup_of") and c["slot"] == slot:
            _complete_dup(s, rid, slot, outcome, detail, notes, ws)
        else:
            if outcome == "retry_va" and s.get("retried", {}).get(rid, {}).get("slot") == slot and \
                    (c is None or c["slot"] != slot):
                return s["stop"]                          # idempotent retry_va (receipt), whatever va did since
            if c is None and s["done"].get(rid, {}).get("slot") == slot and s["done"][rid]["outcome"] == outcome:
                return s["stop"]                          # idempotent: the same completion was already recorded
            if outcome == "tool_out":
                if R.SLOTS[slot]["host"] != "tool":
                    raise RuntimeError("tool_out is a tool outcome (%s on %s)" % (rid, slot))
                if s.get("tool_out_receipts", {}).get(rid) == slot and (c is None or c["slot"] != slot):
                    return s["stop"]                      # idempotent replay (receipt), whatever va did since
            if c is None or c["slot"] != slot:
                raise RuntimeError("%s is not claimed by %s" % (rid, slot))
            if c["host"] == "tool" and c.get("token") != token:                       # S05-8: exact generation
                raise RuntimeError("%s: completion of another claim generation (%s != %s)" % (rid, token, c.get("token")))
            if outcome == "tool_out":
                msgs = _tool_out_return(s, rid, c, slot, detail)      # removes the claim itself
            else:
                del s["claimed"][rid]
                if outcome == "retry_va":                 # back to the todo list, va only, same stage (plan §8.5)
                    s["todo"][rid] = {"stage": c["stage_num"], "stage_name": c["stage"], "added": V.now_iso(),
                                      "reason": "OOM on tool -> retry on va (plan §8.5)", "va_only": True}
                    s.setdefault("retried", {})[rid] = {"slot": slot, "time": V.now_iso(), "detail": detail}
                else:
                    s["done"][rid] = {"outcome": outcome, "slot": slot, "detail": detail, "time": V.now_iso()}
                    if outcome == "stop" and not s["stop"]:
                        s["stop"] = {"reason": "%s: %s" % (rid, detail), "time": V.now_iso()}
        _check_failures_limit(s)
        stop = s["stop"]
    log(ws, "DONE %s on %s: %s %s%s" % (rid, slot, outcome, "" if detail is None else str(detail)[:200],
                                       " (records pending: async push, O13)" if pending else ""))
    for n in notes:
        log(ws, n)
    _emit(ws, msgs)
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
    back, notes, msgs = [], [], []
    with State(ws) as s:
        for rid, c in list(s["claimed"].items()):
            if c["host"] == host:
                m = _finalize_from_receipt(s, rid, c, notes, ws)      # S05-8: records + outcome already on va
                if m is not None:
                    msgs += m
                    continue
                del s["claimed"][rid]
                s["todo"][rid] = {"stage": c["stage_num"], "stage_name": c["stage"], "added": V.now_iso(),
                                  "reason": "recovered dangling claim of %s" % c["slot"], "va_only": c.get("va_only", False)}
                if c.get("dup_of"):                       # S05-8: a recovered va duplicate stays a duplicate …
                    s["todo"][rid]["dup_of"] = c["dup_of"]
                    if rid in s["done"]:                  # … unless tool's result is already final
                        del s["todo"][rid]
                        for a in range(DUP_ATTEMPT_BASE, DUP_ATTEMPT_BASE + Q.MAX_ATTEMPTS):   # every possible attempt
                            Q.exclude_attempt(rid, a, "tool push latency: va duplicate, tool attempt used (O13)", ws)
                back.append(rid)
    if back:
        log(ws, "RECOVER %d dangling claim(s) of %s: %s" % (len(back), host, back))
    for n in notes:
        log(ws, n)
    _emit(ws, msgs)
    return back


LEASE_FACTOR, LEASE_MIN_S = 4.0, 3600.0               # a claim older than max(4 x t_host, 1 h) is reported
TOOL_SILENT_S = 7200.0                                # tool-only work pending and no tool claim for 2 h -> report
# S05-1b / O7: tool-only stalls mark tool out (never a stop). They act earlier than the s04 stop rules (silence 2 h, lease
# max(4 t, 1 h)) so that a va driver still running the s04 code never reaches its stop for tool-only work: the watcher
# (s04_71_campaign.py tool-watch, new code, every 60 s) drops the work first.
TOOL_ONLY_LEASE_FRACTION = 0.75                       # a tool-only claim older than 0.75 x its lease -> tool out


def _expired(s, c, now):
    lease = max(LEASE_FACTOR * s["t"][c["host"]], LEASE_MIN_S)
    return (now - c["claim_ns"]) / 1e9 > lease, lease


def stall_check(s, now_ns=None):
    """-> stop reason or None: a va claim beyond its lease (S05-1b/S05-4: any tool claim and tool-only work are handled by
    tool_stall, which never stops va)"""
    now = now_ns or time.time_ns()
    for rid, c in s["claimed"].items():
        exp, lease = _expired(s, c, now)
        if exp and c["host"] != "tool":
            return "claim of %s on %s older than its lease (%.0f s): driver dead? (orchestrator decides)" % (
                rid, c["slot"], lease)
    return None


def tool_stall(s, now_ns=None):
    """S05-1b / O7 / S05-4 (O8): -> reason or None when tool stalls: any tool claim older than TOOL_ONLY_LEASE_FRACTION x
    its lease (e.g. a record push that does not complete), or tool-only runs pending while tool has been silent for
    TOOL_UNREACHABLE_S (tool_unreachable). The caller handles expired claims per run; tool out only when unreachable."""
    now = now_ns or time.time_ns()
    for rid, c in s["claimed"].items():
        if _tool_only_claim_expired(s, rid, c, now):
            return "claim of %s on tool (tool-only stall) older than %.0f %% of its lease" % (
                rid, 100 * TOOL_ONLY_LEASE_FRACTION)
    return tool_unreachable(s, now)


def tool_unreachable(s, now_ns=None):
    """S05-8 (O13): -> reason when tool has work (tool-only runs queued, tool claims, records pending) and no contact
    (claim, completion, accepted push) for TOOL_UNREACHABLE_S; None otherwise"""
    now = now_ns or time.time_ns()
    if s.get("tool_out"):
        return None
    work = [r for r in s["todo"] if R.parse_run_id(r)["role"] == "xhost"] + \
        [r for r, c in s["claimed"].items() if c["host"] == "tool"] + list(s.get("pushing", {}))
    if work:
        seen = s.get("tool_seen_ns") or s.get("created_ns") or now
        if (now - seen) / 1e9 > TOOL_UNREACHABLE_S:
            return "tool unreachable for > %.0f s with %d tool run(s) waiting" % (TOOL_UNREACHABLE_S, len(work))
    return None


def _tool_only_claim_expired(s, rid, c, now):
    """any claim held by tool (S05-4: also main runs) older than TOOL_ONLY_LEASE_FRACTION x its lease"""
    lease = max(LEASE_FACTOR * s["t"][c["host"]], LEASE_MIN_S)
    return c["host"] == "tool" and (now - c["claim_ns"]) / 1e9 > TOOL_ONLY_LEASE_FRACTION * lease


def _tool_out_return(s, rid, c, slot, detail):
    """S05-1b: tool stopped before an attempt of its claimed run: a tool-only run is skipped, any other run goes back to
    the todo list va-only; receipt for idempotent replays; tool out for the rest of the campaign"""
    del s["claimed"][rid]
    if R.parse_run_id(rid)["role"] == "xhost":            # S05-8 (O13): tool-only runs wait for tool
        s["todo"][rid] = {"stage": c["stage_num"], "stage_name": c["stage"], "added": V.now_iso(),
                          "reason": "tool stopped before the attempt; waits for tool (O13)", "va_only": False}
    else:
        s["todo"][rid] = {"stage": c["stage_num"], "stage_name": c["stage"], "added": V.now_iso(),
                          "reason": "tool unavailable before the attempt -> va (S05-1b)", "va_only": True}
    s.setdefault("tool_out_receipts", {})[rid] = slot
    kind = "disk" if "running gate" in str(detail) else "manual"
    return _mark_tool_out(s, "tool stopped: %s" % (detail,), kind=kind)


def mark_tool_out(reason, ws=None, kind="unreachable"):
    """S05-1b / O7: the tool driver ends (STOP_tool, va unreachable, any exit other than stopped/ended): tool out for the
    rest of the campaign, tool-only todo runs dropped, va continues (a lost completion is re-sent before this by the
    driver with the normal 'complete' rpc). Idempotent. -> True if changed"""
    with State(ws) as s:
        msgs = _mark_tool_out(s, reason, kind=kind)
    _emit(ws, msgs)
    return bool(msgs)


def _pushed_check_failure(rid, ws=None):
    """a tool-only run whose records were pushed to va but whose completion never arrived: does an attempt carry a
    check failure (plan §8.5: stop and report)? An attempt directory without status.json counts as a check failure, as in
    v2_queue.process_run. -> attempt number or None"""
    sp = R.parse_run_id(rid)
    for att in R.attempts(sp, ws):
        p = os.path.join(R.run_dir(sp, att, ws), "status.json")
        if not os.path.exists(p) or V.read_json(p).get("failure_category") == "check":
            return att
    return None


def handle_tool_stall(ws=None, now_ns=None):
    """S05-1b / O7: a stall of tool-only work marks tool out (dead tool-only claims -> done 'skip'); never stops va.
    -> reason or None"""
    msgs, why, notes = [], None, []
    with State(ws) as s:
        why = tool_stall(s, now_ns)
        if why:
            now = now_ns or time.time_ns()
            for rid, c in list(s["claimed"].items()):
                if _tool_only_claim_expired(s, rid, c, now):
                    m = _finalize_from_receipt(s, rid, c, notes, ws)  # S05-8: records + outcome already on va
                    if m is not None:
                        msgs += m
                        continue
                    del s["claimed"][rid]
                    att = _pushed_check_failure(rid, ws)
                    if att is not None:               # the lost report was a check failure: keep its stop semantics
                        s["done"][rid] = {"outcome": "stop", "slot": c["slot"], "time": V.now_iso(),
                                          "detail": "check failure in attempt %d (pushed record; report lost)" % att}
                        if not s["stop"]:
                            s["stop"] = {"reason": "%s: check failure in attempt %d (plan §8.5; found by tool-watch)" % (
                                rid, att), "time": V.now_iso()}
                    elif RS.final_attempt(R.parse_run_id(rid), ws) is not None:   # pushed ok, report lost
                        s["done"][rid] = {"outcome": "ok", "slot": c["slot"], "time": V.now_iso(),
                                          "detail": "successful attempt pushed by tool; report lost (S05-4)"}
                    elif R.parse_run_id(rid)["role"] == "xhost":   # S05-8 (O13): waits for tool, no global out
                        s["todo"][rid] = {"stage": c["stage_num"], "stage_name": c["stage"], "added": V.now_iso(),
                                          "reason": "tool claim expired (%s); waits for tool (O13)" % why, "va_only": False}
                    else:                                 # S05-4: a main run held by a stalled tool goes back to va
                        s["todo"][rid] = {"stage": c["stage_num"], "stage_name": c["stage"], "added": V.now_iso(),
                                          "reason": "tool stalled (%s) -> va (S05-4)" % why, "va_only": True}
            un = tool_unreachable(s, now)                 # S05-8 (O13): tool out as a whole only when unreachable > 2 h
            if un:
                msgs += _mark_tool_out(s, un, kind="unreachable")
    for n in notes:
        log(ws, n)
    _emit(ws, msgs)
    return why


# ======================================================================================= S05-4 (O8): small push, re-entry
PUSH_BIG_NAMES = ("train.log", "wrapper.log", "vram.csv", "poses.npz")
PUSH_MUTABLE = ("outputs/failures_tool.csv",)


def small_push_selection(rid, ws=None, max_attempt=None):
    """S05-4 (O8): files of a tool run that va (scheduler + scorer) reads, vs big files that stay on tool.
    -> {'small': [rel paths], 'big': [rel paths]} over every attempt of the run in this workspace. small: the run dir's
    status.json, run_meta.json, checkpoints.json, eval/val_metrics.json, eval/eval_record.json, eval/trajectory.csv (all
    files except the big ones), the small stage logs of logs/train/<run>/a<N>/, the tool condition-check record and its
    report. big: slim.ckpt and any *.ckpt, eval/views/*, eval/poses.npz, train.log, wrapper.log, vram.csv. sealed/ and ns/
    are never listed (sealed/ is never opened; its sha256 values are in eval/eval_record.json)."""
    w = ws or V.WS
    sp = R.parse_run_id(rid)
    small, big = [], []
    for att in R.attempts(sp, ws):
        if max_attempt is not None and att > int(max_attempt):   # S05-8: a job never carries a newer attempt
            continue
        for root in (R.run_dir(sp, att, ws), R.log_dir(sp, att, ws)):
            if not os.path.isdir(root):
                continue
            for dp, dns, fns in R.walk_unsealed(root):
                dns[:] = sorted(d for d in dns if d != "ns")
                for fn in sorted(fns):
                    rel = os.path.relpath(os.path.join(dp, fn), w)
                    is_big = fn.endswith(".ckpt") or fn in PUSH_BIG_NAMES or os.path.basename(dp) == "views"
                    (big if is_big else small).append(rel)
    rec = os.path.join("logs", "data", "cond_checks", "tool", sp["cond_name"] + ".json")
    if os.path.exists(os.path.join(w, rec)):
        small.append(rec)
        rep = V.read_json(os.path.join(w, rec)).get("report")
        if rep and os.path.exists(os.path.join(w, rep)):
            small.append(rep)
    for m in PUSH_MUTABLE:
        if os.path.exists(os.path.join(w, m)):
            small.append(m)
    return {"small": sorted(set(small)), "big": sorted(set(big))}


def _push_kind(rel):
    """placement rule of a pushed path on va: 'dir' items are attempt dirs (renamed whole when absent), 'mutable' files are
    tool-only names (overwritten), everything else is immutable (absent -> placed, equal -> kept, different -> refused)"""
    if rel in PUSH_MUTABLE or rel.startswith(os.path.join("logs", "data", "cond_checks", "tool") + os.sep):
        return "mutable"
    return "immutable"


def _allowed_push_path(rel, sp, w):
    """S05-4: a pushed path must be normalized, relative, free of sealed/ns components, and one of: a file inside an
    attempt dir a<N> of this run (run dir or log dir), this run's tool condition-check record or one of its timestamped
    reports, or a tool-only mutable name"""
    if not rel or os.path.isabs(rel) or os.path.normpath(rel) != rel or rel.startswith(".."):
        return False
    parts = rel.split(os.sep)
    if ".." in parts or R.path_in_test_store(rel) or "ns" in parts:
        return False
    for root in (os.path.relpath(os.path.dirname(R.run_dir(sp, 1, w)), w),
                 os.path.relpath(os.path.dirname(R.log_dir(sp, 1, w)), w)):
        rp = root.split(os.sep)
        if parts[:len(rp)] == rp and len(parts) >= len(rp) + 2 and re.fullmatch(r"a\d+", parts[len(rp)]):
            return True
    if rel == os.path.join("logs", "data", "cond_checks", "tool", sp["cond_name"] + ".json"):
        return True
    if len(parts) == 4 and parts[:3] == ["logs", "data", "checks"] and \
            re.fullmatch(re.escape(sp["cond_name"]) + r"_\d{8}_\d{6}\.json", parts[3]):
        return True
    return rel in PUSH_MUTABLE


def _finalize_from_receipt(s, rid, c, notes, ws=None):
    """S05-8 (O13): a tool claim whose records already landed with their outcome (push receipt) but whose completion
    report never arrived (crash): finalize it exactly as the report would have. -> messages, or None (no usable receipt)"""
    rc = s.get("push_receipts", {}).get(rid)
    if c is None or c["host"] != "tool" or not rc or rc.get("outcome") is None or rc.get("token") != c.get("token"):
        return None                                       # only a receipt of the current claim generation
    s["push_receipts"].pop(rid)
    del s["claimed"][rid]
    rec = {"slot": c["slot"], "outcome": rc["outcome"], "detail": rc.get("detail"), "attempt": rc.get("attempt"),
           "since": rc.get("time"), "since_ns": time.time_ns(), "stage_num": c["stage_num"], "stage": c["stage"],
           "va_only": bool(c.get("va_only")), "token": c.get("token")}
    s.setdefault("pushing", {})[rid] = rec
    _finalize_tool(s, rid, rec, notes, ws)
    _check_failures_limit(s)
    if rec["outcome"] == "stop" and not s["stop"]:
        s["stop"] = {"reason": "%s: %s" % (rid, rec["detail"]), "time": V.now_iso()}
    notes.append("RECEIPT %s: completion report lost, finalized from the pushed records (%s)" % (rid, rec["outcome"]))
    return _count_tool_result(s, rec["outcome"])


def accept_push(rid, stage, ws=None, outcome=None, detail=None, attempt=None, token=None):
    """S05-4 (va side of tool's small push): files staged by tool under <ws>/.incoming/<name>/ (same relative paths as in
    the workspace, plus _push_sha256.txt = tool's sha256 list) are verified and placed into the workspace ONLY while tool
    holds the claim of rid (checked under the state lock, so a run that went back to va never receives tool records).
    Every path is validated (allow list for rid, no sealed/ns, no symlinks, nothing unlisted in the stage); placement is
    planned completely (hashes, conflicts) before anything moves, then executed under the same lock: attempt dirs that va
    lacks are renamed into place whole, immutable files are never overwritten (any conflict aborts with nothing moved),
    tool-only mutable names are replaced. -> result dict"""
    w = os.path.realpath(ws or V.WS)
    inc = os.path.join(w, ".incoming")
    sd = os.path.realpath(os.path.join(w, stage))
    if os.path.dirname(sd) != inc or not os.path.isdir(sd) or os.path.islink(os.path.join(w, stage)):
        raise RuntimeError("stage must be a direct child of .incoming: %s" % stage)
    sp = R.parse_run_id(rid)
    staged = set()                                         # scan first: nothing staged is opened before this passes
    for dp, dns, fns in R.walk_unsealed(sd):
        if R.test_store_entry_in(dp):                     # never entered, never staged
            raise RuntimeError("forbidden test-split entry in stage: %s" % os.path.relpath(dp, sd))
        for x in dns + fns:
            if os.path.islink(os.path.join(dp, x)):
                raise RuntimeError("symlink in stage: %s" % os.path.relpath(os.path.join(dp, x), sd))
        staged |= {os.path.relpath(os.path.join(dp, f), sd) for f in fns}
    mp = os.path.join(sd, "_push_sha256.txt")
    if "_push_sha256.txt" not in staged or os.path.islink(mp) or not os.path.isfile(mp):
        raise RuntimeError("no regular _push_sha256.txt in stage")
    want = {}
    for line in open(mp).read().splitlines():
        if line.strip():
            h, rel = line.split("  ", 1)
            if not _allowed_push_path(rel, sp, w):
                raise RuntimeError("path not allowed for %s: %r" % (rid, rel))
            want[rel] = h
    extra = sorted(staged - set(want) - {"_push_sha256.txt"})
    if extra:
        raise RuntimeError("unlisted files in stage: %s" % extra[:5])
    bad = [r for r, h in want.items() if not os.path.isfile(os.path.join(sd, r)) or V.sha256_file(os.path.join(sd, r)) != h]
    if bad:
        raise RuntimeError("staged files differ from tool's sha256: %s" % bad[:5])
    roots = [os.path.relpath(os.path.dirname(R.run_dir(sp, 1, w)), w) + os.sep,
             os.path.relpath(os.path.dirname(R.log_dir(sp, 1, w)), w) + os.sep]
    notes = []
    atts = sorted({int(r.split(os.sep)[len(roots[0].split(os.sep)) - 1][1:]) for r in want
                   if r.startswith(roots[0]) and os.sep in r[len(roots[0]):]})
    with State(ws) as s:
        c = s["claimed"].get(rid)
        p = s.get("pushing", {}).get(rid)
        d = s["done"].get(rid)
        replay = d is not None and d.get("pushed") and d.get("slot") == "tool_gpu0"
        if rid in s.get("superseded", {}) and p is None:
            raise RuntimeError("%s superseded (%s; tool push latency): push refused" % (
                rid, s["superseded"][rid].get("by", "va duplicate")))
        if p is None and not replay and (c is None or c["host"] != "tool"):
            raise RuntimeError("%s is not claimed by tool: push refused" % rid)
        s["tool_seen_ns"] = time.time_ns()                # an accepted push is contact with tool (O13)
        # ---- plan (no mutation)
        dir_moves, file_moves, kept, conflicts = [], [], [], []
        moved_dirs = set()
        for rel in sorted(want):
            for root in roots:
                if rel.startswith(root):
                    att_rel = root + rel[len(root):].split(os.sep)[0]
                    if att_rel not in moved_dirs and not os.path.lexists(os.path.join(w, att_rel)):
                        moved_dirs.add(att_rel)
                        dir_moves.append(att_rel)
        for rel, h in sorted(want.items()):
            if any(rel.startswith(d + os.sep) for d in moved_dirs):
                continue
            dst = os.path.join(w, rel)
            if os.path.lexists(dst):
                if os.path.islink(dst) or not os.path.isfile(dst):
                    conflicts.append(rel)
                elif V.sha256_file(dst) == h:
                    kept.append(rel)
                elif _push_kind(rel) == "mutable":
                    file_moves.append(rel)
                else:
                    conflicts.append(rel)
            else:
                file_moves.append(rel)
        if conflicts:
            raise RuntimeError("existing files on va differ (immutable): %s; nothing placed" % conflicts[:5])
        # ---- execute (same lock)
        for d in dir_moves:
            os.makedirs(os.path.dirname(os.path.join(w, d)), exist_ok=True)
            os.rename(os.path.join(sd, d), os.path.join(w, d))
        for rel in file_moves:
            os.makedirs(os.path.dirname(os.path.join(w, rel)), exist_ok=True)
            os.replace(os.path.join(sd, rel), os.path.join(w, rel))
        placed = [r for r in want if r not in kept]
        bad = [r for r in placed if V.sha256_file(os.path.join(w, r)) != want[r]]
        if bad:
            raise RuntimeError("placed file differs after placement: %s" % bad[:5])
        finalized = None
        if p is not None and p.get("token") != token:
            p = None                                      # S05-8: another (or no) generation's push: records only
            finalized = "records only (another claim generation)"
        if finalized is not None:
            pass
        elif p is not None:                               # S05-8 (O13): the records are on va
            _finalize_tool(s, rid, p, notes, ws)
            _check_failures_limit(s)
            finalized = s["done"][rid]["outcome"] if rid in s["done"] else "candidate"
        elif not replay:                                  # pushed before its completion report: receipt (joined there)
            if attempt is not None and atts and attempt == max(atts) and c is not None and token is not None and \
                    c.get("token") == token:              # only the current claim's own newest attempt
                s.setdefault("push_receipts", {})[rid] = {"attempt": attempt, "outcome": outcome, "detail": detail,
                                                          "time": V.now_iso(), "token": token}
                finalized = "receipt"
            else:
                finalized = "records only (no receipt: attempt %s vs pushed %s)" % (attempt, atts)
    shutil.rmtree(sd, ignore_errors=True)                  # only staged duplicates of kept files remain
    for n in notes:
        log(ws, n)
    return {"ok": True, "run": rid, "n": len(want), "placed": len(placed), "kept": len(kept), "finalized": finalized,
            "sha256_list": V.sha256_bytes("".join("%s  %s\n" % (want[r], r) for r in sorted(want)).encode())}


def tool_reenter(reason, ws=None):
    """S05-4 (O8): bring tool back through the plan §8.2 route: tool_out cleared; the cross-host refs dropped by tool-out
    go back to the todo list (a ref whose successful attempt is already on va counts as done 'ok'); the scenes' cross-host
    verdicts are reset so the feeder evaluates §8.2 with the locked calibration when the 5 refs of a scene are final;
    the stage start gates are re-checked; heartbeat set now. Only scenes not yet evaluated with real refs are reset."""
    msgs = []
    with State(ws) as s:
        if s["stop"] or s["ended"]:
            raise RuntimeError("campaign stopped/ended")
        back, ok = [], []
        for rid, d in list(s["done"].items()):
            if R.parse_run_id(rid)["role"] != "xhost" or d["outcome"] != "skip":
                continue
            if RS.final_attempt(R.parse_run_id(rid), ws) is not None:
                s["done"][rid] = {"outcome": "ok", "slot": "tool_gpu0", "time": V.now_iso(),
                                  "detail": "successful attempt already on va (pushed %s); reused at re-entry (S05-4)" %
                                            d.get("time")}
                ok.append(rid)
            else:
                del s["done"][rid]
                _add(s, rid, "clean", "tool re-entry (S05-4, O8): cross-host ref")
                back.append(rid)
        scenes = sorted({R.parse_run_id(r)["scene"] for r in back + ok})
        for sc in scenes:
            s["fired"]["crosshost"][sc] = None
        prev = {"tool_out": s.get("tool_out"), "tool_out_stages": s.get("tool_out_stages"), "tool_gate": s.get("tool_gate")}
        s["tool_out"], s["tool_out_stages"], s["tool_gate"] = None, {}, {}
        s["tool_consec_fail"], s["tool_gate_refused"] = 0, {}          # S05-8 (O13): orchestrator clears
        s["tool_seen_ns"] = time.time_ns()
        s.setdefault("tool_reentries", []).append({"reason": reason, "time": V.now_iso(), "previous": prev,
                                                  "refs_back": back, "refs_reused": ok, "scenes_reset": scenes})
        msgs.append({"type": "campaign_tool_reenter", "reason": reason, "refs_back": back, "refs_reused": ok,
                     "scenes_reset": scenes, "previous": prev})
    for m in msgs:
        RS.append_decision(m, ws)
        log(ws, "TOOL RE-ENTER: %s; %d cross-host ref(s) back to todo, %d reused %s; cross-host reset for %s" % (
            reason, len(m["refs_back"]), len(m["refs_reused"]), m["refs_reused"], m["scenes_reset"]))
    return msgs[0] if msgs else None


def resume(reason, decision, rerun=None, ws=None):
    """S05-5: lift a campaign stop after an orchestrator decision (no driver may hold a claim): the stop and its done
    entry are kept in s['resumes']; rerun = a stopped run whose attempt failed ONLY record-completeness checks
    (v2_queue.record_only_failure on its last attempt) -> that attempt is excluded and the run goes back to the todo list
    (same stage) for the next attempt. -> record"""
    with State(ws) as s:
        if not s["stop"]:
            raise RuntimeError("campaign is not stopped")
        if s["claimed"]:
            raise RuntimeError("claims still held: %s" % list(s["claimed"]))
        rec = {"previous_stop": s["stop"], "reason": reason, "decision": decision, "time": V.now_iso(), "rerun": None}
        if rerun:
            d = s["done"].get(rerun)
            sp = R.parse_run_id(rerun)
            atts = R.attempts(sp, ws)
            if not d or d["outcome"] != "stop" or not atts:
                raise RuntimeError("%s is not a stopped run with an attempt" % rerun)
            att = max(atts)
            st = V.read_json(os.path.join(R.run_dir(sp, att, ws), "status.json"))
            if not Q.record_only_failure(st):
                raise RuntimeError("%s attempt %d is not a record-completeness-only failure: %s" % (
                    rerun, att, st.get("failed_checks")))
            if Q.auto_retried(rerun, ws):
                raise RuntimeError("%s already used its record-completeness retry" % rerun)
            Q.exclude_attempt(rerun, att, "%s (%s): %s retry by resume: %s" % (
                decision, reason, Q.RECORD_RETRY_TAG, ",".join(st["failed_checks"])), ws)
            stage = next((c for c in reversed(s["claims"]) if c["run_id"] == rerun), None)
            s["todo"][rerun] = {"stage": stage["stage_num"] if stage else STAGE["coarse"],
                                "stage_name": stage["stage"] if stage else "coarse", "added": V.now_iso(),
                                "reason": "re-run after %s (attempt %d excluded)" % (decision, att),
                                "va_only": bool(stage.get("va_only")) if stage else False}
            rec["rerun"] = {"run_id": rerun, "excluded_attempt": att, "done_entry": s["done"].pop(rerun)}
        s.setdefault("resumes", []).append(rec)
        s["stop"] = None
    RS.append_decision(dict(rec, type="campaign_resume"), ws)
    log(ws, "RESUME (%s): %s%s" % (decision, reason, "; re-run %s" % rerun if rerun else ""))
    return rec


CODE_EXT = (".py", ".sh", ".yml")


def code_fingerprint(ws=None):
    """S05-6: sha256 of the `sha256sum` listing of every regular .py/.sh/.yml file under scripts/ (directories named
    __pycache__ pruned at any depth, symlinks not followed and not listed), paths 'scripts/…' in LC_ALL=C byte order —
    exactly the 'list sha256' of s04_78_copy_code_to_va.sh (find -type f, LC_ALL=C sort, sha256sum)"""
    import stat
    w = ws or V.WS
    paths = []
    for dp, dns, fns in os.walk(os.path.join(w, "scripts")):            # scripts/ only (no run outputs)
        dns[:] = [d for d in dns if d != "__pycache__"]
        for f in fns:
            full = os.path.join(dp, f)
            if f.endswith(CODE_EXT) and stat.S_ISREG(os.lstat(full).st_mode):
                paths.append(os.path.relpath(full, w))
    unsafe = [p for p in paths if not re.fullmatch(r"[ -~]+", p) or "\\" in p]
    if unsafe:                                        # names sha256sum would escape (or non-ASCII): never deployable
        raise ValueError("unsafe file name(s) under scripts/: %r" % unsafe[:3])
    listing = "".join("%s  %s\n" % (V.sha256_file(os.path.join(w, p)), p) for p in sorted(paths, key=os.fsencode))
    return V.sha256_bytes(listing.encode()), len(paths)


def code_deployed_ok(ws=None):
    """S05-6 (O10): -> (ok, why). The scripts must equal the list recorded by the last verified copy
    (logs/env/code_deployed.json, written by s04_78 on both hosts); a missing record counts as a mismatch"""
    p = os.path.join(ws or V.WS, "logs", "env", "code_deployed.json")
    if not os.path.exists(p):
        return False, "no logs/env/code_deployed.json"
    want = V.read_json(p).get("list_sha256")
    try:
        have, n = code_fingerprint(ws)
    except ValueError as e:
        return False, str(e)
    return (have == want), ("scripts list sha256 %s (%d files) != deployed %s" % (have[:12], n, str(want)[:12])
                            if have != want else "ok")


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
    if handle_tool_stall(ws, now_ns):                    # S05-1b: tool out, va continues
        ev.append("tool_out")
        with State(ws) as s:
            snap = json.loads(json.dumps(s))
    dups = enqueue_va_duplicates(ws, now_ns)            # S05-8 (O13): va never waits for a slow tool push
    if dups:
        ev.append("dup")
        with State(ws) as s:
            snap = json.loads(json.dumps(s))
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
                                    "calibration_sha256": V.sha256_file(RS.cal_paths(ws)[0]),
                                    "tool_out": snap.get("tool_out"), "tool_out_stages": snap.get("tool_out_stages")},
                                   ws)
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
        rest = list(s["todo"]) + list(s.get("pushing", {}))
        tool_cannot = (s.get("tool_out") and s["tool_out"].get("kind") not in AUTO_READMIT_KINDS) or \
            (s.get("tool_out") and ((now_ns or time.time_ns()) - (s.get("tool_seen_ns") or 0)) / 1e9 > TOOL_UNREACHABLE_S) \
            or any(not (s.get("tool_gate") or {}).get(k, {}).get("ok") for k in (s.get("tool_gate_refused") or {}))
        if (tool_cannot and rest and not s["claimed"] and all(R.parse_run_id(r)["role"] == "xhost" for r in rest) and
                s["fired"]["calibration"] and all_densify and s["fired"]["joint"]):
            for r in rest:                        # S05-8: only tool-only runs left and tool cannot take them -> skipped
                s["todo"].pop(r, None)
                p_ = s.get("pushing", {}).pop(r, None)
                if p_ is not None:                # a queued push of it gets a stable 'superseded' answer
                    s.setdefault("superseded", {})[r] = {"tool": p_, "time": V.now_iso(), "by": "campaign end"}
                s["done"][r] = {"outcome": "skip", "slot": "tool_gpu0", "time": V.now_iso(),
                                "detail": "campaign end: tool cannot take it (%s); scene va-only" % (
                                    (s.get("tool_out") or {}).get("reason") or "start gate refused")}
        if (not s["todo"] and not s["claimed"] and not s.get("pushing") and s["fired"]["calibration"] and all_densify
                and s["fired"]["joint"] and not s["ended"]):
            s["ended"] = True
            ended = True
        else:
            ended = False
    if ended:
        RS.append_decision({"type": "campaign_end"}, ws)
        log(ws, "END campaign: all runs final")
        ev.append("end")
    return ev


def enqueue_va_duplicates(ws=None, now_ns=None):
    """S05-8 (O13): a main tool run whose records have been pending for more than DUP_AFTER_S is re-run on va with the
    same seed/inputs (attempt numbers from DUP_ATTEMPT_BASE, va only, same stage), once per run; whichever attempt is
    final first is used, the other is recorded as an excluded duplicate (reason 'tool push latency'). -> run ids"""
    now = now_ns or time.time_ns()
    added = []
    with State(ws) as s:
        for rid, p in sorted(s.get("pushing", {}).items()):
            if R.parse_run_id(rid)["role"] != "main" or (now - p["since_ns"]) / 1e9 <= DUP_AFTER_S:
                continue
            if rid in s["todo"] or rid in s["claimed"] or rid in s["done"] or s.get("dup_count", {}).get(rid):
                continue
            s["todo"][rid] = {"stage": p["stage_num"], "stage_name": p["stage"], "added": V.now_iso(),
                              "reason": "tool records pending > %.0f s -> va duplicate (O13)" % DUP_AFTER_S,
                              "va_only": True, "dup_of": {"tool_attempt": p["attempt"], "since": p["since"]}}
            s.setdefault("dup_count", {})[rid] = 1
            added.append(rid)
    for r in added:
        RS.append_decision({"type": "campaign_va_duplicate", "run_id": r, "reason": "tool push latency (O13)"}, ws)
        log(ws, "DUP %s queued on va: tool records pending > %.0f s (O13)" % (r, DUP_AFTER_S))
    return added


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
        tok = (V.read_json(state_path(ws))["claimed"].get(rid) or {}).get("token")   # the claim's own generation
        complete(rid, sl, outcome, det, ws, token=tok)
        events.append(("complete", t, sl, rid, outcome))
        ev = feed(ws, feed_hooks)
        if ev:
            events.append(("feed", t, ev))
    return events
