#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2 only: va start gate for the 164 runs of plan §10, the simulate
command calls the wp2-replica campaign_sim (va only), init's --cut-decision is the user's gate-3 decision file when
plan §10's P > 50 h; the tool commands are kept but refused (v2_runs.HOSTS has only va); EXPERIMENT_PLAN §7, §8, §10).
Original docstring:
WP2 v2 campaign driver (EXPERIMENT_PLAN §15 revision V1, DECISIONS O5; s04, 2026-12-02). See v2_campaign.py.
On va (the hub; global state in outputs/campaign/):
  python scripts/s04_71_campaign.py init [--cut-decision FILE]     create the state with the s06 runs (after s05 passed)
  python scripts/s04_71_campaign.py driver --footprint-gb F         workers for va_gpu6 + va_gpu7 and the feeder (tmux)
  python scripts/s04_71_campaign.py claim --slot S | complete ...   used by the tool driver over ssh (JSON on stdout)
  python scripts/s04_71_campaign.py make --run R                    build + check a condition on va (tool copy path)
  python scripts/s04_71_campaign.py status | stop --reason TEXT
  python scripts/s04_71_campaign.py pair-rerun --run <so3 run> --reason TEXT   plan §8.5 (only while no va driver runs)
On tool:
  python scripts/s04_71_campaign.py driver --footprint-gb F         one worker for tool_gpu0: claims over ssh, runs locally,
                                                                    pushes its records to va (s04_72), reports over ssh
Anywhere (CPU, offline): python scripts/s04_71_campaign.py simulate  whole campaign on synthetic metrics in a temp workspace
Each driver writes outputs/campaign/DRIVER_EXIT_<host>.json when it ends (the orchestrator's single Monitor waits for it).
Start gate (plan §8.4): va at driver start with the maximum number of runs va may take; tool per stage inside
claim on va (S05-1b / O7: n = tool-eligible runs of the stage); running gate per run. Tool unavailability never stops va.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) > 1 and sys.argv[1] in ("driver", "tool-watch"):
    # S05-6 (O10): long-lived jobs hold the deployment barrier SHARED for their lifetime, taken before the workspace
    # modules are imported; a code copy (s04_78) needs it EXCLUSIVELY, so a copy waits for none and a job never starts
    # (blocks here) while a copy runs. Launch these jobs as `flock -s .deploy.lock …` as well (covers this file itself).
    import fcntl
    _DEPLOY_FD = os.open(os.path.join(os.path.dirname(HERE), ".deploy.lock"), os.O_RDWR | os.O_CREAT, 0o644)
    fcntl.flock(_DEPLOY_FD, fcntl.LOCK_SH)
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_campaign as C  # noqa: E402
import v2_common as V  # noqa: E402
import v2_queue as Q  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402

VA_WS = R.HOSTS["va"]["ws"]
RPC_FAILS_STOP = 3
PUSH_MAX_FILE_BYTES = 8 * 1024 * 1024   # S05-4: a "small" record larger than this is a selection error, not pushed
PUSH_TIMEOUT_S = 1800.0
PUSH_RETRY_S = 60.0
PUSH_ATTEMPT_S = 600.0           # S05-8 (O13): one pusher attempt per job (transient ssh errors retried inside it)
PUSH_BACKOFF_MAX_S = 600.0       # S05-8: pause between pusher attempts of a job grows 60 s, 120 s, … up to 10 min
PUSHER_POLL_S = 30.0
PUSHER_EXIT_WAIT_S = 1800.0      # S05-8: on driver exit, pending pushes get up to 30 min, the rest resume at the next start
PUSH_ROUTE = "tool->va ssh (direct)"   # S05-8: measured fastest working route; va cannot reach tool, the relay is slower              # S05-7: pause between retries of a transient ssh failure within the push deadline          # S05-4 (O8): a tool record push not completed within 30 min -> the run returns to va
VA_POLL_S, TOOL_POLL_S, FEED_S = 20, 60, 30


def jprint(obj):
    sys.stdout.write(json.dumps(V._jsonable(obj)) + "\n")


def max_runs(host):
    """upper bound of the runs a host can take in the campaign (start gate, plan §8.4): va = every study run (plan §9
    total minus the 10 tool cross-host refs); tool = cross-host refs + every unpaired fixed run (image kinds and stride
    coarse grid, densify, joint)"""
    if host == "va":
        return 164                                       # wp2-replica plan §10: every run on va
    raise SystemExit("REFUSED: wp2-replica runs on va only (plan §8)")


def start_gate(host, fp):
    ok, need = Q.start_gate(host, max_runs(host), fp, Q.free_gb(V.WS))
    if not ok:
        raise SystemExit("REFUSED: start gate: free %.1f GB < %.1f GB (plan §8.4, %d runs max)" % (Q.free_gb(V.WS), need,
                                                                                                  max_runs(host)))
    return need


def footprint(a):
    tp = os.path.join(V.WS, "docs", "timing.json")
    fp = a.footprint_gb if a.footprint_gb is not None else (V.read_json(tp).get("footprint_gb_per_run") if os.path.exists(tp) else None)
    if fp is None:
        raise SystemExit("REFUSED: no per-run footprint (docs/timing.json from s05)")
    return float(fp)


