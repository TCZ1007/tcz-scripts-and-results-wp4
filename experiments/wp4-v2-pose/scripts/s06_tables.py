#!/usr/bin/env python3
"""s06 tables (plan §3.5, §4.5) from the synced run files in remote-mirror/outputs.  Run locally after
scripts/sync_from_tool.sh.  Writes refine-logs/s06_tables.md and refine-logs/s06_tables.json.

Every number names its source file (paths relative to remote-mirror/outputs = tool /home/ryan/ws/vamr/wp4v2/outputs).
Recomputes the §3.5 confirmation verdict, the rule-4 claims and the cost label independently of robust3dgs.v2.confirm
(own code, frozen values: ATE_RotL5 diff <= -0.2 cm, ATE_TransL5 diff <= +0.2 cm, P11_ExpL5 diff >= -0.2 dB in each of the
4 (scene, seed) pairs; cost > 0.20 = high-cost control) and compares every value with verdict.json.  Pure Python."""
import csv, hashlib, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
M = os.path.join(HERE, "..", "remote-mirror", "outputs")
DST = os.path.join(HERE, "..", "refine-logs")
CONDS = {"fr1": {"clean": "fr1_clean", "rot": "fr1_pose_rot_7p34deg", "trans": "fr1_pose_trans_7p46cm",
                 "scale": "fr1_drift_scale_1p62pct", "yaw": "fr1_drift_yaw_0p165degpm", "exposure": "fr1_exposure_1p27ev"},
         "fr3": {"clean": "fr3_clean", "rot": "fr3_pose_rot_4p44deg", "trans": "fr3_pose_trans_12p6cm",
                 "scale": "fr3_drift_scale_1p15pct", "yaw": "fr3_drift_yaw_0p0981degpm", "exposure": "fr3_exposure_1p19ev"}}
ORDER = ["rot", "trans", "exposure", "clean", "scale", "yaw"]
CLAB = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "scale": "Scale L4", "yaw": "Yaw L4",
        "exposure": "Exposure L5"}
SEEDS = (1, 2)
TOL = 1e-9


def J(rel):
    with open(os.path.join(M, rel)) as fh:
        return json.load(fh)


