"""s07b GPU stages (one job at a time, sequential subprocesses), after s07b_estimate.py:

    python s07b_gpu.py explicit -> E4 rev. V1 spot check: nf Translation L5 k3 and Mixed k3 per scene, branch R, 5 val views
                                   -> outputs/s07b/s07b_explicit.json (report: the brief asks for the result, not a gate;
                                   a failing view is reported and the queue goes on)
    python s07b_gpu.py score    -> 72 scoring jobs (T, R; U too for the 6 recheck models) -> outputs/s07b/s07b_score.json

Before every job: no other GPU compute process (else wait up to 1 h, then stop), cumulative s07b GPU wall below the
budget (s07b_common.GPU_BUDGET_S).  Per-job logs: logs/train/s07b/<stage>/<run>.log.  Never --split test."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

from s07b_common import (GPU_BUDGET_S, GPU_WALL, PKG, S7B, SCENE_DIR, U_RECHECK, W2, WS, EXPLICIT, gpu_compute_pids,
                         models, qlog, read_json, run_logged, write_json)

LOGD = WS / "logs" / "train" / "s07b"
SCRIPTS = Path(__file__).resolve().parent


def gpu_used_s() -> float:
    return read_json(GPU_WALL)["total_s"] if GPU_WALL.exists() else 0.0


def add_gpu(stage, rid, wall):
    doc = read_json(GPU_WALL) if GPU_WALL.exists() else {"total_s": 0.0, "jobs": []}
    doc["total_s"] += wall
    doc["jobs"].append({"stage": stage, "run_id": rid, "wall_s": wall})
    write_json(GPU_WALL, doc)


def gpu_job(stage, rid, cmd):
    if gpu_used_s() > GPU_BUDGET_S:
        qlog("STOP: s07b GPU wall %.0f s > budget %d s before %s %s" % (gpu_used_s(), GPU_BUDGET_S, stage, rid))
        raise SystemExit(9)
    t0 = time.time()
    while gpu_compute_pids():
        if time.time() - t0 > 3600:
            qlog("STOP: GPU busy > 1 h before %s %s: %s" % (stage, rid, gpu_compute_pids()))
            raise SystemExit(8)
        qlog("GPU busy before %s %s, waiting 60 s: %s" % (stage, rid, gpu_compute_pids()))
        time.sleep(60)
    res = run_logged([sys.executable] + cmd, LOGD / stage / ("%s.log" % rid))
    add_gpu(stage, rid, res["wall_s"])
    return res


def common_args(r):
    return ["--run-dir", r["run_dir"], "--est-dir", r["est_dir"], "--pkg-root", str(PKG),
            "--wp2-scene-dir", str(W2 / SCENE_DIR[r["scene"]])]


def stage_explicit() -> int:
    ms = {(m["scene"], m["cond"], m["k"], m["method"]): m for m in models()}
    out = []
    for key in EXPLICIT:
        r = ms[key]
        o = S7B / r["scene"] / r["run_id"] / "explicit_R.json"
        res = gpu_job("explicit", r["run_id"], [str(SCRIPTS / "s07b_explicit.py")] + common_args(r) + ["--out", str(o)])
        d = read_json(o) if o.exists() else {}
        vs = d.get("views", [])
        out.append({"run_id": r["run_id"], "scene": r["scene"], "cond": r["cond"], "exit": res["exit"], "wall_s": res["wall_s"],
                    "branch": d.get("branch"), "n_views": len(vs), "n_views_pass": d.get("n_pass", 0),
                    "n_views_pass_frozen_max_rule": d.get("n_pass_frozen_max_rule"),
                    "min_psnr_db": min((v["psnr_db"] for v in vs), default=None),
                    "worst_rgb_p999_abs": max((v["rgb_p999_abs"] for v in vs), default=None),
                    "worst_depth_rel_p999": max((v["depth_rel_p999"] for v in vs if not math.isnan(v["depth_rel_p999"])), default=None),
                    "worst_rgb_max_abs": max((v["rgb_max_abs"] for v in vs), default=None),
                    "restore_exact": d.get("restore_exact"), "checks": d.get("checks"), "file": str(o),
                    "pass": bool(res["exit"] == 0 and d.get("pass"))})
        qlog("explicit %-40s exit %d views %s/%d" % (r["run_id"], res["exit"], d.get("n_pass"), len(vs)))
    doc = {"stage": "E4 explicit spot check (rev. V1), s07b: nf Translation L5 k3 + Mixed k3 per scene, branch R, 5 val views",
           "models": out, "n_views": sum(m["n_views"] for m in out), "n_views_pass": sum(m["n_views_pass"] for m in out)}
    doc["pass"] = doc["n_views"] == 20 and doc["n_views_pass"] == 20 and all(m["pass"] for m in out)
    write_json(S7B / "s07b_explicit.json", doc)
    qlog("explicit: %d/%d views pass -> %s (reported; not a gate)" % (doc["n_views_pass"], doc["n_views"],
                                                                     "PASS" if doc["pass"] else "FAIL"))
    return 0


def stage_score() -> int:
    est = read_json(S7B / "s07b_estimate.json")
    est_ok = {m["run_id"]: m["pass"] for m in est["models"]}
    out = []
    for r in models():
        if not est_ok.get(r["run_id"]):
            out.append({"run_id": r["run_id"], "pass": False, "reason": "estimator not PASS"})
            qlog("score %-44s NOT SCORED: estimator not PASS" % r["run_id"])
            continue
        br = "U,T,R" if (r["scene"], r["cond"], r["k"], r["method"]) in U_RECHECK else "T,R"
        res = gpu_job("score", r["run_id"], [str(SCRIPTS / "s07b_score.py")] + common_args(r)
                      + ["--out-dir", r["score_dir"], "--branches", br])
        sp = Path(r["score_dir"]) / "val_summary.json"
        row = {k: r[k] for k in ("run_id", "scene", "cond", "k", "method")}
        row.update({"branches": br, "exit": res["exit"], "oom": res["oom"], "wall_s": res["wall_s"]})
        if sp.exists():
            s = read_json(sp)
            rc = read_json(Path(r["score_dir"]) / "val_record.json")["checks"]
            row.update({"checks_pass": s["checks_pass"], "checks_failed": s["checks_failed"],
                        "finite": all(s[b]["finite"] for b in s["branches"]), "n_scorings": len(s["branches"]),
                        "psnr": {b: s[b]["psnr"] for b in s["branches"]}, "U_s06_psnr": s["U_s06"]["psnr"],
                        "U_recheck": rc.get("U_recheck_vs_s06")})
        row["pass"] = bool(res["exit"] == 0 and row.get("checks_pass") and row.get("finite"))
        out.append(row)
        qlog("score %-44s exit %d %s %s wall %.1f s" % (r["run_id"], res["exit"],
                                                       " ".join("%s %.2f" % kv for kv in row.get("psnr", {}).items()),
                                                       "PASS" if row["pass"] else "FAIL %s" % row.get("checks_failed"), res["wall_s"]))
    rech = [x for x in out if x.get("U_recheck")]
    doc = {"stage": "s07b scoring (val, neutral exposure; T, R; U recheck on 6)", "n_jobs": len(out),
           "n_jobs_pass": sum(x["pass"] for x in out),
           "n_branch_scores_TR": sum(2 for x in out if x.get("finite")),
           "U_recheck": {"n_models": len(rech), "n_pass": sum(bool(x["U_recheck"]["pass"]) for x in rech),
                         "worst_max_abs_db": max((x["U_recheck"]["max_abs_db"] for x in rech), default=None),
                         "models": [x["run_id"] for x in rech]},
           "gpu_wall_s_score": round(sum(x.get("wall_s", 0) for x in out), 1), "models": out}
    doc["pass"] = doc["n_jobs_pass"] == 72 and doc["n_branch_scores_TR"] == 144 and doc["U_recheck"]["n_models"] == 6 \
        and doc["U_recheck"]["n_pass"] == 6
    write_json(S7B / "s07b_score.json", doc)
    qlog("score: jobs %d/72 pass, T/R scores finite %d/144, U recheck %d/%d (worst %s dB) -> %s" % (
        doc["n_jobs_pass"], doc["n_branch_scores_TR"], doc["U_recheck"]["n_pass"], doc["U_recheck"]["n_models"],
        doc["U_recheck"]["worst_max_abs_db"], "PASS" if doc["pass"] else "FAIL"))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit({"explicit": stage_explicit, "score": stage_score}[sys.argv[1]]())