def run_env(slot, ws=None):
    """S05-9 (O14, environment only): per-slot settings from outputs/campaign/run_env_<host>.json, read at every run start
    (changed without a drain): {"<slot>": {"thread_limit": 8 | null, "local_ns_dir": "/tmp/…" | null}}; absent = defaults"""
    p = os.path.join(C.cdir(ws), "run_env_%s.json" % R.SLOTS[slot]["host"])
    allc = V.read_json(p) if os.path.exists(p) else {}
    if type(allc) is not dict:
        raise ValueError("run env file is not an object: %s" % p)
    cfg = allc.get(slot, {})
    if type(cfg) is not dict or set(cfg) - {"thread_limit", "local_ns_dir"}:
        raise ValueError("bad run env entry for %s: %r (object with thread_limit / local_ns_dir only)" % (slot, cfg))
    env = {k: v for k, v in os.environ.items() if k not in ("V2_THREAD_LIMIT", "V2_LOCAL_NS_DIR")}
    tl, ld = cfg.get("thread_limit"), cfg.get("local_ns_dir")
    if tl is not None:
        if not (type(tl) is int and 1 <= tl <= 112):
            raise ValueError("bad thread_limit %r for %s" % (tl, slot))
        env["V2_THREAD_LIMIT"] = str(tl)
    if ld is not None:
        if not (type(ld) is str and os.path.isabs(ld) and os.path.isdir(ld)):
            raise ValueError("bad local_ns_dir %r for %s" % (ld, slot))
        env["V2_LOCAL_NS_DIR"] = ld
    return env, {"thread_limit": tl, "local_ns_dir": ld}


