#!/usr/bin/env python3
"""s05 tables (plan §3.1, §3.2, §3.3, §3.4, §4.3) from the synced run files in remote-mirror/outputs.
Run locally after scripts/sync_from_tool.sh.  Writes refine-logs/s05_tables.md and refine-logs/s05_tables.json.

Every number names its source file (paths relative to remote-mirror/outputs = tool /home/ryan/ws/vamr/wp4v2/outputs).
Also recomputes the §3.4 selection rule independently of robust3dgs.v2.selection (own code, same frozen values from
plan §3.4 / DECISIONS R4) and compares the decision and every intermediate value with candidate.json.
Pure Python (no numpy)."""
import csv, hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
M = os.path.join(HERE, "..", "remote-mirror", "outputs")
DST = os.path.join(HERE, "..", "refine-logs")

CORE = ["clean", "rot", "trans", "scale", "yaw"]
FR1 = {"clean": "fr1_clean", "rot": "fr1_pose_rot_7p34deg_k0", "trans": "fr1_pose_trans_7p46cm_k0",
       "scale": "fr1_drift_scale_1p62pct", "yaw": "fr1_drift_yaw_0p165degpm"}
CLAB = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "scale": "Scale L4", "yaw": "Yaw L4",
        "exp": "Exposure L5"}
METHODS = ["H", "L", "S", "D", "HE", "LE", "SE", "DE"]
ORDER = ["L", "S", "D", "HE", "LE", "SE", "DE"]


def J(rel):
    with open(os.path.join(M, rel)) as fh:
        return json.load(fh)


