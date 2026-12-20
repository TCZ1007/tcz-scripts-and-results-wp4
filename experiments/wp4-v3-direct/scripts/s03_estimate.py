"""s03 stage 1: P-est for the 72 historical models (DECISIONS E1-E3, E5, E6, N1), CPU, each inside the N1 sandbox.

    CUDA_VISIBLE_DEVICES='' python s03_estimate.py  -> outputs/exp1/<scene>/<run_id>/{A_*,A_index.json,estimate_record.json,
                                                      timing.json,access/}, outputs/exp1/s03_estimate.json

Per model: sandbox exit 0, access check PASS, 4 JSON + 4 .npy + A_index.json present and verified against A_index.json;
fixed models: E6 recomputed from the .npy files (A_U, A_T, A_S bitwise I; A_R rotation entries within 1e-9 of I,
translation within 1e-9 m) and P == X bitwise from the export.  Exit 0 only if 72/72 pass."""
from __future__ import annotations

import json
import subprocess
import sys
import time

import numpy as np

from s03_common import EXP1, inventory, model_dir, qlog, sha, split_json, write_json


def main() -> int:
    rows = inventory()
    res = []
    for r in rows:
        o = model_dir(r)
        t0 = time.time()
        p = subprocess.run([sys.executable, "-m", "robust3dgs.v3.sandbox", "pest", "--run-dir", r["run_dir"], "--out-dir", str(o),
                            "--method", r["method"], "--deny-split-json", str(split_json(r["scene"])),
                            "--expect-names-sha256", r["train_names_sha256"], "--expect-ckpt-sha256", r["ckpt_sha256"]],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        row = {"run_id": r["run_id"], "scene": r["scene"], "condition": r["condition"], "k": int(r["k"]), "method": r["method"],
               "exit": p.returncode, "wall_s": round(time.time() - t0, 3),
               "last_line": p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""}
        cj = o / "access" / "check.json"
        chk = json.loads(cj.read_text()) if cj.exists() else {"pass": False, "n_violations": -1}
        row["access_check_pass"], row["access_violations"] = bool(chk["pass"]), chk["n_violations"]
        row["access_check_mtime_unix"] = cj.stat().st_mtime if cj.exists() else None
        ok = p.returncode == 0 and row["access_check_pass"]
        if p.returncode == 0:
            idx = json.loads((o / "A_index.json").read_text())
            files_ok = True
            for b in "UTRS":
                f = idx["files"][b]
                files_ok &= sha(o / f["json"]) == f["json_sha256"] and sha(o / f["npy"]) == f["npy_sha256"]
            timing = json.loads((o / "timing.json").read_text())
            row.update({"n_json": len(list(o.glob("A_[UTRS].json"))), "n_npy": len(list(o.glob("A_[UTRS].npy"))),
                        "A_index": (o / "A_index.json").exists(), "A_files_verified": bool(files_ok),
                        "estimator_end_unix": timing["end_unix"], "R_fallback_T": bool(idx.get("R_fallback_T", False))})
            ok &= files_ok and row["n_json"] == 4 and row["n_npy"] == 4
            if r["method"] == "fixed":
                A = {b: np.load(o / ("A_%s.npy" % b)) for b in "UTRS"}
                I = np.eye(4).tobytes()
                z = np.load(r["run_dir"] + "/v2rec/cameras/step-030000.npz")
                e6 = {"P_eq_X_bitwise": bool(np.array_equal(z["c2w_metric_cv"], z["c2w_input_metric_cv"])),
                      "A_U_bitwise_I": A["U"].tobytes() == I, "A_T_bitwise_I": A["T"].tobytes() == I,
                      "A_S_bitwise_I": A["S"].tobytes() == I,
                      "A_R_rot_maxdev": float(np.abs(A["R"][:3, :3] - np.eye(3)).max()),
                      "A_R_trans_maxdev_m": float(np.abs(A["R"][:3, 3]).max()), "estimator_E6_pass": bool(idx["E6"]["pass"])}
                e6["pass"] = bool(e6["P_eq_X_bitwise"] and e6["A_U_bitwise_I"] and e6["A_T_bitwise_I"] and e6["A_S_bitwise_I"]
                                  and e6["A_R_rot_maxdev"] <= 1e-9 and e6["A_R_trans_maxdev_m"] <= 1e-9 and e6["estimator_E6_pass"])
                row["E6"] = e6
                ok &= e6["pass"]
        row["pass"] = bool(ok)
        res.append(row)
        qlog("estimate %-36s exit %d access %s %s" % (r["run_id"], p.returncode, "PASS" if row["access_check_pass"] else "FAIL",
                                                     "OK" if ok else "FAIL"))
    fixed = [x for x in res if x["method"] == "fixed"]
    doc = {"stage": "s03 estimate (P-est, sandboxed, CPU)", "n_models": len(res), "n_pass": sum(x["pass"] for x in res),
           "n_access_pass": sum(x["access_check_pass"] for x in res),
           "n_A_json": sum(x.get("n_json", 0) for x in res), "n_A_npy": sum(x.get("n_npy", 0) for x in res),
           "n_A_index": sum(bool(x.get("A_index")) for x in res),
           "E6": {"n_models": len(fixed), "n_pass": sum(x.get("E6", {}).get("pass", False) for x in fixed),
                  "worst_A_R_rot_maxdev": max(x["E6"]["A_R_rot_maxdev"] for x in fixed if "E6" in x),
                  "worst_A_R_trans_maxdev_m": max(x["E6"]["A_R_trans_maxdev_m"] for x in fixed if "E6" in x)},
           "n_R_fallback_T": sum(x.get("R_fallback_T", False) for x in res),
           "last_estimator_end_unix": max(x.get("estimator_end_unix", 0) for x in res), "models": res}
    doc["pass"] = doc["n_pass"] == 72
    write_json(EXP1 / "s03_estimate.json", doc)
    qlog("estimate: %d/72 pass, access %d/72, A json %d npy %d index %d, E6 %d/%d, R fallback %d" % (
        doc["n_pass"], doc["n_access_pass"], doc["n_A_json"], doc["n_A_npy"], doc["n_A_index"], doc["E6"]["n_pass"],
        doc["E6"]["n_models"], doc["n_R_fallback_T"]))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