def run_wrapper(spec, slot, att, log_path):
    env, cfg = run_env(slot)
    with open(log_path, "a") as f:
        f.write("=== %s start %s %s a%d env %s\n" % (V.now_iso(), spec["run_id"], slot, att, cfg))
    r = subprocess.run(["bash", os.path.join(HERE, "s04_10_run.sh"), spec["run_id"], slot, str(att)], cwd=V.WS,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    st = os.path.join(R.run_dir(spec, att), "status.json")
    s = V.read_json(st) if os.path.exists(st) else {"ok": False, "failure_category": "check", "reason": "no status.json"}
    if r.returncode != 0:
        s["ok"] = False
    return s


def base_hooks(host, log_path, stopped):
    def ih(spec):
        cond = os.path.join(V.WS, spec["cond_rel"])
        return V.input_hash(cond, spec["arm"], spec["k"], spec["k"])[0] if os.path.exists(cond) else None
    return {"make": lambda spec: Q.make_condition(spec, host, log_path), "input_hash": ih,
            "known_hashes": lambda spec: Q.known_input_hashes(exclude=spec["run_id"]), "free": lambda: Q.free_gb(V.WS),
            "run": lambda spec, slot, att: run_wrapper(spec, slot, att, log_path),
            "partner_ok": lambda spec: RS.final_attempt(R.make_spec(spec["scene"], spec["comps"], spec["k"], "fixed"))
            is not None, "stopped": stopped}


def exit_record(host, extra, ws=None):
    V.write_json(os.path.join(C.cdir(ws), "DRIVER_EXIT_%s.json" % host), dict({"host": host, "time": V.now_iso()}, **extra))


VA_SLOTS = ("va_gpu6", "va_gpu7")


def dispatch_once(claim_fn, busy_fn, start_fn):
    """one dispatcher tick: idle va slots are offered in the fixed order va_gpu6, va_gpu7 (V1 tie rule) -> claimed ids"""
    got = []
    for slot in VA_SLOTS:
        if busy_fn(slot):
            continue
        rid, why = claim_fn(slot)
        if rid:
            start_fn(slot, rid)
            got.append((slot, rid))
    return got


# =============================================================================================== va
def driver_va(a, ws=None, inner=None):
    """always leaves outputs/campaign/DRIVER_EXIT_va.json (the orchestrator's Monitor waits for it), also on a refusal at
    start or an uncaught error (then the campaign is stopped with the reason). ws/inner: offline tests only."""
    hl = Q.FileLock(Q.host_lock_path("va", ws))           # only the lock owner writes the canonical exit record
    if not hl.acquire():
        V.write_json(os.path.join(C.cdir(ws), "DRIVER_REFUSED_va_%d.json" % time.time_ns()),
                     {"host": "va", "time": V.now_iso(), "reason": "another runner/driver holds the va queue lock"})
        raise SystemExit("REFUSED: another runner/driver holds the va queue lock")
    err = None
    try:
        (inner or _driver_va)(a)
    except SystemExit as e:                               # start refusal (gate, lock): campaign state unchanged
        err = "driver refused/exited: %s" % (e.code,)
        raise
    except BaseException as e:
        err = "driver crashed: %r" % (e,)
        try:
            C.request_stop("va driver crashed: %r" % (e,), ws)
        except Exception:
            pass
        raise
    finally:
        st = V.read_json(C.state_path(ws)) if os.path.exists(C.state_path(ws)) else {}
        exit_record("va", {"error": err, "stop": st.get("stop"), "ended": st.get("ended"),
                           "n_done": len(st.get("done", {})), "n_todo": len(st.get("todo", {})),
                           "n_claimed": len(st.get("claimed", {}))}, ws)
        hl.release()


def guarded_claim(slot, ws=None):
    """S05-6 (O10): a va slot claims only while the scripts equal the deployed list; otherwise the campaign stops
    (running runs finish) and the orchestrator is told why"""
    cok, cwhy = C.code_deployed_ok(ws)
    if not cok:
        C.request_stop("scripts differ from the deployed code (S05-6): %s" % cwhy, ws)
        return None, "stopped: code mismatch"
    return C.claim(slot, ws)


def _driver_va(a):
    fp = footprint(a)
    need = start_gate("va", fp)                           # the va host lock is held by driver_va
    os.makedirs(os.path.join(V.WS, "logs", "queue"), exist_ok=True)
    log_path = os.path.join(V.WS, "logs", "queue", "campaign_va_%s.log" % time.strftime("%Y%m%d_%H%M%S"))
    C.log(None, "DRIVER va start (start gate need %.1f GB)" % need)
    stopped = lambda: bool(V.read_json(C.state_path()).get("stop"))
    hooks = base_hooks("va", log_path, stopped)
    C.recover("va")
    running = {}                                          # slot -> thread
    lock = threading.Lock()

    def work(slot, rid):
        try:
            c = V.read_json(C.state_path())["claimed"].get(rid) or {}
            h = dict(hooks, attempt_floor=lambda sp: C.DUP_ATTEMPT_BASE,                                 # S05-8
                     attempt_cap=lambda sp: C.DUP_ATTEMPT_BASE + Q.MAX_ATTEMPTS - 1) if c.get("dup_of") else hooks
            res = Q.process_run(rid, slot, "va", h)
        except Exception as e:                            # never leave a claim dangling
            res = ("stop", "exception %r" % e)
        C.complete(rid, slot, *C.outcome_of(res))

    last_feed = 0.0
    def busy(slot):
        with lock:
            return slot in running and running[slot].is_alive()

    def start(slot, rid):
        t = threading.Thread(target=work, args=(slot, rid), name=slot)
        with lock:
            running[slot] = t
        t.start()

    while True:                                           # one dispatcher: va_gpu6 always offered first (V1 tie rule)
        dispatch_once(guarded_claim, busy, start)
        if time.time() - last_feed >= FEED_S:
            try:
                C.feed()
            except BaseException as e:                    # incl. SystemExit from a refusing script
                C.request_stop("feeder error: %r" % (e,))
            last_feed = time.time()
        st = V.read_json(C.state_path())
        with lock:
            n_run = sum(1 for t in running.values() if t.is_alive())
        if (st.get("stop") or st.get("ended")) and n_run == 0:
            break
        time.sleep(VA_POLL_S)
    st = V.read_json(C.state_path())
    C.log(None, "DRIVER va exit (stop=%s ended=%s)" % (st.get("stop"), st.get("ended")))


# =============================================================================================== tool
def rpc(args, timeout=600):
    """run s04_71_campaign.py <args> on va over ssh; -> parsed JSON (last line) or raises"""
    cmd = "cd %s && source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2 >/dev/null && " \
          "CUDA_VISIBLE_DEVICES= python scripts/s04_71_campaign.py %s" % (VA_WS, " ".join(_q(x) for x in args))
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=30", "va", "bash -lc %s" % _q(cmd)],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                       timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("rpc %s failed rc=%d: %s" % (args[0], r.returncode, r.stderr[-500:]))
    return json.loads(r.stdout.strip().splitlines()[-1])


def _q(x):
    return "'" + str(x).replace("'", "'\"'\"'") + "'"


def fetch_condition(spec, log_path):
    """S02-17 / plan §8.2: when the s05 determinism verdict is not IDENTICAL, tool uses va's condition bytes: va builds and
    checks it (rpc make), tool copies it and verifies every file against the manifest; the check record says 'copied'"""
    r = rpc(["make", "--run", spec["run_id"]], timeout=3600)
    if not r.get("ok"):
        return False, "va make failed: %s" % r
    cond = os.path.join(V.WS, spec["cond_rel"])
    if os.path.exists(os.path.join(cond, "CONDITION_MANIFEST.json")):          # existing copy: verified every time
        man = V.read_json(os.path.join(cond, "CONDITION_MANIFEST.json"))
        bad = [f for f, sha in man.get("files_sha256", {}).items() if not os.path.exists(os.path.join(cond, f))
               or V.sha256_file(os.path.join(cond, f)) != sha]
        if bad:
            return False, "existing condition copy differs from its manifest: %s" % bad[:3]
    else:
        tmp = tempfile.mkdtemp(prefix=".fetch_", dir=os.path.dirname(cond))
        rc = subprocess.run(["rsync", "-a", "va:%s/%s/" % (VA_WS, spec["cond_rel"]), tmp + "/"],
                            stdin=subprocess.DEVNULL).returncode
        man = V.read_json(os.path.join(tmp, "CONDITION_MANIFEST.json")) if rc == 0 else None
        bad = [f for f, sha in (man or {}).get("files_sha256", {}).items()
               if V.sha256_file(os.path.join(tmp, f)) != sha] if man else ["copy failed"]
        if bad:
            V.make_writable_tree(tmp)
            shutil.rmtree(tmp)
            return False, "copied condition differs: %s" % bad[:3]
        os.rename(tmp, cond)
    man_sha = V.sha256_file(os.path.join(cond, "CONDITION_MANIFEST.json"))
    if man_sha != r.get("manifest_sha256"):
        return False, "manifest sha256 differs from va's"
    V.write_json(os.path.join(V.WS, "logs", "data", "cond_checks", "tool", spec["cond_name"] + ".json"),
                 {"cond": spec["cond_rel"], "manifest_sha256": man_sha, "ok": bool(r.get("check_ok")),
                  "copied_from_va": True, "va_check_record": r.get("check_record"), "time": V.now_iso()})
    return bool(r.get("check_ok")), "copied from va (determinism not IDENTICAL)"


def driver_tool(a):
    fp = footprint(a)        # S05-1b / O7: no whole-campaign start gate on tool; the plan §8.4 start gate is checked per
                             # stage on va inside claim (n = tool-eligible runs of the stage), the running gate per run
    hl = Q.FileLock(Q.host_lock_path("tool"))
    if not hl.acquire():
        raise SystemExit("REFUSED: another runner/driver holds the tool queue lock")
    os.makedirs(os.path.join(V.WS, "logs", "queue"), exist_ok=True)
    log_path = os.path.join(V.WS, "logs", "queue", "campaign_tool_%s.log" % time.strftime("%Y%m%d_%H%M%S"))
    stopfile = os.path.join(Q.qdir(), "STOP_tool")
    hooks = base_hooks("tool", log_path, lambda: os.path.exists(stopfile))
    if not Q.determinism_identical():
        hooks["make"] = lambda spec: (Q.make_condition(spec, "tool", log_path) if spec["is_clean"]
                                      else fetch_condition(spec, log_path))
    try:
        rpc(["recover", "--host", "tool"])                # claims left by a crashed tool driver go back to the todo list
    except Exception as e:
        exit_record("tool", {"reason": "va unreachable at start: %r" % e})
        raise SystemExit("REFUSED: va unreachable at start: %r" % e)

    def L(msg):
        with open(log_path, "a") as f:
            f.write("%s %s\n" % (V.now_iso(), msg))

    stop_evt, exit_by = threading.Event(), [None]

    def pusher():                                         # S05-8 (O13): records go to va in the background
        while True:
            draining = stop_evt.is_set()
            try:
                n = pusher_pass(lambda r, t, job: push_small(r, timeout=t, meta=job),
                                lambda r, a, why: Q.exclude_attempt(r, a, why), L,
                                deadline=lambda: exit_by[0] if stop_evt.is_set() else None)
            except Exception as e:                        # never let the pusher die
                L("pusher error %r" % (e,))
                n = -1
            if draining and (n == 0 or time.time() >= exit_by[0]):
                break
            if draining:                                  # normal timed waits while draining (no busy loop)
                time.sleep(max(0.5, min(PUSHER_POLL_S, exit_by[0] - time.time())))
            else:
                stop_evt.wait(PUSHER_POLL_S)
    th = threading.Thread(target=pusher, name="pusher", daemon=True)
    th.start()
    unrep = {}
    reason = tool_loop(rpc, lambda rid: Q.process_run(rid, "tool_gpu0", "tool", hooks), enqueue_push,
                       lambda: os.path.exists(stopfile), L, time.sleep,
                       gate_args=lambda: ["--free-gb", "%.3f" % Q.free_gb(V.WS), "--footprint-gb", "%.6f" % fp],
                       unreported=unrep, code_ok_fn=C.code_deployed_ok, attempt_fn=tool_attempt)
    exit_by[0] = time.time() + PUSHER_EXIT_WAIT_S
    stop_evt.set()
    th.join()          # bounded: no attempt starts after the exit deadline and none runs past it; host lock held until then
    try:
        tool_out_exit(rpc, reason, unrep, L, time.sleep)
    finally:
        exit_record("tool", {"reason": reason, "unreported": unrep or None, "pushes_pending": len(push_jobs())})
        hl.release()


def push_dir(ws=None):
    return os.path.join(Q.qdir(ws), "push_pending")


def push_jobs(ws=None):
    d = push_dir(ws)
    return sorted(f for f in os.listdir(d) if f.endswith(".json")) if os.path.isdir(d) else []


def tool_attempt(rid, ws=None):
    """highest attempt of rid in this (tool) workspace, None if none"""
    a = R.attempts(R.parse_run_id(rid), ws)
    return max(a) if a else None


def enqueue_push(rid, attempt, ws=None, outcome=None, detail=None, token=None):
    """S05-8 (O13): 'done on tool, push pending' -> a job file the background pusher works on (survives restarts); it
    carries the run's outcome so that va can finalize from the records alone if the completion report is lost"""
    d = push_dir(ws)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "%s__a%s__%s.json" % (rid, attempt, token or "notoken"))   # one job per generation
    if not os.path.exists(p):
        V.write_json(p, {"run": rid, "attempt": attempt, "outcome": outcome, "detail": V._jsonable(detail),
                         "token": token, "queued": V.now_iso(), "tries": 0, "next_try": 0.0, "bigfiles": False,
                         "pushed": False})
    return True, "queued"


