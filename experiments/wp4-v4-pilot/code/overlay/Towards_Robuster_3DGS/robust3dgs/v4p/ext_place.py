"""P-solve mode `ext` (FROZEN_RULES_v4_pose.md 23.5), inside the sandbox: place an external RGB-D trajectory (CameraTrajectory.txt
of ORB-SLAM3 or of the Open3D fallback, TUM format, camera-to-world, OpenCV camera axes) into the input poses' frame.

    python -m robust3dgs.v4p.ext_place solve --scene fr1 --k 4 --pkg <pkg>/train --pool <pool> --ext <ext run>/result
        --out <traj dir>

Poses at the training frames (matched by RGB timestamp); a training frame without a pose gets one interpolated in time
(centre linear, rotation SLERP) between the nearest tracked frames, or the nearest tracked pose at either end.  One SE(3)
fit (Umeyama, no scale) of the tracked training frames' centres onto the input X's centres places the trajectory:
Y = T_fit * Y_ext.  Reads only the package, its pool (for the Y cloud) and the external result; never a reference pose.
Writes Y.npz, sparse_pc_Y.ply, solve_record.json (mode 'ext'), cost.json.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import proto as PR

TS_TOL = 5e-5           # s; ORB-SLAM3 writes timestamps with 6 decimals


def quat_to_R(q):
    x, y, z, w = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def R_to_quat(R):
    """(x, y, z, w), w >= 0; Shepperd's method (stable when a component is near zero)"""
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    if tr > 0:
        S = np.sqrt(tr + 1.0) * 2
        q = [(R[2, 1] - R[1, 2]) / S, (R[0, 2] - R[2, 0]) / S, (R[1, 0] - R[0, 1]) / S, 0.25 * S]
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        S = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        q = [0.25 * S, (R[0, 1] + R[1, 0]) / S, (R[0, 2] + R[2, 0]) / S, (R[2, 1] - R[1, 2]) / S]
    elif R[1, 1] > R[2, 2]:
        S = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        q = [(R[0, 1] + R[1, 0]) / S, 0.25 * S, (R[1, 2] + R[2, 1]) / S, (R[0, 2] - R[2, 0]) / S]
    else:
        S = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        q = [(R[0, 2] + R[2, 0]) / S, (R[1, 2] + R[2, 1]) / S, 0.25 * S, (R[1, 0] - R[0, 1]) / S]
    q = np.asarray(q, dtype=np.float64)
    q = q / np.linalg.norm(q)
    return -q if q[3] < 0 else q


def slerp(q0, q1, u):
    d = float(np.dot(q0, q1))
    if d < 0:
        q1, d = -q1, -d
    if d > 0.9995:
        q = q0 + u * (q1 - q0)
        return q / np.linalg.norm(q)
    th = np.arccos(d)
    return (np.sin((1 - u) * th) * q0 + np.sin(u * th) * q1) / np.sin(th)


def read_tum(p: Path):
    ts, P = [], []
    for line in open(p):
        if line.startswith("#") or not line.strip():
            continue
        v = [float(x) for x in line.split()]
        T = np.eye(4)
        T[:3, :3] = quat_to_R(np.array(v[4:8]))
        T[:3, 3] = v[1:4]
        ts.append(v[0])
        P.append(T)
    order = np.argsort(ts)
    return np.asarray(ts)[order], np.asarray(P)[order]


def at_frames(t_ext, P_ext, t_tr):
    """poses at the training timestamps; -> (poses, tracked mask, n interpolated, n held at the ends)"""
    n = len(t_tr)
    out = np.repeat(np.eye(4)[None], n, axis=0)
    tracked = np.zeros(n, dtype=bool)
    for i, t in enumerate(t_tr):
        j = int(np.argmin(np.abs(t_ext - t))) if len(t_ext) else -1
        if j >= 0 and abs(t_ext[j] - t) <= TS_TOL:
            out[i], tracked[i] = P_ext[j], True
    idx = np.flatnonzero(tracked)
    if len(idx) == 0:
        raise RuntimeError("no training frame has an external pose")
    n_interp = n_hold = 0
    for i in np.flatnonzero(~tracked):
        lo, hi = idx[idx < i], idx[idx > i]
        if len(lo) and len(hi):
            a, b = lo[-1], hi[0]
            u = (t_tr[i] - t_tr[a]) / (t_tr[b] - t_tr[a])
            out[i, :3, 3] = (1 - u) * out[a, :3, 3] + u * out[b, :3, 3]
            out[i, :3, :3] = quat_to_R(slerp(R_to_quat(out[a, :3, :3]), R_to_quat(out[b, :3, :3]), u))
            n_interp += 1
        else:
            out[i] = out[lo[-1] if len(lo) else hi[0]]
            n_hold += 1
    return out, tracked, n_interp, n_hold


