"""s09 GPU stage: the 280 test scoring jobs of s09_common.jobs(), one at a time, in list order.

    python s09_gpu.py score  -> outputs/test/s09_score.json (+ per-job access summaries outputs/test/access/<job>.json)
    python s09_gpu.py access -> re-parse the access logs only (no GPU)

Per job: refuses to start without the lock (outputs/test/test_lock.json) and its first verification (lock_verify_start
PASS); a job whose summary already exists with checks_pass is skipped (resume); GPU free before each job (else wait up to
1 h, then stop); cumulative s09 GPU wall below s09_common.GPU_BUDGET_S (32 h ceiling minus the earlier 19.52 h).
The job runs as  strace -f -y -ttt -qq --seccomp-bpf -e trace=open,openat,openat2 -o <log> python <args>  so that every
file opened by the scoring process and its children is on record with an epoch time.  Failure (exit != 0, summary
missing, checks failed or a score not finite) -> the attempt's output folder is moved to outputs/test/set_aside/ and the job
is retried once with the identical command; a second failure is listed and the queue goes on with the next job.
Access summary per job: number of test-image opens (rgb/depth names of the test split), the first / last such open
(epoch), whether any test image was opened before the lock was written, the opening pids (all inside this job's tree)."""
from __future__ import annotations

import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s09_common import (GPU_BUDGET_S, GPU_WALL, N_TEST, SCENE_DIR, TEST, W2, WP2_V2, WS, gpu_compute_pids, job_key, jobs,  # noqa
                        n_branch_scorings, qlog, read_json, status, test_names, write_json)

LOGD = WS / "logs" / "train" / "s09"
ACC = TEST / "access"
ASIDE = TEST / "set_aside"
LOCK = TEST / "test_lock.json"
STRACE = ["strace", "-f", "-y", "-ttt", "-qq", "--seccomp-bpf", "-e", "trace=open,openat,openat2"]
OPEN_RE = re.compile(r'^(\d+)\s+(\d+\.\d+)\s+open(?:at2?)?\((?:[^,]*,\s*)?"([^"]*)"')
TESTN = {s: test_names(s) | test_names(s, WP2_V2 / "data" / SCENE_DIR[s] / "split.json") for s in SCENE_DIR}


def gpu_used_s() -> float:
    return read_json(GPU_WALL)["total_s"] if GPU_WALL.exists() else 0.0


def add_gpu(key, wall):
    doc = read_json(GPU_WALL) if GPU_WALL.exists() else {"total_s": 0.0, "jobs": []}
    doc["total_s"] += wall
    doc["jobs"].append({"job": key, "wall_s": wall})
    write_json(GPU_WALL, doc)


def parse_access(log: Path, scene: str) -> dict:
    """test-image opens in an strace log (plain or .gz): count, first / last epoch, pids, other scene's test names."""
    names = TESTN[scene]
    other = set().union(*[v for k, v in TESTN.items() if k != scene])
    op = gzip.open if str(log).endswith(".gz") else open
    n, first, last, pids, paths, other_hits, n_lines = 0, None, None, set(), set(), 0, 0
    with op(log, "rt", errors="replace") as fh:
        for line in fh:
            n_lines += 1
            m = OPEN_RE.match(line)
            if not m:
                continue
            pid, t, path = int(m.group(1)), float(m.group(2)), m.group(3)
            tail = "/".join(path.split("/")[-2:])
            if tail in names and (path.endswith(".png")):
                n += 1
                first = t if first is None else min(first, t)
                last = t if last is None else max(last, t)
                pids.add(pid)
                paths.add(path)
            elif tail in other:
                other_hits += 1
    return {"n_test_image_opens": n, "n_distinct_test_files": len(paths), "first_open_unix": first, "last_open_unix": last,
            "pids": sorted(pids), "other_scene_test_opens": other_hits, "n_lines": n_lines,
            "dirs": sorted({str(Path(p).parent) for p in paths})}


