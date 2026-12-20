"""s09 copy of s07b_tables.py; only the split changes: SPLIT = "test" reads the s09 O12 scores
outputs/test/s07b/<scene>/<run>/eval/test_* and the s06 test files <run>/sealed_v3/test_*, and writes
outputs/test/s07b/s07b_tables.{json,md} and s07b_spot.json. Computation unchanged.

s07b tables (CPU): 补充分析（O12），只报告，val — NF + post-hoc map transform (T / R, experiment-1 estimators, no GT)
vs Robust on the 72 s06 core models.

    python s07b_tables.py tables -> outputs/s07b/s07b_tables.{json,md}
    python s07b_tables.py spot   -> outputs/s07b/s07b_spot.json (3 table numbers recomputed from the raw score files)

Values: branch T / R from outputs/s07b/<scene>/<run>/eval/val_{summary,metrics}.json and val_depth_<b>.npz; branch U
from the s06 files <run>/eval_v3/val_{summary,metrics}.json, val_depth_U.npz (read only); trajectory (unaligned centre
RMSE, mean rotation error of A_b.P vs G_train) from the s07b summary (b = U, T, R); A from the s07b estimator files.
Comparisons (minuend - subtrahend, per scene / condition / seed k3-k5):
  NF.T - Robust, NF.R - Robust (main); NF.R - NF (= R - U), NF.T - NF (= T - U), Robust.R - Robust, NF.R - Frozen.
Decision rule (DECISIONS S3, EXPERIMENT_PLAN §5.3) per metric: 成立 = all 6 pairs one strict sign and each scene median
|.| >= 0.3 (dB PSNR, cm centre RMSE); 方向一致但在噪声内 = one sign, a median below; 不稳定 = mixed signs; missing /
non-finite = incomplete.  SSIM, LPIPS, rotation error, depth: medians and sign pattern only.  Common-support depth MAE of
a comparison: per view on the intersection of the two own supports (score_v3.common_support), mean over views.
Every input file is listed with its sha256 in the JSON ("sources")."""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_math as M
from robust3dgs.v3 import score_v3 as SV

from s07b_common import EXPORT, OUT, PKG, models as _models, read_json, sha, write_json

SPLIT, SUB = "test", "sealed_v3"
S7B = OUT / "test" / "s07b"          # test scores + test tables (val: OUT / "s07b")


def models():
    """the s07b model list with score_dir pointing at the s09 test scores (est_dir unchanged: s07b A files, read only)."""
    out = []
    for m in _models():
        m = dict(m)
        m["score_dir"] = str(S7B / m["scene"] / m["run_id"] / "eval")
        out.append(m)
    return out

SCENES = ("fr1", "fr3")
CONDS = [("clean", "Clean"), ("rot", "Rotation L5"), ("trans", "Translation L5"), ("mixed", "Mixed")]
KS = (3, 4, 5)
COMPS = [("NF∘T − Robust", ("nf", "T"), ("robust", "U"), True),
         ("NF∘R − Robust", ("nf", "R"), ("robust", "U"), True),
         ("NF∘R − NF", ("nf", "R"), ("nf", "U"), False),
         ("NF∘T − NF", ("nf", "T"), ("nf", "U"), False),
         ("Robust∘R − Robust", ("robust", "R"), ("robust", "U"), False),
         ("NF∘R − Frozen", ("nf", "R"), ("frozen", "U"), False)]
THR = {"psnr": 0.3, "centre_rmse_cm": 0.3}
TITLE = "s07b tables — 补充分析（O12），只报告，test（判定以验证集为准）：NF + 事后整体变换 T/R 对比 Robust"
SOURCES = {}


def src(p) -> Path:
    p = Path(p)
    if str(p) not in SOURCES:
        SOURCES[str(p)] = sha(p)
    return p


def rj(p):
    return json.loads(src(p).read_text())


def fin(x):
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x)


def sgn(x):
    return 0 if x == 0 else (1 if x > 0 else -1)