def sha(rel):
    with open(os.path.join(M, rel), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def f(x, n=3):
    return "—" if x is None else ("%.*f" % (n, x))


def sg(x, n=3):
    return "—" if x is None else ("%+.*f" % (n, x))


def cond_key(cond):
    for k, v in FR1.items():
        if cond == v:
            return k
    for k, tag in (("clean", "_clean"), ("rot", "_pose_rot_"), ("trans", "_pose_trans_"), ("scale", "_drift_scale_"),
                   ("yaw", "_drift_yaw_"), ("exp", "_exposure_")):
        if tag in cond:
            return k
    raise KeyError(cond)


plan = list(csv.DictReader(open(os.path.join(M, "plan.tsv")), delimiter="\t"))
flog = {}
for line in open(os.path.join(M, "formal_log.tsv")):
    p = line.rstrip("\n").split("\t")
    if len(p) >= 6:
        flog.setdefault(p[2], []).append({"time": p[0], "seg": p[1], "status": p[3], "dur": p[4], "what": p[5]})
problems = []
doc = {"source_root": "remote-mirror/outputs (= tool /home/ryan/ws/vamr/wp4v2/outputs)"}

# ---------------------------------------------------------------- screening (44)
scr = [r for r in plan if r["action"] == "train" and r["exp"] in ("screen", "min8", "dof") and r["scene"] == "fr1"]
runs = {}
for r in scr:
    rd = r["run_rel"]
    s = J(rd + "/eval_v2/val_summary.json")
    c = J(rd + "/cost.json")
    m = J(rd + "/run_meta.json")
    ce = c.get("epipolar") or {}
    e = m.get("epipolar")
    last = (flog.get(r["id"]) or [{}])[-1]
    d = {"id": r["id"], "seg": r["segment"], "cond": cond_key(r["cond"]), "method": r["method"], "run_dir": rd,
         "status": last.get("status"), "attempts": len(flog.get(r["id"], [])),
         "P01_psnr": s["P01"]["psnr"], "P01_ssim": s["P01"]["ssim"], "P01_lpips": s["P01"]["lpips"],
         "P11_psnr": s["P11"]["psnr"], "P11_ssim": s["P11"]["ssim"], "P11_lpips": s["P11"]["lpips"],
         "P00_psnr": s["P00"]["psnr"], "P10_psnr": s["P10"]["psnr"],
         "ate_cm": s["trajectory"]["ate_cm"], "rot_mean_deg": s["trajectory"]["rot_err_mean_deg"],
         "rot_rms_deg": s["trajectory"]["rot_err_rms_deg"],
         "rpe1_trans_cm": s["trajectory"]["rpe1"]["trans_rms_cm"], "rpe1_rot_deg": s["trajectory"]["rpe1"]["rot_rms_deg"],
         "rpe10_trans_cm": s["trajectory"]["rpe10"]["trans_rms_cm"], "rpe10_rot_deg": s["trajectory"]["rpe10"]["rot_rms_deg"],
         "coverage_P00": s["coverage_P00"], "depth_mae_P00_m": s["P00"]["mae"], "checks_pass": s["checks_pass"],
         "train_wall_s": c["train_wall_s"], "train_wall_s_meta": m.get("train_wall_s"),
         "eval_wall_s": c.get("eval_wall_s", {}).get("eval_v2:val"),
         "peak_reserved_mb": c["peak_gpu_mem_reserved_mb"], "n_gaussians": c["n_gaussians"],
         "train_exit": m.get("train_exit"), "record_problems": m.get("record_problems"),
         "bundle": (m.get("code") or {}).get("bundle"),
         "lambda": e.get("lambda") if e else None, "epi_calls": ce.get("calls"), "epi_no_partner": ce.get("no_partner"),
         "epi_skipped_pairs": ce.get("skipped_pairs"), "epi_skipped_points": ce.get("skipped_points"),
         "epi_time_share": c.get("epipolar_time_share")}
    d["epi_skip_rate"] = (d["epi_no_partner"] / d["epi_calls"]) if d["epi_calls"] else None
    if r["curve"] == "1":
        d["curve"] = {}
        for st in ("step-000000", "step-003000", "step-009000", "step-018000"):
            ss = J(rd + "/eval_v2_snap/%s/val_summary.json" % st)
            d["curve"][st] = {"P01_psnr": ss["P01"]["psnr"], "P11_psnr": ss["P11"]["psnr"], "ate_cm": ss["trajectory"]["ate_cm"],
                              "rot_mean_deg": ss["trajectory"]["rot_err_mean_deg"], "checks_pass": ss["checks_pass"]}
            if not ss["checks_pass"]:
                problems.append("%s snapshot %s scorer checks fail" % (r["id"], st))
        d["curve"]["step-030000"] = {"P01_psnr": d["P01_psnr"], "P11_psnr": d["P11_psnr"], "ate_cm": d["ate_cm"],
                                     "rot_mean_deg": d["rot_mean_deg"], "checks_pass": d["checks_pass"]}
    if d["status"] != "ok" or d["train_exit"] != 0 or d["record_problems"] or not d["checks_pass"]:
        problems.append("%s not ok: status %s exit %s problems %s checks %s" % (r["id"], d["status"], d["train_exit"],
                                                                              d["record_problems"], d["checks_pass"]))
    if abs(d["train_wall_s"] - float(d["train_wall_s_meta"])) > 1e-6:
        problems.append("%s train_wall_s cost.json %s != run_meta %s" % (r["id"], d["train_wall_s"], d["train_wall_s_meta"]))
    runs[(d["method"], d["cond"])] = d
doc["screening"] = {"%s|%s" % k: v for k, v in runs.items()}
n_scr = len(runs)

# ---------------------------------------------------------------- independent §3.4 recompute
idx = J("match_cache/index.json")
keys = {idx["conditions"][FR1[c]]["key"] for c in CORE}
first = float(idx["conditions"][FR1["rot"]]["first_build_time_s"])
H = {c: runs[("H", c)] for c in CORE}
mine = {"rule1": {}, "rule2": {}}
p1 = []
for m in ORDER:
    X = {c: runs[(m, c)] for c in CORE}
    r = {}
    for c in CORE:
        dp = X[c]["P11_psnr"] - H[c]["P11_psnr"]
        lim = -0.1 if c == "clean" else -0.2
        r["p11_" + c] = (dp, dp >= lim)
        dc = 100.0 * (X[c]["coverage_P00"] - H[c]["coverage_P00"])
        r["cov_" + c] = (dc, dc >= -1.0)
    da = X["trans"]["ate_cm"] - H["trans"]["ate_cm"]
    r["ate_trans"] = (da, da <= 0.2)
    ok = all(v[1] for v in r.values())
    mine["rule1"][m] = {"items": r, "pass": ok}
    if ok:
        p1.append(m)
p2 = []
for m in p1:
    X = {c: runs[(m, c)] for c in CORE}
    a_ok = X["rot"]["ate_cm"] <= H["rot"]["ate_cm"] - 0.2
    r_ok = X["rot"]["rot_mean_deg"] <= H["rot"]["rot_mean_deg"]
    Mv = 0.5 * (X["rot"]["ate_cm"] + X["yaw"]["ate_cm"])
    cost = (first if m.endswith("E") else 0.0) + sum(X[c]["train_wall_s"] for c in CORE) / 5.0
    mine["rule2"][m] = {"ate_rot": X["rot"]["ate_cm"], "a_ok": a_ok, "rot_mean": X["rot"]["rot_mean_deg"], "r_ok": r_ok,
                        "M": Mv, "cost_s": cost, "pass": a_ok and r_ok}
    if a_ok and r_ok:
        p2.append(m)
if p2:
    best = min(mine["rule2"][m]["M"] for m in p2)
    T = [m for m in p2 if mine["rule2"][m]["M"] - best < 0.2]
    choice = sorted(T, key=lambda m: (round(mine["rule2"][m]["cost_s"]), mine["rule2"][m]["M"], ORDER.index(m)))[0]
    mine.update({"decision": "candidate", "candidate": choice, "best_M": best, "set_T": T})
else:
    mine.update({"decision": "keep H", "candidate": None,
                 "reason": "no method passes rule 1" if not p1 else "no method that passes rule 1 also passes rule 2"})
mine["pass1"], mine["pass2"] = p1, p2

cand = J("candidate.json")
res = cand["result"]
cmp_ = []
if res["decision"] != mine["decision"] or res.get("candidate") != mine.get("candidate"):
    cmp_.append("decision differs: candidate.json %s %s, mine %s %s" % (res["decision"], res.get("candidate"),
                                                                     mine["decision"], mine.get("candidate")))
for m in ORDER:
    a, b = res["rule1"][m], mine["rule1"][m]
    if a["pass"] != b["pass"]:
        cmp_.append("rule1 %s pass differs" % m)
    for k, (v, ok) in b["items"].items():
        vv = a[k].get("diff_db", a[k].get("diff_pp", a[k].get("diff_cm")))
        if abs(vv - v) > 1e-9 or a[k]["ok"] != ok:
            cmp_.append("rule1 %s %s: %s/%s vs %s/%s" % (m, k, vv, a[k]["ok"], v, ok))
for m in p1:
    a, b = res["rule2"].get(m), mine["rule2"][m]
    if a is None:
        cmp_.append("rule2 %s missing in candidate.json" % m)
        continue
    for ka, kb in (("M", "M"), ("cost_s", "cost_s"), ("ate_rot", "ate_rot"), ("rot_mean_rot", "rot_mean")):
        if abs(a[ka] - b[kb]) > 1e-9:
            cmp_.append("rule2 %s %s: %s vs %s" % (m, ka, a[ka], b[kb]))
    if a["pass"] != b["pass"]:
        cmp_.append("rule2 %s pass differs" % m)
for rid, h in cand["input_files_sha256"].items():
    for fn, v in h.items():
        if sha("fr1/runs/%s/%s" % (rid, ("eval_v2/" if fn == "val_summary.json" else "") + fn)) != v:
            cmp_.append("input hash changed: %s %s" % (rid, fn))
doc["selection_recompute"] = {"mine": mine, "differences": cmp_, "agree": not cmp_, "fr1_cache_keys": sorted(keys),
                              "first_build_s": first, "candidate_json_sha256": sha("candidate.json")}

# ---------------------------------------------------------------- E1 (56 re-scores)
resc = [r for r in plan if r["action"] == "rescore"]
e1 = {}
mx = {"recompute_P00": 0.0, "recompute_P11": 0.0, "depth_identity_m": 0.0, "train_cam_rot": 0.0,
      "train_cam_centre": 0.0, "exp_interp": 0.0}
for r in resc:
    od = r["out_dir"]
    s, rec, vm = J(od + "/val_summary.json"), J(od + "/val_record.json"), J(od + "/val_metrics.json")
    ch = rec["checks"]
    kind = r["method"].split("(")[0]
    kind = {"so3hi_exp_linear": "H"}.get(kind, kind)
    d = {"id": r["id"], "seg": r["segment"], "scene": r["scene"], "cond": cond_key(r["cond"]), "cond_dir": r["cond"],
         "k": int(r["k"]), "method": kind, "out_dir": od, "checks_pass": s["checks_pass"],
         "status": ((flog.get(r["id"]) or [{}])[-1]).get("status"),
         "cells": {p: {q: s[p][q] for q in ("psnr", "ssim", "lpips", "mae", "cov")} for p in ("P00", "P01", "P10", "P11")},
         "diff": dict(s["psnr_differences"]), "interaction": s["interaction"], "ate_cm": s["trajectory"]["ate_cm"],
         "coverage_P00": s["coverage_P00"], "aligned_is_identity": vm.get("aligned_is_identity"),
         "recompute": ch.get("recompute"), "depth_identity_worst_m": ch["depth_identity"]["worst_m"],
         "train_camera_check": {"pass": ch["train_camera_check"]["pass"],
                                "rot_max": max(x["rot_max_abs"] for x in ch["train_camera_check"]["frames"]),
                                "centre_max": max(x["centre_max_abs_scene"] for x in ch["train_camera_check"]["frames"]),
                                "n_frames": len(ch["train_camera_check"]["frames"])},
         "exp_interp_max": (ch.get("exposure_interp_consistent") or {}).get("max_abs"),
         "view_figure": s.get("view_figure"),
         "per_view_P11_P01": {v: vm["cells"]["P11"][v]["psnr"] - vm["cells"]["P01"][v]["psnr"] for v in vm["views"]}}
    rc = d["recompute"] or {}
    mx["recompute_P00"] = max(mx["recompute_P00"], rc.get("max_abs_P00_db", float("inf")))
    mx["recompute_P11"] = max(mx["recompute_P11"], rc.get("max_abs_P11_db", float("inf")))
    mx["depth_identity_m"] = max(mx["depth_identity_m"], d["depth_identity_worst_m"])
    mx["train_cam_rot"] = max(mx["train_cam_rot"], d["train_camera_check"]["rot_max"])
    mx["train_cam_centre"] = max(mx["train_cam_centre"], d["train_camera_check"]["centre_max"])
    if d["exp_interp_max"] is not None:
        mx["exp_interp"] = max(mx["exp_interp"], d["exp_interp_max"])
    if not d["checks_pass"] or d["status"] != "ok" or not rc.get("pass") or not d["train_camera_check"]["pass"] \
            or d["train_camera_check"]["n_frames"] != 10:
        problems.append("E1 %s not ok" % r["id"])
    e1[r["id"]] = d
e1c = J("e1_checks.json")
doc["e1"] = {"models": e1, "max_deviation": mx, "e1_checks_pass": e1c["pass"], "e1_checks_n_models": e1c["n_models"],
             "e1_checks_n_controls": e1c["n_controls"], "e1_checks_completeness": e1c["completeness"]}
if not e1c["pass"]:
    problems.append("e1_checks.json pass false")

# E1-6: (P11-P01)_H - (P11-P01)_fixed per matched val view, then run mean
e16 = {}
for d in e1.values():
    if d["method"] != "H":
        continue
    fx = [x for x in e1.values() if x["method"] == "fixed" and x["scene"] == d["scene"] and x["cond_dir"] == d["cond_dir"]
          and x["k"] == d["k"]]
    if len(fx) != 1:
        problems.append("E1-6: no unique fixed match for %s" % d["id"])
        continue
    fx = fx[0]
    vs = sorted(set(d["per_view_P11_P01"]) & set(fx["per_view_P11_P01"]))
    if len(vs) != len(d["per_view_P11_P01"]):
        problems.append("E1-6: view sets differ for %s / %s" % (d["id"], fx["id"]))
    e16[d["id"]] = {"fixed_id": fx["id"], "n_views": len(vs),
                    "mean": sum(d["per_view_P11_P01"][v] - fx["per_view_P11_P01"][v] for v in vs) / len(vs)}
doc["e1_6"] = e16

# R0b
r0b = {}
for t in ("T019", "T023", "T027", "T028"):
    for p in ("checks/R0b_%s.json" % t, "checks/s04_R0b_%s.json" % t):
        if os.path.exists(os.path.join(M, p)):
            r0b[t] = dict(J(p), file=p)
            break
doc["r0b"] = r0b
doc["problems"] = problems

# ---------------------------------------------------------------- markdown
o = ["# s05 tables — WP4 v2 screening (fr1 k0, 44 runs) + experiment 1 (56 re-scores) + selection", "",
     "Generated by `scripts/s05_tables.py` from the synced run files (`remote-mirror/outputs/` = tool "
     "`/home/ryan/ws/vamr/wp4v2/outputs/`); machine-readable copy with every value and its run dir: `s05_tables.json`. "
     "Validation split only. Screening: one seed (k0), values per run, no interval (plan §3.4 rule 3).", "",
     "Sources: screening run `<run>` = `fr1/runs/<cond>_k0_<method>` (clean/scale/yaw folders carry no k, the run name "
     "adds `_k0`): image/trajectory/coverage/depth from `<run>/eval_v2/val_summary.json` (`P01`, `P11`, `trajectory.*`, "
     "`coverage_P00`, `P00.mae`), cost from `<run>/cost.json` (`train_wall_s`, `eval_wall_s`, `peak_gpu_mem_reserved_mb`, "
     "`n_gaussians`, `epipolar.*`), status from `formal_log.tsv`, λ from `<run>/run_meta.json`. E1 model `<e1>` = "
     "`e1/<scene>/<cond>_k<k>_<method>/eval_v2`: four cells from `<e1>/val_summary.json`, per-view values from "
     "`<e1>/val_metrics.json`, checks from `<e1>/val_record.json` `checks`; E1 check verdict `e1_checks.json`; selection "
     "`candidate.json`.", ""]
if problems:
    o += ["**PROBLEMS:**", ""] + ["- " + p for p in problems] + [""]

o += ["## 1. Screening — image quality, trajectory, coverage (val, fr1 k0)", "",
      "| ID | Condition | Method | P01 PSNR | P01 SSIM | P01 LPIPS | P11 PSNR | P11 SSIM | P11 LPIPS | ATE (cm) | rot err mean (°) | rot err RMS (°) | RPE1 t (cm) | RPE1 r (°) | RPE10 t (cm) | RPE10 r (°) | coverage P00 | depth MAE P00 (m) |",
      "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
srt = sorted(runs.values(), key=lambda d: d["id"])
for d in srt:
    o.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
        d["id"], CLAB[d["cond"]], d["method"], f(d["P01_psnr"]), f(d["P01_ssim"], 4), f(d["P01_lpips"], 4),
        f(d["P11_psnr"]), f(d["P11_ssim"], 4), f(d["P11_lpips"], 4), f(d["ate_cm"]), f(d["rot_mean_deg"]),
        f(d["rot_rms_deg"]), f(d["rpe1_trans_cm"]), f(d["rpe1_rot_deg"]), f(d["rpe10_trans_cm"]), f(d["rpe10_rot_deg"]),
        f(d["coverage_P00"], 4), f(d["depth_mae_P00_m"], 4)))

