"""s09 copy of s06_post.py; only `tables` is used, and only the split changes: SPLIT = "test" reads
<run>/sealed_v3/test_{summary,record}.json, cost.json["scoring"]["test"] and the test pairs outputs/test/s06/pairs/**, and
writes outputs/test/s06/s06_tables.{json,md} (title: test, 只报告；判定以验证集为准). Computation unchanged.

s06 post-processing (CPU) on tool, bundle d on PYTHONPATH, env nerfstudio_wp2 (through s06_post.sh or the queue):

    python s06_post.py n10     -> outputs/s06/n10.json            (DECISIONS N10, minimal 6; exit 1 if not passed)
    python s06_post.py checks  -> outputs/s06/checks.json         (release conditions 2-5 over all 84 runs)
    python s06_post.py tables  -> outputs/s06/s06_tables.{json,md} (per-run values, §5.3 verdicts, Clean 保持, optional)
    python s06_post.py gpu     -> outputs/s06/gpu_hours.json      (GPU wall from the queue status file)

Every number is read from the run files written by train_v3 / score_v3 / P-solve; nothing is typed in.
Decision rule (DECISIONS S3, EXPERIMENT_PLAN §5.3): per comparison and metric, pairs per scene = 3 (k3-k5); 成立 = all
6 pairs one strict sign and each scene median |.| >= 0.3 (dB for PSNR, cm for unaligned centre RMSE) in that direction;
方向一致但在噪声内 = all one sign, a median below; 不稳定 = mixed signs (scenes reported separately when they disagree);
zero = no sign; missing / non-finite = incomplete.  保持 (per scene medians): dPSNR >= -0.2 dB, d common-support depth
MAE <= +5 mm, d coverage >= -1 pp.  Metrics without a frozen magnitude (SSIM, LPIPS, rotation error, RPE, depth) get
medians and the sign pattern only.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s06_runs as RL  # noqa: E402

from robust3dgs.v3 import proto as PR  # noqa: E402

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = WS / "outputs"
PKG = WS / "data" / "pkg"
SPLIT, SUB = "test", "sealed_v3"
S6 = OUT / "test" / "s06"          # test pairs + test tables (val: OUT / "s06")
MANIFEST_D = "35f48c51c2704e76f7031e6e08d2f0c9fca92914c0c2a861c70d9a4c2c6a8f49"
EXPORTS = [0, 300, 1500, 3000, 9000, 30000]
FROZEN_TOL_M, FROZEN_TOL_RAD, NF_MOVE_MIN_M = 1e-6, 1e-6, 1e-4
THR = {"psnr": 0.3, "centre_rmse_cm": 0.3}
KEEP = {"psnr": -0.2, "depth_mae_mm": 5.0, "coverage_pp": -1.0}
CAMERA_FIXED = {"frozen": "X", "robust": "Y", "robust_origpc": "Y"}
CAMERA_OPT = {"nf", "robust_nf"}
COND_NAME = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "mixed": "Mixed"}


def rj(p):
    return PR.read_json(p)


def sha(p):
    return PR.sha256_file(p)


def runlist():
    return [dict(zip(["seq", "phase", "scene", "pkg", "k", "method", "run_id", "cond"], r)) for r in RL.runs()]


def rdir(r):
    return OUT / r["scene"] / "runs" / r["run_id"]


def rot_angle(Ra, Rb):
    """angle of Ra^T Rb, stable for tiny angles (chordal)."""
    d = np.linalg.norm(np.asarray(Ra) - np.asarray(Rb))
    return float(2.0 * math.asin(min(1.0, d / (2.0 * math.sqrt(2.0)))))


def fin(x):
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x)


# ------------------------------------------------------------------------------------------------ per-run checks
def run_check(r: dict) -> dict:
    d = rdir(r)
    c = {"run_id": r["run_id"], "scene": r["scene"], "cond": r["cond"], "k": r["k"], "method": r["method"], "problems": []}
    P = c["problems"]
    try:
        meta = rj(d / "run_meta.json")
        dv = rj(d / "delivery.json")
        cost = rj(d / "cost.json")
        spec = rj(d / "pmap_spec.json")
        rc = rj(d / "record_check.json")
    except Exception as e:  # noqa: BLE001
        P.append("record file missing: %r" % e)
        c["pass"] = False
        return c
    pkg_train = Path(meta["argv"][meta["argv"].index("--data") + 1])
    man = rj(pkg_train / "PKG_MANIFEST.json")
    c["package"] = meta["package"]
    c["package_kind"] = man["kind"]
    # (1) record
    exports = {s: d / "v2rec" / "cameras" / ("step-%06d.npz" % s) for s in EXPORTS}
    cfg = d / dv["config_yml"]
    rec = {"exit0": meta.get("exit") == 0 and meta.get("inner_exit") == 0, "ok": bool(meta.get("ok")),
           "max_iters_30000": meta.get("max_iters") == 30000 and dv.get("final_step") == 30000,
           "exports_6": all(p.exists() for p in exports.values()) and rc.get("export_points") == EXPORTS,
           "record_check_pass": bool(rc.get("pass")), "delivery": True, "cost": True,
           "config_yml": cfg.exists() and sha(cfg) == dv["config_yml_sha256"],
           "command": bool(spec.get("command")) and spec.get("command") == meta.get("argv"),
           "code_version": bool(meta["versions"].get("CODE_VERSION.txt")) and meta["versions"].get("MANIFEST.sha256") == MANIFEST_D
           and meta["versions"].get("bundle") == "wp4v3_bundle_20261216d",
           "input_hashes": meta.get("pkg_manifest_sha256") == sha(pkg_train / "PKG_MANIFEST.json") == dv.get("pkg_manifest_sha256"),
           "norm_cell": sha(pkg_train / "norm_cell.json") == dv.get("norm_cell_sha256"),
           "slim_ckpt": (d / "slim.ckpt").exists() and sha(d / "slim.ckpt") == dv.get("slim_ckpt_sha256"),
           "seeds_k": meta["seeds"]["machine"] == r["k"] == meta["seeds"]["train_cameras_sampling"],
           "method": meta.get("method") == r["method"]}
    c["record"] = rec
    P += ["record:%s" % k for k, v in rec.items() if not v]
    # (2) access
    acc = rj(d / "access" / "check.json")
    a = {"pmap_access_pass": bool(meta.get("access_check_pass")) and bool(acc.get("pass")) and acc.get("n_violations") == 0,
         "torch_ext_unchanged": bool(meta.get("torch_ext_unchanged"))}
    if man["kind"] == "Y":
        sacc = rj(Path(man["solve_dir"]) / "access" / "check.json")
        a["psolve_access_pass"] = bool(sacc.get("pass")) and sacc.get("n_violations") == 0
        srec = rj(Path(man["solve_dir"]) / "solve_record.json")
        c["solve_end_state"] = srec.get("end_state")
        c["solve_record_sha256_ok"] = sha(Path(man["solve_dir"]) / "solve_record.json") == man["solve_record_sha256"]
        # (6) convergence record
        a["solve_end_state_recorded"] = srec.get("end_state") in ("converged", "stalled", "max_iter", "solver_failed") \
            and c["solve_record_sha256_ok"]
    c["access"] = a
    P += ["access:%s" % k for k, v in a.items() if not v]
    # identities for pairing (3)
    # training-name list: nerfstudio stores each frame as a path through the package folder
    # (<pkg>/train/../../frames_train/rgb/<stem>.png), so the list is compared on the normalised paths (= the frame files
    # actually read); fixed 2026-12-17 01:30 after the first N10 evaluation hashed the raw strings (s06 report, finding 1).
    raw = [str(x) for x in np.load(str(exports[EXPORTS[-1]]), allow_pickle=False)["names"]] if exports[EXPORTS[-1]].exists() else None
    names = [os.path.normpath(x) for x in raw] if raw else None
    pkg_names = [str(x) for x in np.load(str(pkg_train / "X.npz"), allow_pickle=False)["names"]]
    if man["kind"] == "Y":
        ynames = [str(x) for x in np.load(str(pkg_train / "Y.npz"), allow_pickle=False)["names"]]
        if ynames != pkg_names:
            P.append("Y.npz names != X.npz names")
    if names and [n.split("/frames_train/", 1)[-1] for n in names] != pkg_names:
        P.append("export names != package X names")
    cloud = pkg_train / "sparse_pc.ply"
    c["ids"] = {"X_sha256": man.get("X_sha256"), "norm_cell_sha256": dv.get("norm_cell_sha256"),
                "names_sha256": hashlib.sha256("\n".join(names).encode()).hexdigest() if names else None,
                "names_raw_sha256": hashlib.sha256("\n".join(raw).encode()).hexdigest() if raw else None,
                "pkg_names_sha256": hashlib.sha256("\n".join(pkg_names).encode()).hexdigest(),
                "cloud_sha256": sha(cloud), "cloud_poses": man.get("cloud_poses"),
                "cloud_manifest_sha256": (man.get("cloud") or {}).get("sha256")}
    if c["ids"]["cloud_sha256"] != c["ids"]["cloud_manifest_sha256"]:
        P.append("cloud file != manifest")
    # (4) cameras frozen / moving
    cam = {}
    if all(p.exists() for p in exports.values()):
        z0 = np.load(str(exports[0]), allow_pickle=False)
        if r["method"] in CAMERA_FIXED:
            key = CAMERA_FIXED[r["method"]]
            ref = np.load(str(pkg_train / ("%s.npz" % key)), allow_pickle=False)[key]
            dc, da = 0.0, 0.0
            for s, p in exports.items():
                Pm = np.load(str(p), allow_pickle=False)["c2w_metric_cv"]
                dc = max(dc, float(np.abs(np.linalg.norm(Pm[:, :3, 3] - ref[:, :3, 3], axis=1)).max()))
                da = max(da, max(rot_angle(Pm[i, :3, :3], ref[i, :3, :3]) for i in range(len(ref))))
            cam = {"rule": "exports = %s" % key, "max_centre_diff_m": dc, "max_rot_diff_rad": da,
                   "pass": dc <= FROZEN_TOL_M and da <= FROZEN_TOL_RAD}
        elif r["method"] in CAMERA_OPT:
            P0 = z0["c2w_metric_cv"]
            P1 = np.load(str(exports[EXPORTS[-1]]), allow_pickle=False)["c2w_metric_cv"]
            mv = float(np.linalg.norm(P1[:, :3, 3] - P0[:, :3, 3], axis=1).max())
            cam = {"rule": "max centre change export 0 -> 30000 >= 1e-4 m", "max_centre_change_m": mv, "pass": mv >= NF_MOVE_MIN_M}
        fin_cam = np.load(str(d / "delivery" / "cameras_final.npz"), allow_pickle=False)["c2w_metric_cv"]
        cam["delivery_equals_export_30000"] = bool(np.array_equal(fin_cam, np.load(str(exports[EXPORTS[-1]]), allow_pickle=False)["c2w_metric_cv"]))
    else:
        cam = {"pass": False, "why": "exports missing"}
    c["cameras"] = cam
    if not cam.get("pass"):
        P.append("cameras rule")
    # (5) scores
    sp = d / "eval_v3" / "val_summary.json"
    if sp.exists():
        sm = rj(sp)
        br = ["U", "S"] if r["method"] in CAMERA_OPT else ["U"]
        okb = {}
        for b in br:
            x = sm.get(b) or {}
            okb[b] = bool(x.get("finite")) and all(fin(x.get(k)) for k in ("psnr", "ssim", "lpips", "depth_mae_mean_own")) \
                and x.get("n_views_no_support", 1) < sm["n_views"] and (x.get("coverage_mean") or 0) > 0
        c["score"] = {"checks_pass": bool(sm.get("checks_pass")), "branches_finite": okb, "n_views": sm["n_views"],
                      "query_hash": sm.get("query_hash")}
        if not (sm.get("checks_pass") and all(okb.values())):
            P.append("score")
    else:
        c["score"] = None
        P.append("score missing")
    c["pass"] = not P
    return c


def group_checks(checks: list) -> dict:
    """(3) per scene: one metric query (G) hash; per cell (scene, cond, k): same X, norm, names, scene-frame U query;
    frozen / nf / robust_origpc on the X cloud, robust / robust_nf on the Y cloud (Y cloud != X cloud)."""
    out = {"per_scene_G": {}, "cells": {}, "pass": True}
    for scene in RL.SCENES:
        gs = {c["score"]["query_hash"]["G_metric_sha256"] for c in checks if c["scene"] == scene and c.get("score")}
        out["per_scene_G"][scene] = {"values": sorted(gs), "pass": len(gs) == 1}
        out["pass"] &= len(gs) == 1
    checks = [c for c in checks if "ids" in c]
    cells = {}
    for c in checks:
        cells.setdefault("%s|%s|k%d" % (c["scene"], c["cond"], c["k"]), []).append(c)
    for key, cs in cells.items():
        g = {f: len({c["ids"][f] for c in cs}) == 1 for f in ("X_sha256", "norm_cell_sha256", "names_sha256", "pkg_names_sha256")}
        g["scene_U_query"] = len({(c["score"] or {}).get("query_hash", {}).get("scene_U_sha256") for c in cs}) == 1
        by = {c["method"]: c for c in cs}
        xc = {by[m]["ids"]["cloud_sha256"] for m in ("frozen", "nf", "robust_origpc") if m in by}
        yc = {by[m]["ids"]["cloud_sha256"] for m in ("robust", "robust_nf") if m in by}
        g["X_cloud_shared"] = len(xc) == 1 and all(by[m]["ids"]["cloud_poses"] == "X" for m in ("frozen", "nf", "robust_origpc") if m in by)
        g["Y_cloud_used"] = (not yc) or (len(yc) == 1 and yc.isdisjoint(xc)
                                         and all(by[m]["ids"]["cloud_poses"] == "Y" for m in ("robust", "robust_nf") if m in by))
        cells[key] = {"methods": sorted(by), "checks": g, "pass": all(g.values()),
                      "scene_U_sha256": sorted({(c["score"] or {}).get("query_hash", {}).get("scene_U_sha256") or "" for c in cs})}
        out["pass"] &= all(g.values())
    out["cells"] = cells
    return out


def step_n10():
    rows = [r for r in runlist() if r["phase"] == "min6"]
    checks = [run_check(r) for r in rows]
    grp = group_checks(checks)
    items = {"1_exit_step_record": all(not [p for p in c["problems"] if p.startswith("record")] for c in checks),
             "2_access": all(not [p for p in c["problems"] if p.startswith("access:pmap") or p.startswith("access:psolve")
                                  or p.startswith("access:torch")] for c in checks),
             "3_pairing": grp["pass"],
             "4_cameras": all(c["cameras"].get("pass") for c in checks),
             "5_scores_finite": all(c.get("score") and "score" not in c["problems"] for c in checks),
             "6_robust_convergence": all(c["access"].get("solve_end_state_recorded") for c in checks if c["method"] == "robust")}
    res = {"rule": "DECISIONS N10 (data flow and pairing only; no condition on which method scores higher)",
           "items": items, "pass": all(items.values()) and len(checks) == 6, "runs": checks, "groups": grp,
           "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    PR.write_json(S6 / "n10.json", res)
    print("N10: %s %s" % ("PASS" if res["pass"] else "FAIL", items))
    for c in checks:
        print("  %s: %s cameras %s" % (c["run_id"], "ok" if c["pass"] else c["problems"],
                                      {k: v for k, v in c["cameras"].items() if k != "rule"}))
    return res["pass"]


def step_checks():
    rows = runlist()
    checks = [run_check(r) for r in rows]
    grp = group_checks(checks)
    st = (S6 / "gpu_queue.status").read_text().splitlines()
    retries = [l for l in st if l.startswith("RETRY")]
    aside = [l for l in st if l.startswith("SET_ASIDE")]
    pairs = []
    for scene, ck, k, mi, su, cmp in RL.pairs():
        p = S6 / "pairs" / scene / ("%s__minus__%s.json" % (mi, su))
        if not p.exists():
            pairs.append({"file": p.name, "exists": False, "pass": False})
            continue
        d = rj(p)
        pairs.append({"file": p.name, "exists": True, "checks": d["checks"], "n_views_used": d["n_views_used"],
                      "n_views_missing": d["n_views_missing"],
                      "pass": all(d["checks"].values()) and fin(d.get("mae_b_minus_a_m")) and d["run_a"] == su and d["run_b"] == mi})
    res = {"n_runs": len(checks), "n_pass": sum(c["pass"] for c in checks),
           "failed": [{"run_id": c["run_id"], "problems": c["problems"]} for c in checks if not c["pass"]],
           "groups": grp, "pairs": {"n": len(pairs), "n_pass": sum(p["pass"] for p in pairs),
                                    "failed": [p for p in pairs if not p["pass"]]},
           "retries": retries, "set_aside": aside,
           "camera_rule_all": {"n_fixed": sum(1 for c in checks if c["method"] in CAMERA_FIXED),
                               "n_fixed_pass": sum(1 for c in checks if c["method"] in CAMERA_FIXED and c["cameras"].get("pass")),
                               "max_centre_diff_m": max(c["cameras"].get("max_centre_diff_m", 0) for c in checks if c["method"] in CAMERA_FIXED),
                               "max_rot_diff_rad": max(c["cameras"].get("max_rot_diff_rad", 0) for c in checks if c["method"] in CAMERA_FIXED),
                               "n_moving": sum(1 for c in checks if c["method"] in CAMERA_OPT),
                               "n_moving_pass": sum(1 for c in checks if c["method"] in CAMERA_OPT and c["cameras"].get("pass")),
                               "min_centre_change_m": min(c["cameras"].get("max_centre_change_m", 0) for c in checks if c["method"] in CAMERA_OPT),
                               "delivery_equals_export_30000": sum(1 for c in checks if c["cameras"].get("delivery_equals_export_30000"))},
           "runs": checks, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    res["pass"] = res["n_pass"] == 84 and grp["pass"] and res["pairs"]["n_pass"] == 84
    PR.write_json(S6 / "checks.json", res)
    print("checks: %s; runs %d/84, groups %s, pairs %d/84, retries %d, camera rule fixed %d/%d moving %d/%d" % (
        "PASS" if res["pass"] else "FAIL", res["n_pass"], grp["pass"], res["pairs"]["n_pass"], len(retries),
        res["camera_rule_all"]["n_fixed_pass"], res["camera_rule_all"]["n_fixed"], res["camera_rule_all"]["n_moving_pass"],
        res["camera_rule_all"]["n_moving"]))
    return res["pass"]


# ------------------------------------------------------------------------------------------------ tables
def run_values(r: dict) -> dict:
    d = rdir(r)
    sm = rj(d / SUB / ("%s_summary.json" % SPLIT))
    rec = rj(d / SUB / ("%s_record.json" % SPLIT))
    meta = rj(d / "run_meta.json")
    cost = rj(d / "cost.json")
    t = rec["trajectory"]["all"]
    pre = cost.get("pre_delivery") or {}
    sc = (cost.get("scoring") or {}).get(SPLIT) or {}
    v = {"run_id": r["run_id"], "scene": r["scene"], "cond": r["cond"], "k": r["k"], "method": r["method"],
         "U_psnr": sm["U"]["psnr"], "U_ssim": sm["U"]["ssim"], "U_lpips": sm["U"]["lpips"],
         "U_depth_mae_own_m": sm["U"]["depth_mae_mean_own"], "U_coverage_own": sm["U"]["coverage_mean"],
         "centre_rmse_cm": t["centre_rmse_cm"], "rot_err_mean_deg": t["rot_err_mean_deg"],
         "rpe1_trans_cm": t["rpe1"]["trans_rms_cm"], "rpe1_rot_deg": t["rpe1"]["rot_rms_deg"],
         "rpe10_trans_cm": t["rpe10"]["trans_rms_cm"], "rpe10_rot_deg": t["rpe10"]["rot_rms_deg"],
         "aligned_ate_cm_diag": rec["trajectory"].get("aligned_ate_cm_diag"),
         "input_X_centre_rmse_cm": rec["trajectory_input"]["all"]["centre_rmse_cm"],
         "n_gaussians": cost.get("n_gaussians"),
         "cost_psolve_wall_s": pre.get("solve_total_wall_s"), "cost_match_first_build_s": pre.get("match_cache_first_build_s"),
         "cost_edges_wall_s": pre.get("edges_wall_s"), "cost_pose_graph_wall_s": pre.get("pose_graph_wall_s"),
         "cost_cloud_build_s": pre.get("cloud_build_s"),
         "cost_pmap_wall_s": meta.get("pmap_wall_s"), "cost_train_wall_s": cost.get("train_wall_s"),
         "cost_scoring_wall_s": sc.get("scoring_wall_s"),
         "peak_vram_alloc_mb_train": cost.get("peak_gpu_mem_allocated_mb"), "peak_vram_reserved_mb_train": cost.get("peak_gpu_mem_reserved_mb"),
         "peak_vram_reserved_mb_scoring": sc.get("peak_gpu_mem_reserved_mb")}
    v["cost_total_wall_s"] = (v["cost_psolve_wall_s"] or 0.0) + (v["cost_pmap_wall_s"] or 0.0)
    if "S" in sm:
        v["S_psnr"], v["S_ssim"] = sm["S"]["psnr"], sm["S"]["ssim"]
    v["query_G_sha256"] = sm["query_hash"]["G_metric_sha256"]
    v["query_U_sha256"] = sm["query_hash"]["scene_U_sha256"]
    return v


def sgn(x):
    return 0 if x == 0 else (1 if x > 0 else -1)


def verdict(per_scene: dict, thr: float, better_sign: int) -> dict:
    """S3 on {scene: [pairs]}; better_sign = +1 if higher is better (PSNR), -1 if lower is better (centre RMSE)."""
    out = {"pairs": per_scene, "medians": {}, "per_scene": {}}
    vals = [x for s in RL.SCENES for x in per_scene.get(s, [])]
    if any(len(per_scene.get(s, [])) != 3 for s in RL.SCENES) or not all(fin(x) for x in vals):
        out["verdict"] = "incomplete"
        return out
    for s in RL.SCENES:
        p = per_scene[s]
        med = float(np.median(p))
        out["medians"][s] = med
        sg = {sgn(x) for x in p}
        if sg == {1} or sg == {-1}:
            ps = "成立" if abs(med) >= thr else "方向一致但在噪声内"
            out["per_scene"][s] = {"verdict": ps, "sign": sg.pop()}
        else:
            out["per_scene"][s] = {"verdict": "不稳定", "sign": None}
    signs = {sgn(x) for x in vals}
    if signs == {1} or signs == {-1}:
        sign = signs.pop()
        out["sign"] = sign
        out["verdict"] = "成立" if all(abs(out["medians"][s]) >= thr for s in RL.SCENES) else "方向一致但在噪声内"
    else:
        out["sign"] = None
        out["verdict"] = "不稳定"
        sc = [out["per_scene"][s]["sign"] for s in RL.SCENES]
        if None not in sc and sc[0] != sc[1]:
            out["note"] = "scenes conflict: reported per scene"
    if out.get("sign") is not None:
        out["direction"] = "minuend better" if out["sign"] == better_sign else "minuend worse"
    return out


def sign_pattern(per_scene: dict) -> dict:
    vals = [x for s in RL.SCENES for x in per_scene.get(s, [])]
    if not vals or not all(fin(x) for x in vals):
        return {"medians": {}, "pattern": "incomplete"}
    sg = {sgn(x) for x in vals}
    return {"medians": {s: float(np.median(per_scene[s])) for s in RL.SCENES},
            "pattern": "all +" if sg == {1} else ("all -" if sg == {-1} else "mixed")}


COMPARISONS = [("robust", "nf", "robust-nf"), ("robust", "frozen", "robust-frozen"), ("nf", "frozen", "nf-frozen"),
               ("robust_origpc", "robust", "robust_origpc-robust"), ("robust_nf", "robust", "robust_nf-robust")]
DIFF_METRICS = ["U_psnr", "U_ssim", "U_lpips", "centre_rmse_cm", "rot_err_mean_deg", "rpe1_trans_cm", "rpe1_rot_deg",
                "rpe10_trans_cm", "rpe10_rot_deg"]


def step_tables():
    rows = runlist()
    vals = {r["run_id"]: run_values(r) for r in rows}
    idx = {(v["scene"], v["cond"], v["k"], v["method"]): v for v in vals.values()}
    comps = {}
    for mi, su, name in COMPARISONS:
        conds = ["mixed"] if "robust_" in mi else ["clean", "rot", "trans", "mixed"]
        for ck in conds:
            per = {m: {} for m in DIFF_METRICS + ["depth_mae_common_mm", "coverage_pp"]}
            pairs_detail = []
            for s in RL.SCENES:
                for m in per:
                    per[m][s] = []
                for k in RL.KS:
                    a, b = idx[(s, ck, k, mi)], idx[(s, ck, k, su)]
                    for m in DIFF_METRICS:
                        per[m][s].append(a[m] - b[m])
                    pf = S6 / "pairs" / s / ("%s__minus__%s.json" % (a["run_id"], b["run_id"]))
                    pj = rj(pf)
                    per["depth_mae_common_mm"][s].append(1000.0 * pj["mae_b_minus_a_m"] if fin(pj.get("mae_b_minus_a_m")) else None)
                    per["coverage_pp"][s].append(100.0 * (pj["own_coverage_b"] - pj["own_coverage_a"]))
                    pairs_detail.append({"scene": s, "k": k, "minuend": a["run_id"], "subtrahend": b["run_id"],
                                         "pair_file": str(pf), "common_mae_minuend_m": pj["mae_b_m"], "common_mae_subtrahend_m": pj["mae_a_m"],
                                         "n_views_used": pj["n_views_used"], "n_views_missing": pj["n_views_missing"]})
            entry = {"comparison": name, "cond": ck, "pairs": pairs_detail,
                     "psnr": verdict(per["U_psnr"], THR["psnr"], +1),
                     "centre_rmse_cm": verdict(per["centre_rmse_cm"], THR["centre_rmse_cm"], -1),
                     "other": {m: sign_pattern(per[m]) for m in per if m not in ("U_psnr", "centre_rmse_cm")}}
            entry["other"]["U_psnr_values"] = per["U_psnr"]
            if ck == "clean":
                keep = {}
                for s in RL.SCENES:
                    mp = float(np.median(per["U_psnr"][s]))
                    mm = float(np.median(per["depth_mae_common_mm"][s])) if all(fin(x) for x in per["depth_mae_common_mm"][s]) else None
                    mc = float(np.median(per["coverage_pp"][s]))
                    keep[s] = {"d_psnr_median": mp, "d_common_mae_mm_median": mm, "d_coverage_pp_median": mc,
                               "psnr_ok": mp >= KEEP["psnr"], "mae_ok": mm is not None and mm <= KEEP["depth_mae_mm"],
                               "coverage_ok": mc >= KEEP["coverage_pp"]}
                    keep[s]["keep"] = keep[s]["psnr_ok"] and keep[s]["mae_ok"] and keep[s]["coverage_ok"]
                entry["keep_clean"] = {"per_scene": keep, "keep": all(keep[s]["keep"] for s in RL.SCENES),
                                       "rule": "per-scene medians: dPSNR >= -0.2 dB, d common MAE <= +5 mm, d coverage >= -1 pp"}
            comps["%s|%s" % (name, ck)] = entry
    # trajectory-only: X, Robust Y, Uniform for every (scene, condition incl. drift, k)
    traj = []
    for s in RL.SCENES:
        drift = sorted(p.name[:-len("_k3_robust")] for p in (OUT / s / "traj").glob("%s_drift_*_k3_robust" % s))
        bases = [(ck, b) for ck, b in RL.COND[s]] + [(b[len(s) + 1:], b) for b in drift]
        for ck, b in bases:
            for k in RL.KS:
                row = {"scene": s, "cond": ck, "base": b, "k": k}
                for mode in ("robust", "uniform"):
                    p = OUT / s / "traj" / ("%s_k%d_%s" % (b, k, mode))
                    tm = rj(p / "eval_v3" / "traj_metrics.json")
                    e = rj(p / "eval_v3" / "edges.json")
                    row[mode] = {"centre_rmse_cm": tm["Y"]["all"]["centre_rmse_cm"], "rot_err_mean_deg": tm["Y"]["all"]["rot_err_mean_deg"],
                                 "end_state": e["end_state"], "accepted": e["n_accepted"], "candidates": e["n_candidate_edges"],
                                 "edge_trans_median_cm": e["trans_err_cm"]["median"], "edge_rot_median_deg": e["rot_err_deg"]["median"],
                                 "fallback_fraction": e["fallback_fraction"]}
                    row["X_centre_rmse_cm"] = tm["X"]["all"]["centre_rmse_cm"]
                traj.append(row)
    res = {"runs": list(vals.values()), "comparisons": comps, "trajectory_only": traj,
           "rule": {"verdict": "DECISIONS S3 / EXPERIMENT_PLAN §5.3", "thresholds": THR, "keep": KEEP},
           "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "source": "scripts/s09_s06_post.py tables", "split": SPLIT}
    PR.write_json(S6 / "s06_tables.json", res)
    (S6 / "s06_tables.md").write_text(render_md(res))
    print("tables: %d runs, %d comparisons" % (len(vals), len(comps)))
    return True


def f(x, n=3):
    return "—" if x is None else ("%.*f" % (n, x))


def render_md(res):
    L = ["# s06 tables — main experiment 3a (test, U, neutral exposure; test，只报告；判定以验证集为准)", "",
         "Generated %s by `scripts/s09_s06_post.py tables` (copy of `s06_post.py`, split only) from `outputs/<scene>/runs/<run>/sealed_v3/test_{summary,record}.json`, "
         "`cost.json`, `run_meta.json`, `outputs/test/s06/pairs/**` and `outputs/<scene>/traj/**/eval_v3/`. Rule: DECISIONS S3 "
         "(§5.3): 成立 = all 6 pairs one sign and each scene median ≥ 0.3 dB / 0.3 cm; 方向一致但在噪声内 = one sign, a median "
         "below; 不稳定 = mixed signs. Differences are minuend − subtrahend (PSNR: + = minuend better; centre RMSE: − = minuend "
         "better). The verdict words below are computed on test for reporting only; every decision (G2, D*, verdicts) stands on "
         "val (S4). Centre RMSE and the trajectory section use the training cameras and do not depend on the split." % res["time"], ""]
    L += ["## 1. Verdicts per comparison, condition and metric", "",
          "| Comparison | Condition | PSNR pairs fr1 (k3,k4,k5) | fr3 | median fr1 / fr3 (dB) | PSNR verdict | centre RMSE pairs fr1 | fr3 | median fr1 / fr3 (cm) | centre verdict |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for key, e in res["comparisons"].items():
        p, c = e["psnr"], e["centre_rmse_cm"]
        pv = lambda v, s: ", ".join("%+.3f" % x for x in v["pairs"][s])
        vd = lambda v: v["verdict"] + ((" (%s)" % v["direction"]) if v.get("direction") else "") + \
            ((" — fr1 %s, fr3 %s" % (v["per_scene"]["fr1"]["verdict"], v["per_scene"]["fr3"]["verdict"])) if v["verdict"] == "不稳定" else "")
        L.append("| %s | %s | %s | %s | %+.3f / %+.3f | %s | %s | %s | %+.3f / %+.3f | %s |" % (
            e["comparison"], COND_NAME[e["cond"]], pv(p, "fr1"), pv(p, "fr3"), p["medians"]["fr1"], p["medians"]["fr3"], vd(p),
            pv(c, "fr1"), pv(c, "fr3"), c["medians"]["fr1"], c["medians"]["fr3"], vd(c)))
    L += ["", "## 2. Other metrics (medians fr1 / fr3 of the paired differences; sign pattern over the 6 pairs; no frozen magnitude)", "",
          "| Comparison | Condition | SSIM | LPIPS | common depth MAE (mm) | coverage (pp) | rot err (°) | RPE1 t (cm) | RPE10 t (cm) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for key, e in res["comparisons"].items():
        o = e["other"]
        cell = lambda m, n=4: "%s / %s (%s)" % (f(o[m]["medians"].get("fr1"), n), f(o[m]["medians"].get("fr3"), n), o[m]["pattern"])
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (e["comparison"], COND_NAME[e["cond"]], cell("U_ssim"), cell("U_lpips"),
                                                                 cell("depth_mae_common_mm", 2), cell("coverage_pp", 3),
                                                                 cell("rot_err_mean_deg", 3), cell("rpe1_trans_cm", 3), cell("rpe10_trans_cm", 3)))
    L += ["", "## 3. 保持 on Clean (per-scene medians; dPSNR ≥ −0.2 dB, d common MAE ≤ +5 mm, d coverage ≥ −1 pp)", "",
          "| Comparison | fr1 dPSNR / dMAE mm / dcov pp | fr1 保持 | fr3 dPSNR / dMAE mm / dcov pp | fr3 保持 | 保持 (both) |", "|---|---|---|---|---|---|"]
    for key, e in res["comparisons"].items():
        if "keep_clean" not in e:
            continue
        kc = e["keep_clean"]["per_scene"]
        g = lambda s: "%+.3f / %s / %+.3f" % (kc[s]["d_psnr_median"], f(kc[s]["d_common_mae_mm_median"], 2), kc[s]["d_coverage_pp_median"])
        L.append("| %s | %s | %s | %s | %s | %s |" % (e["comparison"], g("fr1"), "yes" if kc["fr1"]["keep"] else "no", g("fr3"),
                                                   "yes" if kc["fr3"]["keep"] else "no", "**yes**" if e["keep_clean"]["keep"] else "**no**"))
    L += ["", "## 4. Per run (test, U)", "",
          "| Run | PSNR | SSIM | LPIPS | depth MAE own (m) | cov | centre RMSE (cm) | rot err (°) | RPE1 t cm / r ° | RPE10 t cm / r ° | S PSNR | P-solve s | P-map s | total s | peak VRAM MB (alloc/res) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in res["runs"]:
        L.append("| %s | %.3f | %.4f | %.4f | %.4f | %.4f | %.3f | %.3f | %.3f / %.3f | %.3f / %.3f | %s | %s | %s | %.0f | %.0f / %.0f |" % (
            v["run_id"], v["U_psnr"], v["U_ssim"], v["U_lpips"], v["U_depth_mae_own_m"], v["U_coverage_own"], v["centre_rmse_cm"],
            v["rot_err_mean_deg"], v["rpe1_trans_cm"], v["rpe1_rot_deg"], v["rpe10_trans_cm"], v["rpe10_rot_deg"], f(v.get("S_psnr")),
            f(v["cost_psolve_wall_s"], 1), f(v["cost_pmap_wall_s"], 1), v["cost_total_wall_s"], v["peak_vram_alloc_mb_train"] or 0,
            v["peak_vram_reserved_mb_train"] or 0))
    L += ["", "## 5. Trajectory only (training cameras, unaligned centre RMSE cm; edges: Robust / Uniform)", "",
          "| Scene | Condition | k | X | Robust Y | Uniform | Robust edges acc/cand | Robust edge median cm / ° | Uniform end state |",
          "|---|---|---|---|---|---|---|---|---|"]
    for t in res["trajectory_only"]:
        L.append("| %s | %s | %d | %.3f | %.3f | %.3f | %d/%d | %.3f / %.3f | %s |" % (
            t["scene"], t["base"], t["k"], t["X_centre_rmse_cm"], t["robust"]["centre_rmse_cm"], t["uniform"]["centre_rmse_cm"],
            t["robust"]["accepted"], t["robust"]["candidates"], t["robust"]["edge_trans_median_cm"], t["robust"]["edge_rot_median_deg"],
            t["uniform"]["end_state"]))
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------ gpu hours
def step_gpu():
    st = (S6 / "gpu_queue.status").read_text().splitlines()
    tr = [int(m.group(1)) for l in st for m in [re.search(r"^END train .* wall (\d+) s", l)] if m]
    sc = [int(m.group(1)) for l in st for m in [re.search(r"^END score .* wall (\d+) s", l)] if m]
    res = {"train_jobs": len(tr), "train_wall_s": sum(tr), "score_jobs": len(sc), "score_wall_s": sum(sc),
           "gpu_wall_s": sum(tr) + sum(sc), "gpu_wall_h": (sum(tr) + sum(sc)) / 3600.0,
           "previous_steps_h": {"s03": 0.35, "s05": 0.66}, "ceiling_h": 32.0}
    res["cumulative_h"] = res["gpu_wall_h"] + 1.01
    done = [l for l in st if l.startswith("QUEUE_DONE")]
    res["queue_wall"] = done[-1] if done else None
    PR.write_json(S6 / "gpu_hours.json", res)
    print("GPU s06: %.0f s = %.2f h (train %d jobs %.0f s, score %d jobs %.0f s); cumulative %.2f h of 32.0" % (
        res["gpu_wall_s"], res["gpu_wall_h"], len(tr), sum(tr), len(sc), sum(sc), res["cumulative_h"]))
    return True


if __name__ == "__main__":
    ok = {"n10": step_n10, "checks": step_checks, "tables": step_tables, "gpu": step_gpu}[sys.argv[1]]()
    sys.exit(0 if ok else 1)