def verdict(per_scene: dict, thr: float, better_sign: int) -> dict:
    """S3 (copied from s06_post.verdict, unchanged): {scene: [3 pairs]}; better_sign +1 if higher is better."""
    out = {"pairs": per_scene, "medians": {}, "per_scene": {}}
    vals = [x for s in SCENES for x in per_scene.get(s, [])]
    if any(len(per_scene.get(s, [])) != 3 for s in SCENES) or not all(fin(x) for x in vals):
        out["verdict"] = "incomplete"
        return out
    for s in SCENES:
        p = per_scene[s]
        med = float(np.median(p))
        out["medians"][s] = med
        sg = {sgn(x) for x in p}
        if sg == {1} or sg == {-1}:
            out["per_scene"][s] = {"verdict": "成立" if abs(med) >= thr else "方向一致但在噪声内", "sign": sg.pop()}
        else:
            out["per_scene"][s] = {"verdict": "不稳定", "sign": None}
    signs = {sgn(x) for x in vals}
    if signs == {1} or signs == {-1}:
        sign = signs.pop()
        out["sign"] = sign
        out["verdict"] = "成立" if all(abs(out["medians"][s]) >= thr for s in SCENES) else "方向一致但在噪声内"
    else:
        out["sign"] = None
        out["verdict"] = "不稳定"
        sc = [out["per_scene"][s]["sign"] for s in SCENES]
        if None not in sc and sc[0] != sc[1]:
            out["note"] = "scenes conflict: reported per scene"
    if out.get("sign") is not None:
        out["direction"] = "minuend better" if out["sign"] == better_sign else "minuend worse"
    return out


def pattern(per_scene: dict) -> dict:
    vals = [x for s in SCENES for x in per_scene.get(s, [])]
    if not vals or not all(fin(x) for x in vals):
        return {"medians": None, "pattern": "incomplete"}
    sg = {sgn(x) for x in vals}
    return {"medians": {s: float(np.median(per_scene[s])) for s in SCENES},
            "pattern": "all +" if sg == {1} else ("all -" if sg == {-1} else "mixed")}


def model_values(m: dict) -> dict:
    rd = Path(m["run_dir"])
    sd = Path(m["score_dir"])
    s7 = rj(sd / ("%s_summary.json" % SPLIT))
    s6 = rj(rd / SUB / ("%s_summary.json" % SPLIT))
    est = rj(Path(m["est_dir"]) / "estimate_record.json")
    v = {"run_id": m["run_id"], "scene": m["scene"], "cond": m["cond"], "k": m["k"], "method": m["method"],
         "checks_pass": s7["checks_pass"], "R_fallback_T": s7["R_fallback_T"],
         "t_hat_cm": est["branches"]["T"]["A_trans_cm"], "t_hat_norm_cm": est["branches"]["T"]["A_trans_norm_cm"],
         "R_angle_deg": est["branches"]["R"]["A_rot_angle_deg"], "R_trans_cm": est["branches"]["R"]["A_trans_cm"],
         "R_trans_norm_cm": est["branches"]["R"]["A_trans_norm_cm"], "branches": {}}
    for b in ("U", "T", "R"):
        if b == "U":
            x = s6["U"]
            d = {"psnr": x["psnr"], "ssim": x["ssim"], "lpips": x["lpips"], "depth_mae_own_m": x["depth_mae_mean_own"],
                 "coverage": x["coverage_mean"], "depth_npz": str(rd / SUB / ("%s_depth_U.npz" % SPLIT)),
                 "metrics_json": str(rd / SUB / ("%s_metrics.json" % SPLIT))}
        else:
            x = s7[b]
            d = {"psnr": x["psnr"], "ssim": x["ssim"], "lpips": x["lpips"], "depth_mae_own_m": x["depth_mae_mean_own"],
                 "coverage": x["coverage_mean"], "dpsnr_vs_U": x["dpsnr_vs_U_s06"],
                 "common_support_dmae_vs_U_m": x["common_support_vs_U_s06"]["mae_b_minus_a_m"],
                 "depth_npz": str(sd / ("%s_depth_%s.npz" % (SPLIT, b))), "metrics_json": str(sd / ("%s_metrics.json" % SPLIT))}
        t = s7["trajectory"][b]
        d.update({"centre_rmse_cm": t["centre_rmse_cm"], "rot_err_mean_deg": t["rot_err_mean_deg"],
                  "centre_rmse_cm_frames_1_on": t["centre_rmse_cm_frames_1_on"]})
        v["branches"][b] = d
    # consistency: s07b trajectory U = s06 trajectory of the delivered cameras
    v["traj_U_equals_s06"] = abs(s7["trajectory"]["U"]["centre_rmse_cm"] - s6["trajectory"]["centre_rmse_cm"]) <= 1e-9
    return v


def common_dmae(va: dict, vb: dict) -> float:
    za = np.load(str(src(va["depth_npz"])), allow_pickle=False)
    zb = np.load(str(src(vb["depth_npz"])), allow_pickle=False)
    views = [str(x) for x in za["views"]]
    assert views == [str(x) for x in zb["views"]]
    cs = SV.common_support(zb["support"], zb["abs_err_m"], za["support"], za["abs_err_m"], views)   # a = subtrahend
    return cs["mae_b_minus_a_m"]                                                                      # minuend - subtrahend


