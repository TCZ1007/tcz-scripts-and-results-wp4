"""s09 test lock (DECISIONS S4; brief s09 item 1).

    python s09_lock.py write   -> outputs/test/test_lock.json (refused if it exists); must run before any test image is read
    python s09_lock.py verify <tag> -> outputs/test/lock_verify_<tag>.json; exit 1 if any locked sha256 changed

Locked (sha256 of every file):
  models       every model to be scored: exp1 = historical slim.ckpt, ns config.yml, training-camera export
               v2rec/cameras/step-030000.npz; new runs (R0, s06, s07) = slim.ckpt, config.yml, every camera export
               v2rec/cameras/step-*.npz, run_meta.json, record_check.json
  A_files      outputs/exp1/<scene>/<run>/A_* (+ timing.json, estimate_record.json) and outputs/s07b/<scene>/<run>/est/A_* (+ same)
  delivery     new runs: delivery.json + delivery/*; the score/train package files the delivery check reads (norm_cell.json,
               PKG_MANIFEST.json) and the score packages (score/heldout.npz, score_pkg.json)
  scripts      every file of bundle d's MANIFEST (+ MANIFEST.sha256) and every wp4v3/scripts file s09 runs or imports
  frozen       refine-logs/DECISIONS.md, refine-logs/EXPERIMENT_PLAN.md (copies in outputs/test/lock_docs/, local sha256 given
               by the caller in lock_docs/LOCAL_SHA256.txt), outputs/exp1/g1.json, outputs/g2.json, outputs/exp2/trigger.json
  val_outputs  (stricter than asked) every val score file of the models (eval_v3/*, s07b eval/*), the val tables of s03, s06,
               s07, s07b, the val pair files, split.json files; cost.json of new runs as sha256 of the JSON without
               ["scoring"]["test"] (the bundle scorer adds that key on test, S6)
"""
from __future__ import annotations

import glob
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s09_common import (BUNDLE, OUT, PKG, SCENE_DIR, SCRIPTS, TEST, W2, WP2_V2, jobs, read_json, sha, status,  # noqa: E402
                        write_json)

LOCK = TEST / "test_lock.json"
LOCK_DOCS = TEST / "lock_docs"
S09_SCRIPTS = ["s09_common.py", "s09_lock.py", "s09_gpu.py", "s09_s07b_score.py", "s09_pairs.py", "s09_s03_tables.py",
               "s09_s06_post.py", "s09_s07_post.py", "s09_s07b_tables.py", "s09_summary.py", "s09_checks.py", "s09_queue.sh",
               "s09_readonly.sh", "s03_common.py", "s06_runs.py", "s07_runs.py", "s07b_common.py"]


def files_of(rd: Path, patterns) -> list:
    out = []
    for p in patterns:
        out += sorted(glob.glob(str(rd / p), recursive=True))
    return out


def collect() -> dict:
    J = jobs()
    sec = {k: [] for k in ("models", "A_files", "delivery", "scripts", "frozen", "val_outputs")}
    cost = []
    pkgs = set()
    for j in J:
        if j["group"] == "exp1":
            rd = Path(j["cmd"][j["cmd"].index("--run-dir") + 1])
            md = Path(j["cmd"][j["cmd"].index("--out-root") + 1])
            sec["models"] += files_of(rd, ["slim.ckpt", "v2rec/cameras/step-030000.npz", "ns/**/config.yml",
                                           "sealed_v2/test_metrics.json", "eval_v2/val_metrics.json"])
            sec["A_files"] += files_of(md, ["A_*", "timing.json", "estimate_record.json"])
            sec["val_outputs"] += files_of(md, ["eval_v3/*"])
        elif j["group"] == "o12":
            ed = Path(j["cmd"][j["cmd"].index("--est-dir") + 1])
            sec["A_files"] += files_of(ed, ["A_*", "timing.json", "estimate_record.json"])
            sec["val_outputs"] += files_of(ed.parent / "eval", ["*"])
        else:
            rd = OUT / j["scene"] / "runs" / j["run_id"]
            sec["models"] += files_of(rd, ["slim.ckpt", "v2rec/cameras/step-*.npz", "run_meta.json", "record_check.json",
                                           "ns/**/config.yml"])
            sec["delivery"] += files_of(rd, ["delivery.json", "delivery/*"])
            sec["val_outputs"] += files_of(rd, ["eval_v3/*"])
            cost.append(str(rd / "cost.json"))
            meta = read_json(rd / "run_meta.json")
            pkgs.add(meta["argv"][meta["argv"].index("--data") + 1])
    for p in sorted(pkgs):
        sec["delivery"] += files_of(Path(p), ["norm_cell.json", "PKG_MANIFEST.json"])
    # score packages of every cell (the scorers read <pkg>/<scene>/<n_cell>/score/)
    for s in SCENE_DIR:
        sec["delivery"] += sorted(glob.glob(str(PKG / s / "*" / "score" / "*")))
    man = BUNDLE / "MANIFEST.sha256"
    sec["scripts"].append(str(man))
    for line in man.read_text().splitlines():
        rel = line.split(None, 1)[1].lstrip("*").strip()
        sec["scripts"].append(str(BUNDLE / rel))
    sec["scripts"] += [str(SCRIPTS / f) for f in S09_SCRIPTS]
    sec["frozen"] += [str(LOCK_DOCS / "DECISIONS.md"), str(LOCK_DOCS / "EXPERIMENT_PLAN.md"),
                      str(OUT / "exp1" / "g1.json"), str(OUT / "g2.json"), str(OUT / "exp2" / "trigger.json")]
    sec["val_outputs"] += sorted(glob.glob(str(OUT / "exp1" / "tables" / "*")))
    for d in ("s06", "s07", "s07b"):
        sec["val_outputs"] += sorted(glob.glob(str(OUT / d / ("%s_tables.*" % d))))
        sec["val_outputs"] += sorted(glob.glob(str(OUT / d / "pairs" / "*" / "*.json")))
    sec["val_outputs"] += [str(OUT / "exp2" / "trigger_check.json"), str(OUT / "exp1" / "g1_rerun.json")]
    for s, sd in SCENE_DIR.items():
        sec["val_outputs"] += [str(W2 / sd / "split.json"), str(WP2_V2 / "data" / sd / "split.json")]
    for k in sec:
        seen, uniq = set(), []
        for p in sec[k]:
            if p not in seen:
                seen.add(p)
                uniq.append(p)
        sec[k] = uniq
    return {"sections": sec, "cost_json": sorted(set(cost))}


