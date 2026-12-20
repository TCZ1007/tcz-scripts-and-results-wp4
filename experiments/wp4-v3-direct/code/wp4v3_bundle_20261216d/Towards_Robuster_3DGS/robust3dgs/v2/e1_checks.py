"""E1 checks over all re-scores (plan §3.1 E1-4, E1-5; DECISIONS E1-4, E1-5, E1-6).  No GPU.

    python -m robust3dgs.v2.e1_checks --plan <OUT>/plan.tsv --out-root <OUT> --out e1_checks.json

Per re-scored model: the scorer's own checks (recompute <= 0.02 dB per view, depth identity, train-camera check,
exposure-interpolation consistency, no-exposure identity).  Negative controls on clean (run mean |diff| <= 0.02 dB):
fixed all six pairs; exp_linear P10-P00 and P11-P01; so3hi P01-P00 and P11-P10.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

TOL_DB = 0.02
NEG_PAIRS = {"fixed": ["P01-P00", "P10-P00", "P11-P00", "P10-P01", "P11-P01", "P11-P10"],
             "exp_linear": ["P10-P00", "P11-P01"], "so3hi": ["P01-P00", "P11-P10"]}


def control_kind(method_label: str):
    m = method_label.split("(")[0]
    return m if m in NEG_PAIRS else None


N_MODELS = 56                          # 24 H (round 1) + 24 fixed (WP2) + 8 negative-control models (plan §3.1)
CONTROL_SET = {(sc, k, kind) for sc in ("fr1", "fr3") for k in ("0", "1") for kind in NEG_PAIRS}   # 12 clean controls


def evaluate(rows, read, n_models=N_MODELS, control_set=CONTROL_SET):
    """rows: plan rows of the re-scores; read(row) -> (summary, record).  Returns the check document.  Complete only if
    every row has a passing score, there are ``n_models`` distinct models and exactly the control set."""
    per, neg, missing = [], [], []
    for r in rows:
        try:
            s, rec = read(r)
        except (OSError, ValueError, KeyError) as e:
            missing.append({"id": r["id"], "error": repr(e)})
            continue
        chk = rec["checks"]
        item = {"id": r["id"], "scene": r["scene"], "cond": r["cond"], "k": r["k"], "method": r["method"],
                "scorer_checks_pass": s["checks_pass"], "failed": s.get("checks_failed", []),
                "recompute": chk.get("recompute"), "depth_identity_worst_m": chk["depth_identity"]["worst_m"]}
        if "recompute" not in chk:
            item["failed"] = item["failed"] + ["recompute missing"]
            item["scorer_checks_pass"] = False
        per.append(item)
        kind = control_kind(r["method"])
        if kind and r["cond"].endswith("_clean"):
            d = {p: s["psnr_differences"][p] for p in NEG_PAIRS[kind]}
            neg.append({"id": r["id"], "scene": r["scene"], "k": r["k"], "kind": kind, "diffs_db": d,
                        "pass": all(abs(v) <= TOL_DB for v in d.values())})
    ids = [r["id"] for r in rows]
    got = [(x["scene"], str(x["k"]), x["kind"]) for x in neg]
    complete = {"rows": len(rows), "distinct_rows": len(set(ids)), "expected_models": n_models, "missing_scores": missing,
                "controls_missing": sorted(control_set - set(got)), "controls_unexpected": sorted(set(got) - control_set),
                "controls_duplicated": sorted({g for g in got if got.count(g) > 1})}
    complete["pass"] = (len(rows) == n_models and len(set(ids)) == n_models and not missing and
                        not complete["controls_missing"] and not complete["controls_unexpected"] and not complete["controls_duplicated"])
    return {"tolerance_db": TOL_DB, "models": per, "negative_controls": neg, "completeness": complete,
            "pass": complete["pass"] and all(x["scorer_checks_pass"] for x in per) and all(x["pass"] for x in neg),
            "n_models": len(per), "n_controls": len(neg)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out-root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with open(a.plan, newline="") as fh:
        rows = [r for r in csv.DictReader(fh, delimiter="\t") if r["action"] == "rescore"]

    def read(r):
        d = os.path.join(a.out_root, r["out_dir"])
        return json.load(open(os.path.join(d, "val_summary.json"))), json.load(open(os.path.join(d, "val_record.json")))

    doc = evaluate(rows, read)
    with open(a.out, "w") as fh:
        json.dump(doc, fh, indent=1)
    print("E1 checks: %d models, %d negative controls: %s" % (doc["n_models"], doc["n_controls"], "PASS" if doc["pass"] else "FAIL"))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