def step_tables() -> int:
    ms = {(m["scene"], m["cond"], m["k"], m["method"]): m for m in models()}
    vals = {key: model_values(m) for key, m in ms.items()}
    comps = []
    for name, (ma, ba), (mb, bb), main in COMPS:
        for ck, cname in CONDS:
            per = {k: {s: [] for s in SCENES} for k in ("psnr", "centre_rmse_cm", "ssim", "lpips", "rot_err_mean_deg",
                                                         "common_depth_mae_mm", "coverage_pp")}
            for s in SCENES:
                for k in KS:
                    A = vals[(s, ck, k, ma)]["branches"][ba]
                    B = vals[(s, ck, k, mb)]["branches"][bb]
                    for key in ("psnr", "centre_rmse_cm", "ssim", "lpips", "rot_err_mean_deg"):
                        per[key][s].append(A[key] - B[key])
                    per["common_depth_mae_mm"][s].append(common_dmae(A, B) * 1000.0)
                    per["coverage_pp"][s].append((A["coverage"] - B["coverage"]) * 100.0)
            comps.append({"comparison": name, "main": main, "cond": cname, "minuend": [ma, ba], "subtrahend": [mb, bb],
                          "psnr": verdict(per["psnr"], THR["psnr"], +1),
                          "centre_rmse_cm": verdict(per["centre_rmse_cm"], THR["centre_rmse_cm"], -1),
                          "other": {k: dict(pattern(per[k]), pairs=per[k]) for k in
                                    ("ssim", "lpips", "rot_err_mean_deg", "common_depth_mae_mm", "coverage_pp")}})
    # frozen sanity: T, R of frozen = U by construction (A = I); report the per-run max |PSNR(b) - PSNR(U)|
    fz = [vals[k] for k in vals if k[3] == "frozen"]
    frozen_check = {"max_abs_dpsnr_T": max(abs(v["branches"]["T"]["dpsnr_vs_U"]) for v in fz),
                    "max_abs_dpsnr_R": max(abs(v["branches"]["R"]["dpsnr_vs_U"]) for v in fz),
                    "max_t_hat_norm_cm": max(v["t_hat_norm_cm"] for v in fz), "max_R_angle_deg": max(v["R_angle_deg"] for v in fz)}
    doc = {"title": TITLE, "split": SPLIT, "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "code": "wp4v3/scripts/s09_s07b_tables.py",
           "rule": "DECISIONS S3 / EXPERIMENT_PLAN §5.3; thresholds 0.3 dB (PSNR), 0.3 cm (unaligned centre RMSE)",
           "note": "added analysis O12 (user-approved 2026-12-17): report-only; no frozen verdict, gate, G2, O3/O10 or s06 "
                   "table changes; test, report only (s09, S4); neutral exposure; T/R estimated from the training cameras vs the noisy input "
                   "X (no GT; Robust also against X, not Y)",
           "comparisons": comps, "frozen_identity_check": frozen_check,
           "traj_U_equals_s06_all": all(v["traj_U_equals_s06"] for v in vals.values()),
           "all_checks_pass": all(v["checks_pass"] for v in vals.values()),
           "models": sorted(vals.values(), key=lambda v: (v["scene"], v["cond"], v["k"], v["method"]))}
    doc["sources"] = dict(sorted(SOURCES.items()))
    doc["n_sources"] = len(SOURCES)
    write_json(S7B / "s07b_tables.json", doc)
    (S7B / "s07b_tables.md").write_text(render_md(doc))
    print("tables: %d comparisons x conditions, %d models, %d sources" % (len(comps), len(vals), len(SOURCES)))
    return 0


def f(x, n=3):
    return "—" if x is None else ("%+.*f" % (n, x))


def vtxt(v):
    if v["verdict"] == "不稳定" and v.get("per_scene"):
        return "不稳定 — fr1 %s, fr3 %s" % (v["per_scene"]["fr1"]["verdict"], v["per_scene"]["fr3"]["verdict"])
    return "%s%s" % (v["verdict"], " (%s)" % v["direction"] if v.get("direction") else "")


