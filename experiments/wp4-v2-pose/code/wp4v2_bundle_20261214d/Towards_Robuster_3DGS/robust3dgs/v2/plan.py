"""EXPERIMENT_TRACKER.md -> plan rows of the WP4 v2 queue (plan §4, §7).  Pure Python 3.8, no Nerfstudio import.

Each tracker row becomes one plan row with the derived fields the queue needs: action (prep | smoke | lambda | rescore |
train | test), segment (s03 | s04 | s05 | s06 | test), bundle (v2 | r1), the v2 method, run suffix, run length,
lambda override (smokes), curve flag, conditional flag, output folder (relative to OUT) and, for re-scores, the stored
round-1 / WP2 metrics file of the reuse inventory (E1-4 recompute check).
"""
from __future__ import annotations

import csv
import re
from typing import Dict, List

SEGMENTS = ["s03", "s04", "s05", "s06", "test"]
FIELDS = ["id", "segment", "exp", "action", "scene", "cond", "cond_base", "k", "method", "bundle", "v2_method", "run_suffix",
          "max_iters", "lam", "curve", "conditional", "source", "ref_metrics", "run_rel", "out_dir", "notes"]
#: tracker counts per segment and action (plan §4, §7; tracker "Counts")
EXPECTED = {"s03": {"prep": 1, "smoke": 14, "lambda": 1, "rescore": 1, "train": 1},
            "s04": {"train": 8},
            "s05": {"train": 35, "rescore": 55},
            "s06": {"prep": 4, "train": 96},
            "test": {"test": 1}}
EXPECTED_S06_UNCONDITIONAL_TRAIN = 72
EXPECTED_TEST_MODELS_MAX = 196
SMOKE = {  # tracker label -> (bundle, method, run suffix, lambda override, curve)
    "H_r1ref": ("r1", "so3hi_exp_linear", "_smoke_r1ref", "", 0),
    "H": ("v2", "H", "_smoke", "", 1), "H_rerun": ("v2", "H", "_smoke_rerun", "", 1),
    "HE_lambda0": ("v2", "HE", "_smoke_lambda0", "0", 0), "HE": ("v2", "HE", "_smoke", "1", 0),
    "L": ("v2", "L", "_smoke", "", 1), "S": ("v2", "S", "_smoke", "", 1), "D": ("v2", "D", "_smoke", "", 1),
    "LE": ("v2", "LE", "_smoke", "1", 0), "SE": ("v2", "SE", "_smoke", "1", 0), "DE": ("v2", "DE", "_smoke", "1", 0),
    "DOFrot": ("v2", "DOFrot", "_smoke", "", 1), "DOFtrans": ("v2", "DOFtrans", "_smoke", "", 1),
    "fixed": ("v2", "fixed", "_smoke", "", 0)}
SMOKE_ITERS, LAMBDA_ITERS, FULL_ITERS = 200, 300, 30000


def parse_tracker(path) -> List[Dict[str, str]]:
    rows = []
    for line in open(path, encoding="utf-8"):
        if not re.match(r"^\| T\d{3} \|", line):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) != 11:
            raise ValueError("tracker row with %d columns: %s" % (len(c), line))
        rows.append(dict(zip(["id", "stage", "exp", "scene", "cond", "k", "method", "source", "est", "status", "notes"], c)))
    return rows


def cond_base(folder: str, k: str) -> str:
    m = re.match(r"^(.*)_k(\d)$", folder)
    return m.group(1) if m and m.group(2) == k else folder