def job_ok(j) -> dict:
    sp = Path(j["summary"])
    if not sp.exists():
        return {"pass": False, "why": "summary missing"}
    s = read_json(sp)
    br = [b for b in s["branches"]]
    want = j["branches"].split(",")
    nv = s["n_views"]
    if j["group"] == "exp1":
        fin = all(s[b].get("finite", True) and all(math.isfinite(s[b][k]) for k in ("psnr", "ssim")) for b in br)
    else:
        fin = all(s[b]["finite"] for b in br)
    ok = bool(s.get("checks_pass")) and fin and nv == N_TEST[j["scene"]] and sorted(br) == sorted(want)
    return {"pass": ok, "checks_pass": s.get("checks_pass"), "checks_failed": s.get("checks_failed"), "finite": fin,
            "n_views": nv, "branches": br, "psnr": {b: s[b]["psnr"] for b in br},
            "why": None if ok else "checks %s finite %s views %s branches %s" % (s.get("checks_failed"), fin, nv, br)}


def run_one(j, attempt: int, lock_t: float) -> dict:
    key = job_key(j)
    log = LOGD / ("%s_a%d.log" % (key, attempt))
    trace = ACC / ("%s_a%d.strace" % (key, attempt))
    log.parent.mkdir(parents=True, exist_ok=True)
    trace.parent.mkdir(parents=True, exist_ok=True)
    cmd = STRACE + ["-o", str(trace), sys.executable] + j["cmd"]
    t0 = time.time()
    with open(log, "w") as fh:
        fh.write("# %s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S %Z"), " ".join(cmd)))
        fh.flush()
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            fh.write(line)
            print(line, end="", flush=True)
        rc = p.wait()
        fh.write("# exit %d\n" % rc)
    t1 = time.time()
    add_gpu("%s_a%d" % (key, attempt), round(t1 - t0, 2))
    acc = parse_access(trace, j["scene"])
    with open(trace, "rb") as fi, gzip.open(str(trace) + ".gz", "wb") as fo:
        shutil.copyfileobj(fi, fo)
    trace.unlink()
    acc.update({"job": key, "attempt": attempt, "strace": str(trace) + ".gz", "start_unix": t0, "end_unix": t1,
                "lock_written_unix": lock_t, "all_after_lock": acc["first_open_unix"] is None or acc["first_open_unix"] > lock_t})
    write_json(ACC / ("%s_a%d.json" % (key, attempt)), acc)
    return {"exit": rc, "start_unix": t0, "end_unix": t1, "wall_s": round(t1 - t0, 2), "log": str(log),
            "oom": "out of memory" in log.read_text(errors="replace").lower(), "access": acc}