def umeyama_se3(src, dst):
    mu_s, mu_d = src.mean(0), dst.mean(0)
    H = (src - mu_s).T @ (dst - mu_d)
    U, _, Vt = np.linalg.svd(H)
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    return R, mu_d - R @ mu_s


def place(X, t_tr, t_ext, P_ext):
    E, tracked, n_interp, n_hold = at_frames(t_ext, P_ext, t_tr)
    R, t = umeyama_se3(E[tracked, :3, 3], X[tracked, :3, 3])
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, t
    Y = np.einsum("ij,njk->nik", T, E)
    res = np.linalg.norm(Y[tracked, :3, 3] - X[tracked, :3, 3], axis=1)
    info = {"n_train": int(len(X)), "n_tracked": int(tracked.sum()), "tracked_fraction": float(tracked.mean()),
            "n_interpolated": n_interp, "n_held_at_ends": n_hold, "T_fit": T.tolist(),
            "fit_residual_rms_cm": float(np.sqrt((res ** 2).mean()) * 100)}
    return Y, info


def cmd_solve(a) -> int:
    from robust3dgs.v3 import package as PK

    t_all = time.time()
    pkg, pool, out, ext = Path(a.pkg), Path(a.pool), Path(a.out), Path(a.ext)
    man = PR.read_json(pkg / "PKG_MANIFEST.json")
    if man["kind"] != "N":
        raise SystemExit("ext solve from an N package")
    nx = np.load(str(pkg / "X.npz"), allow_pickle=False)
    X = np.asarray(nx["X"], dtype=np.float64)
    names = [str(x) for x in nx["names"]]
    t_tr = np.asarray(nx["timestamps"], dtype=np.float64)
    tf = PR.read_json(pkg / "transforms.json")
    intr = PK.intrinsics_of(tf)
    erec = PR.read_json(ext / "ext_record.json")
    if not (erec.get("exit") == 0 and erec.get("access_check_pass") is True):
        raise SystemExit("external run did not pass (exit %s, access %s)" % (erec.get("exit"), erec.get("access_check_pass")))
    t_ext, P_ext = read_tum(ext / "CameraTrajectory.txt")
    Y, info = place(X, t_tr, t_ext, P_ext)
    np.savez(str(out / "Y.npz"), Y=Y, names=np.array(names))
    T, s = PK.load_norm_cell(pkg / "norm_cell.json")
    b, crec = PK.cloud_bytes(T, pool, names, Y, intr)
    with open(out / "sparse_pc_Y.ply", "wb") as fh:
        fh.write(b)
    rec = {"mode": "ext", "scene": a.scene, "k": a.k, "branch": "external RGB-D trajectory (%s), SE(3)-placed onto X" % erec.get("engine", "orbslam3"),
           "end_state": "external", "placement": info, "external_record": erec,
           "external_trajectory_sha256": PR.sha256_file(ext / "CameraTrajectory.txt"), "Y_equals_X": bool(np.array_equal(Y, X)),
           "n_package_sha256": PR.sha256_file(pkg / "PKG_MANIFEST.json"), "package_kind": man["kind"],
           "package_cell": man["cell"], "X_sha256": PR.arr_sha(X), "Y_sha256": PR.arr_sha(Y),
           "cloud": dict(crec, poses="Y (ext)"),
           "code_sha256": {"ext_place.py": PR.sha256_file(Path(__file__))}}
    PR.write_json(out / "solve_record.json", rec)
    PR.write_json(out / "cost.json", {"solve_total_wall_s": round(time.time() - t_all, 2),
                                      "external_wall_s": erec.get("wall_s")})
    print("solve ext %s k%d: %d / %d training frames tracked (%d interpolated, %d held), fit residual %.2f cm" % (
        man["cell"], a.k, info["n_tracked"], info["n_train"], info["n_interpolated"], info["n_held_at_ends"],
        info["fit_residual_rms_cm"]))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("solve")
    s.add_argument("--scene", required=True, choices=sorted(PR.SCENE_ID))
    s.add_argument("--k", type=int, required=True)
    s.add_argument("--pkg", required=True)
    s.add_argument("--pool", required=True)
    s.add_argument("--ext", required=True)
    s.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    return cmd_solve(a)


if __name__ == "__main__":
    sys.exit(main())
