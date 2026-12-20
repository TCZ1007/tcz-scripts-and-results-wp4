"""s02: DECISIONS E4 (d), GT independence, CPU part, on one H model per scene (Rotation L5 k1):
 1. the estimator run inside the N1 sandbox (no GT path exists inside) writes byte-identical A_*.json / A_*.npy /
    A_index.json / estimate_record.json and sees the same ckpt sha256 as a normal (unsandboxed) run;
 2. the scorer (``--pose-only``: everything except rendering) run with the true split.json and with a swapped GT file (a
    copy of split.json with every val c2w_cv centre moved by +5 cm in x) leaves the A files and the ckpt sha256 unchanged;
    only the scores change (query hash and the queries).  The rendered version of this check is s03's (GPU).
    python s02_e4d.py  -> outputs/s02_tests/e4d/..., outputs/s02_tests/s02_e4d.json"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = WS / "outputs" / "s02_tests"
V2 = Path("/home/ryan/ws/vamr/wp4v2/outputs")
WP2 = V2 / "vamr" / "wp2v2"
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
MODELS = {"fr1": "fr1_pose_rot_7p34deg_k1_H", "fr3": "fr3_pose_rot_4p44deg_k1_H"}
COMPARED = ["A_%s.%s" % (b, e) for b in "UTRS" for e in ("json", "npy")] + ["A_index.json", "estimate_record.json"]


def inventory_hashes(run_id):
    """(train_names_sha256, ckpt_sha256) of a model from data/exp1_inventory.tsv (the estimator requires both)."""
    import csv
    rows = [r for r in csv.DictReader(open(WS / "data" / "exp1_inventory.tsv"), delimiter="\t") if r["run_id"] == run_id]
    assert len(rows) == 1, run_id
    return ["--expect-names-sha256", rows[0]["train_names_sha256"], "--expect-ckpt-sha256", rows[0]["ckpt_sha256"]]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode, p.stdout


def main() -> int:
    base = OUT / "e4d"
    if base.exists():
        raise SystemExit("refused: %s exists" % base)
    res = {}
    for sc, rid in MODELS.items():
        rd = V2 / sc / "runs" / rid
        split = WP2 / "data" / SCENE_DIR[sc] / "split.json"
        n_dir, s_dir = base / "normal" / sc / rid, base / "sandbox" / sc / rid
        rc_n, out_n = run([sys.executable, "-m", "robust3dgs.v3.exp1_estimate", "--run-dir", str(rd), "--out-dir", str(n_dir),
                           "--method", "H"] + inventory_hashes(rid))
        rc_s, out_s = run([sys.executable, "-m", "robust3dgs.v3.sandbox", "pest", "--run-dir", str(rd), "--out-dir", str(s_dir),
                           "--method", "H", "--deny-split-json", str(split)] + inventory_hashes(rid))
        same = {f: sha(n_dir / f) == sha(s_dir / f) for f in COMPARED}
        idx_n = json.loads((n_dir / "A_index.json").read_text())
        idx_s = json.loads((s_dir / "A_index.json").read_text())
        chk = json.loads((s_dir / "access" / "check.json").read_text())
        part1 = {"normal_exit": rc_n, "sandbox_exit": rc_s, "byte_identical": same,
                 "ckpt_sha256_normal": idx_n["inputs"]["slim_ckpt_sha256"], "ckpt_sha256_sandbox": idx_s["inputs"]["slim_ckpt_sha256"],
                 "sandbox_access_check_pass": chk["pass"], "sandbox_access_violations": chk["n_violations"]}
        part1["pass"] = bool(rc_n == 0 and rc_s == 0 and all(same.values()) and chk["pass"] and
                             part1["ckpt_sha256_normal"] == part1["ckpt_sha256_sandbox"])
        # part 2: scorer pose-only with the true and with a swapped GT file, on copies of the sandboxed A files
        doc = json.loads(split.read_text())
        for f in doc["frames"]:
            if f["split"] == "val":
                f["c2w_cv"][0][3] += 0.05
        swapped = base / "swap" / ("split_swapped_%s.json" % sc)
        swapped.parent.mkdir(parents=True, exist_ok=True)
        swapped.write_text(json.dumps(doc))
        o_true, o_swap = base / "score_true" / sc / rid, base / "score_swap" / sc / rid
        for o in (o_true, o_swap):
            shutil.copytree(s_dir, o, ignore=shutil.ignore_patterns("access", "eval_v3"))
        a_before = {f: sha(s_dir / f) for f in COMPARED}
        sc_args = [sys.executable, "-m", "robust3dgs.v3.exp1_score", "--wp2-root", str(WP2), "--run-dir", str(rd), "--method", "H",
                   "--pose-only"]
        rc_t, out_t = run(sc_args + ["--out-root", str(o_true)])
        rc_w, out_w = run(sc_args + ["--out-root", str(o_swap), "--split-json", str(swapped)])
        rt = json.loads((o_true / "eval_v3" / "val_pose_record.json").read_text())
        rw = json.loads((o_swap / "eval_v3" / "val_pose_record.json").read_text())
        a_after = {"true": {f: sha(o_true / f) for f in COMPARED}, "swap": {f: sha(o_swap / f) for f in COMPARED}}
        part2 = {"exit_true": rc_t, "exit_swap": rc_w, "A_files_unchanged": a_after["true"] == a_before and a_after["swap"] == a_before,
                 "ckpt_sha256_true": rt["checks"]["ckpt_sha256_equal_estimator"]["slim_ckpt_sha256"],
                 "ckpt_sha256_swap": rw["checks"]["ckpt_sha256_equal_estimator"]["slim_ckpt_sha256"],
                 "A_in_records_equal": rt["A"] == rw["A"],
                 "query_hash_true": rt["query_hash"]["G_metric_sha256"], "query_hash_swap": rw["query_hash"]["G_metric_sha256"],
                 "scene_query_R_changed": rt["query_hash"]["scene_R_sha256"] != rw["query_hash"]["scene_R_sha256"],
                 "swap_recorded": rw["split_json"]["override"]}
        part2["pass"] = bool(rc_t == 0 and rc_w == 0 and part2["A_files_unchanged"] and part2["A_in_records_equal"] and
                             part2["ckpt_sha256_true"] == part2["ckpt_sha256_swap"] == part1["ckpt_sha256_normal"] and
                             part2["query_hash_true"] != part2["query_hash_swap"] and part2["scene_query_R_changed"] and
                             part2["swap_recorded"])
        res[rid] = {"scene": sc, "estimator_sandbox_vs_normal": part1, "scorer_gt_swap": part2,
                    "pass": part1["pass"] and part2["pass"]}
        print("%s: part 1 %s, part 2 %s" % (rid, "PASS" if part1["pass"] else "FAIL", "PASS" if part2["pass"] else "FAIL"))
    doc = {"rule": "DECISIONS E4 (d), CPU part: sandboxed estimator byte-identical to the normal run with the same ckpt sha256; "
                   "scorer with a swapped GT file leaves A files and ckpt sha256 unchanged (only scores change)",
           "models": res, "pass": all(r["pass"] for r in res.values()) and len(res) == 2}
    (OUT / "s02_e4d.json").write_text(json.dumps(doc, indent=1))
    print("E4 (d): %s" % ("PASS" if doc["pass"] else "FAIL"))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
