#!/usr/bin/env python3
"""s12 (audit A13-2): independent precondition check of every val record that the step tables use (local, CPU, stdlib).

The step-table scripts (s03/s06/s07/s07b) read the per-run val records but do not all stop on a failed precondition.
This script checks, independently of them, for every model/run listed in the step tables:
  1. the val summary exists in remote-mirror/outputs (synced from tool wp4v3/outputs), split == "val";
  2. n_views == the split size of its scene (fr1 36, fr3 31; refine-logs/SOURCE_FACTS.md); the per-view metric file
     lists that many distinct views, the same view set for every record of the scene, and every rendered branch holds
     exactly these views (none missing, none extra);
  3. checks_pass is true and checks_failed (if present) is empty;
  4. every number in the summary and in the per-view metric file is finite, and no field is None (no record of the
     276 holds a None; any None, NaN or inf fails);
  5. every branch PSNR the step table holds (U, and T / R / S where present) equals the summary's value
     (|diff| <= 1e-9; for O12 the U of the summary is its `U_s06` copy of the s06 score).
It changes no file except refine-logs/orchestration/s12_preconditions.json (and, with --negative,
s12_preconditions_negative.json). --negative runs in-memory mutations
(wrong view count, NaN, checks_pass false, table PSNR changed, missing file) and requires each to be caught.

    python3 scripts/s12_preconditions.py [--negative]
"""
import argparse
import copy
import json
import math
import sys
from pathlib import Path

if not __debug__:
    sys.exit("s12_preconditions.py: do not run with python -O")

ROOT = Path(__file__).resolve().parent.parent
RL = ROOT / "refine-logs"
O = ROOT / "remote-mirror" / "outputs"
OUT = RL / "orchestration" / "s12_preconditions.json"
NV = {"fr1": 36, "fr3": 31}
TOOL_O = "/home/ryan/ws/vamr/wp4v3/outputs/"


def J(p):
    return json.loads(Path(p).read_text())


def nonfinite(x, path="", out=None):
    out = [] if out is None else out
    if x is None:
        out.append(path + "=None")
        return out
    if isinstance(x, bool) or isinstance(x, str):
        return out
    if isinstance(x, (int, float)):
        if not math.isfinite(x):
            out.append(path)
        return out
    if isinstance(x, dict):
        for k, v in x.items():
            nonfinite(v, "%s.%s" % (path, k), out)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            nonfinite(v, "%s[%d]" % (path, i), out)
    return out


def items():
    """(step, run_id, scene, summary path, metrics path, {branch: table PSNR})"""
    out = []
    s03 = J(RL / "s03_tables.json")
    for m in s03["models"]:
        sp = Path(m["sources"]["val_summary.json"][0].replace(TOOL_O, str(O) + "/"))
        mp = Path(m["sources"]["val_metrics.json"][0].replace(TOOL_O, str(O) + "/"))
        # fixed models render U only (T = R = S = U by construction, E6): compare the rendered branches
        u = {b: m[b]["psnr"] for b in m["rendered_branches"] if isinstance(m.get(b), dict) and "psnr" in m[b]}
        out.append(("s03", m["run_id"], m["scene"], sp, mp, u))
    for r in J(RL / "s06_tables.json")["runs"]:
        d = O / r["scene"] / "runs" / r["run_id"] / "eval_v3"
        out.append(("s06", r["run_id"], r["scene"], d / "val_summary.json", d / "val_metrics.json", {"U": r["U_psnr"]}))
    for rid, r in J(RL / "s07_tables.json")["runs"].items():
        d = O / r["scene"] / "runs" / rid / "eval_v3"
        out.append(("s07", rid, r["scene"], d / "val_summary.json", d / "val_metrics.json", {"U": r["psnr"]}))
    for m in J(RL / "s07b_tables.json")["models"]:
        d = O / "s07b" / m["scene"] / m["run_id"] / "eval"
        out.append(("s07b", m["run_id"], m["scene"], d / "val_summary.json", d / "val_metrics.json",
                    {b: v["psnr"] for b, v in m["branches"].items() if isinstance(v, dict) and "psnr" in v}))
    return out


def n_metric_views(mt):
    v = mt.get("views")
    if isinstance(v, list):
        return len(v)
    if isinstance(v, dict):
        return len(v)
    return None


def view_problems(scene, met, canon):
    """view list complete, unique, equal to the scene's view set, and every branch covers exactly these views"""
    f = []
    v = met.get("views")
    if not isinstance(v, list):
        return ["views is not a list"]
    if len(set(v)) != len(v):
        f.append("duplicate view names")
    if canon.get(scene) is not None and set(v) != canon[scene]:
        f.append("view set differs from the scene's view set")
    br = met.get("branches")
    if not isinstance(br, dict) or not br:
        f.append("no per-branch metrics")
    else:
        for b, per in br.items():
            if not isinstance(per, dict) or set(per) != set(v) or len(per) != len(v):
                f.append("branch %s does not hold exactly the listed views" % b)
    return f


CANON = {}


