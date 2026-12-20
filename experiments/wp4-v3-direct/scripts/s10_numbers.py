#!/usr/bin/env python3
"""s10: derived numbers for the WP4 v3 results doc (local, read-only, CPU, stdlib only).

    python3 scripts/s10_numbers.py          -> refine-logs/orchestration/s10_numbers.json

Only numbers that no step table already holds are computed here, each from the run files that the steps produced
(remote-mirror/outputs/ = tool wp4v3/outputs/, synced; refine-logs/s0*_tables.json = copies of the step tables):
  exp1_offsets  per (method H/HE, scene, condition): median over k1, k2 of |t_hat| (A_T translation, cm), the A_R rotation
                angle (deg) and |A_R translation| (cm)            <- refine-logs/s03_fig_data/fig1_displacements.json
  cost          per method (s06 + s07 runs): median and range of P-map wall, training wall, P-solve wall and its parts,
                Gaussians, peak training VRAM (allocated / reserved)  <- refine-logs/s06_tables.json, s07_tables.json runs
                (these are copied from each run's cost.json by the step scripts; spot-checked against cost.json here)
  gpu           GPU wall per step from the step files (s03, s05, s06, s07, s07b, s09) and the reported hours
  edges         Robust edge statistics per scene pooled over k3-k5   <- remote-mirror/outputs/g2.json
  s07_shift     |common shift| of frames >= 1 and its largest component over the U rows of CL / CF / NF
                                                                     <- refine-logs/s07_tables.json (§3 rows)
  lock          test lock: time, file count, first test read         <- outputs/test/test_lock.json, s09_access.json
Every derived value carries the path of its source file; nothing is written outside refine-logs/orchestration/s10_numbers.json.
"""
import hashlib
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RL = ROOT / "refine-logs"
O = ROOT / "remote-mirror" / "outputs"


def J(p):
    with open(p) as f:
        return json.load(f)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm(v):
    return sum(x * x for x in v) ** 0.5


def med(xs):
    return st.median(xs)


def exp1_offsets():
    src = RL / "s03_fig_data" / "fig1_displacements.json"
    d = J(src)
    cells = {}
    for m in d["models"]:
        key = "%s|%s|%s" % (m["method"], m["scene"], m["condition"])
        c = cells.setdefault(key, {"k": [], "t_hat_cm": [], "R_angle_deg": [], "R_t_cm": [], "S_angle_deg": [], "S_t_cm": []})
        c["k"].append(m["k"])
        c["t_hat_cm"].append(norm(m["t_hat_T_cm"]))
        c["R_angle_deg"].append(m["A_R_rot_deg"])
        c["R_t_cm"].append(norm(m["A_R_t_cm"]))
        c["S_angle_deg"].append(m["A_S_rot_deg"])
        c["S_t_cm"].append(norm(m["A_S_t_cm"]))
    out = {}
    for key, c in sorted(cells.items()):
        assert sorted(c["k"]) == [1, 2], key
        out[key] = {f: {"k1k2": c[f], "median": med(c[f])} for f in ("t_hat_cm", "R_angle_deg", "R_t_cm", "S_angle_deg", "S_t_cm")}
    allt = [v["t_hat_cm"]["median"] for v in out.values()]
    alla = [v["R_angle_deg"]["median"] for v in out.values()]
    return {"source": str(src.relative_to(ROOT)), "source_sha256": sha(src), "cells": out,
            "range_t_hat_cm": [min(allt), max(allt)], "range_R_angle_deg": [min(alla), max(alla)]}


COST_FIELDS = {"pmap_s": "cost_pmap_wall_s", "train_s": "cost_train_wall_s", "psolve_s": "cost_psolve_wall_s",
               "n_gaussians": "n_gaussians", "vram_alloc_mb": None, "vram_res_mb": None}