def sha(rel):
    with open(os.path.join(M, rel), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def f(x, n=3):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%.*f" % (n, x))


def sg(x, n=3):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%+.*f" % (n, x))


problems = []
cand = J("candidate.json")["result"]["candidate"]
ver = J("verdict.json")
dep = J("checks/s06_common_depth.json")
idx = J("match_cache/index.json")
METH = ("fixed", "H", cand)
flog = {}
for line in open(os.path.join(M, "formal_log.tsv")):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 6 and p[1] == "s06" and p[0] >= "2026-12-15 09:05":
        flog.setdefault(p[5], []).append({"time": p[0], "id": p[2], "status": p[3], "dur": p[4]})

# ---------------------------------------------------------------- per-run values
tab, src = {}, {}
for sc, conds in CONDS.items():
    for k in SEEDS:
        for c, base in conds.items():
            for m in METH:
                run = "%s/runs/%s_k%d_%s" % (sc, base, k, m)
                s = J(run + "/eval_v2/val_summary.json")
                meta = J(run + "/run_meta.json")
                cost = J(run + "/cost.json")
                if not s.get("checks_pass"):
                    problems.append("%s: checks_pass false" % run)
                v = {"p01": s["P01"]["psnr"], "p11": s["P11"]["psnr"], "ate": s["trajectory"]["ate_cm"],
                     "rot_mean": s["trajectory"]["rot_err_mean_deg"], "cov": s["coverage_P00"],
                     "train_s": float(meta["train_wall_s"]), "n_gauss": cost.get("n_gaussians"),
                     "vram_mb": cost.get("peak_gpu_mem_reserved_mb"), "bundle": meta["code"]["bundle"],
                     "log": flog.get(os.path.basename(run), [])}
                tab[(sc, k, c, m)] = v
                src[(sc, k, c, m)] = run
n_runs = len(tab)
if n_runs != 72:
    problems.append("runs %d != 72" % n_runs)
bundles = sorted({v["bundle"] for v in tab.values()})


def cd(sc, k, c, pair):
    return dep["cells"]["%s_k%d_%s" % (sc, k, c)][pair]


# ---------------------------------------------------------------- independent verdict
mine = {"pairs": {}}
all_pass = True
for sc in CONDS:
    for k in SEEDS:
        g = lambda c, m, q: tab[(sc, k, c, m)][q]
        d_rot = g("rot", cand, "ate") - g("rot", "H", "ate")
        d_tr = g("trans", cand, "ate") - g("trans", "H", "ate")
        d_ex = g("exposure", cand, "p11") - g("exposure", "H", "p11")
        p = {"ate_rot_diff_cm": d_rot, "ate_rot_ok": d_rot <= -0.2, "ate_trans_diff_cm": d_tr, "ate_trans_ok": d_tr <= 0.2,
             "p11_exposure_diff_db": d_ex, "p11_exposure_ok": d_ex >= -0.2}
        p["pass"] = p["ate_rot_ok"] and p["ate_trans_ok"] and p["p11_exposure_ok"]
        claims = {}
        for c in ("trans", "scale", "yaw"):
            x = cd(sc, k, c, "%s_vs_fixed" % cand)
            mae_ok = None if x["mae_a"] is None or (isinstance(x["mae_a"], float) and math.isnan(x["mae_a"])) else x["mae_a"] <= x["mae_b"]
            ate_ok = g(c, cand, "ate") < g(c, "fixed", "ate")
            cov_ok = g(c, cand, "cov") >= g(c, "fixed", "cov")
            claims[c] = {"ate_lower_than_fixed": ate_ok, "cov_not_lower_than_fixed": cov_ok, "mae_not_worse_than_fixed": mae_ok,
                         "improves_trajectory_and_map": bool(ate_ok and cov_ok and mae_ok)}
        p["claims_rule4"] = claims
        mine["pairs"]["%s_k%d" % (sc, k)] = p
        all_pass &= p["pass"]
mine["confirmed"] = all_pass
mine["failing_pairs"] = [k for k, v in mine["pairs"].items() if not v["pass"]]
mine["cost"] = {}
for sc in CONDS:
    first = float(idx["conditions"][CONDS[sc]["rot"] + "_k1"]["first_build_time_s"])
    cs = [tab[(sc, k, c, cand)]["train_s"] for k in SEEDS for c in CONDS[sc]]
    hs = [tab[(sc, k, c, "H")]["train_s"] for k in SEEDS for c in CONDS[sc]]
    r = (first + sum(cs) / len(cs)) / (sum(hs) / len(hs)) - 1.0
    mine["cost"][sc] = {"cache_first_build_s": first, "mean_cand_train_s": sum(cs) / len(cs), "mean_H_train_s": sum(hs) / len(hs),
                        "relative_extra": r, "high": r > 0.20}
mine["high_cost_control"] = any(v["high"] for v in mine["cost"].values())

# compare with verdict.json
R = ver["result"]
agree = R["confirmed"] == mine["confirmed"] and sorted(R["failing_pairs"]) == sorted(mine["failing_pairs"]) and \
    R["high_cost_control"] == mine["high_cost_control"] and ver["candidate"] == cand
for key, p in mine["pairs"].items():
    q = R["pairs"][key]
    for f_ in ("ate_rot_diff_cm", "ate_trans_diff_cm", "p11_exposure_diff_db"):
        if abs(q[f_] - p[f_]) > TOL:
            agree = False
            problems.append("verdict %s %s: %r vs %r" % (key, f_, q[f_], p[f_]))
    for f_ in ("ate_rot_ok", "ate_trans_ok", "p11_exposure_ok", "pass"):
        if q[f_] != p[f_]:
            agree = False
            problems.append("verdict %s %s differs" % (key, f_))
    for c, cl in p["claims_rule4"].items():
        for f_ in ("ate_lower_than_fixed", "cov_not_lower_than_fixed", "mae_not_worse_than_fixed", "improves_trajectory_and_map"):
            if q["claims_rule4"][c][f_] != cl[f_]:
                agree = False
                problems.append("claims %s %s %s differs" % (key, c, f_))
for sc, v in mine["cost"].items():
    for f_ in ("cache_first_build_s", "mean_cand_train_s", "mean_H_train_s", "relative_extra"):
        if abs(R["cost"][sc][f_] - v[f_]) > TOL:
            agree = False
            problems.append("cost %s %s differs" % (sc, f_))
if not agree:
    problems.append("independent verdict recompute disagrees with verdict.json")

# ---------------------------------------------------------------- markdown
L = []
w = L.append
w("# s06 tables — cross-scene confirmation of candidate %s (val)" % cand)
w("")
w("Generated by `scripts/s06_tables.py` from `remote-mirror/outputs/` (= tool `/home/ryan/ws/vamr/wp4v2/outputs/`). "
  "Run folder of a cell: `<scene>/runs/<condition>_k<k>_<method>/`; columns: P01, P11 = `eval_v2/val_summary.json` "
  "`P01.psnr`, `P11.psnr` (dB, run mean over val views); ATE = `trajectory.ate_cm` (SE(3)-aligned centre RMSE of the used "
  "training cameras, cm); rot = `trajectory.rot_err_mean_deg` (°); cov = `coverage_P00` (own-region depth coverage under the "
  "P00 cameras); depth MAE = common-region MAE (m) against the paired run, `checks/s06_common_depth.json` "
  "(`robust3dgs.v2.geometry.common_support_depth` on `eval_v2/val_depth_P00.npz`); train = `run_meta.json` `train_wall_s`. "
  "One value per (scene, seed); no interval (plan §3.4 item 3, :197).")
w("")
w("Candidate `%s` from `candidate.json` (sha256 `%s`). Verdict: `verdict.json` (sha256 `%s`), written by "
  "`robust3dgs.v2.confirm` (queue gate); independent recompute here: **%s**. Runs: %d, code bundle recorded in run_meta: %s."
  % (cand, sha("candidate.json")[:16] + "…", sha("verdict.json")[:16] + "…", "agrees" if agree else "DISAGREES", n_runs,
     ", ".join(bundles)))
w("")
w("## 1. Verdict (plan §3.5, rule 3/4, :197-198)")
w("")
w("| (scene, seed) | ΔATE Rotation L5 (%s − H, cm; ≤ −0.2) | ΔATE Translation L5 (cm; ≤ +0.2) | ΔP11 Exposure L5 (dB; ≥ −0.2) | pair |" % cand)
w("|---|---:|---:|---:|---|")
for key, p in mine["pairs"].items():
    w("| %s | %s %s | %s %s | %s %s | **%s** |" % (key.replace("_k", " k"), sg(p["ate_rot_diff_cm"]), "ok" if p["ate_rot_ok"] else "FAIL",
      sg(p["ate_trans_diff_cm"]), "ok" if p["ate_trans_ok"] else "FAIL", sg(p["p11_exposure_diff_db"]),
      "ok" if p["p11_exposure_ok"] else "FAIL", "pass" if p["pass"] else "fail"))
w("")
w("**Confirmed: %s**%s." % ("yes" if mine["confirmed"] else "no",
  "" if mine["confirmed"] else " (failing pairs: %s)" % ", ".join(mine["failing_pairs"])))
w("")
w("Cost (D27): per scene (first build of that scene's shared cache + mean %s train wall over its 12 runs) / mean H train wall − 1; > 0.20 → high-cost control." % cand)
w("")
w("| scene | first cache build (s) | mean %s train (s) | mean H train (s) | relative extra | high |" % cand)
w("|---|---:|---:|---:|---:|---|")
for sc, v in mine["cost"].items():
    w("| %s | %s | %s | %s | %s | %s |" % (sc, f(v["cache_first_build_s"], 2), f(v["mean_cand_train_s"], 1), f(v["mean_H_train_s"], 1),
      sg(v["relative_extra"], 3), "yes" if v["high"] else "no"))
w("")
w("High-cost control: **%s**. Source of the first build time: `match_cache/index.json` `conditions.<rot L5 k1>.first_build_time_s`." % ("yes" if mine["high_cost_control"] else "no"))
w("")
w("Rule 4 claims vs fixed (inputs with translation error; D28): \"improves the input trajectory and the map\" needs ATE(%s) < ATE(fixed), common-region depth MAE ≤ fixed's and coverage ≥ fixed's." % cand)
w("")
w("| (scene, seed) | condition | ATE %s / fixed (cm) | MAE %s / fixed (m, common) | cov %s / fixed | claim |" % (cand, cand, cand))
w("|---|---|---:|---:|---:|---|")
for key, p in mine["pairs"].items():
    sc, k = key.split("_k")[0], int(key.split("_k")[1])
    for c, cl in p["claims_rule4"].items():
        x = cd(sc, k, c, "%s_vs_fixed" % cand)
        w("| %s | %s | %s / %s | %s / %s | %s / %s | %s |" % (key.replace("_k", " k"), CLAB[c], f(tab[(sc, k, c, cand)]["ate"]),
          f(tab[(sc, k, c, "fixed")]["ate"]), f(x["mae_a"], 4), f(x["mae_b"], 4), f(tab[(sc, k, c, cand)]["cov"], 4),
          f(tab[(sc, k, c, "fixed")]["cov"], 4), "yes" if cl["improves_trajectory_and_map"] else "no"))
w("")
w("## 2. Per cell: fixed / H / %s" % cand)
for sc in CONDS:
    for k in SEEDS:
        w("")
        w("### %s k%d" % (sc, k))
        w("")
        w("| condition | method | P01 | P11 | ATE (cm) | rot mean (°) | cov | depth MAE vs fixed (m, common: this / fixed) | train (s) | Gaussians |")
        w("|---|---|---:|---:|---:|---:|---:|---|---:|---:|")
        for c in ORDER:
            for m in METH:
                v = tab[(sc, k, c, m)]
                if m == "fixed":
                    dm = "—"
                else:
                    x = cd(sc, k, c, "%s_vs_fixed" % m)
                    dm = "%s / %s" % (f(x["mae_a"], 4), f(x["mae_b"], 4))
                w("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (CLAB[c], m, f(v["p01"]), f(v["p11"]), f(v["ate"]),
                  f(v["rot_mean"]), f(v["cov"], 4), dm, f(v["train_s"], 1), v["n_gauss"]))
