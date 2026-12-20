#!/usr/bin/env python
"""WP2 v2 part B (s04) queue library: run lists per step, deterministic slot assignment, disk gates, slot/host locks,
make stage (condition build + check), retry rule. EXPERIMENT_PLAN §7.3, §8.1, §8.4, §8.5 (S02-10, S02-18); s04, 2026-12-02.
CPU only; the GPU work is done by s04_10_run.sh, called by the runner (s04_70_queue.py). Functions take injectable
callables so the offline tests exercise the logic without a GPU.
"""
import csv
import fcntl
import json
import os
import shutil
import subprocess
import sys
import threading
import time

import v2_common as V
import v2_results as RS
import v2_runs as R

ASSUMED_RUN_S = {"va": 360.0, "tool": 600.0}          # plan §9 assumptions (6 / 10 min), replaced by s05 docs/timing.json
START_GATE_MARGIN_GB = 30.0                           # plan §8.4
START_GATE_FACTOR = 1.5
VA_START_MIN_FREE_GB = 150.0                          # plan §8.4 (RB, shared disk)
RUN_GATE_FREE_GB = 30.0
MAX_ATTEMPTS = 2                                      # plan §8.5: one retry, same seed
STEPS = ("s05_smoke", "s05_timing", "s06", "s07", "s08", "s09", "s10")


def qdir(ws=None):
    return RS.outp(ws, "queue")


# =============================================================================================== run lists
def runlist(step, ws=None):
    """-> list of run ids planned for a step (plan §9/§10); s08/s10 from the planners' files"""
    rids = []
    if step == "s05_smoke":
        for role in ("smoke_tool", "smoke_va"):
            rids += [R.make_run_id("fr1", [], 0, arm, role) for arm in ("fixed", "so3")]
    elif step == "s05_timing":
        rids = [R.make_run_id("fr1", [], 0, "fixed", "timing_va"), R.make_run_id("fr1", [], 0, "so3", "timing_va"),
                R.make_run_id("fr1", [], 0, "fixed", "timing_tool")]
    elif step == "s06":
        for sc in R.SCENE_SHORT:
            for k in range(5):
                rids += [R.make_run_id(sc, [], k, "fixed"), R.make_run_id(sc, [], k, "so3"),
                         R.make_run_id(sc, [], k, "fixed", "xhost")]
    elif step in ("s07", "s09"):
        for sc in R.SCENE_SHORT:
            L = V.load_levels(sc)
            kinds = V.KINDS if step == "s07" else V.GEOM_KINDS
            for kind in kinds:
                for lv in L["kinds"][kind]["levels"]:
                    for k in (0, 1):
                        rids.append(R.make_run_id(sc, [(kind, lv)], k, "fixed" if step == "s07" else "so3"))
    elif step == "s08":
        for sc in R.SCENE_SHORT:
            p = RS.outp(ws, sc, "densify_plan_%s.json" % sc)
            per_kind = [RS.outp(ws, sc, "densify", "densify_plan_%s_%s.json" % (sc, kd)) for kd in V.KINDS]
            if os.path.exists(p):
                rids += V.read_json(p)["runs"]
            elif all(os.path.exists(q) for q in per_kind):          # campaign mode (plan revision V1)
                for q in per_kind:
                    rids += V.read_json(q)["runs"]
            else:
                raise RuntimeError("missing densify plans for %s (plan_densify.py)" % sc)
    elif step == "s10":
        p = RS.outp(ws, "fr1", "joint_axes.json")
        if not os.path.exists(p):
            raise RuntimeError("missing %s (plan_joint.py)" % p)
        rids = list(V.read_json(p)["runs"])
    else:
        raise ValueError("unknown step %r" % step)
    if len(set(rids)) != len(rids):
        raise RuntimeError("duplicate run ids in %s" % step)
    specs = [R.parse_run_id(r) for r in rids]
    if step == "s08":
        per = {}
        for sp in specs:
            if sp["arm"] != "fixed" or sp["role"] != "main" or len(sp["kinds"]) != 1:
                raise RuntimeError("densify run %s must be a fixed-arm single-kind main run" % sp["run_id"])
            per[(sp["scene"], sp["kinds"][0])] = per.get((sp["scene"], sp["kinds"][0]), 0) + 1
        if any(n > 6 for n in per.values()):
            raise RuntimeError("more than 6 densify runs for %s" % [k for k, n in per.items() if n > 6])
    if step == "s10":
        pairs = {}
        for sp in specs:
            if sp["scene"] != "fr1" or sp["arm"] != "fixed" or sp["role"] != "main" or len(sp["kinds"]) != 2 or \
                    sp["k"] not in (0, 1):
                raise RuntimeError("joint run %s must be an fr1 fixed-arm main pair run with k 0/1" % sp["run_id"])
            pairs[tuple(sorted(sp["kinds"]))] = pairs.get(tuple(sorted(sp["kinds"])), 0) + 1
        if len(specs) != 24 or sorted(pairs.values()) != [8, 8, 8] or \
                set(pairs) != {tuple(sorted(p)) for p in V.JOINT_PAIRS}:
            raise RuntimeError("joint run list must be 3 plan pairs x 8 runs: %s" % pairs)
    return rids