o += ["", "## 2. Screening — cost and epipolar statistics", "",
      "| ID | Condition | Method | status (attempts) | train wall (s) | eval wall (s) | peak VRAM reserved (MB) | Gaussians | λ | term calls | no partner | skip rate | skipped pairs | skipped points | term time share |",
      "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
for d in srt:
    o.append("| %s | %s | %s | %s (%d) | %.1f | %s | %.0f | %d | %s | %s | %s | %s | %s | %s | %s |" % (
        d["id"], CLAB[d["cond"]], d["method"], d["status"], d["attempts"], d["train_wall_s"], f(d["eval_wall_s"], 1),
        d["peak_reserved_mb"], d["n_gaussians"], "—" if d["lambda"] is None else "%.6g" % d["lambda"],
        d["epi_calls"] if d["epi_calls"] is not None else "—", d["epi_no_partner"] if d["epi_no_partner"] is not None else "—",
        "—" if d["epi_skip_rate"] is None else "%.2f %%" % (100 * d["epi_skip_rate"]),
        d["epi_skipped_pairs"] if d["epi_skipped_pairs"] is not None else "—",
        d["epi_skipped_points"] if d["epi_skipped_points"] is not None else "—",
        "—" if d["epi_time_share"] is None else "%.1f %%" % (100 * d["epi_time_share"])))

o += ["", "## 3. Screening — paired differences X+E − X (same folder, seed, bundle; only the term differs)", "",
      "| Condition | Pair | ΔP01 PSNR (dB) | ΔP11 PSNR (dB) | ΔATE (cm) | Δrot err mean (°) | Δcoverage (pp) |",
      "|---|---|---:|---:|---:|---:|---:|"]
pairs = {}
for c in CORE:
    for x in ("H", "L", "S", "D"):
        a, b = runs[(x + "E", c)], runs[(x, c)]
        p = {"P01": a["P01_psnr"] - b["P01_psnr"], "P11": a["P11_psnr"] - b["P11_psnr"], "ate": a["ate_cm"] - b["ate_cm"],
             "rot": a["rot_mean_deg"] - b["rot_mean_deg"], "cov_pp": 100 * (a["coverage_P00"] - b["coverage_P00"])}
        pairs["%s|%sE-%s" % (c, x, x)] = p
        o.append("| %s | %sE − %s | %s | %s | %s | %s | %s |" % (CLAB[c], x, x, sg(p["P01"]), sg(p["P11"]), sg(p["ate"]),
                                                             sg(p["rot"]), sg(p["cov_pp"], 2)))
o += ["", "(SE − S) − (HE − H):", "", "| Condition | ΔΔP11 PSNR (dB) | ΔΔATE (cm) | ΔΔrot err mean (°) |", "|---|---:|---:|---:|"]
for c in CORE:
    a, b = pairs["%s|SE-S" % c], pairs["%s|HE-H" % c]
    o.append("| %s | %s | %s | %s |" % (CLAB[c], sg(a["P11"] - b["P11"]), sg(a["ate"] - b["ate"]), sg(a["rot"] - b["rot"])))
doc["pairs"] = pairs

o += ["", "## 4. DOF diagnostics and curves (val; snapshots scored with all four cells, 100 % = final scoring)", "",
      "Source: `<run>/eval_v2_snap/step-NNNNNN/val_summary.json` (0/10/30/60 %) and `<run>/eval_v2/val_summary.json` (100 %). "
      "DOF runs are mechanism diagnostics and do not enter selection (plan §3.2).", "",
      "| ID | Condition | Method | P11 PSNR 0/10/30/60/100 % | ATE (cm) 0/10/30/60/100 % | rot err mean (°) 0/10/30/60/100 % |",
      "|---|---|---|---|---|---|"]
for d in srt:
    if "curve" not in d:
        continue
    st = ["step-000000", "step-003000", "step-009000", "step-018000", "step-030000"]
    o.append("| %s | %s | %s | %s | %s | %s |" % (d["id"], CLAB[d["cond"]], d["method"],
             " / ".join(f(d["curve"][s]["P11_psnr"], 2) for s in st), " / ".join(f(d["curve"][s]["ate_cm"], 2) for s in st),
             " / ".join(f(d["curve"][s]["rot_mean_deg"], 2) for s in st)))

o += ["", "## 5. Selection (plan §3.4, frozen §5.3 values) — `candidate.json`", "",
      "Reference H = v2 H fr1 k0 (T018, T019, T023, T027, T028). Rule 1 (protect): P11(X) − P11(H) ≥ −0.2 dB on each core "
      "condition (≥ −0.1 dB on clean); ATE_TransL5(X) − ATE_TransL5(H) ≤ +0.2 cm; coverage(X) − coverage(H) ≥ −1.0 pp on each "
      "core condition. Rule 2: ATE_RotL5(X) ≤ ATE_RotL5(H) − 0.2 cm and mean rot err_RotL5(X) ≤ H's; rank by M = "
      "mean(ATE_RotL5, ATE_YawL4); T = {M − M_best < 0.2 cm}; lowest cost (fr1 cache first build for E methods + mean "
      "train wall over the core five).", "",
      "### Rule 1", "",
      "| Method | ΔP11 clean | ΔP11 rot | ΔP11 trans | ΔP11 scale | ΔP11 yaw | ΔATE trans (cm) | min Δcov (pp) | failing items | pass |",
      "|---|---:|---:|---:|---:|---:|---:|---:|---|---|"]
for m in ORDER:
    a = res["rule1"][m]
    fails = [k for k, v in a.items() if isinstance(v, dict) and not v["ok"]]
    o.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
        m, *[sg(a["p11_" + c]["diff_db"]) for c in CORE], sg(a["ate_trans"]["diff_cm"]),
        sg(min(a["cov_" + c]["diff_pp"] for c in CORE), 2), ", ".join(fails) or "—", "PASS" if a["pass"] else "fail"))