w("")
w("## 3. Paired differences %s − H and %s − fixed" % (cand, cand))
w("")
w("ΔP11, ΔP01 (dB), ΔATE (cm), Δrot (°), Δcov; depth: common-region MAE difference (m) on the pair's own common support.")
w("")
w("| (scene, seed) | condition | %s−H ΔP11 | ΔP01 | ΔATE | Δrot | ΔMAE | %s−fixed ΔP11 | ΔP01 | ΔATE | Δrot | ΔMAE |" % (cand, cand))
w("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for sc in CONDS:
    for k in SEEDS:
        for c in ORDER:
            a, h, fx = tab[(sc, k, c, cand)], tab[(sc, k, c, "H")], tab[(sc, k, c, "fixed")]
            xh, xf = cd(sc, k, c, "%s_vs_H" % cand), cd(sc, k, c, "%s_vs_fixed" % cand)
            w("| %s k%d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (sc, k, CLAB[c], sg(a["p11"] - h["p11"]),
              sg(a["p01"] - h["p01"]), sg(a["ate"] - h["ate"]), sg(a["rot_mean"] - h["rot_mean"]), sg(xh["mae_a"] - xh["mae_b"], 4),
              sg(a["p11"] - fx["p11"]), sg(a["p01"] - fx["p01"]), sg(a["ate"] - fx["ate"]), sg(a["rot_mean"] - fx["rot_mean"]),
              sg(xf["mae_a"] - xf["mae_b"], 4)))