def cost():
    s6, s7 = J(RL / "s06_tables.json"), J(RL / "s07_tables.json")
    rows = []
    for r in s6["runs"]:
        rows.append({"run_id": r["run_id"], "scene": r["scene"], "method": r["method"], "pmap_s": r["cost_pmap_wall_s"],
                     "train_s": r["cost_train_wall_s"], "psolve_s": r["cost_psolve_wall_s"],
                     "edges_s": r["cost_edges_wall_s"], "pose_graph_s": r["cost_pose_graph_wall_s"],
                     "cloud_s": r["cost_cloud_build_s"], "match_first_s": r["cost_match_first_build_s"],
                     "n_gaussians": r["n_gaussians"], "vram_alloc_mb": r["peak_vram_alloc_mb_train"],
                     "vram_res_mb": r["peak_vram_reserved_mb_train"], "src": "s06"})
    for rid, r in s7["runs"].items():
        if r.get("branch") != "U" or r["method"] not in ("cf", "cl", "robust_ks"):
            continue
        rows.append({"run_id": rid, "scene": r["scene"], "method": r["method"], "pmap_s": r["cost_pmap_wall_s"],
                     "train_s": r["cost_train_wall_s"], "psolve_s": r["cost_psolve_wall_s"], "edges_s": None,
                     "pose_graph_s": None, "cloud_s": None, "match_first_s": None, "n_gaussians": r["n_gaussians"],
                     "vram_alloc_mb": r["peak_vram_alloc_mb"], "vram_res_mb": r["peak_vram_reserved_mb"], "src": "s07"})
    # spot check against the raw cost.json files (mirror)
    spot = []
    for rid in ("fr1_clean_k3_robust", "fr3_pose_trans_12p6cm_k5_nf", "fr1_pose_rot_7p34deg_k4_cl"):
        row = next(x for x in rows if x["run_id"] == rid)
        scene = rid[:3]
        cj = J(O / scene / "runs" / rid / "cost.json")
        spot.append({"run_id": rid, "n_gaussians_table": row["n_gaussians"], "n_gaussians_cost_json": cj["n_gaussians"],
                     "train_s_table": row["train_s"], "train_s_cost_json": cj["train_wall_s"],
                     "ok": row["n_gaussians"] == cj["n_gaussians"] and abs(row["train_s"] - cj["train_wall_s"]) < 1e-9})
    assert all(s["ok"] for s in spot), spot
    out = {}
    for m in ("frozen", "nf", "robust", "robust_origpc", "robust_nf", "cf", "cl", "robust_ks"):
        rr = [x for x in rows if x["method"] == m]
        o = {"n_runs": len(rr)}
        for f in ("pmap_s", "train_s", "psolve_s", "edges_s", "pose_graph_s", "cloud_s", "n_gaussians", "vram_alloc_mb", "vram_res_mb"):
            v = [x[f] for x in rr if x[f] is not None]
            if v:
                o[f] = {"median": med(v), "min": min(v), "max": max(v)}
        out[m] = o
    mf = [x["match_first_s"] for x in rows if x["match_first_s"]]
    return {"source": ["refine-logs/s06_tables.json", "refine-logs/s07_tables.json"], "per_method": out,
            "match_cache_first_build_s": sorted(set(mf)), "spot_cost_json": spot}


