"""s03 GPU stages (one GPU job at a time, sequential subprocesses):

    python s03_gpu.py explicit  -> E4 explicit map-transform check, 3 k1 H models per scene (Rotation L5, Translation L5,
                                   Yaw L4), branch R (T on fallback), 5 val views each; outputs/exp1/s03_explicit.json
    python s03_gpu.py score     -> 72 scoring jobs (fixed: U; H/HE: U, T, R, S) on val; outputs/exp1/s03_score.json
    python s03_gpu.py e4d       -> E4(d) rendered GT swap, one H model per scene (Rotation L5 k1), and the
                                   sandbox-vs-normal estimator comparison against s02's unsandboxed run; E4(c) collected
                                   from all 72 scorer records; outputs/exp1/s03_e4cd.json

Every job: the model's estimator outputs must exist with access check PASS (else not scored, listed); per-job log under
logs/train/s03/<stage>/<run_id>.log; GPU free before each job; stop if the cumulative wall of GPU jobs passes 2 h.
Never uses --split test / --allow-test."""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

from s03_common import (CHECKS, EXP1, GPU_BUDGET_S, WP2, WS, inventory, model_dir, qlog, run_logged, sha, split_json,
                        wait_gpu_free, write_json)

LOGD = WS / "logs" / "train" / "s03"
GPU_WALL = EXP1 / "s03_gpu_wall.json"
EXPLICIT_CONDS = ("Rotation L5", "Translation L5", "Yaw L4")


def gpu_used_s() -> float:
    return json.loads(GPU_WALL.read_text())["total_s"] if GPU_WALL.exists() else 0.0


def add_gpu(stage, rid, wall):
    doc = json.loads(GPU_WALL.read_text()) if GPU_WALL.exists() else {"total_s": 0.0, "jobs": []}
    doc["total_s"] += wall
    doc["jobs"].append({"stage": stage, "run_id": rid, "wall_s": wall})
    write_json(GPU_WALL, doc)


def estimator_ok(r) -> tuple:
    o = model_dir(r)
    cj = o / "access" / "check.json"
    if not cj.exists() or not (o / "timing.json").exists() or not (o / "A_index.json").exists():
        return False, "estimator outputs missing"
    if not json.loads(cj.read_text())["pass"]:
        return False, "access check FAIL"
    return True, ""


def gpu_job(stage, rid, cmd):
    if gpu_used_s() > GPU_BUDGET_S:
        qlog("STOP: GPU wall %.0f s > budget %d s before %s %s" % (gpu_used_s(), GPU_BUDGET_S, stage, rid))
        raise SystemExit(9)
    if not wait_gpu_free("%s %s" % (stage, rid)):
        raise SystemExit(8)
    env = dict(os.environ)
    res = run_logged(cmd, LOGD / stage / ("%s.log" % rid), env=env)
    add_gpu(stage, rid, res["wall_s"])
    return res


