"""s09 copy of s03_tables.py: only the split changes (SPLIT = "test": files <model>/sealed_v3/test_*, output
outputs/test/tables/exp1/, table titles and the note say test; E9 wording: these historical models' test scores were
already seen in v2, so this is a re-evaluation, not blind). Computation unchanged.

s03 tables + figure data (CPU), generated only from the scorer files of outputs/exp1/<scene>/<run_id>/eval_v3/ and the
estimator A files (figure 1 also reads each H/HE model's training-camera export, no GT).

    python s03_tables.py -> outputs/exp1/tables/{s03_tables.json, s03_tables.md, fig1_displacements.json, fig2_branch_diffs.json}

Per model: PSNR/SSIM/LPIPS per branch, old P00 (stored v2 per-view, run mean), T-U, R-U, S-U, R-T, R-P00 (means over val
views of per-view differences); unaligned trajectory metrics per branch (centre RMSE cm, mean rotation error deg, RPE lag
1/10) and of the input; depth MAE / coverage on own support, common-support MAE b vs U.  fixed models: T, R, S = U by
construction (E6, not rendered).  Per (scene, condition, method): median over k1, k2 (= mean of the two).
Every number carries its source file (path + sha256 in the JSON)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

from s03_common import EXP1, inventory, model_dir, sha, write_json

SPLIT, SUB = "val", "eval_v3"
OUT = Path("/data/vamr/wp4v3/outputs/test/dryrun_val/exp1")
COND_ORDER = ["Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4", "Exposure L5"]
DIFFS = [("T", "U"), ("R", "U"), ("S", "U"), ("R", "T")]
NOTE = ("historical model; poses read back through the old (clean-derived) norm.json metric conversion; GT not used to "
        "estimate U/T/R/S (DECISIONS E9); test, report only (the verdicts and G1 stand on val); these models' test "
        "scores were already seen in v2, so this is a re-evaluation, not blind (E9, plan :390); neutral exposure")


def vmean(x):
    return float(np.mean(x))


def model_row(r):
    d = model_dir(r) / SUB
    fm, fs, fr = (d / ("%s_%s.json" % (SPLIT, x)) for x in ("metrics", "summary", "record"))
    met, summ, rec = (json.loads(f.read_text()) for f in (fm, fs, fr))
    views, tb, p00 = met["views"], met["branches"], met["P00_stored"]
    br = summ["branches"]
    fixed = r["method"] == "fixed"
    row = {"run_id": r["run_id"], "scene": r["scene"], "condition": r["condition"], "k": int(r["k"]), "method": r["method"],
           "n_views": len(views), "R_fallback_T": summ["R_fallback_T"], "rendered_branches": br,
           "TRS_by_construction": fixed,
           "sources": {fm.name: [str(fm), sha(fm)], fs.name: [str(fs), sha(fs)], fr.name: [str(fr), sha(fr)]}}
    eff = {b: (b if b in br else "U") for b in "UTRS"}
    for b in "UTRS":
        t = tb[eff[b]]
        row[b] = {"psnr": vmean([t[n]["psnr"] for n in views]), "ssim": vmean([t[n]["ssim"] for n in views]),
                  "lpips": vmean([t[n]["lpips"] for n in views]),
                  "depth_mae_m": float(np.nanmean([t[n]["mae"] for n in views])),
                  "depth_cov": float(np.nanmean([t[n]["cov"] for n in views])),
                  "trajectory": rec["trajectory"][b]}
        if b in br and b != "U":
            ok = [n for n in views if t[n]["cs_n"] > 0]
            row[b]["common_support"] = {"mae_b_m": vmean([t[n]["cs_mae"] for n in ok]) if ok else float("nan"),
                                        "mae_U_m": vmean([t[n]["cs_mae_U"] for n in ok]) if ok else float("nan"),
                                        "n_views": len(ok), "n_views_empty": len(views) - len(ok)}
            row[b]["common_support"]["dmae_b_minus_U_mm"] = 1000 * (row[b]["common_support"]["mae_b_m"] - row[b]["common_support"]["mae_U_m"])
    row["trajectory_input"] = rec["trajectory_input"]
    row["P00_old_psnr"] = vmean([p00[n] for n in views])
    for a, b in DIFFS:
        row["%s-%s" % (a, b)] = vmean([tb[eff[a]][n]["psnr"] - tb[eff[b]][n]["psnr"] for n in views])
        row["%s-%s_ssim" % (a, b)] = vmean([tb[eff[a]][n]["ssim"] - tb[eff[b]][n]["ssim"] for n in views])
    row["R-P00"] = vmean([tb[eff["R"]][n]["psnr"] - p00[n] for n in views])
    row["U-P00"] = vmean([tb["U"][n]["psnr"] - p00[n] for n in views])
    # consistency with the scorer's own summary (same run)
    for b in br:
        if b != "U":
            assert abs(summ[b]["dpsnr_vs_U"] - row["%s-U" % b]) <= 1e-9, (r["run_id"], b)
    assert abs(summ["R" if "R" in br else "U"]["minus_P00_db"] - row["R-P00"]) <= 1e-9, r["run_id"]
    return row


def fig1(r):
    """per training frame d_i = C(X_i) - C(P_i) (cm, metric, OpenCV world) and t_hat of A_T, A_R translation (cm)."""
    z = np.load(Path(r["run_dir"]) / "v2rec" / "cameras" / "step-030000.npz")
    P, X = np.asarray(z["c2w_metric_cv"], np.float64), np.asarray(z["c2w_input_metric_cv"], np.float64)
    dvec = (X[:, :3, 3] - P[:, :3, 3]) * 100.0
    o = model_dir(r)
    AT, AR, AS = (np.load(o / ("A_%s.npy" % b)) for b in "TRS")
    return {"run_id": r["run_id"], "scene": r["scene"], "condition": r["condition"], "k": int(r["k"]), "method": r["method"],
            "names": [str(x) for x in z["names"]], "d_cm": np.round(dvec, 5).tolist(),
            "t_hat_T_cm": (AT[:3, 3] * 100).tolist(), "A_R_rot_deg": float(np.degrees(np.arccos(np.clip((np.trace(AR[:3, :3]) - 1) / 2, -1, 1)))),
            "A_R_t_cm": (AR[:3, 3] * 100).tolist(), "A_S_t_cm": (AS[:3, 3] * 100).tolist(),
            "A_S_rot_deg": float(np.degrees(np.arccos(np.clip((np.trace(AS[:3, :3]) - 1) / 2, -1, 1)))),
            "d_norm_median_cm": float(np.median(np.linalg.norm(dvec, axis=1))),
            "source": str(Path(r["run_dir"]) / "v2rec" / "cameras" / "step-030000.npz")}


def f(x, n=2):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%+.*f" % (n, x))


def main() -> int:
    inv = inventory()
    rows = [model_row(r) for r in inv]
    cells = {}
    keys = ["T-U", "R-U", "S-U", "R-T", "R-P00", "U-P00"]
    for m in ("fixed", "H", "HE"):
        for sc in ("fr1", "fr3"):
            for c in COND_ORDER:
                rr = sorted([x for x in rows if x["method"] == m and x["scene"] == sc and x["condition"] == c], key=lambda x: x["k"])
                assert [x["k"] for x in rr] == [1, 2], (m, sc, c)
                cell = {"run_ids": [x["run_id"] for x in rr]}
                for k in keys:
                    cell[k] = {"k1": rr[0][k], "k2": rr[1][k], "median": float(np.median([rr[0][k], rr[1][k]]))}
                for b in "UTRS":
                    cell["psnr_" + b] = float(np.median([x[b]["psnr"] for x in rr]))
                    cell["centre_rmse_cm_" + b] = float(np.median([x[b]["trajectory"]["centre_rmse_cm"] for x in rr]))
                    cell["rot_err_deg_" + b] = float(np.median([x[b]["trajectory"]["rot_err_mean_deg"] for x in rr]))
                    if b != "U" and m != "fixed":
                        cell["cs_dmae_mm_" + b] = float(np.median([x[b]["common_support"]["dmae_b_minus_U_mm"] for x in rr]))
                cell["P00_old_psnr"] = float(np.median([x["P00_old_psnr"] for x in rr]))
                cells["%s|%s|%s" % (m, sc, c)] = cell
    doc = {"note": NOTE, "split": SPLIT, "aggregation": "per model: mean over %s views of per-view differences; per cell: median over k1, k2" % SPLIT,
           "models": rows, "cells": cells}
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "s03_tables.json", doc)

    # figure data (s11 draws)
    f1 = [fig1(r) for r in inv if r["method"] in ("H", "HE")]
    write_json(OUT / "fig1_displacements.json", {"figure": "plan :190 figure 1: per-frame displacement d_i = C(X_i) - C(P_i) "
                                                 "(input minus mapped camera centre, cm) and the geometric median t_hat (A_T)",
                                                 "note": NOTE, "models": f1})
    f2 = [{"run_id": x["run_id"], "scene": x["scene"], "condition": x["condition"], "k": x["k"], "method": x["method"],
           "T-U": x["T-U"], "R-U": x["R-U"], "S-U": x["S-U"],
           "centre_rmse_cm": {b: x[b]["trajectory"]["centre_rmse_cm"] for b in "UTRS"},
           "rot_err_mean_deg": {b: x[b]["trajectory"]["rot_err_mean_deg"] for b in "UTRS"},
           "cs_dmae_mm": {b: x[b].get("common_support", {}).get("dmae_b_minus_U_mm") for b in "TRS"},
           "depth_cov": {b: x[b]["depth_cov"] for b in "UTRS"}} for x in rows if x["method"] in ("H", "HE")]
    write_json(OUT / "fig2_branch_diffs.json", {"figure": "plan :190 figure 2: T-U, R-U, S-U (dB) with unaligned trajectory "
                                                "error and depth change (common-support MAE b - U, mm)", "note": NOTE, "models": f2})

    # markdown
    L = ["# s09 experiment-1 tables (test, 只报告；判定以验证集为准)", "", "*%s.* Generated by `scripts/s09_s03_tables.py` (copy of `s03_tables.py`, split only) from `outputs/exp1/<scene>/<run_id>/sealed_v3/` "
         "(sources and sha256 in `s03_tables.json`). Differences in dB, mean over test views of per-view differences; cell = median "
         "over k1, k2 (= mean). fixed: T, R, S = U by construction (E6), only U rendered. Trajectory columns use the training cameras and do not depend on the split." % NOTE, "",
         "## Scene medians per condition (dB)", "",
         "| Method | Condition | fr1 T−U | fr1 R−U | fr1 S−U | fr1 R−T | fr1 R−P00 | fr3 T−U | fr3 R−U | fr3 S−U | fr3 R−T | fr3 R−P00 |",
         "|---|---|" + "---:|" * 10]
    for m in ("H", "HE", "fixed"):
        for c in COND_ORDER:
            v = []
            for sc in ("fr1", "fr3"):
                cell = cells["%s|%s|%s" % (m, sc, c)]
                v += [f(cell[k]["median"]) for k in ("T-U", "R-U", "S-U", "R-T", "R-P00")]
            L.append("| %s | %s | %s |" % (m, c, " | ".join(v)))
    L += ["", "## Scene medians: PSNR per branch, old P00, unaligned trajectory, depth", "",
          "| Method | Scene | Condition | U | T | R | S | P00 old | centre RMSE U / T / R / S (cm) | rot err U / T / R / S (°) | cs ΔMAE T / R / S (mm) |",
          "|---|---|---|---:|---:|---:|---:|---:|---|---|---|"]
    for m in ("H", "HE", "fixed"):
        for sc in ("fr1", "fr3"):
            for c in COND_ORDER:
                cell = cells["%s|%s|%s" % (m, sc, c)]
                cs = " / ".join("%.1f" % cell["cs_dmae_mm_" + b] for b in "TRS") if m != "fixed" else "—"
                L.append("| %s | %s | %s | %.2f | %.2f | %.2f | %.2f | %.2f | %s | %s | %s |" % (
                    m, sc, c, cell["psnr_U"], cell["psnr_T"], cell["psnr_R"], cell["psnr_S"], cell["P00_old_psnr"],
                    " / ".join("%.2f" % cell["centre_rmse_cm_" + b] for b in "UTRS"),
                    " / ".join("%.2f" % cell["rot_err_deg_" + b] for b in "UTRS"), cs))
    L += ["", "## Per model (dB; trajectory unaligned, training cameras)", "",
          "| run_id | U | T−U | R−U | S−U | R−T | R−P00 | U−P00 | centre RMSE in / U / R (cm) | RPE1 U (cm, °) | RPE10 U (cm, °) | depth MAE U (m) / cov U | R fallback |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---|"]
    for x in sorted(rows, key=lambda x: (x["method"], x["scene"], COND_ORDER.index(x["condition"]), x["k"])):
        tu = x["U"]["trajectory"]
        L.append("| %s | %.2f | %s | %s | %s | %s | %s | %s | %.2f / %.2f / %.2f | %.2f, %.3f | %.2f, %.3f | %.4f / %.3f | %s |" % (
            x["run_id"], x["U"]["psnr"], f(x["T-U"]), f(x["R-U"]), f(x["S-U"]), f(x["R-T"]), f(x["R-P00"]), f(x["U-P00"]),
            x["trajectory_input"]["centre_rmse_cm"], tu["centre_rmse_cm"], x["R"]["trajectory"]["centre_rmse_cm"],
            tu["rpe1"]["trans_rms_cm"], tu["rpe1"]["rot_rms_deg"], tu["rpe10"]["trans_rms_cm"], tu["rpe10"]["rot_rms_deg"],
            x["U"]["depth_mae_m"], x["U"]["depth_cov"], "yes" if x["R_fallback_T"] else "no"))
    (OUT / "s03_tables.md").write_text("\n".join(L) + "\n")
    print("tables: %d models, %d cells, fig1 %d models, fig2 %d models -> %s" % (len(rows), len(cells), len(f1), len(f2), OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