def gpu():
    s03 = J(O / "exp1" / "s03_gpu_wall.json")["total_s"]
    s05 = J(O / "s05" / "results" / "gpu_hours.json")
    s06 = J(O / "s06" / "gpu_hours.json")
    s07 = J(O / "s07" / "gpu_hours.json")
    s07b = J(O / "s07b" / "gpu_wall.json")["total_s"]
    s09 = J(O / "test" / "gpu_wall.json")["total_s"]
    # reported hours (step reports; s03 and s05 include diagnostics outside the queue files)
    rep = {"s03": 0.35, "s05": 0.66, "s06": 11.44, "s07": 6.78, "s07b": 0.29, "s09": 1.06}
    return {"queue_wall_s": {"s03": s03, "s06": s06["gpu_wall_s"], "s07": s07["gpu_wall_s"], "s07b": s07b, "s09": s09},
            "s06_train_s": s06["train_wall_s"], "s06_score_s": s06["score_wall_s"],
            "s07_train_s": s07["train_wall_s"], "s07_score_s": s07["score_wall_s"],
            "reported_h": rep, "cumulative_h": round(sum(rep.values()), 2), "ceiling_h": s06["ceiling_h"],
            "sources": ["outputs/exp1/s03_gpu_wall.json", "outputs/s05/results/gpu_hours.json", "outputs/s06/gpu_hours.json",
                        "outputs/s07/gpu_hours.json", "outputs/s07b/gpu_wall.json", "outputs/test/gpu_wall.json",
                        "refine-logs/orchestration/s0{3,5,6,7,7b,9}_report.md (hours incl. diagnostics)"]}


def edges():
    g2 = J(O / "g2.json")
    ps = g2["conditions"]["clean"]["2a"]["per_scene"]
    return {"source": "outputs/g2.json", "per_scene": {s: {k: ps[s][k] for k in (
        "edge_trans_median_cm", "edge_rot_median_deg", "n_accepted_pooled", "n_candidates_pooled", "rejected_fraction",
        "fallback_fraction")} for s in ("fr1", "fr3")},
            "accepted_fraction": {s: ps[s]["n_accepted_pooled"] / ps[s]["n_candidates_pooled"] for s in ("fr1", "fr3")}}


def s07_shift():
    s7 = J(RL / "s07_tables.json")
    # U rows of CL / CF / NF as they enter the cl-cf and cf-nf pairs (NF = CF of Clean and NF of the CF-NF pairs)
    vals = {}
    for key in ("cl-cf", "cf-nf"):
        for cname, comp in s7["comparisons"].items():
            if not cname.startswith(key + "|"):
                continue
            for p in comp["pairs"]:
                for side in ("minuend", "subtrahend"):
                    if p[side].endswith("[U]"):
                        vals[p[side]] = p[side + "_values"]
    rows = list(vals.values())
    nrm = [r["common_shift_norm_cm"] for r in rows]
    z = [r["common_shift_cm"][2] for r in rows]
    largest_is_z = [abs(r["common_shift_cm"][2]) >= max(abs(x) for x in r["common_shift_cm"]) for r in rows]
    return {"source": "refine-logs/s07_tables.json comparisons cl-cf, cf-nf (U rows of CL / CF / NF)", "n_rows": len(rows),
            "norm_cm_min": min(nrm), "norm_cm_max": max(nrm), "z_cm_min": min(z), "z_cm_max": max(z),
            "n_largest_component_z": sum(largest_is_z), "n_z_positive": sum(1 for v in z if v > 0)}


def lock():
    lk = J(O / "test" / "test_lock.json")
    acc = J(O / "test" / "s09_access.json")
    nf = sum(v for v in lk["n_files"].values()) if isinstance(lk["n_files"], dict) else lk["n_files"]
    return {"source": ["outputs/test/test_lock.json", "outputs/test/s09_access.json"], "written": lk["written"],
            "written_unix": lk["written_unix"], "n_files": nf, "n_cost_json": lk["n_cost_json"], "jobs": lk["jobs"],
            "access": {k: v for k, v in acc.items() if not isinstance(v, (list, dict))}}


def main():
    out = {"what": "s10 derived numbers (WP4 v3 results doc)", "code": "scripts/s10_numbers.py",
           "exp1_offsets": exp1_offsets(), "cost": cost(), "gpu": gpu(), "edges": edges(), "s07_shift": s07_shift(),
           "lock": lock()}
    (RL / "orchestration" / "s10_numbers.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k in ("gpu", "edges", "s07_shift", "lock")}, indent=1)[:4000])


if __name__ == "__main__":
    main()