o += ["", "### Rule 2 (methods passing rule 1)", ""]
if res["rule2"]:
    o += ["| Method | ATE RotL5 (cm) | H − 0.2 | ATE ok | rot err mean RotL5 (°) | H | rot ok | M (cm) | cost (s) | pass |",
          "|---|---:|---:|---|---:|---:|---|---:|---:|---|"]
    for m, a in res["rule2"].items():
        o.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            m, f(a["ate_rot"]), f(a["ate_rot_H"] - 0.2), a["ate_rot_ok"], f(a["rot_mean_rot"]), f(a["rot_mean_rot_H"]),
            a["rot_ok"], f(a["M"]), f(a["cost_s"], 1), "PASS" if a["pass"] else "fail"))
else:
    o.append("No method passes rule 1.")
o += ["", "**Decision (`candidate.json`): %s%s.**" % (res["decision"], (" → " + res["candidate"]) if res.get("candidate")
                                                      else (" (" + res.get("reason", "") + ")")),
      "", "Independent recompute (`scripts/s05_tables.py`, own code): decision %s %s; %s." % (
          mine["decision"], mine.get("candidate") or "", "all intermediate values agree (|Δ| ≤ 1e-9), input sha256 unchanged"
          if not cmp_ else "DIFFERENCES: " + "; ".join(cmp_)),
      "fr1 cache first build (`match_cache/index.json`): %.2f s; one key over the core five: %s." % (first, len(keys) == 1)]

