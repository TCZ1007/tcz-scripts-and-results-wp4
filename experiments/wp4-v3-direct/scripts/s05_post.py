"""s05 post-processing (CPU, after the GPU queue): smoke checks, R0 report (DECISIONS N9, K4), GPU hours.
Run on tool with bundle c on PYTHONPATH (env nerfstudio_wp2), through s05_post.sh:

    python s05_post.py smoke      -> outputs/s05/results/smoke.json
    python s05_post.py r0         -> outputs/s05/r0_report.{json,md}
    python s05_post.py gpu        -> outputs/s05/results/gpu_hours.json
R0 compares each v3 R0 run (nf, k1, new protocol) with the historical v2 H k1 model of the same cell, with the v2 scorer
definitions (diagnostic, plan :144): |dP00 PSNR| <= 0.20 dB (fr1) / 0.35 dB (fr3), |d aligned ATE| <= 0.2 cm,
|d coverage (P00)| <= 1 pp.  Report-only (JC7); the Clean normalisation (K4) bitwise check is blocking.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = WS / "outputs"
PKG = WS / "data" / "pkg"
S5 = OUT / "s05"
RES = S5 / "results"
W2 = Path("/home/ryan/ws/vamr/wp2v2/data")
V2C = Path("/home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2/data")
V2R = Path("/home/ryan/ws/vamr/wp4v2/outputs")
SD = PR.SCENE_DIR
PY = sys.executable
SMOKES = ["fr1_clean_k3_frozen_smoke", "fr1_clean_k3_nf_smoke", "fr1_clean_k3_robust_smoke", "fr1_clean_k3_cl_smoke"]
R0 = [("fr1", "fr1_clean", "fr1_clean_k1_nf_r0", "fr1_clean_k1_H"),
      ("fr1", "fr1_pose_trans_7p46cm_k1", "fr1_pose_trans_7p46cm_k1_nf_r0", "fr1_pose_trans_7p46cm_k1_H"),
      ("fr3", "fr3_clean", "fr3_clean_k1_nf_r0", "fr3_clean_k1_H"),
      ("fr3", "fr3_pose_trans_12p6cm_k1", "fr3_pose_trans_12p6cm_k1_nf_r0", "fr3_pose_trans_12p6cm_k1_H")]
TOL_P00 = {"fr1": 0.20, "fr3": 0.35}
TOL_ATE_CM = 0.2
TOL_COV_PP = 1.0
V2_RERUN_SPREAD = {"psnr_db": 0.263, "centre_cm": 0.320, "source": "v2 RES §7 (DECISIONS N9)"}


def rj(p):
    return PR.read_json(p)


def save(name, res):
    RES.mkdir(parents=True, exist_ok=True)
    res.update(time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), bundle=str(PR.bundle_root()))
    PR.write_json(RES / name, res)


# ------------------------------------------------------------------------------------------------ smoke
def step_smoke():
    rows = []
    for rid in SMOKES:
        r = OUT / "fr1" / "runs" / rid
        meta = rj(r / "run_meta.json")
        rc = rj(r / "record_check.json") if (r / "record_check.json").exists() else {}
        summ = rj(r / "eval_v3" / "val_summary.json") if (r / "eval_v3" / "val_summary.json").exists() else {}
        exports = sorted(p.name for p in (r / "v2rec" / "cameras").glob("step-*.npz"))
        row = {"run_id": rid, "exit": meta.get("exit"), "ok": meta.get("ok"), "access_check_pass": meta.get("access_check_pass"),
               "access_violations": meta.get("access_violations"), "torch_ext_unchanged": meta.get("torch_ext_unchanged"),
               "pmap_wall_s": meta.get("pmap_wall_s"), "record_check_pass": rc.get("pass"), "record_problems": rc.get("problems"),
               "exports": exports, "n_exports": len(exports), "delivery": (r / "delivery.json").exists(),
               "slim": (r / "slim.ckpt").exists(), "lock": rc.get("lock"), "frozen_max_abs": rc.get("frozen_max_abs"),
               "score_checks_pass": summ.get("checks_pass"), "score_checks_failed": summ.get("checks_failed"),
               "score_branches": {b: summ.get(b) for b in ("U", "S", "P00")}, "query_hash": summ.get("query_hash"),
               "n_gaussians": (meta.get("cost") or {}).get("n_gaussians"), "train_wall_s": (meta.get("cost") or {}).get("train_wall_s")}
        if "robust" in rid:
            row["pre_delivery"] = (meta.get("cost") or {}).get("pre_delivery")
        row["pass"] = bool(row["exit"] == 0 and row["ok"] and row["access_check_pass"] and row["record_check_pass"] and
                           row["n_exports"] == 6 and row["delivery"] and row["score_checks_pass"])
        rows.append(row)
    pairs = []
    for f in sorted((S5 / "smoke_pairs").glob("*.json")):
        d = rj(f)
        pairs.append({"file": f.name, "checks": d["checks"], "mae_a_m": d["mae_a_m"], "mae_b_m": d["mae_b_m"],
                      "n_views_used": d["n_views_used"], "n_views_missing": d["n_views_missing"]})
    qh = {r["run_id"]: (r["query_hash"] or {}).get("scene_U_sha256") for r in rows}
    res = {"runs": rows, "pairs": pairs, "same_query_hash_U": len(set(qh.values())) == 1, "query_hash_U": qh,
           "note": "300-step smokes: code-path check only, scores are not results"}
    res["pass"] = all(r["pass"] for r in rows) and len(pairs) == 3 and all(all(p["checks"].values()) for p in pairs) \
        and res["same_query_hash_U"]
    save("smoke.json", res)
    print("smoke: %s" % ("PASS" if res["pass"] else "FAIL"))
    return res["pass"]


# ------------------------------------------------------------------------------------------------ r0
def old_norm(scene):
    d = rj(W2 / SD[scene] / "norm.json")
    return np.frombuffer(bytes.fromhex(d["T_float32_hex"]), dtype=np.float32).reshape(3, 4), float(d["scale"])


def step_r0():
    rows = []
    for scene, cell, rid, hid in R0:
        r = OUT / scene / "runs" / rid
        h = V2R / scene / "runs" / hid
        meta = rj(r / "run_meta.json")
        summ = rj(r / "eval_v3" / "val_summary.json")
        rec = rj(r / "eval_v3" / "val_record.json")
        hs = rj(h / "eval_v2" / "val_summary.json")
        tr = PKG / scene / cell / "train"
        T_new, s_new = PK.load_norm_cell(tr / "norm_cell.json")
        T_old, s_old = old_norm(scene)
        norm = {"T_bitwise_equal_old": T_new.tobytes() == T_old.tobytes(), "s_bitwise_equal_old": repr(s_new) == repr(s_old),
                "s_cell": repr(s_new), "s_old": repr(s_old), "ds": s_new - s_old, "ds_rel": (s_new - s_old) / s_old,
                "dT_max_abs": float(np.abs(T_new.astype(np.float64) - T_old.astype(np.float64)).max()),
                "dT_translation": (T_new[:, 3].astype(np.float64) - T_old[:, 3].astype(np.float64)).tolist(),
                "dR_angle_deg": float(np.degrees(PR.rot_angle(T_new[:, :3].astype(np.float64).T @ T_old[:, :3].astype(np.float64))))}
        run_norm_hex = meta["norm_cell"]["T_float32_hex"]
        norm["run_meta_norm_equals_pkg"] = run_norm_hex == T_new.tobytes().hex() and meta["norm_cell"]["scale_repr"] == repr(s_new)
        v3 = {"P00_psnr": summ["P00"]["psnr"], "P00_ssim": summ["P00"]["ssim"], "P00_coverage": summ["P00"]["coverage_mean"],
              "P00_depth_mae": summ["P00"]["depth_mae_mean_own"], "U_psnr": summ["U"]["psnr"], "U_ssim": summ["U"]["ssim"],
              "U_lpips": summ["U"]["lpips"], "U_depth_mae": summ["U"]["depth_mae_mean_own"], "U_coverage": summ["U"]["coverage_mean"],
              "aligned_ate_cm": rec["trajectory"]["aligned_ate_cm_diag"],
              "centre_rmse_cm_unaligned": rec["trajectory"]["all"]["centre_rmse_cm"],
              "rot_err_mean_deg_unaligned": rec["trajectory"]["all"]["rot_err_mean_deg"],
              "input_X_centre_rmse_cm": rec["trajectory_input"]["all"]["centre_rmse_cm"],
              "n_gaussians": rec.get("n_gaussians"), "train_wall_s": (meta.get("cost") or {}).get("train_wall_s")}
        v2 = {"P00_psnr": hs["P00"]["psnr"], "P00_ssim": hs["P00"]["ssim"], "P00_coverage": hs.get("coverage_P00", hs["P00"].get("cov")),
              "P00_depth_mae": hs["P00"]["mae"], "aligned_ate_cm": hs["trajectory"]["ate_cm"]}
        hrec = rj(h / "eval_v2" / "val_record.json")
        v2["n_gaussians"] = hrec.get("n_gaussians")
        d = {"P00_psnr_db": v3["P00_psnr"] - v2["P00_psnr"], "aligned_ate_cm": v3["aligned_ate_cm"] - v2["aligned_ate_cm"],
             "coverage_pp": 100.0 * (v3["P00_coverage"] - v2["P00_coverage"]),
             "P00_depth_mae_mm": 1000.0 * (v3["P00_depth_mae"] - v2["P00_depth_mae"])}
        tol = {"P00_psnr_db": abs(d["P00_psnr_db"]) <= TOL_P00[scene], "aligned_ate_cm": abs(d["aligned_ate_cm"]) <= TOL_ATE_CM,
               "coverage_pp": abs(d["coverage_pp"]) <= TOL_COV_PP}
        # diagnostics: inputs and cloud vs the historical run
        hz = np.load(str(h / "v2rec" / "cameras" / "step-030000.npz"), allow_pickle=False)
        X = np.load(str(tr / "X.npz"), allow_pickle=False)["X"]
        hX = np.asarray(hz["c2w_input_metric_cv"], np.float64)
        cond_ply = V2C / SD[scene] / "conditions" / cell / "sparse_pc.ply"
        diag = {"X_vs_hist_input_max_abs": float(np.abs(X - hX).max()) if X.shape == hX.shape else None,
                "names_equal_hist": [str(x) for x in np.load(str(tr / "X.npz"))["names"]] == [str(x) for x in hz["names"]],
                "cloud_sha_v3": PR.sha256_file(tr / "sparse_pc.ply"), "cloud_sha_hist_condition": PR.sha256_file(cond_ply),
                "cloud_bytes_equal": PR.sha256_file(tr / "sparse_pc.ply") == PR.sha256_file(cond_ply)}
        cfgs = sorted(h.glob("ns/*/*/run/config.yml"))
        cd_out = S5 / "r0_config_diff" / ("%s.json" % rid)
        cd_out.parent.mkdir(parents=True, exist_ok=True)
        p = subprocess.run([PY, "-m", "robust3dgs.v3.config_diff", "--method", "nf", "--pkg", str(tr), "--k", "1",
                            "--reference", str(cfgs[0]), "--out", str(cd_out)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        cdd = rj(cd_out) if cd_out.exists() else {}
        diag["config_diff"] = {"exit": p.returncode, "pass": cdd.get("pass"),
                               "by_class": {k: v for k, v in (cdd.get("by_class") or {}).items() if v}, "file": str(cd_out)}
        diag["eval_during_training"] = {"v3": "off (D10)", "v2": "on (v2 rendered val views during training, s00 finding)"}
        rows.append({"scene": scene, "cell": cell, "run_id": rid, "hist_run": hid, "v3": v3, "v2": v2, "delta": d,
                     "tolerance": {"P00_psnr_db": TOL_P00[scene], "aligned_ate_cm": TOL_ATE_CM, "coverage_pp": TOL_COV_PP},
                     "within": tol, "all_within": all(tol.values()), "norm": norm, "diag": diag,
                     "run_ok": meta.get("ok"), "access_check_pass": meta.get("access_check_pass"),
                     "score_checks_pass": summ.get("checks_pass")})
    k4 = {rw["run_id"]: rw["norm"]["T_bitwise_equal_old"] and rw["norm"]["s_bitwise_equal_old"] and rw["norm"]["run_meta_norm_equals_pkg"]
          for rw in rows if "clean" in rw["cell"]}
    res = {"rows": rows, "K4_clean_bitwise": k4, "K4_pass": all(k4.values()) and len(k4) == 2,
           "n_all_within": sum(1 for rw in rows if rw["all_within"]), "v2_rerun_spread": V2_RERUN_SPREAD,
           "rule": "N9 report-only (JC7); K4 Clean bitwise blocking"}
    res["pass"] = res["K4_pass"] and all(rw["run_ok"] and rw["access_check_pass"] and rw["score_checks_pass"] for rw in rows)
    PR.write_json(S5 / "r0_report.json", res)
    md = ["# R0 report (s05; DECISIONS N9, report-only; K4 blocking)", "",
          "Generated %s by `scripts/s05_post.py r0` from `outputs/<scene>/runs/<run>/eval_v3/val_*.json` (v3) and "
          "`wp4v2/outputs/<scene>/runs/<cell>_k1_H/eval_v2/val_summary.json` (v2). Tolerances: |dP00| <= 0.20 dB (fr1) / "
          "0.35 dB (fr3), |d aligned ATE| <= 0.2 cm, |d coverage| <= 1 pp. v2 same-cell rerun spread: 0.263 dB / 0.320 cm." %
          time.strftime("%Y-%m-%d %H:%M %Z"), "",
          "| Run | P00 v3 / v2 (dB) | dP00 | ATE v3 / v2 (cm) | dATE | cov v3 / v2 | dcov (pp) | within | U PSNR v3 | K4 / dT, ds |",
          "|---|---|---:|---|---:|---|---:|---|---:|---|"]
    for rw in rows:
        v3, v2, d, n = rw["v3"], rw["v2"], rw["delta"], rw["norm"]
        nk = ("T, s bitwise = norm.json: %s" % (n["T_bitwise_equal_old"] and n["s_bitwise_equal_old"])) if "clean" in rw["cell"] \
            else "dT max %.3g, ds %.3g (rel %.2e)" % (n["dT_max_abs"], n["ds"], n["ds_rel"])
        md.append("| %s | %.3f / %.3f | %+.3f | %.3f / %.3f | %+.3f | %.4f / %.4f | %+.2f | %s | %.3f | %s |" % (
            rw["run_id"], v3["P00_psnr"], v2["P00_psnr"], d["P00_psnr_db"], v3["aligned_ate_cm"], v2["aligned_ate_cm"],
            d["aligned_ate_cm"], v3["P00_coverage"], v2["P00_coverage"], d["coverage_pp"],
            " ".join("%s:%s" % (k.split("_")[0], "yes" if v else "NO") for k, v in rw["within"].items()), v3["U_psnr"], nk))
    md += ["", "K4 (Clean bitwise, blocking): %s" % res["K4_clean_bitwise"], ""]
    PR.write_json(S5 / "r0_report_rows.json", rows)
    (S5 / "r0_report.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return res["pass"]


# ------------------------------------------------------------------------------------------------ gpu hours
def step_gpu():
    rows = []
    for scene, rid in [("fr1", s) for s in SMOKES] + [(s, r) for s, _, r, _ in R0]:
        r = OUT / scene / "runs" / rid
        meta = rj(r / "run_meta.json")
        cost = rj(r / "cost.json")
        sc = (cost.get("scoring") or {}).get("val") or {}
        rows.append({"run_id": rid, "pmap_wall_s": meta.get("pmap_wall_s"), "train_wall_s": cost.get("train_wall_s"),
                     "scoring_wall_s": sc.get("scoring_wall_s"), "peak_gpu_mem_reserved_mb_scoring": sc.get("peak_gpu_mem_reserved_mb"),
                     "train_peak": {k: v for k, v in cost.items() if "peak" in k or "mem" in k}})
    tot = sum((x["pmap_wall_s"] or 0) + (x["scoring_wall_s"] or 0) for x in rows)
    res = {"rows": rows, "total_gpu_wall_s": tot, "total_gpu_wall_h": tot / 3600.0}
    save("gpu_hours.json", res)
    print("GPU wall (P-map + scoring): %.0f s = %.3f h" % (tot, tot / 3600.0))
    return True


if __name__ == "__main__":
    st = sys.argv[1]
    ok = {"smoke": step_smoke, "r0": step_r0, "gpu": step_gpu}[st]()
    sys.exit(0 if ok else 1)