def stage_explicit() -> int:
    rows = [r for r in inventory() if r["method"] == "H" and r["k"] == "1" and r["condition"] in EXPLICIT_CONDS]
    assert len(rows) == 6, len(rows)
    out = []
    for r in rows:
        ok, why = estimator_ok(r)
        if not ok:
            out.append({"run_id": r["run_id"], "pass": False, "reason": why})
            continue
        res = gpu_job("explicit", r["run_id"], [sys.executable, "-m", "robust3dgs.v3.exp1_explicit", "--wp2-root", WP2,
                                                "--run-dir", r["run_dir"], "--out-root", model_dir(r), "--branch", "R"])
        fs = sorted((model_dir(r) / "eval_v3").glob("val_explicit_*.json"))
        doc = json.loads(fs[-1].read_text()) if fs else {}
        views = doc.get("views", [])
        out.append({"run_id": r["run_id"], "scene": r["scene"], "condition": r["condition"], "exit": res["exit"],
                    "wall_s": res["wall_s"], "file": str(fs[-1]) if fs else None, "branch": doc.get("branch"),
                    "n_views": len(views), "n_views_pass": sum(bool(v.get("pass")) for v in views),
                    "worst_rgb_max_abs": max((v["rgb_max_abs"] for v in views), default=None),
                    "min_psnr_db": min((v["psnr_db"] for v in views), default=None),
                    "worst_depth_rel": max((v["depth_rel_max"] for v in views), default=None),
                    "worst_rgb_p999_abs": max((v.get("rgb_p999_abs", float("nan")) for v in views), default=None),
                    "worst_depth_rel_p999": max((v.get("depth_rel_p999", float("nan")) for v in views), default=None),
                    "n_views_pass_frozen_max_rule": doc.get("n_pass_frozen_max_rule"), "rule": doc.get("rule"),
                    "pass": bool(res["exit"] == 0 and doc.get("pass"))})
        qlog("explicit %-36s exit %d views %d/%d" % (r["run_id"], res["exit"], out[-1]["n_views_pass"], out[-1]["n_views"]))
    d = {"stage": "E4 explicit map transform (DECISIONS E4, JC10, revision V1): PSNR >= 60 dB, p99.9 |dRGB| <= 1/255, "
                  "p99.9 depth rel <= 1e-4", "models": out,
         "n_views_pass_frozen_max_rule": sum(m.get("n_views_pass_frozen_max_rule") or 0 for m in out),
         "n_views": sum(m.get("n_views", 0) for m in out), "n_views_pass": sum(m.get("n_views_pass", 0) for m in out)}
    d["pass"] = d["n_views"] == 30 and d["n_views_pass"] == 30 and all(m["pass"] for m in out)
    write_json(EXP1 / "s03_explicit.json", d)
    qlog("explicit: %d/%d views pass -> %s" % (d["n_views_pass"], d["n_views"], "PASS" if d["pass"] else "FAIL"))
    return 0 if d["pass"] else 1