o += ["", "## 6. R0b (v2 H vs round-1 H re-scored, same cell and seed; reported only, plan §4.2)", "",
      "| Row | ΔP11 (dB) | ΔATE (cm) | Δcoverage (pp) | within tolerance (0.20 dB / 0.2 cm / 1 pp) | file |", "|---|---:|---:|---:|---|---|"]
for t, r in r0b.items():
    o.append("| %s | %s | %s | %s | %s | `%s` |" % (t, sg(r["diff"]["P11_db"]), sg(r["diff"]["ATE_cm"]), sg(r["diff"]["coverage_pp"]),
                                              "yes" if r["pass"] else "**no**", r["file"]))

# E1 tables
o += ["", "## 7. Experiment 1 — checks (56 re-scores)", "",
      "`e1_checks.json`: pass **%s**, %d models, %d negative controls, completeness %s." % (
          e1c["pass"], e1c["n_models"], e1c["n_controls"], e1c["completeness"]["pass"]),
      "", "| Check | Max over all 56 models | Tolerance |", "|---|---:|---:|",
      "| E1-4 recompute |P00_new − aligned_stored| (dB, max over views) | %.3g | 0.02 |" % mx["recompute_P00"],
      "| E1-4 recompute |P11_new − localw_stored| (dB) | %.3g | 0.02 |" % mx["recompute_P11"],
      "| E1-5 depth identity (exposure switch at fixed pose), max |Δdepth| (m) | %.3g | 1e-6 |" % mx["depth_identity_m"],
      "| E1-7 train-camera check, rotation entries | %.3g | 1e-5 |" % mx["train_cam_rot"],
      "| E1-7 train-camera check, centre (scene units) | %.3g | 1e-5 |" % mx["train_cam_centre"],
      "| exposure interpolation consistency (P01 vs P11 gain) | %.3g | — |" % mx["exp_interp"], "",
      "### Negative controls on clean (run-mean |Δ| ≤ 0.02 dB; identity-by-construction pairs are scorer-routing checks)", "",
      "| ID | Scene | k | Model | pairs: Δ (dB) | pass |", "|---|---|---|---|---|---|"]
