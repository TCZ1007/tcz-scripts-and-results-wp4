"""Gate G1 (DECISIONS K1, JC1; EXPERIMENT_PLAN §5.1), frozen in s02 before any experiment-1 score exists.

    python -m robust3dgs.v3.g1 --exp1-root <wp4v3/outputs/exp1> --out <wp4v3/outputs/exp1/g1.json>

Inputs: the 12 historical H models fr1/fr3 x k1, k2 x {Clean, Rotation L5, Translation L5}; per model the scorer's
completed score <exp1-root>/<scene>/<run_id>/eval_v3/val_summary.json (written last by exp1_score: marks a complete
score) and its per-view table val_metrics.json.  Per model and branch b in {T, R}: Delta_b = mean over the val views of
per-view PSNR(b) - PSNR(U) (neutral exposure, full image).  R falls back to T by E2 and is then used as such: when the
summary says R_fallback_T, Delta_R := Delta_T (the per-view |R - T| of the render is recorded, not used).
Per (scene, condition): median over {k1, k2} (= mean of the two).
G1 = true iff there is a condition c in {Clean, Rotation L5, Translation L5} such that in fr1 AND in fr3:
median(R - U) >= 0.3 dB OR median(T - U) >= 0.3 dB (per scene either branch; unrounded; >= inclusive).
Validity (fail closed): every one of the 12 models must have both files, summary run_id / method H / split val /
branches U, T, R, S / checks_pass true / n_views = metrics' view list, each branch's per-view table on exactly that view
list, finite PSNR, and the summary's dpsnr_vs_U equal to the value recomputed from the table (|diff| <= 1e-9 dB, a
consistency check of the two files of one scorer run).  If any model is invalid, G1 is NOT decided: "G1" = null,
"decided" = false, every problem listed, exit code 3 (the JSON is still written for the audit).
The other 12 H models (Scale L4, Yaw L4, Exposure L5) are scored but not read here (names listed only).
Output: per model the two input files (path, sha256), summary fields used, per-view differences, Delta_T / Delta_R;
per cell the medians and which branch meets; per condition both_scenes; G1, decided, fired_conditions, rule, script sha.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

THRESHOLD_DB = 0.3
CONDITIONS = {"Clean": {"fr1": "fr1_clean", "fr3": "fr3_clean"},
              "Rotation L5": {"fr1": "fr1_pose_rot_7p34deg", "fr3": "fr3_pose_rot_4p44deg"},
              "Translation L5": {"fr1": "fr1_pose_trans_7p46cm", "fr3": "fr3_pose_trans_12p6cm"}}
NOT_IN_G1 = {"Scale L4": {"fr1": "fr1_drift_scale_1p62pct", "fr3": "fr3_drift_scale_1p15pct"},
             "Yaw L4": {"fr1": "fr1_drift_yaw_0p165degpm", "fr3": "fr3_drift_yaw_0p0981degpm"},
             "Exposure L5": {"fr1": "fr1_exposure_1p27ev", "fr3": "fr3_exposure_1p19ev"}}
SCENES = ("fr1", "fr3")
SEEDS = (1, 2)
BRANCHES = ("U", "T", "R", "S")
SUMMARY_CONSISTENCY_DB = 1e-9         # summary vs metrics of the same scorer run (same floats, different summation)
RULE = ("G1 = exists c in {Clean, Rotation L5, Translation L5}: for fr1 and fr3: median_k(R-U) >= 0.3 dB or "
        "median_k(T-U) >= 0.3 dB; Delta = mean over val views of per-view PSNR(b) - PSNR(U); median over k1, k2 = mean")


def run_id(cond_base: str, k: int) -> str:
    return "%s_k%d_H" % (cond_base, k)


def model_deltas(eval_dir: Path, rid: str):
    """(record, list of problems) of one model; problems empty = valid.  Never raises on file content: every missing,
    unreadable, mistyped or inconsistent input becomes a problem (G1 then not decided)."""
    sp, mp = eval_dir / "val_summary.json", eval_dir / "val_metrics.json"
    rec = {"summary": {"path": str(sp)}, "metrics": {"path": str(mp)}}
    probs, docs = [], {}
    for key, path in (("summary", sp), ("metrics", mp)):              # each present file is hashed on its own
        if not path.exists():
            probs.append("%s file missing: %s" % (key, path))
            continue
        try:
            raw = path.read_bytes()
            rec[key]["sha256"] = hashlib.sha256(raw).hexdigest()
            docs[key] = json.loads(raw)
        except (OSError, ValueError) as e:
            probs.append("%s file unreadable: %r" % (key, e))
    if probs:
        return rec, probs
    try:
        return _validate(docs["summary"], docs["metrics"], rid, rec)
    except (AttributeError, KeyError, OverflowError, TypeError, ValueError) as e:   # wrong JSON types / schema
        return rec, ["score file schema: %s: %s" % (type(e).__name__, e)]


def _validate(summ: dict, met: dict, rid: str, rec: dict):
    probs = []
    if not isinstance(summ, dict) or not isinstance(met, dict):
        raise TypeError("top level is not an object")
    views, brs = met.get("views"), met.get("branches")
    if not isinstance(views, list) or not all(isinstance(v, str) for v in views) or not isinstance(brs, dict):
        raise TypeError("metrics views must be a list of names and branches an object")
    used = {k: summ.get(k) for k in ("run_id", "method", "split", "branches", "n_views", "checks_pass", "checks_failed",
                                     "R_fallback_T")}
    rec["summary_fields"] = used
    if used["run_id"] != rid:
        probs.append("summary run_id %r != %r" % (used["run_id"], rid))
    if used["method"] != "H":
        probs.append("summary method %r != 'H'" % used["method"])
    if used["split"] != "val" or met.get("split") != "val":
        probs.append("split is not val (summary %r, metrics %r)" % (used["split"], met.get("split")))
    if not isinstance(used["branches"], list) or sorted(map(str, used["branches"])) != sorted(BRANCHES) \
            or len(used["branches"]) != len(BRANCHES):
        probs.append("summary branches %r != %r" % (used["branches"], list(BRANCHES)))
    if used["checks_pass"] is not True:
        probs.append("scorer checks failed: %r" % (used["checks_failed"],))
    if not isinstance(used["R_fallback_T"], bool):
        probs.append("summary R_fallback_T missing")
    if not views or len(set(views)) != len(views) or used["n_views"] != len(views):
        probs.append("view list empty, duplicated or != summary n_views (%r vs %d)" % (used["n_views"], len(views)))
    for b in BRANCHES:                                                 # every branch the scorer wrote, S included
        if not isinstance(brs.get(b), dict) or sorted(brs[b].keys()) != sorted(views):
            probs.append("branch %s missing or its view set differs from the view list" % b)
    if probs:
        return rec, probs
    per = {}
    for b in BRANCHES:
        vals = [brs[b][v]["psnr"] for v in views]
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in vals):
            raise TypeError("branch %s: per-view psnr is not a number" % b)
        per[b] = [float(x) for x in vals]
    bad = [b for b in BRANCHES if not all(math.isfinite(x) for x in per[b])]
    if bad:
        return rec, ["non-finite per-view PSNR in branch %s" % ", ".join(bad)]
    for b in ("T", "R"):
        d = [x - u for x, u in zip(per[b], per["U"])]
        rec["per_view_%s_minus_U" % b] = d
        rec["delta_%s_render_db" % b] = float(np.mean(d))
        sb = summ.get(b)
        sv = sb.get("dpsnr_vs_U") if isinstance(sb, dict) else None
        if not isinstance(sv, (int, float)) or isinstance(sv, bool) or not math.isfinite(sv) \
                or abs(sv - rec["delta_%s_render_db" % b]) > SUMMARY_CONSISTENCY_DB:
            probs.append("summary %s.dpsnr_vs_U %r != recomputed %r" % (b, sv, rec["delta_%s_render_db" % b]))
    rec["n_views"] = len(views)
    rec["R_fallback_T"] = used["R_fallback_T"]
    rec["max_abs_R_minus_T_render_db"] = float(max(abs(r - t) for r, t in zip(per["R"], per["T"])))
    rec["delta_T_db"] = rec["delta_T_render_db"]
    rec["delta_R_db"] = rec["delta_T_render_db"] if used["R_fallback_T"] else rec["delta_R_render_db"]   # E2
    return rec, probs


def evaluate(exp1_root: Path) -> dict:
    models, cells, problems = {}, {}, []
    for cname, bases in CONDITIONS.items():
        cells[cname] = {}
        for sc in SCENES:
            vals = {"T": [], "R": []}
            for k in SEEDS:
                rid = run_id(bases[sc], k)
                rec, probs = model_deltas(exp1_root / sc / rid / "eval_v3", rid)
                models[rid] = {"scene": sc, "condition": cname, "k": k, "inputs": rec, "problems": probs}
                problems.extend({"run_id": rid, "problem": p} for p in probs)
                if not probs:
                    vals["T"].append(rec["delta_T_db"])
                    vals["R"].append(rec["delta_R_db"])
            if len(vals["T"]) == len(SEEDS):
                mT, mR = float(np.median(vals["T"])), float(np.median(vals["R"]))
                cell = {"median_T_minus_U_db": mT, "median_R_minus_U_db": mR,
                        "meets_T": mT >= THRESHOLD_DB, "meets_R": mR >= THRESHOLD_DB}
                cell["meets"] = bool(cell["meets_T"] or cell["meets_R"])
            else:
                cell = {"median_T_minus_U_db": None, "median_R_minus_U_db": None, "meets_T": None, "meets_R": None,
                        "meets": None}
            cells[cname][sc] = cell
        ms = [cells[cname][sc]["meets"] for sc in SCENES]
        cells[cname]["both_scenes"] = None if any(m is None for m in ms) else bool(all(ms))
    decided = not problems
    fired = [c for c in CONDITIONS if cells[c]["both_scenes"]] if decided else []
    return {"G1": (bool(fired) if decided else None), "decided": decided, "fired_conditions": fired,
            "rule": RULE, "threshold_db": THRESHOLD_DB, "conditions": cells, "models": models, "problems": problems,
            "not_in_g1_run_ids": sorted(run_id(b[sc], k) for b in NOT_IN_G1.values() for sc in SCENES for k in SEEDS),
            "consequence": "G1 true -> s07 trains experiment 2 and the known-start Robust; false -> s07 skipped, "
                           "only S-branch predictions are reported; null (not decided) -> stop, fix the inputs"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exp1-root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    doc = evaluate(a.exp1_root)
    doc["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(a.out) + ".tmp")
    with open(tmp, "w") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
    tmp.replace(a.out)
    for c in CONDITIONS:
        print("%-15s %s" % (c, "  ".join("%s T %s R %s" % (sc, doc["conditions"][c][sc]["median_T_minus_U_db"],
                                                         doc["conditions"][c][sc]["median_R_minus_U_db"]) for sc in SCENES)))
    for pr in doc["problems"]:
        print("INVALID %s: %s" % (pr["run_id"], pr["problem"]))
    if not doc["decided"]:
        print("G1 NOT DECIDED (%d problems)" % len(doc["problems"]))
        return 3
    print("G1 = %s  (fired: %s)" % (doc["G1"], ", ".join(doc["fired_conditions"]) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
