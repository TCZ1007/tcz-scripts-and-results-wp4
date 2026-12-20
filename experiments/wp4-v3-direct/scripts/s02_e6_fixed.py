"""s02: DECISIONS E6 on the 24 historical fixed models (CPU, P-est inside the N1 sandbox), plus the positive access-check
control.  Run on tool with the bundle on PYTHONPATH:

    python s02_e6_fixed.py   -> outputs/s02_tests/e6/<scene>/<run_id>/ (A files + access/), outputs/s02_tests/s02_e6_fixed.json

Per model: sandboxed estimator exit 0; access check PASS; and, recomputed here from the .npy files: A_T and A_S bitwise
identity, A_U bitwise identity, A_R rotation entries within 1e-9 of I and translation within 1e-9 m; P == X bitwise
(read from the export).  Test outputs only (production A files are written by s03 under outputs/exp1/)."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = WS / "outputs" / "s02_tests"
WP2 = Path("/home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2/data")
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}


def main() -> int:
    rows = [r for r in csv.DictReader(open(WS / "data" / "exp1_inventory.tsv"), delimiter="\t") if r["method"] == "fixed"]
    assert len(rows) == 24, len(rows)
    res = []
    for r in rows:
        o = OUT / "e6" / r["scene"] / r["run_id"]
        t0 = time.time()
        p = subprocess.run([sys.executable, "-m", "robust3dgs.v3.sandbox", "pest", "--run-dir", r["run_dir"], "--out-dir", str(o),
                            "--method", "fixed", "--deny-split-json", str(WP2 / SCENE_DIR[r["scene"]] / "split.json"),
                            "--expect-names-sha256", r["train_names_sha256"], "--expect-ckpt-sha256", r["ckpt_sha256"]],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        row = {"run_id": r["run_id"], "scene": r["scene"], "exit": p.returncode, "wall_s": round(time.time() - t0, 2),
               "output": p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""}
        chk = json.loads((o / "access" / "check.json").read_text())
        row["access_check_pass"] = chk["pass"]
        row["access_violations"] = chk["n_violations"]
        if p.returncode == 0:
            A = {b: np.load(o / ("A_%s.npy" % b)) for b in "UTRS"}
            I = np.eye(4).tobytes()
            z = np.load(Path(r["run_dir"]) / "v2rec" / "cameras" / "step-030000.npz")
            row.update({"P_eq_X_bitwise": bool(np.array_equal(z["c2w_metric_cv"], z["c2w_input_metric_cv"])),
                        "A_U_bitwise_I": A["U"].tobytes() == I, "A_T_bitwise_I": A["T"].tobytes() == I,
                        "A_S_bitwise_I": A["S"].tobytes() == I,
                        "A_R_rot_maxdev": float(np.abs(A["R"][:3, :3] - np.eye(3)).max()),
                        "A_R_trans_maxdev_m": float(np.abs(A["R"][:3, 3]).max()),
                        "estimator_E6": json.loads((o / "A_index.json").read_text())["E6"]})
            row["pass"] = bool(row["access_check_pass"] and row["P_eq_X_bitwise"] and row["A_U_bitwise_I"] and
                               row["A_T_bitwise_I"] and row["A_S_bitwise_I"] and row["A_R_rot_maxdev"] <= 1e-9 and
                               row["A_R_trans_maxdev_m"] <= 1e-9 and row["estimator_E6"]["pass"])
        else:
            row["pass"] = False
        res.append(row)
        print("%-34s exit %d  access %s  E6 %s" % (r["run_id"], p.returncode, "PASS" if row["access_check_pass"] else "FAIL",
                                                  "PASS" if row["pass"] else "FAIL"))
    doc = {"rule": "DECISIONS E6: fixed models: A_T = (I,0) and A_S = I bitwise, A_R within 1e-9 of I (rotation entries) and "
                   "1e-9 m; estimator run sandboxed (N1) with access check", "n_models": len(res),
           "n_pass": sum(r["pass"] for r in res), "worst_A_R_rot_maxdev": max(r.get("A_R_rot_maxdev", float("nan")) for r in res),
           "worst_A_R_trans_maxdev_m": max(r.get("A_R_trans_maxdev_m", float("nan")) for r in res),
           "pass": all(r["pass"] for r in res) and len(res) == 24, "models": res}
    (OUT / "s02_e6_fixed.json").write_text(json.dumps(doc, indent=1))
    print("E6: %d/%d pass; worst A_R rot %.3g, trans %.3g m" % (doc["n_pass"], doc["n_models"], doc["worst_A_R_rot_maxdev"],
                                                               doc["worst_A_R_trans_maxdev_m"]))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