def write_bigfile_list(rid, ws=None, stop_fn=None):
    """big files stay on tool: their sha256 list logs/env/bigfiles/<run>.sha256 (written by the pusher when it is not
    draining, never in the training loop). stop_fn() is checked every 8 MiB: True -> interrupted (raises; nothing
    written, the job keeps the obligation for the next pass/start)"""
    import hashlib
    w = ws or V.WS
    bd = os.path.join(w, "logs", "env", "bigfiles")
    os.makedirs(bd, exist_ok=True)
    lines = []
    for rel in C.small_push_selection(rid, ws)["big"]:
        h = hashlib.sha256()
        with open(os.path.join(w, rel), "rb") as f:
            for chunk in iter(lambda: f.read(8 << 20), b""):
                if stop_fn is not None and stop_fn():
                    raise InterruptedError("big-file list of %s interrupted (driver exit)" % rid)
                h.update(chunk)
        lines.append("%s  %s\n" % (h.hexdigest(), rel))
    tmp = os.path.join(bd, rid + ".sha256.tmp")
    with open(tmp, "w") as f:
        f.write("".join(lines))
    os.replace(tmp, os.path.join(bd, rid + ".sha256"))


def pusher_pass(push_fn, exclude_fn, log_fn, now_fn=time.time, ws=None, deadline=None):
    """deadline: a number or a callable returning the live deadline (None = not draining)"""
    dl = deadline if callable(deadline) else (lambda: deadline)
    return _pusher_pass(push_fn, exclude_fn, log_fn, now_fn, ws, dl)