def crosshost_pass(ws=None):
    out = {}
    for sc in R.SCENE_SHORT:
        p = RS.outp(ws, "crosshost_%s.json" % sc)
        out[sc] = bool(os.path.exists(p) and V.read_json(p).get("pass") is True)
    return out


_LEVELS = {}


def coarse_levels(scene, kind):
    """locked coarse levels (levels.json verified against its lock once per process)"""
    if scene not in _LEVELS:
        _LEVELS[scene] = V.load_levels(scene)
    return [float(x) for x in _LEVELS[scene]["kinds"][kind]["levels"]]


def is_pair_partner(spec):
    """fixed coarse pose-kind runs k 0/1: partners of the so3 pairs, va only (plan §7.3, §8.1 (ii))"""
    if spec["arm"] != "fixed" or spec["role"] != "main" or len(spec["kinds"]) != 1 or spec["kinds"][0] not in V.GEOM_KINDS:
        return False
    lv = coarse_levels(spec["scene"], spec["kinds"][0])
    return float(spec["comps"][0][1]) in lv and spec["k"] in (0, 1)


def allowed_slots(spec, xpass):
    """plan §8.1 constraints"""
    va = ["va_gpu6", "va_gpu7"]
    if spec["role"] in ("xhost", "smoke_tool", "timing_tool"):
        return ["tool_gpu0"]
    if spec["role"] in ("smoke_va", "timing_va"):
        return va
    if spec["is_clean"] or spec["arm"] == "so3" or is_pair_partner(spec):
        return va
    if not xpass.get(spec["scene"], False):
        return va
    return va + ["tool_gpu0"]


def run_seconds(ws=None):
    p = os.path.join(ws or V.WS, "docs", "timing.json")
    if os.path.exists(p):
        t = V.read_json(p)
        return t["per_run_s"], "docs/timing.json sha256 %s" % V.sha256_file(p)
    return {h: {"fixed": s, "so3": s} for h, s in ASSUMED_RUN_S.items()}, "plan §9 assumption (va 6 min, tool 10 min)"


def assign(rids, xpass, d_table):
    """plan §8.1: sort by (-d(va, run), run_id); each run to the allowed slot with the smallest load + d(slot, run);
    ties va_gpu6 < va_gpu7 < tool_gpu0. -> {slot: [run ids in execution order]}, loads"""
    specs = [R.parse_run_id(r) for r in rids]

    def d(slot, spec):
        return float(d_table[R.SLOTS[slot]["host"]][spec["arm"]])

    order = sorted(specs, key=lambda s: (-d("va_gpu6", s), s["run_id"]))
    load = {s: 0.0 for s in R.SLOT_ORDER}
    plan = {s: [] for s in R.SLOT_ORDER}
    for s in order:
        al = allowed_slots(s, xpass)
        best = min(al, key=lambda sl: (load[sl] + d(sl, s), R.SLOT_ORDER.index(sl)))
        plan[best].append(s["run_id"])
        load[best] += d(best, s)
    return plan, load


