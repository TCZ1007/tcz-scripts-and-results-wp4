"""P-est: experiment-1 estimator of the map transforms U/T/R/S of one historical model (DECISIONS E1-E3, E5, E6).

    python -m robust3dgs.v3.exp1_estimate --run-dir <historical run> --out-dir <dir> --method fixed|H|HE
        --expect-names-sha256 <inventory train_names_sha256> --expect-ckpt-sha256 <inventory ckpt_sha256>

Both expected hashes are required (data/exp1_inventory.tsv): the record must name the inventoried model.

Reads ONLY (E1, E5, N1): <run>/v2rec/cameras/step-030000.npz (P = c2w_metric_cv, X = c2w_input_metric_cv, names; the
key list must be exactly EXPORT_KEYS, so the file holds no GT), and the run's config.yml and slim.ckpt (hashed only, so the
record names the model).  Never opens a val/test file, split.json, pert.npz, norm.json or eval_v2/ (it runs inside the N1
sandbox in production; the access checker verifies this).
Writes into --out-dir (refuses if any A file exists already):
  A_{U,T,R,S}.json  (branch, A 4x4 as JSON floats = repr round-trip, float64 hex, info)  -- deterministic content
  A_{U,T,R,S}.npy   (float64 4x4)
  A_index.json      (sha256 of every A file, input hashes, n_train, names sha256, E6 block)  -- deterministic content
  estimate_record.json (unit checks, branch infos; deterministic content)
  timing.json       (start / end wall clock, written last; the scorer requires end < its own start)
Exit codes: 0 ok; 2 refused (output exists / bad arguments); 3 input unreadable or E1 unit check failed (missing file,
not exactly one config.yml, bad key list / step / timestamps / units); 4 E6 failed (fixed model: P != X bitwise, or the
A files are not identity as required; nothing is written); 5 input mismatch (names or ckpt sha256 != inventory).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_math as M

CODE_ID = "robust3dgs.v3.exp1_estimate"


def sha256_file(p, chunk=1 << 20) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def find_config(run_dir: Path) -> Path:
    found = sorted(run_dir.glob("ns/*/*/run/config.yml"))
    if len(found) != 1:
        raise FileNotFoundError("expected one ns/<run>/<method>/run/config.yml in %s, found %d" % (run_dir, len(found)))
    return found[0]


def load_export(path: Path):
    """E1: the export npz; returns (P, X, names, keys).  Refuses any other key list."""
    z = np.load(path, allow_pickle=False)
    keys = tuple(z.files)
    if sorted(keys) != sorted(M.EXPORT_KEYS):
        raise M.EstimatorInputError("export key list %s != expected %s" % (sorted(keys), sorted(M.EXPORT_KEYS)))
    if int(z["step"]) != 30000:
        raise M.EstimatorInputError("export step %r != 30000" % int(z["step"]))
    P = np.asarray(z["c2w_metric_cv"])
    X = np.asarray(z["c2w_input_metric_cv"])
    names = [M.name_key(x) for x in z["names"]]
    if len(names) != len(P) or len(names) != len(X):
        raise M.EstimatorInputError("names / pose lengths differ")
    ts = [float(n.split("/")[-1][:-4]) for n in names]
    if not all(a < b for a, b in zip(ts, ts[1:])):
        raise M.EstimatorInputError("training names are not in strict time order")
    return P, X, names, list(keys)


def a_json(branch: str, A: np.ndarray, info: dict) -> bytes:
    doc = {"branch": branch, "A": [[float(v) for v in row] for row in A], "A_float64_hex": A.astype("<f8").tobytes().hex(),
           "maps": "map/training cameras -> input frame (A.P ~ X), metric OpenCV c2w, TUM world, metres; "
                   "query of branch b = A_b^-1 . G", "info": info}
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def write_bytes(path: Path, data: bytes) -> None:
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(str(tmp), str(path))


def npy_bytes(A: np.ndarray) -> bytes:
    import io

    buf = io.BytesIO()
    np.save(buf, np.ascontiguousarray(A, dtype="<f8"), allow_pickle=False)
    return buf.getvalue()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--method", required=True, choices=["fixed", "H", "HE"])
    ap.add_argument("--expect-names-sha256", required=True)
    ap.add_argument("--expect-ckpt-sha256", required=True)
    a = ap.parse_args(argv)
    t0 = time.time()
    rdir = a.run_dir
    out = a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    if any((out / ("A_%s.%s" % (b, e))).exists() for b in M.BRANCHES for e in ("json", "npy")) or (out / "A_index.json").exists():
        print("refused: A files exist already in %s" % out, file=sys.stderr)
        return 2

    exp_path = rdir / "v2rec" / "cameras" / M.EXPORT_NAME
    try:
        P, X, names, keys = load_export(exp_path)
        checks = M.unit_checks(P, X)
        names_sha = M.sha_text(names)
        cfg = find_config(rdir)
        ckpt = rdir / "slim.ckpt"
        inputs = {"export_npz": str(exp_path), "export_npz_sha256": sha256_file(exp_path), "export_keys": sorted(keys),
                  "config_yml": str(cfg), "config_yml_sha256": sha256_file(cfg), "slim_ckpt": str(ckpt),
                  "slim_ckpt_sha256": sha256_file(ckpt), "names_sha256": names_sha, "n_train": len(names),
                  "first_frame": names[0]}
    except M.EstimatorInputError as e:
        print("E1 unit check failed: %s" % e, file=sys.stderr)
        return 3
    except (OSError, ValueError, KeyError, IndexError) as e:                  # missing / unreadable / malformed input
        print("input unreadable: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 3
    if a.expect_names_sha256 != names_sha:
        print("names sha256 %s != expected %s" % (names_sha, a.expect_names_sha256), file=sys.stderr)
        return 5
    if a.expect_ckpt_sha256 != inputs["slim_ckpt_sha256"]:
        print("slim.ckpt sha256 != expected", file=sys.stderr)
        return 5
    P_eq_X = bool(np.array_equal(P, X))
    if a.method == "fixed" and not P_eq_X:
        print("E6: historical fixed model but P != X bitwise: check the coordinate reading", file=sys.stderr)
        return 4

    A, info = M.estimate_all(P, X)
    e6 = M.e6_check(A) if P_eq_X else None
    if e6 is not None and not e6["pass"]:                                     # checked before anything is written
        print("E6 failed: %s" % json.dumps(e6), file=sys.stderr)
        return 4
    files = {}
    for b in M.BRANCHES:
        jb = a_json(b, A[b], info[b])
        nb = npy_bytes(A[b])
        write_bytes(out / ("A_%s.json" % b), jb)
        write_bytes(out / ("A_%s.npy" % b), nb)
        files[b] = {"json": "A_%s.json" % b, "json_sha256": hashlib.sha256(jb).hexdigest(),
                    "npy": "A_%s.npy" % b, "npy_sha256": hashlib.sha256(nb).hexdigest()}
    rec = {"code": CODE_ID, "method": a.method, "inputs": inputs, "unit_checks": checks, "P_equals_X_bitwise": P_eq_X,
           "branches": {b: {"info": info[b], "A_rot_angle_deg": M.angle_deg(A[b][:3, :3]),
                            "A_trans_norm_cm": float(np.linalg.norm(A[b][:3, 3])) * 100.0} for b in M.BRANCHES},
           "R_fallback_T": bool(info["R"].get("R_fallback_T", False)), "E6": e6}
    write_bytes(out / "estimate_record.json", (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode())
    idx = {"code": CODE_ID, "files": files, "inputs": inputs, "R_fallback_T": rec["R_fallback_T"],
           "P_equals_X_bitwise": P_eq_X, "E6": e6,
           "estimate_record_sha256": sha256_file(out / "estimate_record.json")}
    write_bytes(out / "A_index.json", (json.dumps(idx, indent=1, sort_keys=True) + "\n").encode())
    t1 = time.time()
    write_bytes(out / "timing.json", (json.dumps({"start_unix": t0, "end_unix": t1, "wall_s": round(t1 - t0, 3)},
                                                 indent=1) + "\n").encode())
    print("%s  T %.3f cm  R %.3f deg / %.3f cm%s  S %.3f deg / %.3f cm" % (
        rdir.name, rec["branches"]["T"]["A_trans_norm_cm"], rec["branches"]["R"]["A_rot_angle_deg"],
        rec["branches"]["R"]["A_trans_norm_cm"], " (fallback T)" if rec["R_fallback_T"] else "",
        rec["branches"]["S"]["A_rot_angle_deg"], rec["branches"]["S"]["A_trans_norm_cm"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