def stage_score() -> int:
    if not LOCK.exists():
        raise SystemExit("refused: no test lock")
    v = TEST / "lock_verify_start.json"
    if not (v.exists() and read_json(v)["pass"]):
        raise SystemExit("refused: lock_verify_start missing or not PASS")
    lock_t = read_json(LOCK)["written_unix"]
    out, failed = [], []
    J = jobs()
    for i, j in enumerate(J):
        key = job_key(j)
        pre = job_ok(j) if Path(j["summary"]).exists() else None
        if pre and pre["pass"]:
            qlog("SKIP %s (scored ok)" % key)
            out.append({"job": key, **{k: j[k] for k in ("group", "scene", "run_id", "branches")}, "skipped": True, **pre})
            continue
        row = {"job": key, **{k: j[k] for k in ("group", "scene", "run_id", "branches")}, "attempts": []}
        for att in (1, 2):
            if gpu_used_s() > GPU_BUDGET_S:
                status("S09_BLOCKED budget: s09 GPU wall %.0f s > %d s" % (gpu_used_s(), GPU_BUDGET_S))
                qlog("STOP budget before %s" % key)
                return 9
            t0 = time.time()
            while gpu_compute_pids():
                if time.time() - t0 > 3600:
                    status("S09_BLOCKED GPU busy > 1 h before %s" % key)
                    return 8
                qlog("GPU busy before %s, waiting 60 s: %s" % (key, gpu_compute_pids()))
                time.sleep(60)
            od = Path(j["out_dir"])
            if od.exists() and any(od.iterdir()):
                dst = ASIDE / ("%s.before_a%d_%s" % (key, att, time.strftime("%Y%m%d_%H%M%S")))
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(od), str(dst))
                status("SET_ASIDE %s -> %s" % (key, dst))
            status("START %d/%d %s attempt %d" % (i + 1, len(J), key, att))
            res = run_one(j, att, lock_t)
            ok = job_ok(j)
            res.update(ok)
            row["attempts"].append(res)
            status("END %s attempt %d exit %d wall %.0f s %s" % (key, att, res["exit"], res["wall_s"], "OK" if (res["exit"] == 0 and ok["pass"]) else "FAIL %s" % ok["why"]))
            qlog("%s a%d exit %d %s %s wall %.1f s test opens %d first %.3f" % (
                key, att, res["exit"], " ".join("%s %.3f" % kv for kv in ok.get("psnr", {}).items()),
                "OK" if ok["pass"] else "FAIL %s" % ok["why"], res["wall_s"], res["access"]["n_test_image_opens"],
                res["access"]["first_open_unix"] or 0))
            if res["exit"] == 0 and ok["pass"]:
                break
            if att == 1:
                status("RETRY %s" % key)
        last = row["attempts"][-1]
        row.update({"pass": bool(last["exit"] == 0 and last["pass"]), "n_attempts": len(row["attempts"]),
                    "psnr": last.get("psnr"), "n_views": last.get("n_views"), "branches_scored": last.get("branches"),
                    "wall_s": sum(a["wall_s"] for a in row["attempts"])})
        if not row["pass"]:
            failed.append({"job": key, "why": last.get("why"), "exit": last["exit"]})
            status("JOB_FAIL %s after retry" % key)
        out.append(row)
        write_json(TEST / "s09_score_partial.json", {"n_done": len(out), "failed": failed})
    doc = {"stage": "s09 test scoring once (S4), neutral exposure", "n_jobs": len(out), "n_jobs_pass": sum(bool(x["pass"]) for x in out),
           "by_group": {g: {"n": sum(x["group"] == g for x in out), "n_pass": sum(x["group"] == g and bool(x["pass"]) for x in out)}
                        for g in ("exp1", "r0", "s06", "o12", "s07")},
           "n_branch_scorings": sum(n_branch_scorings(j) for j, x in zip(J, out) if x["pass"]),
           "n_retries": sum(1 for x in out if x.get("n_attempts", 1) > 1), "failed": failed,
           "gpu_wall_s": gpu_used_s(), "models": out}
    doc["pass"] = doc["n_jobs_pass"] == 280 and not failed
    write_json(TEST / "s09_score.json", doc)
    status("SCORE_DONE jobs %d/280 pass, branch scorings %d, retries %d, failed %d, GPU %.0f s" % (
        doc["n_jobs_pass"], doc["n_branch_scorings"], doc["n_retries"], len(failed), doc["gpu_wall_s"]))
    return 0 if doc["pass"] else 1


def stage_access() -> int:
    """re-summarise the access logs of the final attempts (no GPU)."""
    lock_t = read_json(LOCK)["written_unix"]
    rows = []
    for j in jobs():
        fs = sorted(ACC.glob("%s_a*.json" % job_key(j)))
        if not fs:
            rows.append({"job": job_key(j), "missing": True})
            continue
        rows += [read_json(f) for f in fs]
    firsts = [r["first_open_unix"] for r in rows if r.get("first_open_unix")]
    doc = {"lock_written_unix": lock_t, "n_logs": len(rows), "n_missing": sum(1 for r in rows if r.get("missing")),
           "earliest_test_open_unix": min(firsts) if firsts else None,
           "earliest_minus_lock_s": (min(firsts) - lock_t) if firsts else None,
           "all_after_lock": all(r.get("all_after_lock") for r in rows if not r.get("missing")),
           "n_jobs_with_test_opens": sum(1 for r in rows if r.get("n_test_image_opens")),
           "n_test_image_opens": sum(r.get("n_test_image_opens", 0) for r in rows),
           "other_scene_test_opens": sum(r.get("other_scene_test_opens", 0) for r in rows),
           "test_dirs": sorted({d for r in rows for d in r.get("dirs", [])})}
    doc["pass"] = doc["n_missing"] == 0 and doc["all_after_lock"] and doc["earliest_test_open_unix"] is not None
    write_json(TEST / "s09_access.json", doc)
    status("ACCESS %s earliest test open %.3f, lock %.3f (+%.1f s), jobs with test opens %d" % (
        "PASS" if doc["pass"] else "FAIL", doc["earliest_test_open_unix"] or 0, lock_t, doc["earliest_minus_lock_s"] or 0,
        doc["n_jobs_with_test_opens"]))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit({"score": stage_score, "access": stage_access}[sys.argv[1]]())