def retry_runlist(step, ws=None):
    """runs a tool OOM sent to va (outputs/queue/retry_va_<step>.json, pushed from tool with s04_72_push_results.sh)"""
    p = os.path.join(qdir(ws), "retry_va_%s.json" % step)
    if not os.path.exists(p):
        raise RuntimeError("missing %s" % p)
    return sorted({r["run_id"] for r in V.read_json(p)})


def build_queue(step, ws=None, retry=False):
    rids = retry_runlist(step, ws) if retry else runlist(step, ws)
    xp = crosshost_pass(ws)
    dt, src = run_seconds(ws)
    if retry:
        xp = {sc: False for sc in R.SCENE_SHORT}              # retries after a tool OOM run on va only
        if any(R.parse_run_id(r)["role"] != "main" for r in rids):
            raise RuntimeError("va retry list may only hold study (main-role) runs")
    plan, load = assign(rids, xp, dt)
    if retry and plan["tool_gpu0"]:
        raise RuntimeError("retry assignment put a run on tool")
    for slot, lst in plan.items():
        for rid in lst:
            if slot not in allowed_slots(R.parse_run_id(rid), xp):
                raise RuntimeError("assignment violates constraints: %s on %s" % (rid, slot))
    return {"step": step + ("_retry_va" if retry else ""), "n_runs": len(rids), "runs": rids, "assignment": plan, "load_s": load, "d_source": src,
            "d_table": dt, "crosshost_pass": xp, "slot_phys": {s: R.SLOTS[s]["phys"] for s in R.SLOT_ORDER},
            "created": V.now_iso()}


# ================================================================================================ gates
def free_gb(path):
    return shutil.disk_usage(path).free / 1e9


def start_gate(host, n_runs, footprint_gb, free):
    """plan §8.4: free >= n x footprint x 1.5 + 30 GB, and on va also >= 150 GB"""
    need = n_runs * footprint_gb * START_GATE_FACTOR + START_GATE_MARGIN_GB
    if host == "va":
        need = max(need, VA_START_MIN_FREE_GB)
    return free >= need, need


def run_gate(free):
    return free >= RUN_GATE_FREE_GB


# ================================================================================================ locks
class FileLock:
    """non-blocking exclusive flock (the same lock files the bash wrapper uses with flock -n)"""

    def __init__(self, path):
        self.path, self.fd = path, None

    def acquire(self, blocking=False):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
            return True
        except BlockingIOError:
            os.close(self.fd)
            self.fd = None
            return False

    def release(self):
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
            self.fd = None


def slot_lock_path(slot, ws=None):
    return os.path.join(ws or V.WS, ".slot_%s.lock" % slot)


# ================================================================================================ make stage
def determinism_identical(ws=None):
    p = os.path.join(ws or V.WS, "logs", "env", "crosshost_determinism.json")
    return os.path.exists(p) and V.read_json(p).get("verdict") == "IDENTICAL"


def _py(args, log):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", PYTHONDONTWRITEBYTECODE="1")
    with open(log, "a") as f:
        f.write("=== %s %s\n" % (V.now_iso(), " ".join(args)))
        f.flush()
        r = subprocess.run([sys.executable] + args, cwd=V.WS, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                           env=env)
    return r.returncode


def cond_lock_path(spec, ws=None):
    """per-condition build/check lock; kept under outputs/queue/locks so data/ (part A products) is never touched"""
    return os.path.join(qdir(ws), "locks", "%s__%s.lock" % (spec["scene"], spec["cond_name"]))


def host_lock_path(host, ws=None):
    return os.path.join(qdir(ws), ".queue_%s.lock" % host)


