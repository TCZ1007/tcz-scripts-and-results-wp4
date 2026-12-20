#!/usr/bin/env python3
"""s06 (local, read-only, CPU): derived tables for the WP4 round-1 results doc that analyze.py does not print.

Inputs (all under wp4-correction/remote-mirror/outputs/, synced from tool wp4/outputs/):
  report_v2_localw/{cells.csv,winners.csv}  main report (k0+k1, 224 runs); cells.csv holds every score as a column
  report_v2/winners.csv                     same runs, analyze.py's default score local (secondary)
  report_v1_localw/winners.csv              k0 only (116 runs): only used for "what changed with the second seed"
  <scene>/runs/<run>/{run_meta.json,eval/val_record.json}   cost per training (120 runs)
Nothing is judged anew: the winners and the decision numbers come from analyze.py's winners.csv; this script only
re-expresses per-cell means (mean over seeds, then over scenes, as analyze.py's mean_score / mean_of do) for the
secondary scores, the per-(scene, seed) signs, and the cost per method.

Writes wp4-correction/refine-logs/orchestration/s06_tables.{json,md}.
"""
import csv
import json
import statistics as stt
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
O = ROOT / "outputs"  # pub-vamr layout
DST = ROOT / "refine-logs" / "orchestration"
SCENES = ("fr1", "fr3")
METHODS = ["fixed", "exp_linear", "so3", "so3hi", "so3hi_exp_linear", "so3hi_exp_blur"]      # analyze.py order
SHORT = {"fixed": "fixed", "exp_linear": "exp", "so3": "so3", "so3hi": "so3hi", "so3hi_exp_linear": "so3hi+exp",
         "so3hi_exp_blur": "so3hi+exp+blur"}
KINDS = ["clean", "pose_rot", "pose_trans", "drift_scale", "drift_yaw", "blur", "exposure", "noise", "stride"]
PSNR = ["localw_psnr", "local_psnr", "tto_psnr", "aligned_psnr"]
LPIPS = ["localw_lpips", "local_lpips", "tto_lpips", "aligned_lpips"]
COLS = PSNR + LPIPS + ["ate_cm"]


