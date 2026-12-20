"""s07b dry run (CPU only, scratch outputs/s07b_dry/, deleted-by-hand afterwards is NOT needed: kept as evidence):
for the three models of one cell per scene (Translation L5 k3: frozen, nf, robust) run the sandboxed estimator into the
scratch folder, then the scorer with CUDA hidden: it must print "pre-render checks PASS" and then stop at the GPU
(expected failure).  Also checks the 72-model list, the split.json train names sha256 against the export names of all 72
models (no sandbox; names only), the frozen-cell X source (nf own input = frozen input bitwise, all 24 cells) and the s07
run names (no overlap with the 72 core runs).

    CUDA_VISIBLE_DEVICES='' python s07b_dryrun.py  -> outputs/s07b_dry/dryrun.json"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np

import s07b_common as C
import s07b_estimate as SE
from robust3dgs.v3 import exp1_math as M

DRY = C.OUT / "s07b_dry"


def main() -> int:
    ms = C.models()
    res = {"n_models": len(ms), "methods": sorted({m["method"] for m in ms})}
    want = {s: SE.train_names_sha(s) for s in ("fr1", "fr3")}
    bad_names, bad_x = [], []
    for m in ms:
        z = np.load(Path(m["run_dir"]) / C.EXPORT, allow_pickle=False)
        if M.sha_text([M.name_key(x) for x in z["names"]]) != want[m["scene"]]:
            bad_names.append(m["run_id"])
        if m["method"] == "nf":
            zx = np.load(Path(m["x_run_dir"]) / C.EXPORT, allow_pickle=False)
            if not np.array_equal(z["c2w_input_metric_cv"], zx["c2w_input_metric_cv"]):
                bad_x.append(m["run_id"])
    res.update({"names_vs_split_bad": bad_names, "nf_input_vs_frozen_input_bad": bad_x})
    sel = [m for m in ms if m["cond"] == "trans" and m["k"] == 3]
    runs = []
    for m in sel:
        m = dict(m)
        m["est_dir"] = str(DRY / m["scene"] / m["run_id"] / "est")
        m["score_dir"] = str(DRY / m["scene"] / m["run_id"] / "eval")
        sb = SE.sandbox_run(m, want[m["scene"]])
        o = Path(m["est_dir"])
        row = {"run_id": m["run_id"], "sandbox": sb}
        if sb["exit"] == 0:
            row["A_files_verified"] = SE.verify_files(o)
            row["pkg_X_report"] = SE.report_pkg_x(m, o)
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="")
        p = subprocess.run([sys.executable, str(Path(__file__).parent / "s07b_score.py"), "--run-dir", m["run_dir"],
                            "--est-dir", m["est_dir"], "--out-dir", m["score_dir"], "--pkg-root", str(C.PKG),
                            "--wp2-scene-dir", str(C.W2 / C.SCENE_DIR[m["scene"]]), "--branches", "U,T,R"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        row["score_prerender_pass"] = "pre-render checks PASS" in p.stdout
        row["score_exit"] = p.returncode
        row["score_tail"] = p.stdout.strip().splitlines()[-3:]
        runs.append(row)
        print(m["run_id"], sb["exit"], sb["access_pass"], sb["stdout_last"], "| prerender", row["score_prerender_pass"],
              row["score_tail"][-1:])
    res["runs"] = runs
    s07 = (C.OUT / "s07" / "runlist.tsv").read_text().split("\n")
    s07ids = {l.split("\t")[6] for l in s07 if l.count("\t") >= 6}
    res["s07_overlap_with_core"] = sorted(s07ids & {m["run_id"] for m in ms})
    res["s07_run_suffixes"] = sorted({i.rsplit("_", 1)[-1] for i in s07ids})
    res["pass"] = (not bad_names and not bad_x and not res["s07_overlap_with_core"]
                   and all(r["sandbox"]["exit"] == 0 and r["sandbox"]["access_pass"] and r["score_prerender_pass"] for r in runs))
    C.write_json(DRY / "dryrun.json", res)
    print("dryrun:", "PASS" if res["pass"] else "FAIL", {k: res[k] for k in ("names_vs_split_bad", "nf_input_vs_frozen_input_bad",
                                                                           "s07_overlap_with_core", "s07_run_suffixes")})
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
