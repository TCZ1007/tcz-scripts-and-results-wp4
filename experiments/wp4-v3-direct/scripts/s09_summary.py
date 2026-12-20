"""s09 summary tables (CPU): collects the four test tables made by the s09_* copies of the val table scripts, puts the
val values next to them (read only), and adds the val-vs-test agreement table and spot checks.  Nothing is decided here:
test is report-only, every verdict / gate / threshold / choice stands on val (DECISIONS S4).

    python s09_summary.py -> outputs/test/s09_test_tables.{json,md}, outputs/test/s09_spot.json

Inputs (sha256 recorded): test  outputs/test/tables/exp1/s03_tables.json, outputs/test/s06/s06_tables.json,
outputs/test/s07/s07_tables.json, outputs/test/s07b/s07b_tables.json, R0 <run>/sealed_v3/test_summary.json;
val  outputs/exp1/tables/s03_tables.json, outputs/s06/s06_tables.json, outputs/s07/s07_tables.json,
outputs/s07b/s07b_tables.json, R0 <run>/eval_v3/val_summary.json.
Val-vs-test: every val comparison whose verdict is 成立 (s06, s07, s07b; PSNR and the centre-RMSE metric of the table) ->
its test medians in fr1 and fr3, the test verdict word, and "consistent" = both test scene medians have the val sign.
Centre RMSE uses the training cameras, so its test value equals val by construction (stated per row).
Experiment 1 has no §5.3 verdicts; its G1 inputs (H, medians over k1, k2 of T−U and R−U) are shown on val and test."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s09_common import OUT, R0, TEST, read_json, sha, status, write_json  # noqa: E402
import s07_runs as RL7  # noqa: E402

SRC = {"exp1": (OUT / "exp1" / "tables" / "s03_tables.json", TEST / "tables" / "exp1" / "s03_tables.json"),
       "s06": (OUT / "s06" / "s06_tables.json", TEST / "s06" / "s06_tables.json"),
       "s07": (OUT / "s07" / "s07_tables.json", TEST / "s07" / "s07_tables.json"),
       "s07b": (OUT / "s07b" / "s07b_tables.json", TEST / "s07b" / "s07b_tables.json")}
COND_NAME = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "mixed": "Mixed"}
SOURCES = {}


def rj(p):
    p = Path(p)
    SOURCES[str(p)] = sha(p)
    return read_json(p)


def sgn(x):
    return 0 if x == 0 else (1 if x > 0 else -1)


def fmt(x, n=3, sign=True):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return ("%+.*f" if sign else "%.*f") % (n, x)


def vword(v):
    if v["verdict"] == "不稳定" and v.get("per_scene"):
        return "不稳定 (fr1 %s, fr3 %s)" % (v["per_scene"]["fr1"]["verdict"], v["per_scene"]["fr3"]["verdict"])
    return v["verdict"] + (" (%s)" % v["direction"] if v.get("direction") else "")


def items(name, val, test):
    """(experiment, comparison, condition, metric, val verdict dict, test verdict dict, split-independent?)"""
    out = []
    if name == "s06":
        for key, e in val["comparisons"].items():
            for m in ("psnr", "centre_rmse_cm"):
                out.append((name, e["comparison"], COND_NAME[e["cond"]], m, e[m], test["comparisons"][key][m], m != "psnr"))
    elif name == "s07":
        for key, e in val["comparisons"].items():
            for m in ("psnr", "centre_1on_cm", "centre_all_cm"):
                out.append((name, e["comparison"], COND_NAME[e["cond"]], m, e[m], test["comparisons"][key][m], m != "psnr"))
    elif name == "s07b":
        tk = {(c["comparison"], c["cond"]): c for c in test["comparisons"]}
        for e in val["comparisons"]:
            for m in ("psnr", "centre_rmse_cm"):
                out.append((name, e["comparison"], e["cond"], m, e[m], tk[(e["comparison"], e["cond"])][m], m != "psnr"))
    return out


def view_mean_diff(fa, ba, fb, bb):
    a, b = read_json(fa), read_json(fb)
    assert a["views"] == b["views"]
    return float(np.mean([a["branches"][ba][n]["psnr"] for n in a["views"]]) - np.mean([b["branches"][bb][n]["psnr"] for n in b["views"]]))


def spot(T) -> dict:
    res = []
    # (1) exp1 fr1 Translation L5 k1 H: R - U (test), per view from the scorer metrics file
    m = next(x for x in T["exp1"]["models"] if x["run_id"] == "fr1_pose_trans_7p46cm_k1_H")
    f = OUT / "exp1" / "fr1" / "fr1_pose_trans_7p46cm_k1_H" / "sealed_v3" / "test_metrics.json"
    d = read_json(f)
    x = float(np.mean([d["branches"]["R"][n]["psnr"] - d["branches"]["U"][n]["psnr"] for n in d["views"]]))
    res.append({"what": "exp1 fr1_pose_trans_7p46cm_k1_H R−U (dB, test)", "table": m["R-U"], "recomputed": x, "file": str(f)})
    # (2) s06 robust - nf, fr1 Mixed k3, PSNR (U)
    r = lambda s, rid: OUT / s / "runs" / rid / "sealed_v3" / "test_metrics.json"
    x = view_mean_diff(r("fr1", "fr1_pose_rot_2deg__pose_trans_3cm_k3_robust"), "U", r("fr1", "fr1_pose_rot_2deg__pose_trans_3cm_k3_nf"), "U")
    tv = T["s06"]["comparisons"]["robust-nf|mixed"]["psnr"]["pairs"]["fr1"][0]
    res.append({"what": "s06 robust−nf fr1 Mixed k3 PSNR (dB, test)", "table": tv, "recomputed": x})
    # (3) s07b NF∘R − Robust, fr3 Clean k4, PSNR
    fn = TEST / "s07b" / "fr3" / "fr3_clean_k4_nf" / "eval" / "test_metrics.json"
    x = view_mean_diff(fn, "R", r("fr3", "fr3_clean_k4_robust"), "U")
    c = next(c for c in T["s07b"]["comparisons"] if c["comparison"] == "NF∘R − Robust" and c["cond"] == "Clean")
    res.append({"what": "O12 NF∘R − Robust fr3 Clean k4 PSNR (dB, test)", "table": c["psnr"]["pairs"]["fr3"][1], "recomputed": x})
    # (4) s07 cl - cf, fr1 Rotation L5 k5, PSNR
    x = view_mean_diff(r("fr1", RL7.run_id("fr1", "rot", 5, "cl")), "U", r("fr1", RL7.run_id("fr1", "rot", 5, "cf")), "U")
    res.append({"what": "s07 cl−cf fr1 Rotation L5 k5 PSNR (dB, test)",
                "table": T["s07"]["comparisons"]["cl-cf|rot"]["psnr"]["pairs"]["fr1"][2], "recomputed": x})
    for q in res:
        q["abs_diff"] = abs(q["table"] - q["recomputed"])
    doc = {"spot": res, "tolerance": 1e-9, "pass": all(q["abs_diff"] <= 1e-9 for q in res)}
    write_json(TEST / "s09_spot.json", doc)
    return doc


def main() -> int:
    V, T = {}, {}
    for k, (pv, pt) in SRC.items():
        V[k], T[k] = rj(pv), rj(pt)
    # val-vs-test
    vt = []
    for name in ("s06", "s07", "s07b"):
        for exp, comp, cond, met, v, t, indep in items(name, V[name], T[name]):
            if v["verdict"] != "成立":
                continue
            tm = t.get("medians", {})
            cons = (v.get("sign") is not None and all(s in tm and sgn(tm[s]) == v["sign"] for s in ("fr1", "fr3")))
            vt.append({"experiment": exp, "comparison": comp, "condition": cond, "metric": met, "val_verdict": vword(v),
                       "val_sign": v.get("sign"), "val_medians": v.get("medians"), "test_medians": tm, "test_verdict": vword(t),
                       "test_sign": t.get("sign"), "consistent": bool(cons), "split_independent": indep})
    # exp1 G1 inputs (H, Clean / Rotation L5 / Translation L5)
    g1 = []
    for c in ("Clean", "Rotation L5", "Translation L5"):
        row = {"condition": c}
        for sp, D in (("val", V["exp1"]), ("test", T["exp1"])):
            for s in ("fr1", "fr3"):
                cell = D["cells"]["H|%s|%s" % (s, c)]
                row["%s_%s_T-U" % (sp, s)] = cell["T-U"]["median"]
                row["%s_%s_R-U" % (sp, s)] = cell["R-U"]["median"]
            row["%s_rule_met" % sp] = all(max(row["%s_%s_T-U" % (sp, s)], row["%s_%s_R-U" % (sp, s)]) >= 0.3 for s in ("fr1", "fr3"))
        g1.append(row)
    # R0
    r0 = []
    for s, rid in R0:
        d = OUT / s / "runs" / rid
        st, sv = rj(d / "sealed_v3" / "test_summary.json"), rj(d / "eval_v3" / "val_summary.json")
        r0.append({"run_id": rid, "scene": s, "test_U_psnr": st["U"]["psnr"], "test_P00_psnr": st["P00"]["psnr"],
                   "test_U_ssim": st["U"]["ssim"], "test_U_lpips": st["U"]["lpips"], "test_checks_pass": st["checks_pass"],
                   "val_U_psnr": sv["U"]["psnr"], "val_P00_psnr": sv["P00"]["psnr"]})
    sp = spot(T)
    doc = {"title": "s09 test tables (test，只报告；判定以验证集为准)", "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "code": "wp4v3/scripts/s09_summary.py",
           "note": "Test scored once (DECISIONS S4) after the lock outputs/test/test_lock.json; nothing chosen or changed after "
                   "test. Experiment 1: historical models, poses read back through the old (clean-derived) norm.json metric "
                   "conversion, GT not used to estimate U/T/R/S; their test scores were already seen in v2, so the exp-1 test "
                   "rows are a re-evaluation, not blind (E9). Public TUM test views are reused (:390). Neutral exposure (E8).",
           "val_vs_test": vt, "val_vs_test_summary": {"n": len(vt), "n_consistent": sum(x["consistent"] for x in vt),
                                                      "n_image_metric": sum(not x["split_independent"] for x in vt),
                                                      "n_image_metric_consistent": sum(x["consistent"] for x in vt if not x["split_independent"])},
           "exp1_G1_inputs_val_and_test": g1, "r0": r0, "spot": sp,
           "tables": {k: str(SRC[k][1]) for k in SRC}}
    doc["sources"] = dict(sorted(SOURCES.items()))
    write_json(TEST / "s09_test_tables.json", doc)
    (TEST / "s09_test_tables.md").write_text(render(doc, V, T))
    status("SUMMARY val-vs-test %d/%d consistent (image metrics %d/%d), spot %s" % (
        doc["val_vs_test_summary"]["n_consistent"], len(vt), doc["val_vs_test_summary"]["n_image_metric_consistent"],
        doc["val_vs_test_summary"]["n_image_metric"], "PASS" if sp["pass"] else "FAIL"))
    print(json.dumps(doc["val_vs_test_summary"]), "spot", sp["pass"])
    return 0 if sp["pass"] else 1


def render(doc, V, T) -> str:
    L = ["# " + doc["title"], "", "Generated %s by `scripts/s09_summary.py` from the s09 test tables (copies of the val table "
         "scripts with only the split changed) and the val tables (read only); sources with sha256 in `s09_test_tables.json`. "
         "%s" % (doc["generated"], doc["note"]), "",
         "Full test tables: `s09_exp1_tables.md`, `s09_s06_tables.md`, `s09_s07_tables.md`, `s09_s07b_tables.md` (same layout as "
         "the val tables).", ""]
    L += ["## 1. Val vs test: every comparison 成立 on val", "",
          "Consistent = both test scene medians have the val sign. Centre RMSE (training cameras) does not depend on the split: "
          "its test value equals val by construction.", "",
          "| Experiment | Comparison | Condition | Metric | Val verdict | Val medians fr1 / fr3 | Test medians fr1 / fr3 | Test verdict (report only) | Consistent |",
          "|---|---|---|---|---|---|---|---|---|"]
    for x in doc["val_vs_test"]:
        vm, tm = x["val_medians"], x["test_medians"]
        L.append("| %s | %s | %s | %s%s | %s | %s / %s | %s / %s | %s | %s |" % (
            x["experiment"], x["comparison"], x["condition"], x["metric"], " (split-indep.)" if x["split_independent"] else "",
            x["val_verdict"], fmt(vm.get("fr1")), fmt(vm.get("fr3")), fmt(tm.get("fr1")), fmt(tm.get("fr3")), x["test_verdict"],
            "yes" if x["consistent"] else "**no**"))
    s = doc["val_vs_test_summary"]
    L += ["", "%d of %d rows consistent; image metric (PSNR) rows: %d of %d." % (s["n_consistent"], s["n"], s["n_image_metric_consistent"],
                                                                              s["n_image_metric"]), ""]
    L += ["## 2. Main experiment 3a (s06), PSNR (U): test verdict words (test，只报告；判定以验证集为准)", "",
          "| Comparison | Condition | Val medians fr1 / fr3 (dB) | Val verdict | Test pairs fr1 (k3,k4,k5) | Test pairs fr3 | Test medians fr1 / fr3 (dB) | Test verdict |",
          "|---|---|---|---|---|---|---|---|"]
    for key, e in T["s06"]["comparisons"].items():
        v, t = V["s06"]["comparisons"][key]["psnr"], e["psnr"]
        L.append("| %s | %s | %s / %s | %s | %s | %s | %s / %s | %s |" % (
            e["comparison"], COND_NAME[e["cond"]], fmt(v["medians"]["fr1"]), fmt(v["medians"]["fr3"]), vword(v),
            ", ".join(fmt(x) for x in t["pairs"]["fr1"]), ", ".join(fmt(x) for x in t["pairs"]["fr3"]),
            fmt(t["medians"]["fr1"]), fmt(t["medians"]["fr3"]), vword(t)))
    L += ["", "Clean 保持 on test (report only): " + "; ".join(
        "%s: %s" % (e["comparison"], "yes" if e["keep_clean"]["keep"] else "no")
        for key, e in T["s06"]["comparisons"].items() if "keep_clean" in e) + ".", ""]
    L += ["## 3. Experiment 2 (s07), PSNR: test verdict words", "",
          "| Comparison | Condition | Val medians fr1 / fr3 | Val verdict | Test medians fr1 / fr3 | Test verdict |", "|---|---|---|---|---|---|"]
    for key, e in T["s07"]["comparisons"].items():
        v, t = V["s07"]["comparisons"][key]["psnr"], e["psnr"]
        L.append("| %s | %s | %s / %s | %s | %s / %s | %s |" % (e["comparison"], COND_NAME[e["cond"]], fmt(v["medians"]["fr1"]),
                                                             fmt(v["medians"]["fr3"]), vword(v), fmt(t["medians"]["fr1"]),
                                                             fmt(t["medians"]["fr3"]), vword(t)))
    L += ["", "## 4. 补充分析 O12 (s07b), PSNR: test verdict words", "",
          "| Comparison | Condition | Val medians fr1 / fr3 | Val verdict | Test medians fr1 / fr3 | Test verdict |", "|---|---|---|---|---|---|"]
    tk = {(c["comparison"], c["cond"]): c for c in T["s07b"]["comparisons"]}
    for e in V["s07b"]["comparisons"]:
        v, t = e["psnr"], tk[(e["comparison"], e["cond"])]["psnr"]
        L.append("| %s | %s | %s / %s | %s | %s / %s | %s |" % (e["comparison"], e["cond"], fmt(v["medians"]["fr1"]), fmt(v["medians"]["fr3"]),
                                                             vword(v), fmt(t["medians"]["fr1"]), fmt(t["medians"]["fr3"]), vword(t)))
    L += ["", "## 5. Experiment 1 (historical models; re-evaluation, not blind, E9): G1 inputs on val and test (H, medians over k1, k2; dB)", "",
          "G1 was decided on val (`outputs/exp1/g1.json`, true); the test columns are report only.", "",
          "| Condition | val fr1 T−U / R−U | val fr3 T−U / R−U | rule met (val) | test fr1 T−U / R−U | test fr3 T−U / R−U | rule met (test, report) |",
          "|---|---|---|---|---|---|---|"]
    for r in doc["exp1_G1_inputs_val_and_test"]:
        L.append("| %s | %s / %s | %s / %s | %s | %s / %s | %s / %s | %s |" % (
            r["condition"], fmt(r["val_fr1_T-U"]), fmt(r["val_fr1_R-U"]), fmt(r["val_fr3_T-U"]), fmt(r["val_fr3_R-U"]),
            "yes" if r["val_rule_met"] else "no", fmt(r["test_fr1_T-U"]), fmt(r["test_fr1_R-U"]), fmt(r["test_fr3_T-U"]),
            fmt(r["test_fr3_R-U"]), "yes" if r["test_rule_met"] else "no"))
    L += ["", "Experiment-1 scene medians on test (dB; historical model, re-evaluation):", "",
          "| Method | Condition | fr1 T−U | fr1 R−U | fr1 S−U | fr1 R−T | fr1 R−P00 | fr3 T−U | fr3 R−U | fr3 S−U | fr3 R−T | fr3 R−P00 |",
          "|---|---|" + "---:|" * 10]
    for m in ("H", "HE", "fixed"):
        for c in ("Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4", "Exposure L5"):
            v = []
            for s in ("fr1", "fr3"):
                cell = T["exp1"]["cells"]["%s|%s|%s" % (m, s, c)]
                v += [fmt(cell[k]["median"], 2) for k in ("T-U", "R-U", "S-U", "R-T", "R-P00")]
            L.append("| %s | %s | %s |" % (m, c, " | ".join(v)))
    L += ["", "## 6. R0 (s05; nf k1, new protocol; report only)", "",
          "| Run | test U PSNR | test P00 PSNR | test U SSIM | test U LPIPS | val U PSNR | val P00 PSNR |", "|---|---|---|---|---|---|---|"]
    for r in doc["r0"]:
        L.append("| %s | %.3f | %.3f | %.4f | %.4f | %.3f | %.3f |" % (r["run_id"], r["test_U_psnr"], r["test_P00_psnr"], r["test_U_ssim"],
                                                                     r["test_U_lpips"], r["val_U_psnr"], r["val_P00_psnr"]))
    L += ["", "## 7. Spot checks (table number vs the raw test score files; tolerance 1e-9)", "",
          "| Number | Table | Recomputed | abs diff |", "|---|---|---|---|"]
    for q in doc["spot"]["spot"]:
        L.append("| %s | %.12f | %.12f | %.1e |" % (q["what"], q["table"], q["recomputed"], q["abs_diff"]))
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    sys.exit(main())