for x in e1c["negative_controls"]:
    o.append("| %s | %s | %s | %s | %s | %s |" % (x["id"], x["scene"], x["k"], x["kind"],
             ", ".join("%s %+.2g" % (k, v) for k, v in x["diffs_db"].items()), "PASS" if x["pass"] else "**FAIL**"))
o += ["", "`fixed` on drift (P10 ≠ P00 expected, reported, not a check):", "", "| ID | Scene | Condition | k | P10 − P00 (dB) |", "|---|---|---|---|---:|"]
for d in sorted(e1.values(), key=lambda d: d["id"]):
    if d["method"] == "fixed" and d["cond"] in ("scale", "yaw"):
        o.append("| %s | %s | %s | %d | %s |" % (d["id"], d["scene"], CLAB[d["cond"]], d["k"], sg(d["diff"]["P10-P00"])))

o += ["", "## 8. Experiment 1 — four cells (PSNR dB; P00 aligned+neutral, P01 aligned+interp. exposure, P10 localw+neutral, "
      "P11 localw+interp.)", "",
      "| ID | Scene | Condition | k | Model | P00 | P01 | P10 | P11 | P00 depth MAE (m) | P10 depth MAE (m) | ATE (cm) |",
      "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
CO = ["clean", "rot", "trans", "scale", "yaw", "exp"]
MO = {"H": 0, "fixed": 1, "exp_linear": 2, "so3hi": 3}
e1s = sorted(e1.values(), key=lambda d: (MO[d["method"]], d["scene"], CO.index(d["cond"]), d["k"]))
for d in e1s:
    c = d["cells"]
    o.append("| %s | %s | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
        d["id"], d["scene"], CLAB[d["cond"]], d["k"], d["method"], f(c["P00"]["psnr"]), f(c["P01"]["psnr"]),
        f(c["P10"]["psnr"]), f(c["P11"]["psnr"]), f(c["P00"]["mae"], 4), f(c["P10"]["mae"], 4), f(d["ate_cm"])))