def read_cells(rep):
    """{(kind, level): {method: {(scene, k): {col: value}}}}"""
    out = defaultdict(lambda: defaultdict(dict))
    with open(O / rep / "cells.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            out[(r["kind"], int(r["level"]))][r["method"]][(r["scene"], int(r["k"]))] = {c: float(r[c]) for c in COLS}
    return out


def cellmean(runs, col, keys=None):
    """mean over seeds within a scene, then over scenes (analyze.py mean_score)"""
    by = defaultdict(list)
    for (sc, k), v in runs.items():
        if keys is None or (sc, k) in keys:
            by[sc].append(v[col])
    return stt.mean(stt.mean(x) for x in by.values()) if by else None


def diff(runs_a, runs_b, col):
    """paired a - b over the (scene, seed) both have: per (scene, seed) and the analyze.py mean (seeds, then scenes)"""
    common = sorted(set(runs_a) & set(runs_b))
    per = {"%s_k%d" % key: runs_a[key][col] - runs_b[key][col] for key in common}
    by = defaultdict(list)
    for (sc, k) in common:
        by[sc].append(per["%s_k%d" % (sc, k)])
    return (stt.mean(stt.mean(x) for x in by.values()) if by else None), per


def read_winners(rep):
    with open(O / rep / "winners.csv", newline="") as fh:
        return {(r["kind"], int(r["level"])): r for r in csv.DictReader(fh)}


def r(x, d=3):
    return None if x is None else round(x, d)


def main():
    C = read_cells("report_v2_localw")
    W2, W2l, W1 = read_winners("report_v2_localw"), read_winners("report_v2"), read_winners("report_v1_localw")
    J = {"source": "remote-mirror/outputs/report_v2_localw/cells.csv (+ winners.csv of report_v2_localw, report_v2, report_v1_localw; run files for cost)",
         "cells": {}, "loss_from_clean": {}, "winners": {}, "local_vs_localw": [], "v1_vs_v2": [], "cost": {}, "params": {}}
    cells = [("clean", 0)] + sorted([c for c in C if c[0] != "clean"], key=lambda c: (KINDS.index(c[0]), c[1]))
    # ---- per cell x method: mean of every score, difference to fixed (paired), per (scene, seed) sign of localw
    for cell in cells:
        key = "%s|%d" % cell
        J["cells"][key] = {}
        fx = C[cell]["fixed"]
        for m in METHODS:
            if m not in C[cell]:
                continue
            runs = C[cell][m]
            e = {"n_runs": len(runs), "seeds": sorted({k for _, k in runs}), "mean": {c: cellmean(runs, c) for c in COLS}}
            if m != "fixed":
                e["vs_fixed"] = {}
                for c in COLS:
                    mu, per = diff(runs, fx, c)
                    e["vs_fixed"][c] = {"mean": mu, "per": per}
                per = e["vs_fixed"]["localw_psnr"]["per"]
                e["localw_sign"] = {"pos": sum(v > 0 for v in per.values()), "n": len(per)}
            J["cells"][key][m] = e
    # ---- every method pair in a cell, localw PSNR and local LPIPS, paired over the common (scene, seed)
    J["pairs"] = {}
    for cell in cells:
        ms = [m for m in METHODS if m in C[cell]]
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                mu, per = diff(C[cell][b], C[cell][a], "localw_psnr")
                lp, _ = diff(C[cell][b], C[cell][a], "local_lpips")
                J["pairs"]["%s|%d|%s-%s" % (cell[0], cell[1], b, a)] = {"localw_psnr": mu, "per": per, "local_lpips": lp}
    # ---- loss from the method's own clean (mean over scenes of clean mean - level mean; analyze.py loss_from_clean)
    for m in METHODS:
        for cell in cells[1:]:
            if m not in C[cell]:
                continue
            e = {}
            for c in PSNR + LPIPS:
                per = []
                for sc in SCENES:
                    a = cellmean({k: v for k, v in C[("clean", 0)][m].items() if k[0] == sc}, c)
                    b = cellmean({k: v for k, v in C[cell][m].items() if k[0] == sc}, c)
                    if a is not None and b is not None:
                        per.append(a - b if c.endswith("psnr") else b - a)          # positive = worse than own clean
                e[c] = stt.mean(per) if per else None
            J["loss_from_clean"].setdefault(m, {})["%s|%d" % cell] = e
    # ---- winners (analyze.py), main score and secondary, v1 vs v2
    for cell in cells:
        key = "%s|%d" % cell
        w = W2[cell]
        wl = W2l[cell]
        e = {"winner": w["winner"], "best": w["best"], "gain_over_fixed": float(w["gain_over_fixed"]),
             "ci": [float(w["ci_low"]), float(w["ci_high"])], "scenes": int(w["scenes"]), "seeds": int(w["seeds"]),
             "note": w["note"], "tie": "tie:" in w["note"],
             "local_winner": wl["winner"], "local_gain_over_fixed": float(wl["gain_over_fixed"]), "local_note": wl["note"]}
        if w["winner"] != "fixed":
            sg = J["cells"][key][w["winner"]]["localw_sign"]
            e["winner_vs_fixed_localw_pos"] = "%d/%d" % (sg["pos"], sg["n"])
            e["winner_vs_fixed_localw_per"] = J["cells"][key][w["winner"]]["vs_fixed"]["localw_psnr"]["per"]
        J["winners"][key] = e
        if wl["winner"] != w["winner"]:
            J["local_vs_localw"].append({"cell": key, "localw_winner": w["winner"], "localw_note": w["note"],
                                         "local_winner": wl["winner"], "local_note": wl["note"]})
        v1 = W1[cell]
        tie = lambda n: next((x[5:] for x in n.split("; ") if x.startswith("tie: ")), "")
        if (v1["winner"], v1["best"], tie(v1["note"])) != (w["winner"], w["best"], tie(w["note"])) or \
                ("trajectory" in v1["note"]) != ("trajectory" in w["note"]):
            J["v1_vs_v2"].append({"cell": key, "v1_winner": v1["winner"], "v1_best": v1["best"], "v1_note": v1["note"],
                                  "v1_gain": float(v1["gain_over_fixed"]), "v2_winner": w["winner"], "v2_best": w["best"],
                                  "v2_note": w["note"], "v2_gain": float(w["gain_over_fixed"])})
    # ---- cost per method, from the run files of the 120 trainings
    runs = []
    for meta in sorted(O.glob("fr*/runs/*/run_meta.json")):
        m = json.load(open(meta))
        rec = json.load(open(meta.parent / "eval" / "val_record.json"))
        runs.append(dict(method=m["method"], kind=m["run_id"].split("_", 1)[1], train=m["train_wall_s"], eval=rec["wall_s"],
                         alloc=m["cost"]["peak_gpu_mem_allocated_mb"], res=m["cost"]["peak_gpu_mem_reserved_mb"],
                         ng=rec["n_gaussians"], flags=m["flags"], n_train=rec["trajectory"]["n_train"], scene=m["scene"]))
    J["cost"]["n_trainings"] = len(runs)
    for meth in METHODS:
        g = [x for x in runs if x["method"] == meth]
        if not g:
            continue
        tr, ev = [x["train"] for x in g], [x["eval"] for x in g]
        J["cost"][meth] = {"n": len(g), "train_s_mean": stt.mean(tr), "train_s_min": min(tr), "train_s_max": max(tr),
                           "eval_s_mean": stt.mean(ev), "train_eval_min_mean": (stt.mean(tr) + stt.mean(ev)) / 60,
                           "peak_alloc_mb_max": r(max(x["alloc"] for x in g), 1), "peak_res_mb_max": max(x["res"] for x in g),
                           "gaussians_mean": stt.mean(x["ng"] for x in g),
                           "flags": sorted({json.dumps(x["flags"], sort_keys=True) for x in g})}
    J["cost"]["blur_over_main_train"] = J["cost"]["so3hi_exp_blur"]["train_s_mean"] / J["cost"]["so3hi_exp_linear"]["train_s_mean"]
    rs = [json.load(open(p))["wall_s"] for p in sorted(O.glob("wp2_rescore/*/*/eval/val_record.json"))]
    J["cost"]["rescore"] = {"n": len(rs), "eval_s_mean": stt.mean(rs), "min": min(rs), "max": max(rs)}
    # ---- per-frame parameters: from the flags (SO3xR3 = 6 per frame, exposure linear = 1 log gain per frame,
    #      blur_model frame = 6 motion values per frame + 1 global exposure time; model.py:104, 124, 126; analyze.py PARAMS)
    per_frame = {"fixed": 0, "exp_linear": 1, "so3": 6, "so3hi": 6, "so3hi_exp_linear": 7, "so3hi_exp_blur": 13}
    ntr = {sc: sorted({x["n_train"] for x in runs if x["scene"] == sc and x["kind"].startswith("clean")}) for sc in SCENES}
    for meth, p in per_frame.items():
        J["params"][meth] = {"per_frame": p, "global": 1 if meth == "so3hi_exp_blur" else 0,
                             "total_clean": {sc: p * ntr[sc][0] + (1 if meth == "so3hi_exp_blur" else 0) for sc in SCENES}}
    J["params"]["n_train_clean"] = {sc: ntr[sc] for sc in SCENES}
    (DST / "s06_tables.json").write_text(json.dumps(J, indent=1, ensure_ascii=False) + "\n")

    # ---- markdown for drafting
    md = ["# s06 derived tables (from report_v2_localw/cells.csv and winners.csv; run files for cost)", ""]
    md += ["## Per cell: mean over seeds then scenes, minus fixed (paired); localw sign count over (scene, seed)", "",
           "| cell | method | localw | local | tto | aligned | localw LPIPS | ATE cm | localw +/n |", "|---|---|---|---|---|---|---|---|---|"]
    for cell in cells:
        key = "%s|%d" % cell
        for m, e in J["cells"][key].items():
            if m == "fixed":
                mm = e["mean"]
                md.append("| %s | fixed (abs) | %.2f | %.2f | %.2f | %.2f | %.3f | %.2f | |" % (
                    key, mm["localw_psnr"], mm["local_psnr"], mm["tto_psnr"], mm["aligned_psnr"], mm["localw_lpips"], mm["ate_cm"]))
                continue
            v = e["vs_fixed"]
            md.append("| %s | %s | %+.2f | %+.2f | %+.2f | %+.2f | %+.3f | %+.2f | %d/%d |" % (
                key, SHORT[m], v["localw_psnr"]["mean"], v["local_psnr"]["mean"], v["tto_psnr"]["mean"], v["aligned_psnr"]["mean"],
                v["localw_lpips"]["mean"], v["ate_cm"]["mean"], e["localw_sign"]["pos"], e["localw_sign"]["n"]))
    md += ["", "## Method pairs (B - A), localw PSNR paired over (scene, seed); local LPIPS", "",
           "| cell | B - A | localw dB | per (scene, seed) | local LPIPS |", "|---|---|---|---|---|"]
    for key, e in J["pairs"].items():
        md.append("| %s | %s | %+.2f | %s | %+.3f |" % ("|".join(key.split("|")[:2]), key.split("|")[2], e["localw_psnr"],
                                                       " ".join("%s %+.2f" % kv for kv in e["per"].items()), e["local_lpips"]))
    md += ["", "## Loss from own clean (positive = worse): PSNR dB / LPIPS", "",
           "| method | cell | localw | local | tto | aligned | localw LPIPS | local LPIPS |", "|---|---|---|---|---|---|---|---|"]
    for m, d in J["loss_from_clean"].items():
        for key, e in d.items():
            md.append("| %s | %s | %.2f | %.2f | %.2f | %.2f | %+.3f | %+.3f |" % (
                SHORT[m], key, e["localw_psnr"], e["local_psnr"], e["tto_psnr"], e["aligned_psnr"], e["localw_lpips"], e["local_lpips"]))
    md += ["", "## Winners (report_v2_localw) and sign of winner - fixed over (scene, seed)", "",
           "| cell | winner | best | gain | 95% | +/n | per | note | local winner | local gain |", "|---|---|---|---|---|---|---|---|---|---|"]
    for key, e in J["winners"].items():
        md.append("| %s | %s | %s | %+.2f | [%.2f, %.2f] | %s | %s | %s | %s | %+.2f |" % (
            key, e["winner"], e["best"], e["gain_over_fixed"], e["ci"][0], e["ci"][1], e.get("winner_vs_fixed_localw_pos", ""),
            " ".join("%s %+.2f" % kv for kv in e.get("winner_vs_fixed_localw_per", {}).items()), e["note"], e["local_winner"],
            e["local_gain_over_fixed"]))
    md += ["", "## local vs localw winners (report_v2 vs report_v2_localw)", ""]
    md += ["- %(cell)s: localw %(localw_winner)s (%(localw_note)s); local %(local_winner)s (%(local_note)s)" % x for x in J["local_vs_localw"]]
    md += ["", "## v1 (k0) -> v2 (k0+k1), localw", ""]
    md += ["- %(cell)s: v1 %(v1_winner)s / best %(v1_best)s %(v1_gain)+.2f (%(v1_note)s) -> v2 %(v2_winner)s / best %(v2_best)s %(v2_gain)+.2f (%(v2_note)s)" % x
           for x in J["v1_vs_v2"]]
    md += ["", "## Cost per method (all %d trainings; run_meta.json train_wall_s, cost.peak_*; val_record.json wall_s, n_gaussians)" % len(runs), "",
           "| method | n | train s mean (min-max) | eval s mean | train+eval min | peak alloc / reserved MB | Gaussians mean | params per frame | total (fr1 / fr3 clean) |",
           "|---|---|---|---|---|---|---|---|---|"]
    for meth in METHODS:
        if meth not in J["cost"]:
            continue
        c, p = J["cost"][meth], J["params"][meth]
        md.append("| %s | %d | %.0f (%.0f-%.0f) | %.0f | %.1f | %.0f / %.0f | %.0fk | %d%s | %d / %d |" % (
            meth, c["n"], c["train_s_mean"], c["train_s_min"], c["train_s_max"], c["eval_s_mean"], c["train_eval_min_mean"],
            c["peak_alloc_mb_max"], c["peak_res_mb_max"], c["gaussians_mean"] / 1e3, p["per_frame"], " + 1 global" if p["global"] else "",
            p["total_clean"]["fr1"], p["total_clean"]["fr3"]))
    md += ["", "blur model / main, mean training time: %.2f; re-scores: %d, eval %.0f s mean (%.0f-%.0f); n_train clean fr1 %s, fr3 %s" % (
        J["cost"]["blur_over_main_train"], J["cost"]["rescore"]["n"], J["cost"]["rescore"]["eval_s_mean"], J["cost"]["rescore"]["min"],
        J["cost"]["rescore"]["max"], J["params"]["n_train_clean"]["fr1"], J["params"]["n_train_clean"]["fr3"])]
    (DST / "s06_tables.md").write_text("\n".join(md) + "\n")
    print("wrote", DST / "s06_tables.json", DST / "s06_tables.md")


if __name__ == "__main__":
    main()
