"""s07b P-est for one s06 core model (added analysis O12): A_U, A_T, A_R by the frozen experiment-1 rules (DECISIONS E2,
E5; E6 for frozen), no GT.  Runs inside the N1 sandbox (s07b_estimate.py), CPU only.

    python s07b_estimate_one.py --p-npz <run>/v2rec/cameras/step-030000.npz --x-npz <cell frozen run>/v2rec/cameras/step-030000.npz
        --ckpt <run>/slim.ckpt --out-dir <outputs/s07b/<scene>/<run>/est> --method frozen|nf|robust --expect-names-sha256 H

P_i = key c2w_metric_cv of the model's own v3 export (final training cameras, metric OpenCV c2w through the cell's
norm_cell.json, K4).  X_i = the cell's noisy input as the training export reads it back: key c2w_input_metric_cv of the
cell's **frozen** run (for frozen and nf this equals the model's own c2w_input_metric_cv bitwise -- checked here for nf;
for robust the own key holds Y, which is NOT used, brief: "robust：同样用带噪输入 X，不用 Y").  Pairing by names
(exp1_math.name_key, time order); P names must equal X names, sha256 must equal the expected (split.json train list,
computed by the driver outside the sandbox).  Both npz files go through exp1_estimate.load_export (exact key list, step
30000, strict time order: no GT key) and exp1_math.unit_checks (E1).  frozen: P == X bitwise is required (else exit 4:
check the coordinate reading) and E6 (A_T bitwise I, A_R within 1e-9 of I) must hold before anything is written.
Writes (refuses if any A file exists): A_{U,T,R}.json / .npy, estimate_record.json, A_index.json, timing.json (last).
Exit: 0 ok; 2 refused; 3 input / E1 check failed; 4 frozen identity (E6) failed; 5 names mismatch."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_estimate as EE
from robust3dgs.v3 import exp1_math as M

BRANCHES = ("U", "T", "R")
CODE_ID = "wp4v3/scripts/s07b_estimate_one.py"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--p-npz", required=True, type=Path)
    ap.add_argument("--x-npz", required=True, type=Path)
    ap.add_argument("--ckpt", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--method", required=True, choices=["frozen", "nf", "robust"])
    ap.add_argument("--expect-names-sha256", required=True)
    a = ap.parse_args(argv)
    t0 = time.time()
    out = a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    if any((out / ("A_%s.%s" % (b, e))).exists() for b in BRANCHES for e in ("json", "npy")) or (out / "A_index.json").exists():
        print("refused: A files exist already in %s" % out, file=sys.stderr)
        return 2
    try:
        P, Xown, names_p, keys_p = EE.load_export(a.p_npz)
        _Pf, X, names_x, keys_x = EE.load_export(a.x_npz)           # cell frozen export: X = c2w_input_metric_cv
        checks = M.unit_checks(P, X)
        inputs = {"p_npz": str(a.p_npz), "p_npz_sha256": EE.sha256_file(a.p_npz), "p_keys": sorted(keys_p),
                  "x_npz": str(a.x_npz), "x_npz_sha256": EE.sha256_file(a.x_npz), "x_keys": sorted(keys_x),
                  "x_key": "c2w_input_metric_cv", "p_key": "c2w_metric_cv",
                  "slim_ckpt": str(a.ckpt), "slim_ckpt_sha256": EE.sha256_file(a.ckpt), "n_train": len(names_p)}
    except M.EstimatorInputError as e:
        print("E1 unit check failed: %s" % e, file=sys.stderr)
        return 3
    except (OSError, ValueError, KeyError, IndexError) as e:
        print("input unreadable: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 3
    names_sha = M.sha_text(names_p)
    inputs["names_sha256"] = names_sha
    inputs["first_frame"] = names_p[0]
    if names_p != names_x:
        print("names of P (%s) != names of X (%s)" % (a.p_npz, a.x_npz), file=sys.stderr)
        return 5
    if names_sha != a.expect_names_sha256:
        print("names sha256 %s != expected (split.json train list) %s" % (names_sha, a.expect_names_sha256), file=sys.stderr)
        return 5
    own_input_equals_X = bool(np.array_equal(Xown, X))
    if a.method in ("frozen", "nf") and not own_input_equals_X:
        print("%s: own c2w_input_metric_cv != cell frozen c2w_input_metric_cv (bitwise)" % a.method, file=sys.stderr)
        return 3
    P_eq_X = bool(np.array_equal(P, X))
    if a.method == "frozen" and not P_eq_X:
        print("E6: frozen model but P != X bitwise: check the coordinate reading", file=sys.stderr)
        return 4
    A_T, iT = M.estimate_T(P, X)
    A_R, iR = M.estimate_R(P, X, A_T)
    A = {"U": np.eye(4), "T": A_T, "R": A_R}
    info = {"U": {"branch": "identity"}, "T": iT, "R": iR}
    e6 = None
    if a.method == "frozen":
        rdev = float(np.abs(A_R[:3, :3] - np.eye(3)).max())
        tdev = float(np.abs(A_R[:3, 3]).max())
        e6 = {"P_equals_X_bitwise": P_eq_X, "A_T_bitwise_identity": A_T.tobytes() == np.eye(4).tobytes(),
              "A_U_bitwise_identity": A["U"].tobytes() == np.eye(4).tobytes(),
              "A_R_rot_maxdev": rdev, "A_R_trans_maxdev_m": tdev, "tolerance": M.E6_R_TOL}
        e6["pass"] = bool(P_eq_X and e6["A_T_bitwise_identity"] and e6["A_U_bitwise_identity"] and rdev <= M.E6_R_TOL
                          and tdev <= M.E6_R_TOL)
        if not e6["pass"]:
            print("E6 failed: %s" % json.dumps(e6), file=sys.stderr)
            return 4
    files = {}
    for b in BRANCHES:
        jb = EE.a_json(b, A[b], info[b])
        nb = EE.npy_bytes(A[b])
        EE.write_bytes(out / ("A_%s.json" % b), jb)
        EE.write_bytes(out / ("A_%s.npy" % b), nb)
        files[b] = {"json": "A_%s.json" % b, "json_sha256": hashlib.sha256(jb).hexdigest(),
                    "npy": "A_%s.npy" % b, "npy_sha256": hashlib.sha256(nb).hexdigest()}
    rec = {"code": CODE_ID, "method": a.method, "inputs": inputs, "unit_checks": checks, "P_equals_X_bitwise": P_eq_X,
           "own_input_equals_X_bitwise": own_input_equals_X,
           "branches": {b: {"info": info[b], "A_rot_angle_deg": M.angle_deg(A[b][:3, :3]),
                            "A_trans_norm_cm": float(np.linalg.norm(A[b][:3, 3])) * 100.0,
                            "A_trans_cm": (A[b][:3, 3] * 100.0).tolist()} for b in BRANCHES},
           "R_fallback_T": bool(info["R"].get("R_fallback_T", False)), "E6": e6}
    EE.write_bytes(out / "estimate_record.json", (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode())
    idx = {"code": CODE_ID, "files": files, "inputs": inputs, "R_fallback_T": rec["R_fallback_T"],
           "P_equals_X_bitwise": P_eq_X, "E6": e6, "estimate_record_sha256": EE.sha256_file(out / "estimate_record.json")}
    EE.write_bytes(out / "A_index.json", (json.dumps(idx, indent=1, sort_keys=True) + "\n").encode())
    t1 = time.time()
    EE.write_bytes(out / "timing.json", (json.dumps({"start_unix": t0, "end_unix": t1, "wall_s": round(t1 - t0, 3)},
                                                    indent=1) + "\n").encode())
    print("%s  T %.3f cm  R %.3f deg / %.3f cm%s" % (
        a.p_npz.parents[2].name, rec["branches"]["T"]["A_trans_norm_cm"], rec["branches"]["R"]["A_rot_angle_deg"],
        rec["branches"]["R"]["A_trans_norm_cm"], " (fallback T)" if rec["R_fallback_T"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