o += ["", "## 9. Experiment 1 — differences for round-1 H (run means of per-view differences, dB)", "",
      "Exposure share at global pose P01−P00; registration share with exposure P11−P01; registration share without exposure "
      "P10−P00; interaction P11−P10−P01+P00; E1-6 (P11−P01)_H − (P11−P01)_fixed per matched val view, then mean.", "",
      "| Scene | Condition | k | P01−P00 | P11−P01 | P10−P00 | interaction | (P11−P01)_H − (P11−P01)_fixed | fixed P10−P00 |",
      "|---|---|---|---:|---:|---:|---:|---:|---:|"]
agg = {}
for d in e1s:
    if d["method"] != "H":
        continue
    fx = e1[e16[d["id"]]["fixed_id"]]
    row = {"P01-P00": d["diff"]["P01-P00"], "P11-P01": d["diff"]["P11-P01"], "P10-P00": d["diff"]["P10-P00"],
           "inter": d["interaction"], "e16": e16[d["id"]]["mean"], "fixed_P10-P00": fx["diff"]["P10-P00"]}
    agg.setdefault((d["scene"], d["cond"]), {})[d["k"]] = row
    o.append("| %s | %s | %d | %s | %s | %s | %s | %s | %s |" % (d["scene"], CLAB[d["cond"]], d["k"], *[sg(row[k]) for k in row]))