def stage_score() -> int:
    rows = inventory()
    out = []
    for r in rows:
        ok, why = estimator_ok(r)
        if not ok:
            out.append({"run_id": r["run_id"], "pass": False, "reason": why})
            qlog("score %-36s NOT SCORED: %s" % (r["run_id"], why))
            continue
        summ_p = model_dir(r) / "eval_v3" / "val_summary.json"
        if summ_p.exists():
            raise SystemExit("refused: %s exists (one scoring per model)" % summ_p)
        res = gpu_job("score", r["run_id"], [sys.executable, "-m", "robust3dgs.v3.exp1_score", "--wp2-root", WP2,
                                             "--run-dir", r["run_dir"], "--out-root", model_dir(r), "--method", r["method"]])
        row = {"run_id": r["run_id"], "scene": r["scene"], "condition": r["condition"], "k": int(r["k"]), "method": r["method"],
               "exit": res["exit"], "oom": res["oom"], "start_unix": res["start_unix"], "end_unix": res["end_unix"],
               "wall_s": res["wall_s"]}
        if summ_p.exists():
            s = json.loads(summ_p.read_text())
            rec = json.loads((model_dir(r) / "eval_v3" / "val_record.json").read_text())
            met = json.loads((model_dir(r) / "eval_v3" / "val_metrics.json").read_text())
            fin = all(np.isfinite(met["branches"][b][n][k]) for b in s["branches"] for n in met["views"] for k in ("psnr", "ssim"))
            row.update({"branches": s["branches"], "n_scorings": len(s["branches"]), "n_views": s["n_views"],
                        "checks_pass": s["checks_pass"], "checks_failed": s["checks_failed"], "finite": bool(fin),
                        "estimator_end_unix": rec["checks"]["estimator_before_scorer"]["estimator_end_unix"],
                        "scorer_start_unix": rec["checks"]["estimator_before_scorer"]["scorer_start_unix"],
                        "E7": rec["checks"].get("E7_U_equals_P00_identity"),
                        "psnr": {b: s[b]["psnr"] for b in s["branches"]}})
        row["pass"] = bool(res["exit"] == 0 and row.get("checks_pass") and row.get("finite"))
        out.append(row)
        qlog("score %-36s exit %d %s %s wall %.1f s" % (r["run_id"], res["exit"], " ".join("%s %.2f" % kv for kv in row.get("psnr", {}).items()),
                                                         "PASS" if row["pass"] else "FAIL %s" % row.get("checks_failed"), res["wall_s"]))
    e7 = [x for x in out if x.get("E7")]
    d = {"stage": "s03 scoring (val, neutral exposure)", "n_jobs": len(out), "n_jobs_pass": sum(x["pass"] for x in out),
         "n_scorings": sum(x.get("n_scorings", 0) for x in out),
         "n_scorings_finite": sum(x.get("n_scorings", 0) for x in out if x.get("finite")),
         "failed": [{"run_id": x["run_id"], "exit": x.get("exit"), "reason": x.get("reason") or x.get("checks_failed")}
                    for x in out if not x["pass"]],
         "E7": {"n_models": len(e7), "n_pass": sum(bool(x["E7"]["pass"]) for x in e7),
                "worst_max_abs_db": max((x["E7"]["max_abs_db"] for x in e7), default=None),
                "models": [x["run_id"] for x in e7]},
         "gpu_wall_s_score": round(sum(x.get("wall_s", 0) for x in out), 1), "models": out}
    d["pass"] = d["n_jobs_pass"] == 72 and d["n_scorings"] == 216 and d["E7"]["n_models"] == 8 and d["E7"]["n_pass"] == 8
    write_json(EXP1 / "s03_score.json", d)
    qlog("score: jobs %d/72 pass, scorings %d (finite %d), E7 %d/%d (worst %.4f dB) -> %s" % (
        d["n_jobs_pass"], d["n_scorings"], d["n_scorings_finite"], d["E7"]["n_pass"], d["E7"]["n_models"],
        d["E7"]["worst_max_abs_db"] or float("nan"), "PASS" if d["pass"] else "FAIL"))
    return 0 if d["pass"] else 1


COMPARED = ["A_%s.%s" % (b, e) for b in "UTRS" for e in ("json", "npy")] + ["A_index.json", "estimate_record.json"]


