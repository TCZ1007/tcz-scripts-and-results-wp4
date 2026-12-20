#!/usr/bin/env python
"""Fixed fixtures for the runbook code checks 1-3 (EXPERIMENT_PLAN §4.7), each run against the real implementation
('correct') or the historical buggy variant ('wrong', NEGATIVE CONTROL). Exit 0 iff the fixture check passes, so every
'wrong' variant must exit non-zero.
  python scripts/s03_80_fixtures.py --fixture align|align_collinear|yaw|coverage --variant correct|wrong [--out FILE]
align           Q: two cameras, centres (0,0,0), (1,0,0) m, orientations I and R_y(30 deg); P = Q rotated about the x axis
                (the line through both centres) by 90 deg. Correct align_se3 recovers R_x(-90 deg) (error <= 1e-9 rad);
                wrong = centres-only Umeyama, blind to the rotation about the line (returns I, 90 deg error)
align_collinear same with 5 collinear cameras (x = 0..4 m, orientations R_y(0, 15, 30, 45, 60 deg))
yaw             u = (0,0,1), 226 cameras every 0.1 m along x (22.5 m), orientation I, l = +15 deg/m (end 337.5 deg);
                correct kappa_hat within 1e-6 relative of 15 and |psi_hat - psi| <= 1e-6 deg; wrong = per-frame
                principal yaw regressed directly (off by > 1 deg/m)
coverage        640x480, K = (500, 500, 319.5, 239.5), depth 2 m everywhere, camera translating along x so that the
                exposure end points shift pixels by +-320 px; coverage must equal the analytic
                mean_m #{x in 0..639 : 0 <= x + d_m <= 639} / 640 within 1e-9; wrong = source-depth validity (1.0)
"""
import argparse
import json
import math
import os
import sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_pert as VP  # noqa: E402


def align_centres_only(P, Q):
    """WRONG variant: rigid Umeyama on the camera centres only (ignores orientations); 2 points -> no information about
    the rotation about their line; returns the minimal-rotation solution"""
    CP, CQ = np.asarray(P)[:, :3, 3], np.asarray(Q)[:, :3, 3]
    _, R, t = V.umeyama(CP, CQ, with_scale=False)       # rank-1 cross-covariance: no information about the line rotation
    return V.make_pose(R, t)


def fixture_align(variant, collinear=False):
    if collinear:
        Q = np.array([V.make_pose(V.rot_y3(15.0 * i), [float(i), 0, 0]) for i in range(5)])
    else:
        Q = np.array([V.make_pose(np.eye(3), [0, 0, 0]), V.make_pose(V.rot_y3(30.0), [1.0, 0, 0])])
    G = V.make_pose(V.rot_x(90.0), [0, 0, 0])
    P = np.array([G @ q for q in Q])                    # centres on the x axis unchanged, orientations rotated
    A = V.align_se3(P, Q)[0] if variant == "correct" else align_centres_only(P, Q)
    want = V.make_pose(V.rot_x(-90.0), [0, 0, 0])
    err_rot = V.rot_angle(A[:3, :3].T @ want[:3, :3])
    err_t = float(np.linalg.norm(A[:3, 3] - want[:3, 3]))
    ok = err_rot <= 1e-9 and err_t <= 1e-9
    return ok, {"err_rot_rad": err_rot, "err_rot_deg": math.degrees(err_rot), "err_t_m": err_t, "n_cameras": len(Q),
                "branch": V.align_se3(P, Q)[1]["branch"] if variant == "correct" else "centres-only umeyama (wrong)"}


def fixture_yaw(variant):
    n = 226
    C = np.zeros((n, 4, 4))
    for j in range(n):
        C[j] = V.make_pose(np.eye(3), [0.1 * j, 0.0, 0.0])
    u = np.array([0.0, 0.0, 1.0])
    lev = 15.0
    s = VP.path_length(C[:, :3, 3])
    psi = np.zeros(n)
    for j in range(1, n):
        psi[j] = psi[j - 1] + lev * (s[j] - s[j - 1])
    Rin = np.array([V.exp_so3(u * math.radians(psi[j])) for j in range(n)])
    if variant == "correct":
        kap, ph = VP.recover_yaw(C[:, :3, :3], Rin, u, s)
    else:
        kap, ph = VP.recover_yaw_wrapped_variant(C[:, :3, :3], Rin, u, s)
    err = abs(kap - lev) / lev
    perr = float(np.abs(np.asarray(ph) - psi).max())
    ok = err <= 1e-6 and perr <= 1e-6
    return ok, {"kappa_hat": kap, "rel_err": err, "abs_err_deg_per_m": abs(kap - lev), "max_psi_err_deg": perr,
                "psi_end_deg": float(psi[-1]), "path_m": float(s[-1]), "monotone": bool(np.all(np.diff(psi) > 0))}


def fixture_coverage(variant):
    H, W = 480, 640
    intr = {"fx": 500.0, "fy": 500.0, "cx": 319.5, "cy": 239.5, "w": W, "h": H}
    Z = 2.0
    depth = np.full((H, W), Z)
    img = np.full((H, W, 3), 128, np.uint8)
    tau = 1.0
    end_px = 320.0

    def rel(dts):
        dts = np.asarray(dts, dtype=np.float64)
        d = end_px * dts / (tau / 2.0)                      # pixel shift at time dt (end points +-320 px)
        tx = -d * Z / intr["fx"]                            # camera moves so that x_m = x + d
        Rr = np.repeat(np.eye(3)[None], len(dts), 0)
        tr = np.stack([tx, np.zeros_like(tx), np.zeros_like(tx)], 1)
        return Rr, tr, 0
    _, st = VP.blur_apply(img, depth, intr, rel, tau)
    M = st["M"]
    xs = np.arange(W)
    cov = 0.0
    for m in range(M):
        dm = -end_px + 2 * end_px * (m + 0.5) / M
        cov += np.count_nonzero((xs + dm >= 0) & (xs + dm <= W - 1)) / float(W)
    analytic = cov / M
    got = st["projection_coverage"] if variant == "correct" else VP.blur_coverage_wrong_variant(st)
    ok = abs(got - analytic) <= 1e-9
    return ok, {"coverage": got, "analytic": analytic, "abs_err": abs(got - analytic), "M": M,
                "source_depth_valid_frac": st["source_depth_valid_frac"], "endpoint_set_empty": st["endpoint_set_empty"]}


FIX = {"align": lambda v: fixture_align(v), "align_collinear": lambda v: fixture_align(v, True), "yaw": fixture_yaw,
       "coverage": fixture_coverage}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", choices=sorted(FIX), required=True)
    ap.add_argument("--variant", choices=["correct", "wrong"], required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    ok, det = FIX[a.fixture](a.variant)
    rec = {"fixture": a.fixture, "variant": a.variant, "pass": bool(ok), "details": det, "created": V.now_iso(),
           "scripts_sha256": V.script_hashes(["s03_80_fixtures.py", "v2_common.py", "v2_pert.py"])}
    if a.out:
        V.write_json(a.out, rec)
    print(json.dumps({"fixture": a.fixture, "variant": a.variant, "pass": bool(ok), "details": det}, default=float))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