o += ["", "Aggregation (E1-9): seed mean per scene, then equal-weight scene mean.", "",
      "| Condition | Scene | P01−P00 | P11−P01 | P10−P00 | interaction | E1-6 | fixed P10−P00 |", "|---|---|---:|---:|---:|---:|---:|---:|"]
KS = ["P01-P00", "P11-P01", "P10-P00", "inter", "e16", "fixed_P10-P00"]
doc["e1_agg"] = {}
for c in CO:
    sm = {}
    for sc in ("fr1", "fr3"):
        rr = agg[(sc, c)]
        sm[sc] = {k: sum(rr[kk][k] for kk in rr) / len(rr) for k in KS}
        o.append("| %s | %s (k0,k1 mean) | %s |" % (CLAB[c], sc, " | ".join(sg(sm[sc][k]) for k in KS)))
    both = {k: (sm["fr1"][k] + sm["fr3"][k]) / 2 for k in KS}
    o.append("| %s | **both scenes** | %s |" % (CLAB[c], " | ".join(sg(both[k]) for k in KS)))
    doc["e1_agg"][c] = {"fr1": sm["fr1"], "fr3": sm["fr3"], "both": both}
fig = [d for d in e1.values() if d.get("view_figure")]
o += ["", "## 10. E1-10 example view", ""]
for d in fig:
    o.append("Model %s (`%s`): `view_figure` = `%s`." % (d["id"], d["out_dir"], json.dumps(d["view_figure"])[:600]))
if not fig:
    o.append("No `view_figure` entry found in any re-score summary.")
    problems.append("E1-10 view figure missing")

o += ["", "## 11. Counts", "", "- screening runs read: %d (expected 44)" % n_scr, "- E1 re-scores read: %d (expected 56)" % len(e1),
      "- problems: %d" % len(problems)]
if n_scr != 44 or len(e1) != 56:
    problems.append("counts: screening %d, E1 %d" % (n_scr, len(e1)))
with open(os.path.join(DST, "s05_tables.md"), "w") as fh:
    fh.write("\n".join(o) + "\n")
with open(os.path.join(DST, "s05_tables.json"), "w") as fh:
    json.dump(doc, fh, indent=1, default=str)
print("screening %d, E1 %d, selection agree %s, problems %d" % (n_scr, len(e1), not cmp_, len(problems)))
for p in problems:
    print("PROBLEM", p)
sys.exit(1 if problems else 0)