def pair_rerun(so3_run_id, ws=None, reason=""):
    """plan §8.5: a pair member must be re-run (e.g. condition directory damaged) -> BOTH members are re-run with the same
    condition directory (same input files); their current attempts stay as recorded extra runs, excluded from the analysis
    (outputs/excluded_attempts.json). -> [fixed run id, so3 run id] to queue on va (both are va-only, allowed_slots)"""
    so3 = R.parse_run_id(so3_run_id)
    if so3["arm"] != "so3" or so3["role"] != "main" or so3["is_clean"] or not so3["pose_kind"]:
        raise ValueError("%s is not an so3 pair run" % so3_run_id)
    fx = R.make_spec(so3["scene"], so3["comps"], so3["k"], "fixed")
    if fx["cond_rel"] != so3["cond_rel"]:
        raise RuntimeError("pair members do not share the condition directory")
    p = RS.outp(ws, "excluded_attempts.json")
    excl = V.read_json(p) if os.path.exists(p) else []
    have = {(x["run_id"], int(x["attempt"])) for x in excl}
    for sp in (fx, so3):
        for att in R.attempts(sp, ws):
            if (sp["run_id"], att) not in have:
                excl.append({"run_id": sp["run_id"], "attempt": att, "reason": "pair re-run: " + reason})
    V.write_json(p, excl)
    RS.append_decision({"type": "pair_rerun", "runs": [fx["run_id"], so3["run_id"]], "reason": reason,
                        "cond": so3["cond_rel"]}, ws)
    for sp in (fx, so3):
        if allowed_slots(sp, {}) != ["va_gpu6", "va_gpu7"]:
            raise RuntimeError("pair member %s would not be va-only" % sp["run_id"])
    return [fx["run_id"], so3["run_id"]]


def make_condition(spec, host, log):
    """build (if absent) + check (if no passing record for the current manifest) under a per-condition lock"""
    cond = os.path.join(V.WS, spec["cond_rel"])
    lk = FileLock(cond_lock_path(spec))
    lk.acquire(blocking=True)
    try:
        man = os.path.join(cond, "CONDITION_MANIFEST.json")
        if not os.path.exists(man):
            if host == "tool" and not spec["is_clean"] and not determinism_identical():
                return False, "tool may generate conditions only after the s05 cross-host determinism check is IDENTICAL"
            args = ["scripts/s03_60_make_condition.py", spec["scene"]]
            if spec["is_clean"]:
                args.append("--clean")
            for kind, lv in spec["comps"]:
                args += ["--comp", "%s=%r" % (kind, lv)]
            args += ["--k", str(spec["k"])]
            if _py(args, log) != 0 or not os.path.exists(man):
                return False, "condition build failed"
        rec_p = os.path.join(V.WS, "logs", "data", "cond_checks", host, spec["cond_name"] + ".json")
        msha = V.sha256_file(man)
        if os.path.exists(rec_p) and V.read_json(rec_p).get("ok") and V.read_json(rec_p).get("manifest_sha256") == msha:
            return True, "condition present and checked"
        rep = os.path.join("logs", "data", "checks", "%s_%s.json" % (spec["cond_name"], time.strftime("%Y%m%d_%H%M%S")))
        rc = _py(["scripts/s03_70_check_condition.py", spec["cond_rel"], "--out", rep], log)
        repa = os.path.join(V.WS, rep)
        V.write_json(rec_p, {"cond": spec["cond_rel"], "manifest_sha256": msha, "ok": rc == 0, "exit": rc, "report": rep,
                             "report_sha256": V.sha256_file(repa) if os.path.exists(repa) else None,
                             "host": V.host(), "time": V.now_iso()})
        return rc == 0, "condition check exit %d" % rc
    finally:
        lk.release()