w("")
w("Means over the 4 (scene, seed) pairs (equal weight; values, not findings):")
w("")
w("| condition | %s−H ΔP11 | ΔATE | Δrot |" % cand)
w("|---|---:|---:|---:|")
for c in ORDER:
    ds = [(tab[(sc, k, c, cand)]["p11"] - tab[(sc, k, c, "H")]["p11"], tab[(sc, k, c, cand)]["ate"] - tab[(sc, k, c, "H")]["ate"],
           tab[(sc, k, c, cand)]["rot_mean"] - tab[(sc, k, c, "H")]["rot_mean"]) for sc in CONDS for k in SEEDS]
    w("| %s | %s | %s | %s |" % (CLAB[c], sg(sum(d[0] for d in ds) / 4), sg(sum(d[1] for d in ds) / 4), sg(sum(d[2] for d in ds) / 4)))
w("")
# reproduction report
w("## 4. Reproduction report (report only; plan §3.5, DECISIONS B2)")
w("")
try:
    rp = J("checks/s06_repro.json")
    w("New v2 `fixed` / `H` k1 vs the v2 re-scores of WP2 `fixed` k1 / round-1 H k1 (s05, `e1/<scene>/…/eval_v2`), `robust3dgs.v2.checks r0`; "
      "tolerances |ΔP11| ≤ 0.20 dB (fr1) / 0.35 dB (fr3), |ΔATE| ≤ 0.2 cm, |Δcov| ≤ 1 pp. Source `checks/s06_repro.json`: %d comparisons, %d within tolerance."
      % (rp["n"], rp["n_pass"]))
    w("")
    w("| scene | condition | method | ΔP11 (dB) | ΔATE (cm) | Δcov (pp) | within |")
    w("|---|---|---|---:|---:|---:|---|")
    for r in sorted(rp["rows"], key=lambda r: (r["scene"], ORDER.index([c for c, b in CONDS[r["scene"]].items() if b == r["cond"]][0]), r["method"])):
        c = [c for c, b in CONDS[r["scene"]].items() if b == r["cond"]][0]
        w("| %s | %s | %s | %s | %s | %s | %s |" % (r["scene"], CLAB[c], r["method"], sg(r["diff"]["P11_db"]), sg(r["diff"]["ATE_cm"]),
          sg(r["diff"]["coverage_pp"], 2), "yes" if r["pass"] else "**no**"))