def _pusher_pass(push_fn, exclude_fn, log_fn, now_fn, ws, dl):
    """S05-8 (O13): one pass over the pending pushes (oldest first). push_fn(run, timeout). Success -> job removed; va
    refuses because the run is superseded (a va duplicate won, or campaign end) -> tool's attempt excluded locally
    (reason 'tool push latency'), job removed; any other failure -> retried later with backoff (indefinitely).
    deadline (driver exit): no attempt starts after it and none runs past it. -> number of jobs still pending"""
    for f in push_jobs(ws):
        deadline = dl()                                   # live: draining may begin during a pass
        if deadline is not None and now_fn() >= deadline:
            break
        p = os.path.join(push_dir(ws), f)
        job = V.read_json(p)
        if job.get("next_try", 0) > now_fn():
            continue
        if deadline is None and not job.get("bigfiles"):  # not draining: record the big files first (local, quick)
            try:
                write_bigfile_list(job["run"], ws, stop_fn=lambda: dl() is not None)   # stops when draining begins
                job["bigfiles"] = True
                V.write_json(p, job)
            except Exception as e:
                log_fn("bigfile list %s failed (retried next pass): %r" % (job["run"], e))
        if job.get("pushed"):                             # records already on va; only the big-file list was missing
            if job.get("bigfiles"):
                os.remove(p)
            continue
        t0 = now_fn()
        if deadline is not None and deadline - t0 <= 0:
            break
        budget = PUSH_ATTEMPT_S if deadline is None else min(PUSH_ATTEMPT_S, deadline - t0)   # never past the deadline
        try:
            rec = push_fn(job["run"], budget, job)
            if job.get("bigfiles"):
                os.remove(p)
            else:                                         # keep the job until its big-file list exists too
                job["pushed"] = True
                V.write_json(p, job)
            log_fn("push %s a%s: %s via %s in %.0f s (%d retries inside, after %d earlier tries)" % (
                job["run"], job["attempt"], rec.get("verdict"), PUSH_ROUTE, now_fn() - t0,
                len(rec.get("transient_retries") or []), job["tries"]))
        except Exception as e:
            if "superseded" in str(e):                    # terminal: never pushed again
                exclude_fn(job["run"], job["attempt"], "tool push latency: va duplicate used first (O13)")
                if job.get("bigfiles"):
                    os.remove(p)
                else:                                     # kept until its big-file list exists (next non-draining pass)
                    job["pushed"], job["superseded"] = True, True
                    V.write_json(p, job)
                log_fn("push %s a%s: superseded -> tool attempt excluded locally" % (job["run"], job["attempt"]))
                continue
            job["tries"] += 1
            job["next_try"] = now_fn() + min(PUSH_BACKOFF_MAX_S, 60.0 * 2 ** min(job["tries"] - 1, 4))
            job["last_error"] = repr(e)[-300:]
            V.write_json(p, job)
            log_fn("push %s a%s failed (try %d), next in %.0f s: %s" % (job["run"], job["attempt"], job["tries"],
                                                                       job["next_try"] - now_fn(), repr(e)[-200:]))
    return len(push_jobs(ws))


def _transient_ssh(e):
    """S05-7: an ssh transport failure (ssh exit 255: refused/closed connection, kex failure, timeout) — retried"""
    m = str(e)
    return "rc=255" in m or "kex_exchange_identification" in m or "Connection closed" in m or \
        "Connection timed out" in m or "Connection reset" in m