def known_input_hashes(ws=None, exclude=None):
    """input hashes of existing MAIN-role runs (study runs). Smoke/timing runs and the tool cross-host clean refs
    (__xhost, same inputs and seeds as the va refs by design) are not study duplicates (plan §7.1 applies to study runs)"""
    out = {}
    for it in RS.collect(ws, None, role="main"):
        for att in it["attempts"]:
            p = os.path.join(R.run_dir(it["spec"], att, ws), "run_meta.json")
            if os.path.exists(p) and it["spec"]["run_id"] != exclude:
                h = V.read_json(p).get("input_hash")
                if h:
                    out.setdefault(h, it["spec"]["run_id"])
    return out


# ================================================================================================ worker
_FAIL_LOCK = threading.Lock()


def append_failure(row, ws=None):
    with _FAIL_LOCK:
        _append_failure(row, ws)


def failures_path(host, ws=None):
    """one failures file per host (each host is the only writer of its file; tool's is copied to va by
    s04_72_push_results.sh); readers take the union (failed_runs)"""
    return RS.outp(ws, "failures_%s.csv" % host)


def failed_runs(ws=None):
    out = set()
    for h in R.HOSTS:
        p = failures_path(h, ws)
        if os.path.exists(p):
            out |= {r["run_id"] for r in csv.DictReader(open(p))}
    return out