def cost_wo_test(p) -> str:
    import hashlib

    d = read_json(p)
    (d.get("scoring") or {}).pop("test", None)
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()


def hash_all(col: dict) -> dict:
    out = {"sections": {}, "cost_json_without_scoring_test": {}}
    for k, ps in col["sections"].items():
        out["sections"][k] = {p: sha(p) for p in ps}
    for p in col["cost_json"]:
        out["cost_json_without_scoring_test"][p] = cost_wo_test(p)
    return out


def step_write() -> int:
    if LOCK.exists():
        raise SystemExit("refused: %s exists (the lock is written once)" % LOCK)
    t0 = time.time()
    col = collect()
    missing = [p for k, ps in col["sections"].items() for p in ps if not Path(p).is_file()]
    if missing:
        raise SystemExit("refused: %d listed files missing, e.g. %s" % (len(missing), missing[:5]))
    h = hash_all(col)
    local = (LOCK_DOCS / "LOCAL_SHA256.txt").read_text()
    doc = {"what": "WP4 v3 s09 test lock (DECISIONS S4): sha256 of every model, A file, delivery file, scoring script, "
                   "DECISIONS.md, EXPERIMENT_PLAN.md, g1/g2/trigger json, plus the val outputs; written before the first "
                   "test image is read",
           "started_unix": t0, "written_unix": time.time(), "written": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "local_docs_sha256": local, "n_files": {k: len(v) for k, v in h["sections"].items()},
           "n_cost_json": len(h["cost_json_without_scoring_test"]), "jobs": len(jobs()), **h}
    doc["written_unix"] = time.time()
    write_json(LOCK, doc)
    status("LOCK_WRITTEN files %d sha256 %s" % (sum(doc["n_files"].values()), sha(LOCK)))
    print("lock written: %s files %s, cost.json %d, sha256 %s" % (LOCK, doc["n_files"], doc["n_cost_json"], sha(LOCK)))
    return 0


def step_verify(tag: str) -> int:
    lock = read_json(LOCK)
    changed, missing = [], []
    for k, d in lock["sections"].items():
        for p, h in d.items():
            if not Path(p).is_file():
                missing.append(p)
            elif sha(p) != h:
                changed.append(p)
    cchg = [p for p, h in lock["cost_json_without_scoring_test"].items() if cost_wo_test(p) != h]
    n = sum(len(d) for d in lock["sections"].values())
    res = {"tag": tag, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "lock_sha256": sha(LOCK), "n_files": n,
           "n_changed": len(changed), "n_missing": len(missing), "changed": changed, "missing": missing,
           "n_cost_json": len(lock["cost_json_without_scoring_test"]), "cost_json_changed_besides_scoring_test": cchg}
    res["pass"] = not changed and not missing and not cchg
    write_json(TEST / ("lock_verify_%s.json" % tag), res)
    status("LOCK_VERIFY %s %s (%d files, %d changed, %d missing, cost.json other keys changed %d)" % (
        tag, "PASS" if res["pass"] else "FAIL", n, len(changed), len(missing), len(cchg)))
    print("lock verify %s: %s" % (tag, "PASS" if res["pass"] else "FAIL"), json.dumps({k: res[k] for k in ("n_files", "n_changed", "n_missing")}))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(step_write() if sys.argv[1] == "write" else step_verify(sys.argv[2]))