except FileNotFoundError:
    problems.append("checks/s06_repro.json missing")
w("")
w("## 5. Run log")
w("")
w("| run | formal_log rows (time, id, status, duration) |")
w("|---|---|")
for (sc, k, c, m), v in sorted(tab.items(), key=lambda kv: (kv[1]["log"][0]["id"] if kv[1]["log"] else "")):
    w("| `%s` | %s |" % (os.path.basename(src[(sc, k, c, m)]), "; ".join("%s %s %s %s" % (x["time"], x["id"], x["status"], x["dur"]) for x in v["log"])))
w("")
w("Problems: %s" % ("none" if not problems else "; ".join(problems)))
open(os.path.join(DST, "s06_tables.md"), "w").write("\n".join(L) + "\n")
json.dump({"candidate": cand, "verdict_recompute": mine, "agree_with_verdict_json": agree, "problems": problems,
           "cells": {"%s_k%d_%s_%s" % key: dict(v, run=src[key]) for key, v in tab.items()}},
          open(os.path.join(DST, "s06_tables.json"), "w"), indent=1, default=str)
print("runs %d, verdict agree %s, confirmed %s, failing %s, high-cost %s, problems %d" % (
    n_runs, agree, mine["confirmed"], mine["failing_pairs"], mine["high_cost_control"], len(problems)))
for p in problems:
    print("PROBLEM", p)
sys.exit(1 if problems else 0)
