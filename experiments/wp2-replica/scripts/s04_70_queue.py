#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2 only: the campaign step is s05 (one list, X23) and is refused here
like v2's s06-s10 (it runs through s04_71_campaign.py); this static queue serves s04_smoke / s04_timing (room0, va) and
pair re-runs; --retry-va and static build/run of s05 are refused (C7); EXPERIMENT_PLAN §7, §11). Original docstring:
WP2 v2 queue (EXPERIMENT_PLAN §8.1, §8.4, §8.5; s04, 2026-12-02). One runner process per host, one worker per GPU slot.
Plan revision V1 (DECISIONS O5): s06-s10 are executed by the dynamic campaign (s04_71_campaign.py); this static queue is
used for s05 (smoke + timing, every run pinned to its host by role) and stays available as a dry run / reference.
  python scripts/s04_70_queue.py build   --step s06            run list + deterministic assignment -> outputs/queue/
                                                               runlist_<step>.json, queue_<step>.json (refuses to change an
                                                               existing queue: the assignment is not edited during a step)
  python scripts/s04_70_queue.py dry-run --step s06            print the run list and slot assignment; nothing is written,
                                                               no condition is built, nothing is trained
  python scripts/s04_70_queue.py run     --step s06 [--footprint-gb F]    execute THIS host's slots of queue_<step>.json
  python scripts/s04_70_queue.py build   --step s07 --retry-va   (on va, after s04_72_push_results.sh brought tool's records
                                                               and retry_va_<step>.json) -> queue_<step>_retry_va.json
  python scripts/s04_70_queue.py run     --step s07 --retry-va   execute it on va (the retry is the run's second attempt)
  python scripts/s04_70_queue.py pair-rerun --run <so3 run> --reason "..."   plan §8.5 pair re-run (orchestrator decision):
                                                               both members' attempts excluded, both re-run on va
Per run (worker of a slot): skip if a successful attempt exists; so3 pair runs only after their fixed partner succeeded;
make stage (condition build + s03_70 check, per-condition lock; tool builds only after the s05 cross-host determinism
verdict is IDENTICAL); identical-input skip (plan §7.1); running disk gate (< 30 GB -> stop); bash s04_10_run.sh;
retry once with the same seed on the same slot (OOM on tool -> retry list for va); check failure -> the host queue stops
after the current runs (plan §8.5; remembered across restarts through status.json); a second failure ->
outputs/failures_<host>.csv (repeat missing).
Start gate (plan §8.4): free >= assigned runs x footprint x 1.5 + 30 GB (va also >= 150 GB); footprint from docs/timing.json
(s05) or --footprint-gb (s05 only). STOP file: outputs/queue/STOP_<host> stops the host after the current runs.
Run inside tmux; the log is logs/queue/<step>_<host>_<ts>.log.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_queue as Q  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402


def show(q):
    print("step %s: %d runs, d source: %s, cross-host pass: %s" % (q["step"], q["n_runs"], q["d_source"], q["crosshost_pass"]))
    for slot in R.SLOT_ORDER:
        lst = q["assignment"][slot]
        print("  %-9s (physical GPU %d, %s) %3d runs, load %.0f s" % (slot, R.SLOTS[slot]["phys"], R.SLOTS[slot]["host"],
                                                                       len(lst), q["load_s"][slot]))
        for rid in lst:
            print("      " + rid)


def qname(a):
    return a.step + ("_retry_va" if getattr(a, "retry_va", False) else "")


def refuse_unplanned(a):
    """C7: wp2-replica has no tool host, so no retry_va queues; the campaign step is never built or run statically"""
    if getattr(a, "retry_va", False):
        raise SystemExit("REFUSED: no --retry-va queues in wp2-replica (va only, no tool OOM path; C7)")
    if a.step in CAMPAIGN_STEPS:
        raise SystemExit("REFUSED: s05 runs as one campaign (plan §7): scripts/s04_71_campaign.py")


def cmd_build(a):
    refuse_unplanned(a)
    if a.retry_va and R.host_key() != "va":
        raise SystemExit("REFUSED: retry queues are built and run on va")
    q = Q.build_queue(a.step, retry=a.retry_va)
    os.makedirs(Q.qdir(), exist_ok=True)
    rp, qp = os.path.join(Q.qdir(), "runlist_%s.json" % qname(a)), os.path.join(Q.qdir(), "queue_%s.json" % qname(a))
    rl = {"step": a.step, "runs": [{"run_id": r, "allowed_slots": Q.allowed_slots(R.parse_run_id(r), q["crosshost_pass"])}
                                   for r in q["runs"]]}
    for p, obj in ((rp, rl), (qp, q)):
        if os.path.exists(p):
            old = V.read_json(p)
            keep = {k: v for k, v in old.items() if k != "created"}
            if keep != json.loads(json.dumps(V._jsonable({k: v for k, v in obj.items() if k != "created"}))):
                raise SystemExit("REFUSED: %s exists with a different content (assignment is fixed during a step)" % p)
            continue
        V.write_json(p, obj)
    show(q)
    print("written %s, %s" % (rp, qp))


def real_hooks(host, log_path):
    def run(spec, slot, att):
        with open(log_path, "a") as f:
            f.write("=== %s start %s %s a%d\n" % (V.now_iso(), spec["run_id"], slot, att))
        r = subprocess.run(["bash", os.path.join(HERE, "s04_10_run.sh"), spec["run_id"], slot, str(att)], cwd=V.WS,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        st = os.path.join(R.run_dir(spec, att), "status.json")
        s = V.read_json(st) if os.path.exists(st) else {"ok": False, "failure_category": "check", "reason": "no status.json"}
        s["wrapper_exit"] = r.returncode
        if r.returncode != 0:
            s["ok"] = False
        return s

    def ih(spec):
        cond = os.path.join(V.WS, spec["cond_rel"])
        return V.input_hash(cond, spec["arm"], spec["k"], spec["k"])[0] if os.path.exists(cond) else None

    return {"make": lambda spec: Q.make_condition(spec, host, log_path), "input_hash": ih,
            "known_hashes": lambda spec: Q.known_input_hashes(exclude=spec["run_id"]),
            "free": lambda: Q.free_gb(V.WS), "run": run,
            "partner_ok": lambda spec: RS.final_attempt(R.make_spec(spec["scene"], spec["comps"], spec["k"], "fixed"))
            is not None}


CAMPAIGN_STEPS = ("s05",)                                  # wp2-replica: the one campaign list (X23)


def cmd_run(a):
    refuse_unplanned(a)
    host = R.host_key()
    hl = Q.FileLock(Q.host_lock_path(host))                 # one runner per host, taken before anything else
    if not hl.acquire():
        raise SystemExit("REFUSED: another queue runner holds the %s queue lock" % host)
    qp = os.path.join(Q.qdir(), "queue_%s.json" % qname(a))
    if not os.path.exists(qp):
        raise SystemExit("REFUSED: %s missing (build first)" % qp)
    q = V.read_json(qp)
    if a.retry_va and host != "va":
        raise SystemExit("REFUSED: retry queues run on va")
    mine = [r for s in R.SLOT_ORDER if R.SLOTS[s]["host"] == host for r in q["assignment"][s]]
    for s in R.SLOT_ORDER:
        if R.SLOTS[s]["host"] == host and R.slot_violations(s, host):
            raise SystemExit("REFUSED: slot %s" % s)
    tp = os.path.join(V.WS, "docs", "timing.json")
    fp = a.footprint_gb if a.footprint_gb is not None else (V.read_json(tp).get("footprint_gb_per_run") if os.path.exists(tp) else None)
    if fp is None:
        raise SystemExit("REFUSED: no per-run disk footprint (docs/timing.json from s05, or --footprint-gb in s05)")
    ok, need = Q.start_gate(host, len(mine), float(fp), Q.free_gb(V.WS))
    if not ok:
        raise SystemExit("REFUSED: start gate: free %.1f GB < %.1f GB (plan §8.4)" % (Q.free_gb(V.WS), need))
    ts = time.strftime("%Y%m%d_%H%M%S")
    os.makedirs(os.path.join(V.WS, "logs", "queue"), exist_ok=True)
    log_path = os.path.join(V.WS, "logs", "queue", "%s_%s_%s.log" % (a.step, host, ts))
    lock = threading.Lock()

    def log(msg):
        with lock, open(log_path, "a") as f:
            f.write("%s %s\n" % (V.now_iso(), msg))
        print(msg, flush=True)

    log("START step=%s host=%s runs=%d free=%.1f GB start-gate need=%.1f GB queue sha256=%s" % (
        a.step, host, len(mine), Q.free_gb(V.WS), need, V.sha256_file(qp)))
    stop = threading.Event()
    stopfile = os.path.join(Q.qdir(), "STOP_%s" % host)

    def watch():
        while not stop.is_set():
            if os.path.exists(stopfile):
                log("STOP file found: stopping after the current runs")
                stop.set()
            time.sleep(10)
    w = threading.Thread(target=watch, daemon=True)
    w.start()
    hooks = real_hooks(host, log_path)
    hooks["stopped"] = lambda: os.path.exists(stopfile)          # checked synchronously before every run / attempt
    res, stopped = Q.run_host(q, host, hooks, log, stop=stop)
    retry = [d for s in res.values() for (_, r, d) in s if r == "retry_va"]
    if retry:
        p = os.path.join(Q.qdir(), "retry_va_%s.json" % a.step)
        old = V.read_json(p) if os.path.exists(p) else []
        V.write_json(p, old + retry)
        log("RETRY ON VA NEEDED: %d run(s) -> %s; push records (s04_72_push_results.sh), then on va: build/run --retry-va"
            % (len(retry), p))
    summary = {"step": a.step, "host": host, "results": {s: [list(x) for x in v] for s, v in res.items()},
               "stopped": stopped, "retry_va": retry, "end": V.now_iso()}
    V.write_json(os.path.join(Q.qdir(), "result_%s_%s_%s.json" % (a.step, host, ts)), summary)
    stop.set()
    hl.release()
    n = {k: sum(1 for s in res.values() for x in s if x[1] == k) for k in ("ok", "skip", "failed", "retry_va", "stop",
                                                                            "not_started")}
    log("END %s stopped=%s" % (n, stopped))
    sys.exit(1 if stopped or n["failed"] else (3 if retry else 0))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("build", "dry-run", "run"):
        p = sub.add_parser(n)
        p.add_argument("--step", choices=Q.STEPS + (("pair_rerun",) if n == "run" else ()), required=True)
        if n == "run":
            p.add_argument("--footprint-gb", type=float)
        if n in ("build", "run"):
            p.add_argument("--retry-va", action="store_true")
    p = sub.add_parser("pair-rerun")
    p.add_argument("--run", required=True, help="the so3 member's run id")
    p.add_argument("--reason", required=True)
    a = ap.parse_args()
    if a.cmd == "dry-run":
        show(Q.build_queue(a.step, retry=False))
        print("DRY RUN: nothing written, built or trained")
    elif a.cmd == "build":
        cmd_build(a)
    elif a.cmd == "pair-rerun":
        if R.host_key() != "va":
            raise SystemExit("REFUSED: pair re-runs are prepared and run on va")
        hl = Q.FileLock(Q.host_lock_path("va"))          # no runner may be active while attempts are excluded
        if not hl.acquire():
            raise SystemExit("REFUSED: a queue runner is active on va")
        try:
            qp = os.path.join(Q.qdir(), "queue_pair_rerun.json")
            if os.path.exists(qp):
                raise SystemExit("REFUSED: %s exists (finish/archive the previous pair re-run first)" % qp)
            runs = Q.pair_rerun(a.run, reason=a.reason)
            q = {"step": "pair_rerun", "n_runs": 2, "runs": runs, "reason": a.reason, "created": V.now_iso(),
                 "assignment": {"va_gpu6": runs, "va_gpu7": [], "tool_gpu0": []},       # one slot: fixed first, then so3
                 "load_s": {s: 0.0 for s in R.SLOT_ORDER}, "d_source": "pair re-run (serialized)",
                 "crosshost_pass": {}}
            V.write_json(qp, q)
        finally:
            hl.release()
        print("pair re-run prepared: %s -> run with: s04_70_queue.py run --step pair_rerun --footprint-gb <F>" % runs)
    else:
        cmd_run(a)


if __name__ == "__main__":
    main()