def _append_failure(row, ws=None):
    p = failures_path(row["host"], ws)
    cols = ["run_id", "attempts", "categories", "host", "slot", "time"]
    new = not os.path.exists(p)
    with open(p, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new:
            w.writeheader()
        w.writerow({c: (json.dumps(row.get(c)) if isinstance(row.get(c), list) else row.get(c)) for c in cols})


def attempt_category(spec, att, ws=None):
    """failure category recorded in the attempt's status.json ('check' if the status is missing; None if ok)"""
    p = os.path.join(R.run_dir(spec, att, ws), "status.json")
    if not os.path.exists(p):
        return "check"
    st = V.read_json(p)
    return None if st.get("ok") else (st.get("failure_category") or "other")


def counted_attempts(spec, ws=None):
    """attempts that count for the one-retry rule: all attempts except those listed in outputs/excluded_attempts.json
    (a pair re-run decided by the orchestrator, plan §8.5: the old members stay as recorded extra runs)"""
    excl = RS.excluded_set(spec, ws)                    # S05-5: global list + per-attempt markers
    return [a for a in R.attempts(spec, ws) if a not in excl]


# S05-5 (orchestrator O9): a check failure whose failed checks are ONLY record-completeness items (TB scalars missing at
# the final step: nerfstudio's 'Train Total (time)' or the SO3xR3 camera-optimizer stats), with pipeline exit 0 and every
# other post/eval check passed (training finished banner, eval ok, config/seed/input hash/condition/sealed files ...), is
# retried ONCE automatically (same seed/inputs, next attempt number); the failed attempt is excluded and recorded. A second
# such failure, or any other check failure, stops as before (plan §8.5).
RECORD_ONLY_CHECKS = ("tb_train_total_present", "tb_camera_opt_stats_present")
RECORD_RETRY_TAG = "record-completeness"             # every exclusion that consumes the one record retry carries it
AUTO_RETRY_REASON = "auto retry: record-completeness only (S05-5, O9)"


def record_only_failure(st):
    """status dict of an attempt -> True iff it is a check failure of record-completeness items only (S05-5)"""
    f = st.get("failed_checks") or []
    return st.get("ok") is False and st.get("failure_category") == "check" and st.get("pipeline_exit") == 0 and \
        bool(f) and set(f) <= set(RECORD_ONLY_CHECKS)


def excluded_attempts(ws=None):
    p = RS.outp(ws, "excluded_attempts.json")
    return V.read_json(p) if os.path.exists(p) else []


def exclude_attempt(rid, att, reason, ws=None):
    """append {run_id, attempt, reason, time} to outputs/excluded_attempts.json under a file lock (idempotent per
    (run, attempt)) and write the per-attempt marker <attempt dir>/excluded_attempt.json (S05-5: the marker travels with
    the attempt in tool's small push, so va's counted/final attempts agree); recorded in decisions.jsonl"""
    rec = {"run_id": rid, "attempt": int(att), "reason": reason, "time": V.now_iso()}
    lk = FileLock(RS.outp(ws, ".excluded_attempts.lock"))
    lk.acquire(blocking=True)
    try:
        d = R.run_dir(R.parse_run_id(rid), int(att), ws)
        mk = os.path.join(d, RS.EXCLUDED_MARKER)
        if os.path.isdir(d) and not os.path.exists(mk):
            V.write_json(mk, rec)
        ex = excluded_attempts(ws)
        if any(x["run_id"] == rid and int(x["attempt"]) == int(att) for x in ex):
            return False
        ex.append(rec)
        V.write_json(RS.outp(ws, "excluded_attempts.json"), ex)
    finally:
        lk.release()
    RS.append_decision({"type": "attempt_excluded", "run_id": rid, "attempt": int(att), "reason": reason}, ws)
    return True


def auto_retried(rid, ws=None):
    """has the run's one record-completeness retry been used (automatic, by resume, or by hand, global list or marker)?"""
    if any(x["run_id"] == rid and RECORD_RETRY_TAG in str(x.get("reason", "")) for x in excluded_attempts(ws)):
        return True
    sp = R.parse_run_id(rid)
    for a in R.attempts(sp, ws):
        mk = os.path.join(R.run_dir(sp, a, ws), RS.EXCLUDED_MARKER)
        if os.path.exists(mk) and RECORD_RETRY_TAG in str(V.read_json(mk).get("reason", "")):
            return True
    return False


def attempt_status(spec, att, ws=None):
    p = os.path.join(R.run_dir(spec, att, ws), "status.json")
    return V.read_json(p) if os.path.exists(p) else {}


def next_attempt(spec, ws=None):
    a = R.attempts(spec, ws)
    return (max(a) + 1) if a else 1


def process_run(rid, slot, host, hooks, ws=None):
    """one queue entry -> ('ok'|'skip'|'failed'|'retry_va'|'stop', detail). hooks: make(spec)->(ok, why),
    input_hash(spec)->hash|None, known_hashes(spec)->{hash: run}, free()->GB, run(spec, slot, att)->status dict,
    partner_ok(spec)->bool"""
    spec = R.parse_run_id(rid)
    if RS.final_attempt(spec, ws) is not None:
        return "skip", "already has a successful attempt"
    if spec["arm"] == "so3" and spec["role"] == "main" and not spec["is_clean"] and not hooks["partner_ok"](spec):
        return "skip", "fixed partner has no successful attempt (plan §7.3): not scheduled"
    prior = counted_attempts(spec, ws)                  # lifetime limit: one retry in total, across restarts and hosts
    cats_prior = [attempt_category(spec, a, ws) for a in prior]
    if "check" in cats_prior:
        chk = [a for a, c in zip(prior, cats_prior) if c == "check"]
        if len(chk) == 1 and record_only_failure(attempt_status(spec, chk[0], ws)) and not auto_retried(rid, ws):
            # S05-5: a record-only failure left unexcluded by a crash/restart: take the one automatic retry now
            exclude_attempt(rid, chk[0], "%s (after restart): %s" % (
                AUTO_RETRY_REASON, ",".join(attempt_status(spec, chk[0], ws).get("failed_checks") or [])), ws)
            prior = counted_attempts(spec, ws)
            cats_prior = [attempt_category(spec, a, ws) for a in prior]
        else:                                           # a check failure is never retried (plan §8.5), also after restarts
            return "stop", "earlier attempt failed a check (plan §8.5): orchestrator decision needed"
    if host == "tool" and spec["role"] == "main" and "OOM" in cats_prior and len(prior) < MAX_ATTEMPTS:
        # an earlier tool OOM (e.g. reported before a driver crash) is retried on va only (plan §8.5)
        return "retry_va", {"run_id": rid, "attempt": len(R.attempts(spec, ws)) + 1, "reason": "earlier OOM on tool"}
    if len(prior) >= MAX_ATTEMPTS:
        if rid not in failed_runs(ws):                  # repair a missing failures row (crash between status and append)
            append_failure({"run_id": rid, "attempts": len(prior), "categories": cats_prior, "host": host, "slot": slot,
                            "time": V.now_iso()}, ws)
        return "skip", "already %d failed attempt(s): repeat missing (plan §8.5; failures_<host>.csv)" % len(prior)
    ok, why = hooks["make"](spec)
    if not ok:
        return "stop", "make stage: %s" % why
    if spec["role"] == "main":
        h = hooks["input_hash"](spec)
        other = hooks["known_hashes"](spec).get(h) if h else None
        if other and other != rid:
            return "skip", "identical input to %s (plan §7.1)" % other
    if not run_gate(hooks["free"]()):
        return "stop", "free disk < %.0f GB (plan §8.4 running gate)" % RUN_GATE_FREE_GB
    cats = []
    while len(counted_attempts(spec, ws)) < MAX_ATTEMPTS:
        if hooks.get("stopped", lambda: False)():
            return "stop", "STOP requested before attempt"
        att = max(next_attempt(spec, ws), hooks.get("attempt_floor", lambda sp: 1)(spec))   # S05-8: va duplicates
        if att > hooks.get("attempt_cap", lambda sp: 10 ** 9)(spec):                       # … with their own cap
            break
        st = hooks["run"](spec, slot, att)
        if st.get("ok"):
            return "ok", "attempt %d" % att
        cat = st.get("failure_category") or "other"
        if cat == "check" and record_only_failure(st) and not auto_retried(rid, ws):
            exclude_attempt(rid, att, "%s: %s" % (AUTO_RETRY_REASON, ",".join(st.get("failed_checks") or [])), ws)
            continue                                    # S05-5: one automatic re-run, same seed/inputs, next attempt
        cats.append(cat)
        if cat == "check":
            return "stop", "check failure in attempt %d (plan §8.5: stop and report)" % att
        if cat == "OOM" and host == "tool" and spec["role"] == "main":     # study runs only; xhost/smoke/timing runs
            return "retry_va", {"run_id": rid, "attempt": att + 1, "reason": "OOM on tool (plan §8.5)"}   # stay on tool
    if not cats:
        return "skip", "no attempt left"
    append_failure({"run_id": rid, "attempts": len(R.attempts(spec, ws)), "categories": cats, "host": host, "slot": slot,
                    "time": V.now_iso()}, ws)
    return "failed", cats


def run_slot(slot, rids, host, hooks, stop, log, ws=None):
    results = []
    for rid in rids:
        if hooks.get("stopped", lambda: False)():
            stop.set()
        if stop.is_set():
            results.append((rid, "not_started", "host queue stopped"))
            continue
        try:
            res, det = process_run(rid, slot, host, hooks, ws)
        except Exception as e:                     # a crash in the queue logic stops the host (reported)
            res, det = "stop", "exception %r" % e
        results.append((rid, res, det))
        log("%s %s %s %s" % (slot, rid, res, det))
        if res == "stop":
            stop.set()
    return results


def run_host(queue, host, hooks, log, ws=None, stop=None):
    """one thread per slot of this host; a 'stop' result stops all slots of the host after their current run"""
    stop = stop or threading.Event()
    slots = [s for s in R.SLOT_ORDER if R.SLOTS[s]["host"] == host]
    out, th = {}, []
    for s in slots:
        if R.slot_violations(s, host):
            raise RuntimeError("bad slot %s on %s" % (s, host))

        def work(s=s):
            out[s] = run_slot(s, queue["assignment"].get(s, []), host, hooks, stop, log, ws)
        t = threading.Thread(target=work, name=s)
        t.start()
        th.append(t)
    for t in th:
        t.join()
    return out, stop.is_set()