def push_small(rid, timeout=PUSH_TIMEOUT_S, rpc_fn=None, ssh_fn=None, ws=None, sleep_fn=time.sleep, meta=None):
    """S05-4 (O8), tool side: push only the records va reads (v2_campaign.small_push_selection) of every attempt of rid:
    stage them on va under .incoming/<rid>_<ns>/ with tool's sha256 list, then va's accept-push verifies and places them
    while tool still holds the claim. One monotonic deadline (timeout s) bounds preparation, staging and acceptance; each
    remote step gets only the remaining time. Big files stay on tool, listed with sha256 in logs/env/bigfiles/<rid>.sha256
    (written after a successful push, outside the deadline). -> record dict (raises on failure)"""
    import io
    import tarfile
    w = ws or V.WS
    t0 = time.monotonic()
    deadline = t0 + timeout

    def left():
        r = deadline - time.monotonic()
        if r <= 0:
            raise RuntimeError("push deadline (%.0f s) exhausted" % timeout)
        return r
    sel = C.small_push_selection(rid, ws, max_attempt=(meta or {}).get("attempt"))
    left()
    shas = {}
    for rel in sel["small"]:                              # deadline checked per file during preparation
        if os.path.getsize(os.path.join(w, rel)) > PUSH_MAX_FILE_BYTES:
            raise RuntimeError("small-push file larger than %d B: %s" % (PUSH_MAX_FILE_BYTES, rel))
        shas[rel] = V.sha256_file(os.path.join(w, rel))
        left()
    listing = "".join("%s  %s\n" % (shas[r], r) for r in sorted(shas)).encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for rel in sorted(shas):
            tf.add(os.path.join(w, rel), arcname=rel, recursive=False)
            left()
        ti = tarfile.TarInfo("_push_sha256.txt")
        ti.size = len(listing)
        tf.addfile(ti, io.BytesIO(listing))
    data = buf.getvalue()
    transient_errors = []
    while True:                                       # S05-7 (O8 "no completed push within 30 min"): transient ssh
        stage = os.path.join(".incoming", "%s_%d" % (rid, time.time_ns()))   # failures are retried until the deadline
        try:
            if ssh_fn is None:
                p = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=30", "va",
                                    "mkdir -p %s/%s && tar -xf - -C %s/%s" % (VA_WS, stage, VA_WS, stage)],
                                   input=data, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=left())
                if p.returncode != 0:
                    raise RuntimeError("staging on va failed rc=%d: %s" % (p.returncode, p.stdout[-300:]))
            else:
                left()
                ssh_fn(stage, data)
            rem = left()
            extra = [] if not meta or meta.get("outcome") is None else [
                "--outcome", meta["outcome"], "--attempt", str(meta.get("attempt")), "--detail",
                json.dumps(V._jsonable(meta.get("detail")))[:2000]] + (
                ["--token", meta["token"]] if meta.get("token") else [])          # S05-8: outcome travels with the push
            r = (rpc_fn or (lambda a: rpc(a, timeout=rem)))(["accept-push", "--run", rid, "--stage", stage] + extra)
            break
        except subprocess.TimeoutExpired as e:
            transient_errors.append(repr(e)[-200:])
        except RuntimeError as e:
            if not _transient_ssh(e):                 # a refusal by va (claim, path, conflict, hash) is final
                raise
            transient_errors.append(str(e)[-200:])
        sleep_fn(min(PUSH_RETRY_S, max(0.0, deadline - time.monotonic())))
        left()                                        # deadline exhausted -> raises: the run returns to va (tool out)
    left()
    same = r.get("ok") and r.get("sha256_list") == V.sha256_bytes(listing) and r.get("n") == len(shas)
    verdict = ("IDENTICAL %d files" % len(shas)) if same else "DIFFERENT"
    secs = round(time.monotonic() - t0, 1)
    rec = {"run": rid, "verdict": verdict, "n_files": len(shas), "bytes_tar": len(data), "n_big_kept_on_tool": len(sel["big"]),
           "transient_retries": transient_errors, "route": PUSH_ROUTE,
           "seconds": secs, "stage": stage, "va": r, "time": V.now_iso()}
    V.write_json(os.path.join(w, "logs", "env", "push_small_%s_%s.json" % (time.strftime("%Y%m%d_%H%M%S"), rid)), rec)
    if not same:
        raise RuntimeError("push verdict DIFFERENT: %s" % r)
    return rec


def tool_out_exit(rpc_fn, reason, unrep, log_fn, sleep_fn, tries=RPC_FAILS_STOP):
    """S05-1b / O7: the tool driver leaves (any reason other than stopped/ended): first re-send a completion whose report
    was lost (any outcome, incl. stop / tool_out: exactly the normal 'complete' rpc), then tell va that tool is out (va
    continues). Best effort: tool-watch on va covers a lost tool-out through the tool-only rules (and turns a pushed but
    unreported check failure of a tool-only run into a stop). -> last rpc answer or None"""
    if str(reason).startswith(("stopped", "ended")):
        return None
    def send(args):
        for _ in range(tries):
            try:
                return True, rpc_fn(args)
            except Exception as e:
                log_fn("rpc %s failed: %r" % (args[0], e))
                sleep_fn(TOOL_POLL_S)
        return False, None
    payload = []
    if unrep.get("run"):
        payload = (["--pending-push", "--attempt", str(unrep["attempt"])] if unrep.get("attempt") is not None else []) + \
            (["--token", unrep["token"]] if unrep.get("token") else []) + \
            ["--run", unrep["run"], "--slot", "tool_gpu0", "--outcome", unrep["outcome"], "--detail",
                   json.dumps(V._jsonable(unrep.get("detail")))[:2000]]
        ok, ans = send(["complete"] + payload)
        if ok:
            payload = []                                  # delivered; otherwise tool-out carries it
    ok, ans = send(["tool-out", "--reason", "tool driver ended: %s" % reason] + payload)
    return ans


TOOL_OUT_DETAILS = ("running gate", "STOP requested before attempt")


def tool_loop(rpc_fn, run_fn, push_fn, stopped_fn, log_fn, sleep_fn, gate_args=None, unreported=None, code_ok_fn=None,
              attempt_fn=None):
    """tool worker: claim over rpc -> run -> push records -> report over rpc. -> exit reason.
    3 consecutive rpc failures (claim) or 3 failed reports of one run = va unreachable -> tool stops (V1 item 5).
    S05-1b / O7: gate_args() adds tool's free disk + footprint to each claim (per-stage start gate on va); a claim refused
    with 'tool_out', or a run stopped before its attempt by the running gate / STOP_tool (reported as outcome tool_out:
    the run returns to va), ends the tool driver without stopping va"""
    fails = 0
    while not stopped_fn():
        if code_ok_fn is not None:                        # S05-6 (O10): never claim with undeployed code -> tool leaves
            cok, cwhy = code_ok_fn()
            if not cok:
                return "code mismatch (S05-6): %s" % cwhy
        try:
            r = rpc_fn(["claim", "--slot", "tool_gpu0"] + (gate_args() if gate_args else []))
            fails = 0
        except Exception as e:
            fails += 1
            log_fn("rpc claim failed (%d): %r" % (fails, e))
            if fails >= RPC_FAILS_STOP:
                return "va unreachable (%d rpc failures)" % fails
            sleep_fn(TOOL_POLL_S)
            continue
        rid = r.get("run_id")
        if not rid:
            if str(r.get("why", "")).startswith(("stopped", "ended", "tool_out:")):
                return r["why"]                           # 'tool_out stage N' (stage-local): keep polling
            sleep_fn(TOOL_POLL_S)
            continue
        token = r.get("token")                            # S05-8: claim generation
        log_fn("claimed %s" % rid)
        try:
            res = run_fn(rid)
        except Exception as e:
            res = ("stop", "exception %r" % e)
        outcome, det = C.outcome_of(res)
        if outcome == "stop" and any(x in str(det) for x in TOOL_OUT_DETAILS):
            outcome = "tool_out"                          # no attempt was made: va takes the run, va continues
        att = (attempt_fn or tool_attempt)(rid) if outcome in ("ok", "skip", "failed", "stop") else None
        extra = ["--token", token] if token else []      # S05-8: every tool completion names its claim generation
        if att is not None:                               # S05-8 (O13): done on tool, records pushed in the background
            push_fn(rid, att, outcome=outcome, detail=det, token=token)
            extra += ["--pending-push", "--attempt", str(att)]
        for _ in range(RPC_FAILS_STOP):
            try:
                rpc_fn(["complete", "--run", rid, "--slot", "tool_gpu0", "--outcome", outcome, "--detail",
                        json.dumps(V._jsonable(det))[:2000]] + extra)
                break
            except Exception as e:
                log_fn("rpc complete failed: %r" % e)
                sleep_fn(TOOL_POLL_S)
        else:
            if unreported is not None:                    # S05-1b: the driver's fallback tool-out rpc reports it
                unreported.update(run=rid, outcome=outcome, detail=det, attempt=att, token=token)
            return "va unreachable while reporting %s" % rid
        log_fn("completed %s: %s" % (rid, outcome))
        if outcome == "tool_out":
            return "tool_out: %s" % (det,)
    return "STOP_tool file"