def derive(t: Dict[str, str], inventory: Dict[str, str]) -> Dict[str, str]:
    cond = t["cond"].strip("`")
    r = {"id": t["id"], "segment": t["stage"], "exp": t["exp"], "scene": t["scene"], "cond": cond, "k": t["k"],
         "method": t["method"], "bundle": "v2", "v2_method": "", "run_suffix": "", "max_iters": "", "lam": "", "curve": "0",
         "conditional": "1" if "only if" in t["source"] + t["notes"] else "0", "source": "", "ref_metrics": "",
         "run_rel": "", "out_dir": "", "notes": t["notes"]}
    exp = t["exp"]
    base = cond_base(cond, t["k"])
    r["cond_base"] = base
    if exp == "prep":
        r["action"] = "prep"
    elif exp == "test":
        r["action"] = "test"
    elif exp == "smoke":
        b, m, suf, lam, curve = SMOKE[t["method"]]
        rid = "%s_k%s_%s%s" % (base, t["k"], m, suf)
        r.update(action="smoke", bundle=b, v2_method=m, run_suffix=suf, lam=lam, curve=str(curve), max_iters=str(SMOKE_ITERS),
                 run_rel="smoke/%s/runs/%s" % (t["scene"], rid), out_dir="smoke/%s/runs/%s/eval_v2" % (t["scene"], rid))
    elif exp == "lambda":
        rid = "%s_k%s_H_lambda300" % (base, t["k"])
        r.update(action="lambda", v2_method="H", run_suffix="_lambda300", max_iters=str(LAMBDA_ITERS),
                 run_rel="lambda/%s/runs/%s" % (t["scene"], rid), out_dir="lambda")
    elif exp.startswith("exp1"):
        src = t["source"].split("reuse:", 1)[1].strip()
        rid = src.rstrip("/").split("/")[-2] if re.search(r"/a\d+$", src) else src.rstrip("/").split("/")[-1]
        if src not in inventory:
            raise ValueError("%s: source %s is not in the reuse inventory" % (t["id"], src))
        r.update(action="rescore", source=src, ref_metrics=inventory[src], out_dir="e1/%s/%s/eval_v2" % (t["scene"], rid))
    else:
        m = t["method"]
        rid = "%s_k%s_%s" % (base, t["k"], m)
        curve = "curve run" in t["notes"] or "snapshots" in t["notes"]
        r.update(action="train", v2_method=m, max_iters=str(FULL_ITERS), curve="1" if curve else "0",
                 run_rel="%s/runs/%s" % (t["scene"], rid), out_dir="%s/runs/%s/eval_v2" % (t["scene"], rid))
    return r


def read_inventory(path) -> Dict[str, str]:
    """reuse_inventory.tsv: run_dir -> stored val_metrics.json of round 1 / WP2 (empty if none)."""
    with open(path, newline="") as fh:
        return {x["run_dir"]: x["eval_val_metrics"] for x in csv.DictReader(fh, delimiter="\t")}


def make_plan(tracker, inventory) -> List[Dict[str, str]]:
    return [derive(t, read_inventory(inventory)) for t in parse_tracker(tracker)]


def counts(rows) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {s: {} for s in SEGMENTS}
    for r in rows:
        out[r["segment"]][r["action"]] = out[r["segment"]].get(r["action"], 0) + 1
    return out


def test_models(rows) -> List[Dict[str, str]]:
    """Every non-smoke model of the round (plan §4.7): trainings of s03-s06 (conditional ones included = maximum) and
    the E1 re-scores."""
    return [r for r in rows if r["action"] in ("train", "rescore")]


def check_counts(rows) -> List[str]:
    """Differences between the plan and the tracker counts (empty = equal)."""
    bad = []
    c = counts(rows)
    for seg, want in EXPECTED.items():
        if c.get(seg) != want:
            bad.append("%s: %s, expected %s" % (seg, c.get(seg), want))
    s06 = sum(1 for r in rows if r["segment"] == "s06" and r["action"] == "train" and r["conditional"] == "0")
    if s06 != EXPECTED_S06_UNCONDITIONAL_TRAIN:
        bad.append("s06 unconditional trainings %d, expected %d" % (s06, EXPECTED_S06_UNCONDITIONAL_TRAIN))
    n = len(test_models(rows))
    if n != EXPECTED_TEST_MODELS_MAX:
        bad.append("test models %d, expected %d" % (n, EXPECTED_TEST_MODELS_MAX))
    ids = [r["id"] for r in rows]
    if ids != ["T%03d" % i for i in range(1, len(rows) + 1)] or len(rows) != 217:
        bad.append("tracker ids are not T001..T217")
    return bad


def write_plan(rows, path) -> None:
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