def stage_e4d() -> int:
    inv = {r["run_id"]: r for r in inventory()}
    res = {}
    s02 = WS / "outputs" / "s02_tests" / "e4d" / "normal"
    for sc, rid in (("fr1", "fr1_pose_rot_7p34deg_k1_H"), ("fr3", "fr3_pose_rot_4p44deg_k1_H")):
        r = inv[rid]
        prod = model_dir(r)
        # (1) production (sandboxed, s03) A files vs s02's unsandboxed estimator run of the same model: byte-identical
        nd = s02 / sc / rid
        same_s02 = {f: (nd / f).exists() and sha(nd / f) == sha(prod / f) for f in COMPARED}
        # (2) rendered GT swap: copy of the A files, scorer with split.json whose val centres moved +5 cm in x
        base = CHECKS / "e4d_swap"
        o = base / sc / rid
        if o.exists():
            raise SystemExit("refused: %s exists" % o)
        doc = json.loads(split_json(sc).read_text())
        for f in doc["frames"]:
            if f["split"] == "val":
                f["c2w_cv"][0][3] += 0.05
        swapped = base / ("split_swapped_%s.json" % sc)
        swapped.parent.mkdir(parents=True, exist_ok=True)
        swapped.write_text(json.dumps(doc))
        shutil.copytree(prod, o, ignore=shutil.ignore_patterns("access", "eval_v3"))
        a_before = {f: sha(prod / f) for f in COMPARED}
        job = gpu_job("e4d", rid, [sys.executable, "-m", "robust3dgs.v3.exp1_score", "--wp2-root", WP2, "--run-dir", r["run_dir"],
                                   "--out-root", o, "--method", "H", "--split-json", swapped])
        rt = json.loads((prod / "eval_v3" / "val_record.json").read_text())
        rw = json.loads((o / "eval_v3" / "val_record.json").read_text())
        mt = json.loads((prod / "eval_v3" / "val_metrics.json").read_text())
        mw = json.loads((o / "eval_v3" / "val_metrics.json").read_text())
        a_after = {f: sha(o / f) for f in COMPARED}
        dps = {b: float(np.max([abs(mw["branches"][b][n]["psnr"] - mt["branches"][b][n]["psnr"]) for n in mt["views"]]))
               for b in "UTRS"}
        part = {"sandbox_vs_s02_normal_byte_identical": same_s02,
                "swap_exit": job["exit"], "A_files_unchanged": a_after == a_before and a_before == {f: sha(prod / f) for f in COMPARED},
                "A_in_records_equal": rt["A"] == rw["A"],
                "ckpt_sha256_true": rt["checks"]["ckpt_sha256_equal_estimator"]["slim_ckpt_sha256"],
                "ckpt_sha256_swap": rw["checks"]["ckpt_sha256_equal_estimator"]["slim_ckpt_sha256"],
                "query_hash_true": rt["query_hash"]["G_metric_sha256"], "query_hash_swap": rw["query_hash"]["G_metric_sha256"],
                "max_abs_dpsnr_swap_vs_true_db": dps,
                "swap_checks_failed": json.loads((o / "eval_v3" / "val_summary.json").read_text())["checks_failed"],
                "note": "U renders the dataparser's own camera (I9), so its score does not move; the swap is detected by the "
                        "U-camera sanity check (expected FAIL in the swapped run only); T/R/S queries use the swapped G"}
        part["pass"] = bool(all(same_s02.values()) and part["A_files_unchanged"] and part["A_in_records_equal"] and
                            part["ckpt_sha256_true"] == part["ckpt_sha256_swap"] and
                            part["query_hash_true"] != part["query_hash_swap"] and
                            all(dps[b] > 0 for b in "TRS"))
        res[rid] = part
        qlog("e4d %s: %s (swap dPSNR max %s; swapped-run failed checks %s)" % (
            rid, "PASS" if part["pass"] else "FAIL", {b: round(v, 3) for b, v in dps.items()}, part["swap_checks_failed"]))
    # E4(c) from the production scorer records of all scored models
    e4c = []
    for r in inventory():
        p = model_dir(r) / "eval_v3" / "val_record.json"
        if not p.exists():
            e4c.append({"run_id": r["run_id"], "pass": False, "reason": "no record"})
            continue
        c = json.loads(p.read_text())["checks"]["E4c_invariance"]
        worst = max(v for b in c["branches"].values() for k, v in b.items() if k != "pass")
        e4c.append({"run_id": r["run_id"], "pass": bool(c["pass"]), "worst": worst})
    d = {"E4d": res, "E4d_pass": all(v["pass"] for v in res.values()) and len(res) == 2,
         "E4c": {"n_models": len(e4c), "n_pass": sum(x["pass"] for x in e4c), "worst": max(x.get("worst", float("inf")) for x in e4c),
                 "tolerance": 1e-9, "models": e4c}}
    d["E4c"]["pass"] = d["E4c"]["n_pass"] == 72 and d["E4c"]["worst"] <= 1e-9
    d["pass"] = d["E4d_pass"] and d["E4c"]["pass"]
    write_json(EXP1 / "s03_e4cd.json", d)
    qlog("E4(c) %d/72 (worst %.3g), E4(d) %s -> %s" % (d["E4c"]["n_pass"], d["E4c"]["worst"], "PASS" if d["E4d_pass"] else "FAIL",
                                                       "PASS" if d["pass"] else "FAIL"))
    return 0 if d["pass"] else 1


if __name__ == "__main__":
    st = sys.argv[1]
    sys.exit({"explicit": stage_explicit, "score": stage_score, "e4d": stage_e4d}[st]())
