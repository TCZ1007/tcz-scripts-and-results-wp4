"""s09 release checks over the 280 test scoring outputs (CPU):

    python s09_checks.py -> outputs/test/s09_checks.json

(2) coverage: every job's test metrics file holds the scene's test views (fr1 36, fr3 32) in the split.json order, every
    requested branch, and finite PSNR / SSIM (and LPIPS) per view and branch; summary checks_pass.
(3) S5 query hash: per scene one metric G hash over all test records (new runs, O12, exp1 separately and together);
    per cell (scene, condition, k) one scene-frame U query hash over the methods of that cell, test grouped the same way as
    val (the val records are read for the comparison of patterns); O12 U query = the s06 test U query of the model.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s09_common import N_TEST, OUT, SCENE_DIR, TEST, W2, WP2_V2, job_key, jobs, read_json, status, write_json  # noqa: E402


def split_names(scene, root):
    d = read_json(root / SCENE_DIR[scene] / "split.json")
    return [f["rgb"] for f in d["frames"] if f["split"] == "test"]


def fin(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def main() -> int:
    names = {s: split_names(s, W2) for s in SCENE_DIR}
    names_v2 = {s: split_names(s, WP2_V2 / "data") for s in SCENE_DIR}
    cov, qG, cellU, cellU_val, o12U = [], {}, {}, {}, []
    for j in jobs():
        sd = Path(j["summary"]).parent
        mp, rp = sd / "test_metrics.json", sd / "test_record.json"
        row = {"job": job_key(j), "group": j["group"], "scene": j["scene"]}
        if not mp.exists() or not rp.exists():
            row.update({"pass": False, "why": "files missing"})
            cov.append(row)
            continue
        m, rec, sm = read_json(mp), read_json(rp), read_json(j["summary"])
        want = j["branches"].split(",")
        exp_names = names_v2[j["scene"]] if j["group"] == "exp1" else names[j["scene"]]
        bad = []
        for b in want:
            t = m["branches"].get(b)
            if t is None:
                bad.append("branch %s missing" % b)
                continue
            for n in exp_names:
                v = t.get(n)
                if v is None or not (fin(v.get("psnr")) and fin(v.get("ssim")) and fin(v.get("lpips"))):
                    bad.append("%s/%s" % (b, n))
        row.update({"n_views": len(m["views"]), "views_equal_split": m["views"] == exp_names,
                    "n_expected": N_TEST[j["scene"]], "branches": want, "bad": bad[:10], "n_bad": len(bad),
                    "checks_pass": bool(sm.get("checks_pass"))})
        row["pass"] = (row["views_equal_split"] and row["n_views"] == N_TEST[j["scene"]] and not bad and row["checks_pass"])
        cov.append(row)
        qh = rec.get("query_hash") or {}
        g = qh.get("G_metric_sha256")
        qG.setdefault(j["scene"], {}).setdefault(j["group"], set()).add(g)
        if j["group"] in ("s06", "s07"):
            key = "%s|%s|k%d" % (j["scene"], j["cond"], j["k"])
            cellU.setdefault(key, {})[j["run_id"]] = qh.get("scene_U_sha256")
            rv = read_json(OUT / j["scene"] / "runs" / j["run_id"] / "eval_v3" / "val_record.json")
            cellU_val.setdefault(key, {})[j["run_id"]] = rv["query_hash"]["scene_U_sha256"]
        if j["group"] == "o12":
            c = rec["checks"].get("U_query_equals_s06", {})
            o12U.append({"job": job_key(j), "pass": bool(c.get("pass"))})
    # cell patterns: partition of the cell's runs by U hash, val vs test
    part = lambda d: sorted(sorted(r for r, h in d.items() if h == hv) for hv in set(d.values()))
    cells = {}
    for key in cellU:
        cells[key] = {"test_groups": part(cellU[key]), "val_groups": part(cellU_val[key]),
                      "n_distinct_test": len(set(cellU[key].values()))}
        cells[key]["same_pattern_as_val"] = cells[key]["test_groups"] == cells[key]["val_groups"]
        cells[key]["one_hash"] = cells[key]["n_distinct_test"] == 1
    G = {s: {g: sorted(v) for g, v in d.items()} for s, d in qG.items()}
    G_new = {s: set().union(*[v for g, v in qG[s].items() if g != "exp1"]) for s in qG}
    doc = {"coverage": {"n_jobs": len(cov), "n_pass": sum(r["pass"] for r in cov), "failed": [r for r in cov if not r["pass"]],
                        "n_view_scores": sum(r.get("n_views", 0) * len(r.get("branches", [])) for r in cov if r["pass"])},
           "S5": {"G_per_scene_by_group": G,
                  "G_one_hash_new_runs_per_scene": {s: len(G_new[s]) == 1 for s in G_new},
                  "G_exp1_equals_new_per_scene": {s: set(qG[s]["exp1"]) == G_new[s] for s in qG},
                  "cells": cells, "n_cells": len(cells), "n_cells_one_hash": sum(c["one_hash"] for c in cells.values()),
                  "n_cells_same_pattern_as_val": sum(c["same_pattern_as_val"] for c in cells.values()),
                  "o12_U_equals_s06_test": {"n": len(o12U), "n_pass": sum(x["pass"] for x in o12U)}},
           "rows": cov}
    s5 = doc["S5"]
    s5["pass"] = (all(s5["G_one_hash_new_runs_per_scene"].values()) and all(len(v) == 1 for d in G.values() for v in d.values())
                  and s5["n_cells_same_pattern_as_val"] == s5["n_cells"] and s5["o12_U_equals_s06_test"]["n_pass"] == 72)
    doc["pass"] = doc["coverage"]["n_pass"] == 280 and s5["pass"]
    write_json(TEST / "s09_checks.json", doc)
    status("CHECKS %s coverage %d/280, S5 cells %d (one hash %d, same pattern as val %d), G one hash %s, exp1 G = new %s, O12 U %d/72" % (
        "PASS" if doc["pass"] else "FAIL", doc["coverage"]["n_pass"], s5["n_cells"], s5["n_cells_one_hash"],
        s5["n_cells_same_pattern_as_val"], s5["G_one_hash_new_runs_per_scene"], s5["G_exp1_equals_new_per_scene"],
        s5["o12_U_equals_s06_test"]["n_pass"]))
    print(json.dumps({k: v for k, v in s5.items() if k != "cells"}, default=str)[:2000])
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