# =============================================================================================== rpc side (va)
def cmd_claim(a):
    if R.host_key() != "va":
        raise SystemExit("REFUSED: the campaign state lives on va")
    gate = None
    if a.free_gb is not None or a.footprint_gb is not None:
        if a.free_gb is None or a.footprint_gb is None:
            raise SystemExit("REFUSED: --free-gb and --footprint-gb go together")
        gate = {"free": a.free_gb, "footprint": a.footprint_gb}
    rid, why = C.claim(a.slot, gate=gate)
    tok = (V.read_json(C.state_path())["claimed"].get(rid) or {}).get("token") if rid else None
    jprint({"run_id": rid, "why": why, "token": tok})


def cmd_complete(a):
    if R.host_key() != "va":
        raise SystemExit("REFUSED: the campaign state lives on va")
    try:
        det = json.loads(a.detail) if a.detail else None
    except ValueError:
        det = a.detail
    stop = C.complete(a.run, a.slot, a.outcome, det, pending=a.pending_push, attempt=a.attempt, token=a.token)
    jprint({"ok": True, "stop": stop})


def cmd_make(a):
    if R.host_key() != "va":
        raise SystemExit("REFUSED: make for tool runs on va")
    spec = R.parse_run_id(a.run)
    log_path = os.path.join(V.WS, "logs", "queue", "campaign_make_for_tool.log")
    ok, why = Q.make_condition(spec, "va", log_path)
    man = os.path.join(V.WS, spec["cond_rel"], "CONDITION_MANIFEST.json")
    rec = os.path.join(V.WS, "logs", "data", "cond_checks", "va", spec["cond_name"] + ".json")
    jprint({"ok": os.path.exists(man), "check_ok": ok, "why": why,
            "manifest_sha256": V.sha256_file(man) if os.path.exists(man) else None,
            "check_record": V.read_json(rec) if os.path.exists(rec) else None})


def cmd_resume(a):
    if R.host_key() != "va":
        raise SystemExit("REFUSED: the campaign state lives on va")
    hl = Q.FileLock(Q.host_lock_path("va"))
    if not hl.acquire():
        raise SystemExit("REFUSED: a va driver is running (resume only while it is stopped)")
    try:
        jprint(C.resume(a.reason, a.decision, rerun=a.rerun))
    finally:
        hl.release()


def cmd_accept_push(a):
    if R.host_key() != "va":
        raise SystemExit("REFUSED: the campaign state lives on va")
    try:
        det = json.loads(a.detail) if a.detail else None
    except ValueError:
        det = a.detail
    jprint(C.accept_push(a.run, a.stage, outcome=a.outcome, detail=det, attempt=a.attempt, token=a.token))


def cmd_tool_reenter(a):
    if R.host_key() != "va":
        raise SystemExit("REFUSED: the campaign state lives on va")
    jprint(C.tool_reenter(a.reason))


def cmd_push_small(a):
    if R.host_key() != "tool":
        raise SystemExit("REFUSED: push-small runs on tool")
    jprint(push_small(a.run))


def cmd_tool_out(a):
    if R.host_key() != "va":
        raise SystemExit("REFUSED: the campaign state lives on va")
    applied = None
    if a.run:                                             # a completion the tool driver could not deliver (S05-1b)
        try:
            det = json.loads(a.detail) if a.detail else None
        except ValueError:
            det = a.detail
        try:
            C.complete(a.run, a.slot, a.outcome, det, pending=a.pending_push, attempt=a.attempt, token=a.token)
            applied = True
        except RuntimeError as e:                        # already recorded / not claimed by tool: nothing to apply
            applied = "not applied: %s" % e
    jprint({"marked": C.mark_tool_out(a.reason, kind=a.kind), "completion": applied})