def render_md(doc) -> str:
    L = ["# " + doc["title"], "",
         "Generated %s by `scripts/s09_s07b_tables.py tables` (copy of `s07b_tables.py`, split only) from `outputs/s07b/<scene>/<run>/est/` (A, read only), "
         "`outputs/test/s07b/<scene>/<run>/eval/` (T, R, test) and the s06 files `outputs/<scene>/runs/<run>/sealed_v3/` (U, test); %d source files with sha256 in `s07b_tables.json` "
         "(`sources`). %s. Rule: %s; 成立 = all 6 pairs one sign and each scene median ≥ threshold; 方向一致但在噪声内 = "
         "one sign, a median below; 不稳定 = mixed signs. Differences are minuend − subtrahend (PSNR: + = minuend better; "
         "centre RMSE: − = minuend better). X∘b = model X rendered with branch b (query A_b⁻¹G); a name without ∘ = U "
         "(in place, the s06 score)." % (doc["generated"], doc["n_sources"], doc["note"], doc["rule"]), "",
         "## 1. Verdicts (PSNR dB, unaligned centre RMSE cm)", "",
         "| Comparison | Condition | PSNR pairs fr1 (k3,k4,k5) | fr3 | median fr1 / fr3 (dB) | PSNR verdict | centre RMSE pairs fr1 | fr3 | median fr1 / fr3 (cm) | centre verdict |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for c in doc["comparisons"]:
        p, r = c["psnr"], c["centre_rmse_cm"]
        nm = "**%s**" % c["comparison"] if c["main"] else c["comparison"]
        L.append("| %s | %s | %s | %s | %s / %s | %s | %s | %s | %s / %s | %s |" % (
            nm, c["cond"], ", ".join(f(x) for x in p["pairs"]["fr1"]), ", ".join(f(x) for x in p["pairs"]["fr3"]),
            f(p["medians"].get("fr1")), f(p["medians"].get("fr3")), vtxt(p),
            ", ".join(f(x) for x in r["pairs"]["fr1"]), ", ".join(f(x) for x in r["pairs"]["fr3"]),
            f(r["medians"].get("fr1")), f(r["medians"].get("fr3")), vtxt(r)))
    L += ["", "## 2. Other metrics (medians fr1 / fr3 of the paired differences; sign pattern over the 6 pairs; no frozen magnitude)", "",
          "| Comparison | Condition | SSIM | LPIPS | common depth MAE (mm) | coverage (pp) | rot err (°) |", "|---|---|---|---|---|---|---|"]
    for c in doc["comparisons"]:
        o = c["other"]
        cell = lambda k, n: ("%s / %s (%s)" % (f(o[k]["medians"]["fr1"], n), f(o[k]["medians"]["fr3"], n), o[k]["pattern"])
                             if o[k]["medians"] else "incomplete")
        L.append("| %s | %s | %s | %s | %s | %s | %s |" % (c["comparison"], c["cond"], cell("ssim", 4), cell("lpips", 4),
                                                       cell("common_depth_mae_mm", 2), cell("coverage_pp", 3),
                                                       cell("rot_err_mean_deg", 3)))
    fc = doc["frozen_identity_check"]
    L += ["", "## 3. Sanity", "",
          "- Frozen (P = X bitwise, A_T = I bitwise, A_R within 1e-9 of I): max |PSNR(T) − PSNR(U)| = %.3g dB, "
          "max |PSNR(R) − PSNR(U)| = %.3g dB over 24 runs; max ‖t̂‖ = %.3g cm, max R angle = %.3g°." % (
              fc["max_abs_dpsnr_T"], fc["max_abs_dpsnr_R"], fc["max_t_hat_norm_cm"], fc["max_R_angle_deg"]),
          "- s07b trajectory U = s06 trajectory (centre RMSE within 1e-9 cm) in all 72 runs: %s; all 72 scorer check sets "
          "pass: %s." % (doc["traj_U_equals_s06_all"], doc["all_checks_pass"]), "",
          "## 4. Per model (test; U = s06 test; t̂ = T translation; R = rigid branch)", "",
          "| Run | t̂ (cm, x/y/z) | ‖t̂‖ cm | R angle ° / ‖t‖ cm | PSNR U / T / R | SSIM U / T / R | centre RMSE cm U / T / R | rot err ° U / T / R | ΔMAE common T−U / R−U (mm) | cov U / T / R |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for v in doc["models"]:
        B = v["branches"]
        L.append("| %s | %s | %.3f | %.3f / %.3f | %.3f / %.3f / %.3f | %.4f / %.4f / %.4f | %.3f / %.3f / %.3f | %.3f / %.3f / %.3f | %s / %s | %.4f / %.4f / %.4f |" % (
            v["run_id"], "/".join("%.2f" % x for x in v["t_hat_cm"]), v["t_hat_norm_cm"], v["R_angle_deg"],
            v["R_trans_norm_cm"], B["U"]["psnr"], B["T"]["psnr"], B["R"]["psnr"], B["U"]["ssim"], B["T"]["ssim"],
            B["R"]["ssim"], B["U"]["centre_rmse_cm"], B["T"]["centre_rmse_cm"], B["R"]["centre_rmse_cm"],
            B["U"]["rot_err_mean_deg"], B["T"]["rot_err_mean_deg"], B["R"]["rot_err_mean_deg"],
            f(B["T"]["common_support_dmae_vs_U_m"] * 1000.0, 2), f(B["R"]["common_support_dmae_vs_U_m"] * 1000.0, 2),
            B["U"]["coverage"], B["T"]["coverage"], B["R"]["coverage"]))
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------ spot check
def step_spot() -> int:
    """3 table numbers recomputed from the raw files with independent code paths (per-view metrics, cameras + A + G)."""
    t = read_json(S7B / "s07b_tables.json")
    ms = {(m["scene"], m["cond"], m["k"], m["method"]): m for m in models()}
    get = lambda name, cond: next(c for c in t["comparisons"] if c["comparison"] == name and c["cond"] == cond)
    res = []

    def view_mean(path, branch):
        d = json.loads(Path(path).read_text())
        return float(np.mean([d["branches"][branch][n]["psnr"] for n in d["views"]]))

    # (1) fr1 Translation L5 k3: NF.R - Robust PSNR
    nf, rb = ms[("fr1", "trans", 3, "nf")], ms[("fr1", "trans", 3, "robust")]
    x = view_mean(Path(nf["score_dir"]) / ("%s_metrics.json" % SPLIT), "R") - view_mean(Path(rb["run_dir"]) / SUB / ("%s_metrics.json" % SPLIT), "U")
    tv = get("NF∘R − Robust", "Translation L5")["psnr"]["pairs"]["fr1"][0]
    res.append({"what": "fr1 Translation L5 k3 NF∘R − Robust PSNR (dB)", "table": tv, "recomputed": x, "abs_diff": abs(tv - x)})
    # (2) fr3 Mixed k5: NF.T - Robust PSNR
    nf, rb = ms[("fr3", "mixed", 5, "nf")], ms[("fr3", "mixed", 5, "robust")]
    x = view_mean(Path(nf["score_dir"]) / ("%s_metrics.json" % SPLIT), "T") - view_mean(Path(rb["run_dir"]) / SUB / ("%s_metrics.json" % SPLIT), "U")
    tv = get("NF∘T − Robust", "Mixed")["psnr"]["pairs"]["fr3"][2]
    res.append({"what": "fr3 Mixed k5 NF∘T − Robust PSNR (dB)", "table": tv, "recomputed": x, "abs_diff": abs(tv - x)})
    # (3) fr1 Rotation L5 k4: NF.R - Robust centre RMSE (cm), from cameras, A_R.npy and the score package G_train
    nf, rb = ms[("fr1", "rot", 4, "nf")], ms[("fr1", "rot", 4, "robust")]
    zG = np.load(str(PKG / "fr1" / nf["n_cell"] / "score" / "heldout.npz"), allow_pickle=False)
    G = np.asarray(zG["G_train"], np.float64)

    def rmse(run_dir, A):
        P = np.asarray(np.load(str(Path(run_dir) / "delivery" / "cameras_final.npz"), allow_pickle=False)["c2w_metric_cv"], np.float64)
        C = np.einsum("ij,njk->nik", A, P)[:, :3, 3]
        return float(np.sqrt(np.mean(np.sum((C - G[:, :3, 3]) ** 2, axis=1)))) * 100.0

    x = rmse(nf["run_dir"], np.load(Path(nf["est_dir"]) / "A_R.npy")) - rmse(rb["run_dir"], np.eye(4))
    tv = get("NF∘R − Robust", "Rotation L5")["centre_rmse_cm"]["pairs"]["fr1"][1]
    res.append({"what": "fr1 Rotation L5 k4 NF∘R − Robust centre RMSE (cm)", "table": tv, "recomputed": x, "abs_diff": abs(tv - x)})
    tol = 1e-9
    doc = {"spot": res, "tolerance": tol, "pass": all(r["abs_diff"] <= tol for r in res),
           "tables_json_sha256": sha(S7B / "s07b_tables.json")}
    write_json(S7B / "s07b_spot.json", doc)
    for r in res:
        print("spot %-52s table %+.9f recomputed %+.9f |d| %.2e" % (r["what"], r["table"], r["recomputed"], r["abs_diff"]))
    print("spot: %s" % ("PASS" if doc["pass"] else "FAIL"))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit({"tables": step_tables, "spot": step_spot}[sys.argv[1]]())