def check_one(it, summ, met):
    step, rid, scene, sp, mp, u_tab = it
    f = []
    if summ is None:
        return ["%s %s: val summary missing (%s)" % (step, rid, sp)]
    if met is None:
        f.append("%s %s: val metrics missing (%s)" % (step, rid, mp))
    if summ.get("split") != "val":
        f.append("%s %s: split %r" % (step, rid, summ.get("split")))
    if summ.get("n_views") != NV[scene]:
        f.append("%s %s: n_views %r != %d" % (step, rid, summ.get("n_views"), NV[scene]))
    if met is not None and n_metric_views(met) != NV[scene]:
        f.append("%s %s: per-view metric count %r != %d" % (step, rid, n_metric_views(met), NV[scene]))
    if met is not None:
        f += ["%s %s: %s" % (step, rid, x) for x in view_problems(scene, met, CANON)]
    if summ.get("checks_pass") is not True:
        f.append("%s %s: checks_pass %r" % (step, rid, summ.get("checks_pass")))
    if summ.get("checks_failed"):
        f.append("%s %s: checks_failed %r" % (step, rid, summ.get("checks_failed")))
    bad = nonfinite(summ, "summary") + (nonfinite(met, "metrics") if met is not None else [])
    if bad:
        f.append("%s %s: non-finite %s" % (step, rid, bad[:3]))
    if not u_tab:
        f.append("%s %s: no branch PSNR in the step table" % (step, rid))
    for b, v in sorted(u_tab.items()):
        sb = summ.get(b) if isinstance(summ.get(b), dict) else (summ.get("U_s06") if b == "U" else None)
        us = sb.get("psnr") if isinstance(sb, dict) else None
        if v is None or us is None or not (abs(v - us) <= 1e-9):
            f.append("%s %s: table %s PSNR %r != summary %r" % (step, rid, b, v, us))
    return f


def load(it):
    sp, mp = it[3], it[4]
    return (J(sp) if sp.exists() else None), (J(mp) if mp.exists() else None)


def run(its, cache):
    fails = []
    for it in its:
        s, m = cache[it[1], it[0]]
        fails += check_one(it, s, m)
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--negative", action="store_true")
    a = ap.parse_args()
    its = items()
    cache = {(it[1], it[0]): load(it) for it in its}
    # the scene's val view set: the views of the first s06 record of that scene (all others must equal it)
    for sc in NV:
        first = next(it for it in its if it[0] == "s06" and it[2] == sc)
        CANON[sc] = set(cache[first[1], first[0]][1]["views"])
    fails = run(its, cache)
    per_step = {}
    for it in its:
        per_step[it[0]] = per_step.get(it[0], 0) + 1
    res = {"result": "PASS" if not fails else "FAIL", "n_records": len(its), "per_step": per_step,
           "expected_views": NV, "fails": fails}
    if a.negative:
        if fails:
            print("base does not pass; fix it before the negatives")
            return 1
        muts = []

        def mut(name, k, fn):
            c2 = dict(cache)
            s, m = copy.deepcopy(cache[k])
            s, m = fn(s, m)
            c2[k] = (s, m)
            caught = bool(run(its, c2))
            muts.append({"what": name, "record": "%s %s" % (k[1], k[0]), "caught": caught})

        k6 = next((it[1], it[0]) for it in its if it[0] == "s06")
        k7 = next((it[1], it[0]) for it in its if it[0] == "s07")
        kb = next((it[1], it[0]) for it in its if it[0] == "s07b")
        k3 = next((it[1], it[0]) for it in its if it[0] == "s03")
        mut("wrong n_views", k6, lambda s, m: ({**s, "n_views": s["n_views"] - 1}, m))
        mut("one per-view metric dropped", k7, lambda s, m: (s, {**m, "views": m["views"][:-1]}))
        mut("NaN in the T branch", kb, lambda s, m: ({**s, "T": {**s["T"], "ssim": float("nan")}}, m))
        mut("checks_pass false", k3, lambda s, m: ({**s, "checks_pass": False}, m))
        mut("summary PSNR changed (table no longer matches)", k6, lambda s, m: ({**s, "U": {**s["U"], "psnr": s["U"]["psnr"] + 0.01}}, m))
        mut("summary missing", k7, lambda s, m: (None, m))
        mut("split test", kb, lambda s, m: ({**s, "split": "test"}, m))
        mut("None in a per-view metric", k3, lambda s, m: (s, {**m, "views": [None] + m["views"][1:]}))

        def drop_branch_view(s, m):
            b = sorted(m["branches"])[0]
            per = dict(m["branches"][b]); per.pop(sorted(per)[0])
            return s, {**m, "branches": {**m["branches"], b: per}}
        mut("one view missing in one branch", k6, drop_branch_view)
        mut("duplicate view name (count unchanged)", k7, lambda s, m: (s, {**m, "views": m["views"][:-1] + m["views"][:1]}))
        mut("a view from outside the scene's view set", kb,
            lambda s, m: (s, {**m, "views": m["views"][:-1] + ["rgb/not_a_val_view.png"]}))
        res = {"result": "PASS" if all(x["caught"] for x in muts) else "FAIL", "n": len(muts),
               "n_caught": sum(x["caught"] for x in muts), "mutations": muts}
        (RL / "orchestration" / "s12_preconditions_negative.json").write_text(json.dumps(res, indent=1) + "\n")
        print(res["result"], "%d/%d" % (res["n_caught"], res["n"]))
        return 0 if res["result"] == "PASS" else 1
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    for x in fails[:40]:
        print(x)
    print(res["result"], len(its), per_step)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