def cmd_tool_watch(a):
    """S05-1b / O7 (va, new code, own tmux): every 60 s mark tool out on a tool-only stall, before the s04 stop rules of a
    va driver started with the s04 code can fire; ends when the campaign has stopped or ended"""
    if R.host_key() != "va":
        raise SystemExit("REFUSED: the campaign state lives on va")
    C.log(None, "TOOL-WATCH start (tool unreachable after %.0f s, tool claim lease fraction %.2f, va duplicates after "
                "%.0f s)" % (C.TOOL_UNREACHABLE_S, C.TOOL_ONLY_LEASE_FRACTION, C.DUP_AFTER_S))
    while True:
        st = V.read_json(C.state_path())
        if st.get("stop") or st.get("ended"):
            break
        try:
            C.handle_tool_stall()
        except Exception as e:                            # never stop the campaign from here; report and retry
            C.log(None, "TOOL-WATCH error %r" % (e,))
        time.sleep(a.every)
    C.log(None, "TOOL-WATCH exit")


def cmd_status(a):
    s = V.read_json(C.state_path())
    by = {}
    for d in s["done"].values():
        by[d["outcome"]] = by.get(d["outcome"], 0) + 1
    jprint({"todo": len(s["todo"]), "claimed": s["claimed"], "done": by, "fired": {
        "calibration": s["fired"]["calibration"], "crosshost": s["fired"]["crosshost"],
        "densify": sorted(s["fired"]["densify"]), "so3": len(s["fired"]["so3"]), "joint": s["fired"]["joint"]},
        "stop": s["stop"], "ended": s["ended"]})


def cmd_simulate(a):
    sys.path.insert(0, os.path.join(HERE, "tests"))
    import campaign_sim
    if a.crosshost_fail:
        raise SystemExit("REFUSED: wp2-replica has no cross-host check (X13)")
    res = campaign_sim.run_simulation(keep=a.keep)
    jprint(res["summary"])
    sys.exit(0 if res["summary"]["invariants_ok"] else 1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--cut-decision")
    p = sub.add_parser("driver")
    p.add_argument("--footprint-gb", type=float)
    p = sub.add_parser("claim")
    p.add_argument("--slot", required=True)
    p.add_argument("--free-gb", type=float)                # S05-1b: tool's per-stage start gate inputs
    p.add_argument("--footprint-gb", type=float)
    p = sub.add_parser("complete")
    p.add_argument("--run", required=True)
    p.add_argument("--slot", required=True)
    p.add_argument("--outcome", required=True, choices=("ok", "skip", "failed", "retry_va", "stop", "tool_out"))
    p.add_argument("--detail")
    p.add_argument("--pending-push", action="store_true")     # S05-8: done on tool, records pending
    p.add_argument("--attempt", type=int)
    p.add_argument("--token")
    p = sub.add_parser("recover")
    p.add_argument("--host", required=True, choices=("tool",))
    p = sub.add_parser("make")
    p.add_argument("--run", required=True)
    sub.add_parser("status")
    p = sub.add_parser("resume")
    p.add_argument("--reason", required=True)
    p.add_argument("--decision", required=True)
    p.add_argument("--rerun")
    p = sub.add_parser("accept-push")
    p.add_argument("--run", required=True)
    p.add_argument("--stage", required=True)
    p.add_argument("--outcome", choices=("ok", "skip", "failed", "stop"))      # S05-8: the run's outcome (receipt)
    p.add_argument("--detail")
    p.add_argument("--attempt", type=int)
    p.add_argument("--token")
    p = sub.add_parser("tool-reenter")
    p.add_argument("--reason", required=True)
    p = sub.add_parser("push-small")
    p.add_argument("--run", required=True)
    p = sub.add_parser("tool-out")
    p.add_argument("--reason", required=True)
    p.add_argument("--run")                               # optional undelivered completion (applied first)
    p.add_argument("--slot", choices=("tool_gpu0",))
    p.add_argument("--outcome", choices=("ok", "skip", "failed", "retry_va", "stop", "tool_out"))
    p.add_argument("--detail")
    p.add_argument("--pending-push", action="store_true")
    p.add_argument("--attempt", type=int)
    p.add_argument("--token")
    p.add_argument("--kind", default="unreachable", choices=("unreachable", "disk", "manual", "failures"))
    p = sub.add_parser("tool-watch")
    p.add_argument("--every", type=float, default=60.0)
    p = sub.add_parser("stop")
    p.add_argument("--reason", required=True)
    p = sub.add_parser("pair-rerun")
    p.add_argument("--run", required=True)
    p.add_argument("--reason", required=True)
    p = sub.add_parser("simulate")
    p.add_argument("--crosshost-fail", action="store_true")
    p.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if a.cmd == "init":
        if R.host_key() != "va":
            raise SystemExit("REFUSED: init on va")
        s = C.init(cut_decision=a.cut_decision)
        jprint({"todo": len(s["todo"]), "t": s["t"]})
    elif a.cmd == "driver":
        (driver_va if R.host_key() == "va" else driver_tool)(a)
    elif a.cmd == "stop":
        C.request_stop(a.reason)
    elif a.cmd == "recover":
        if R.host_key() != "va":
            raise SystemExit("REFUSED: the campaign state lives on va")
        jprint({"recovered": C.recover(a.host)})
    elif a.cmd == "pair-rerun":
        if R.host_key() != "va":
            raise SystemExit("REFUSED: pair re-runs on va")
        jprint({"requeued": C.pair_rerun(a.run, a.reason)})
    else:
        {"claim": cmd_claim, "complete": cmd_complete, "make": cmd_make, "status": cmd_status, "tool-out": cmd_tool_out,
         "accept-push": cmd_accept_push, "resume": cmd_resume, "tool-reenter": cmd_tool_reenter, "push-small": cmd_push_small,
         "tool-watch": cmd_tool_watch,
         "simulate": cmd_simulate}[a.cmd](a)


if __name__ == "__main__":
    main()
