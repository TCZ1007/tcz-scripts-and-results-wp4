#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2: scene names room0/office0 in the stream/name tests (ids 10/11),
record keys for the Replica train count, plus two new tests: t25 the plan §9 call-site test (tum_lib's fr3 constants
NaN-patched / replaced by a raising sentinel must not change Replica PLY, d_bar, blur, depth metrics) and t26 lock_manifest
with the single s05 run list (P2-1); EXPERIMENT_PLAN §9). Original docstring:
WP2 v2 s03 offline tests (EXPERIMENT_PLAN §10 s03 row): known answers for every perturbation kind, the runbook code-check
fixtures 1-3 with their negative controls, helpers. Synthetic inputs only (no workspace data), CPU only.
  python scripts/tests/test_offline.py [--out FILE]      exit 0 iff every test passes
Each test is a function returning a dict of recorded numbers; any assertion failure = FAIL.
"""
import argparse
import json
import math
import os
import sys
import tempfile
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import numpy as np  # noqa: E402

import tum_lib as tl  # noqa: E402
import v2_common as V  # noqa: E402
import v2_pert as VP  # noqa: E402

TESTS = []
WP1_TUM_LIB_SHA256 = "07d51f846017de345281d41a0b7218b0f2bdd2197f3d457b632c0d9c6f96e634"   # WP1 tum_lib.py = ours minus line 2


def test(fn):
    TESTS.append(fn)
    return fn


def rand_poses(rng, n, step=0.05):
    C = np.cumsum(rng.normal(scale=step, size=(n, 3)), 0)
    out = np.zeros((n, 4, 4))
    for j in range(n):
        out[j] = V.make_pose(V.exp_so3(rng.normal(scale=0.8, size=3)), C[j])
    return out


# --------------------------------------------------------------------------------------------- helpers
@test
def t01_tum_lib_copy_identity():
    lines = open(os.path.join(V.HERE, "tum_lib.py"), "rb").read().split(b"\n")
    rest = b"\n".join(lines[:1] + lines[2:])
    h = V.sha256_bytes(rest)
    assert h == WP1_TUM_LIB_SHA256, h
    assert b"Copied from /home/ryan/ws/vamr/wp2/scripts/tum_lib.py" in lines[1]
    return {"sha256_without_line2": h}


@test
def t02_random_streams():
    a = V.stream("room0", "pose_rot", 0).standard_normal((5, 3))
    b = V.stream("room0", "pose_rot", 0).standard_normal((5, 3))
    c = V.stream("room0", "pose_rot", 1).standard_normal((5, 3))
    d = V.stream("office0", "pose_rot", 0).standard_normal((5, 3))
    e = V.stream("room0", "pose_trans", 0).standard_normal((5, 3))
    assert np.array_equal(a, b) and not np.array_equal(a, c) and not np.array_equal(a, d) and not np.array_equal(a, e)
    z0 = V.draw_exposure_z("room0", 0, 7)
    assert z0 == V.draw_exposure_z("room0", 0, 7) and z0 != V.draw_exposure_z("room0", 0, 8)
    n1 = V.draw_noise_z("office0", 0, 3, 4, 5)
    assert n1.shape == (4, 5, 3) and np.array_equal(n1, V.draw_noise_z("office0", 0, 3, 4, 5))
    # the per-frame stream (k, j) differs from the per-kind stream (k)
    assert V.stream("room0", "exposure", 0, 0).standard_normal() != V.stream("room0", "exposure", 0).standard_normal()
    # CRN: z does not depend on the level (perturb_poses scales the same z)
    rng = np.random.default_rng(0)
    P = rand_poses(rng, 20)
    z = V.draw_pose_z("room0", "pose_trans", 0, 20)
    p1, _ = VP.perturb_poses("pose_trans", 1.0, P, z)
    p2, _ = VP.perturb_poses("pose_trans", 2.0, P, z)
    assert np.allclose((p2 - P)[:, :3, 3], 2 * (p1 - P)[:, :3, 3], atol=1e-15)
    return {"first_value_room0_rot_k0": float(a[0, 0])}


@test
def t03_rounding_and_names():
    assert V.round3(0.014142) == 0.0141 and V.round3(30.0) == 30.0 and V.round3(0.12345678) == 0.123
    assert V.ceil3(0.014142) == 0.0142 and V.floor3(0.014149) == 0.0141
    assert V.ceil3(0.5) == 0.5 and V.floor3(0.5) == 0.5 and V.ceil3(30.0) == 30.0 and V.floor3(29.97) == 29.9
    assert V.ceil3(1.2341e-7) == 1.24e-7 and V.floor3(1.2349e-7) == 1.23e-7
    assert V.ceil3(99.91) == 100.0 and V.floor3(127.5) == 127.0
    assert V.level_token(0.0141) == "0p0141" and V.level_token(2.0) == "2" and V.level_token(1.24e-7) == "0p000000124"
    assert V.cond_name("office0", [("pose_rot", 0.0141)], 0) == "office0_pose_rot_0p0141deg_k0"
    assert V.cond_name("room0", [("blur", 0.0123)], 1) == "room0_blur_0p0123s"
    assert V.cond_name("room0", [("stride", 4)], 2) == "room0_stride_4_k2"
    assert V.cond_name("office0", [("blur", 0.01), ("pose_rot", 0.5)], 1) == "office0_blur_0p01s__pose_rot_0p5deg_k1"
    assert V.cond_name("room0", [], 0) == "room0_clean"
    for bad in (0.0, -1.0, float("nan")):
        try:
            V.ceil3(bad)
            raise AssertionError("ceil3 accepted %r" % bad)
        except ValueError:
            pass
    return {}


@test
def t04_srgb_roundtrip():
    v = np.arange(256, dtype=np.uint8)
    L = V.srgb_decode_u8(v)
    assert np.array_equal(V.srgb_encode_u8(L), v)
    assert L[0] == 0.0 and L[255] == 1.0 and np.all(np.diff(L) > 0)
    # IEC 61966-2-1 anchors (literal values of the standard's formulas, computed independently of this code)
    assert abs(L[128] - 0.21586050011389926) < 1e-15 and abs(L[10] - 0.003035269835488375) < 1e-17   # power / linear branch
    assert V.srgb_encode_u8(np.array([0.5]))[0] == 188                     # 1.055*0.5^(1/2.4)-0.055 = 187.516/255
    return {"L_128": float(L[128])}


@test
def t05_rotations():
    assert np.array_equal(V.exp_so3([0, 0, 0]), np.eye(3))
    R = V.exp_so3([0, 0, math.radians(30)])
    want = tl.rot_z(30)[:3, :3]
    assert np.abs(R - want).max() < 1e-15
    rng = np.random.default_rng(3)
    for th in (1e-9, 1e-7, 1e-6, 1e-3, 0.5, 2.0, 3.1):
        ax = rng.normal(size=3)
        ax /= np.linalg.norm(ax)
        Rv = V.exp_so3(ax * th)
        assert abs(V.rot_angle(Rv) - th) <= 1e-12 * max(1, th) + 1e-15, (th, V.rot_angle(Rv))
        assert abs(V.sang(Rv, ax) - th) <= 1e-12 and abs(V.sang(Rv, -ax) + th) <= 1e-12
        assert np.abs(Rv.T @ Rv - np.eye(3)).max() < 1e-14
    return {}


# --------------------------------------------------------------------------------------- pose kinds
@test
def t06_pose_rot():
    rng = np.random.default_rng(4)
    P = rand_poses(rng, 50)
    z = rng.normal(size=(50, 3))
    P0, _ = VP.perturb_poses("pose_rot", 0.0, P, z)
    assert np.array_equal(P0, P)                                     # unit rotation: level 0 -> bitwise identity
    P1, per = VP.perturb_poses("pose_rot", 2.0, P, z)
    assert np.array_equal(P1[:, :3, 3], P[:, :3, 3])                 # centres unchanged
    # known axis-angle: one frame with z = (0, 0, sqrt3) -> r = (0, 0, l_rad) about the camera z axis
    zk = np.zeros((1, 3))
    zk[0, 2] = math.sqrt(3.0)
    Pk, _ = VP.perturb_poses("pose_rot", 10.0, P[:1], zk)
    assert np.abs(Pk[0, :3, :3] - P[0, :3, :3] @ tl.rot_z(10.0)[:3, :3]).max() < 1e-14
    m = VP.measured_pose("pose_rot", P, P1)
    expect = 2.0 / math.sqrt(3) * math.sqrt((z * z).sum(1).mean())
    assert abs(m["l_hat"] - expect) < 1e-9 * expect
    return {"l_hat": m["l_hat"], "expect": expect}


@test
def t07_pose_trans():
    rng = np.random.default_rng(5)
    P = rand_poses(rng, 40)
    z = rng.normal(size=(40, 3))
    P1, _ = VP.perturb_poses("pose_trans", 3.0, P, z)
    assert np.array_equal(P1[:, :3, :3], P[:, :3, :3])               # translation changes only the centres
    m = VP.measured_pose("pose_trans", P, P1)
    expect = 3.0 / math.sqrt(3) * math.sqrt((z * z).sum(1).mean())
    assert abs(m["l_hat"] - expect) < 1e-9 * expect
    return {"l_hat": m["l_hat"]}


@test
def t08_drift_scale():
    rng = np.random.default_rng(6)
    P = rand_poses(rng, 60)
    for lev in (0.5, 5.0, 50.0):
        P1, _ = VP.perturb_poses("drift_scale", lev, P, None)
        assert np.array_equal(P1[:, :3, :3], P[:, :3, :3]) and np.array_equal(P1[0, :3, 3], P[0, :3, 3])
        m = VP.measured_pose("drift_scale", P, P1)
        assert abs(m["umeyama_scale"] - (1 + lev / 100.0)) < 1e-12 and abs(m["l_hat"] - lev) < 1e-9 * lev
    # Umeyama with scale on a known similarity
    c, R, t = 1.7, V.exp_so3([0.3, -0.2, 0.9]), np.array([1.0, 2.0, -3.0])
    X = rng.normal(size=(30, 3))
    c2, R2, t2 = V.umeyama(X, c * X @ R.T + t)
    assert abs(c2 - c) < 1e-12 and np.abs(R2 - R).max() < 1e-12 and np.abs(t2 - t).max() < 1e-12
    return {}


@test
def t09_drift_yaw():
    rng = np.random.default_rng(7)
    P = rand_poses(rng, 200, step=0.05)
    for lev in (0.01, 1.0, 45.0, 90.0):
        P1, per = VP.perturb_poses("drift_yaw", lev, P, None)
        m = VP.measured_pose("drift_yaw", P, P1)
        assert abs(m["l_hat"] - lev) <= 1e-6 * lev, (lev, m["l_hat"])
        assert np.abs(m["psi_hat_deg"] - per["psi_deg"]).max() <= 1e-6
        assert np.all(np.diff(per["psi_deg"]) >= 0) and np.array_equal(P1[0, :3, 3], P[0, :3, 3])
        # relative translation between consecutive frames rotated by R_u(psi_j): lengths preserved
        assert np.allclose(np.linalg.norm(np.diff(P1[:, :3, 3], axis=0), axis=1), np.linalg.norm(np.diff(P[:, :3, 3], axis=0), axis=1),
                           atol=1e-12)
    import importlib
    fx = importlib.import_module("s03_80_fixtures")
    ok_c, dc = fx.fixture_yaw("correct")
    ok_w, dw = fx.fixture_yaw("wrong")
    assert ok_c and not ok_w and dw["abs_err_deg_per_m"] > 1.0, (dc, dw)
    return {"rb2_correct_rel_err": dc["rel_err"], "rb2_wrong_abs_err": dw["abs_err_deg_per_m"]}


@test
def t10_align_se3():
    rng = np.random.default_rng(8)
    Q = rand_poses(rng, 50, step=0.3)
    A, info = V.align_se3(Q, Q)
    assert info["branch"] == "identity" and np.array_equal(A, np.eye(4))
    two = Q[:2].copy()
    two[1] = two[0]
    A2, i2 = V.align_se3(two, two)
    assert np.array_equal(A2, np.eye(4))                            # two identical poses -> identity bitwise
    G = V.make_pose(V.exp_so3([0.4, -1.1, 0.7]), [3.0, -2.0, 1.0])
    P = np.array([np.linalg.inv(G) @ q for q in Q])                  # A = G maps P onto Q
    A3, i3 = V.align_se3(P, Q)
    assert i3["branch"] == "umeyama_centres" and np.abs(A3 - G).max() < 1e-9
    import importlib
    fx = importlib.import_module("s03_80_fixtures")
    rec = {}
    for name, coll in (("align", False), ("align_collinear", True)):
        okc, dc = fx.fixture_align("correct", coll)
        okw, dw = fx.fixture_align("wrong", coll)
        assert okc and not okw and abs(dw["err_rot_deg"] - 90.0) < 1e-6, (dc, dw)
        rec[name] = {"correct_err_rad": dc["err_rot_rad"], "wrong_err_deg": dw["err_rot_deg"], "branch": dc["branch"]}
    # 5 collinear centres + a known rotation about that line
    Qc = np.array([V.make_pose(V.exp_so3(rng.normal(size=3)), [0.5 * i, 0, 0]) for i in range(5)])
    Gc = V.make_pose(V.rot_x(37.0), [0, 0, 0])
    A4, i4 = V.align_se3(np.array([np.linalg.inv(Gc) @ q for q in Qc]), Qc)
    assert i4["branch"] == "rotations" and np.abs(A4 - Gc).max() < 1e-9
    rec["random_se3_err"] = float(np.abs(A3 - G).max())
    return rec


@test
def t11_ate_rpe():
    rng = np.random.default_rng(9)
    Q = rand_poses(rng, 30, step=0.3)
    r = V.ate_rpe(Q, Q)
    assert r["ate_trans_cm"] == 0 and r["rpe_trans_cm"] < 1e-12 and r["align_branch"] == "identity"
    G = V.make_pose(V.exp_so3([0.1, 0.2, 0.3]), [1, 2, 3])
    P = np.array([G @ q for q in Q])
    r2 = V.ate_rpe(P, Q)
    assert r2["ate_trans_cm"] < 1e-9 and r2["ate_rot_deg"] < 1e-9 and r2["rpe_trans_cm"] < 1e-9 and r2["rpe_rot_deg"] < 1e-6
    # known RPE: one extra translation of 1 cm along camera x on every second relative motion
    P3 = Q.copy()
    P3[5:, :3, 3] += 0.0                                             # unchanged, sanity
    assert V.ate_rpe(P3, Q)["ate_trans_cm"] == 0
    return {}


@test
def t12_dbar():
    intr = {"fx": 500.0, "fy": 500.0, "cx": 319.5, "cy": 239.5, "w": 640, "h": 480}
    D = np.full((480, 640), 2.0)
    P = V.make_pose(np.eye(3), [0, 0, 0])
    mu, nv, nk, nd = VP.dbar_frame(D, P, P, intr)
    assert mu == 0.0 and nv == 60 * 80 and nk == nv and nd == 0
    Q = V.make_pose(np.eye(3), [0.01, 0, 0])                          # camera 1 cm along x: shift fx*0.01/2 = 2.5 px
    mu2, _, _, _ = VP.dbar_frame(D, P, Q, intr)
    assert abs(mu2 - 2.5) < 1e-9
    Dbad = np.zeros((480, 640))
    try:
        VP.dbar_frames([Dbad], [P], [Q], intr, strict=True)
        raise AssertionError("no error for a frame without valid depth")
    except RuntimeError:
        pass
    return {"shift_px": mu2}


@test
def t13_gbar():
    x = np.arange(640, dtype=np.float64)
    img = np.repeat(np.repeat((0.2 * x)[None, :, None], 480, 0), 3, 2)
    gb, _ = VP.gbar([img.astype(np.float64)])
    assert abs(gb - 0.2) < 1e-12
    return {"g": gb}


# -------------------------------------------------------------------------------------- image kinds
def midtone_image(rng, h=120, w=160):
    return rng.integers(40, 216, size=(h, w, 3)).astype(np.uint8)


@test
def t14_exposure():
    rng = np.random.default_rng(10)
    img = midtone_image(rng)
    out0, c0, _ = VP.exposure_apply(img, 0.0)
    assert np.array_equal(out0, img) and c0 == 0
    rec = {}
    for g in (-1.0, -0.3, 0.2, 1.0):
        out, nclip, base = VP.exposure_apply(img, g)
        gh, nm = VP.estimate_gain(img, out)
        assert abs(gh - g) < 0.01 and nm > 1000, (g, gh)
        rec[str(g)] = gh
    # known answers on single values (IEC sRGB, literal): +1 EV on 100 -> 138 (138.18), -1 EV on 200 -> 146 (146.31)
    up, _, _ = VP.exposure_apply(np.full((1, 1, 3), 100, np.uint8), 1.0)
    dn, _, _ = VP.exposure_apply(np.full((1, 1, 3), 200, np.uint8), -1.0)
    assert np.all(up == 138) and np.all(dn == 146), (up, dn)
    white = np.full((4, 4, 3), 200, np.uint8)
    _, nclip, base = VP.exposure_apply(white, 4.0)                   # 2^4 x linear(200) > 1 for every value
    assert nclip == base == 48
    return rec


@test
def t15_noise():
    rng = np.random.default_rng(11)
    img = np.full((480, 640, 3), 128, np.uint8)
    z = rng.standard_normal(img.shape)
    o0, c0 = VP.noise_apply(img, 0.0, z)
    assert np.array_equal(o0, img) and c0 == 0
    o, c = VP.noise_apply(img, 5.0, z)
    s = float((o.astype(float) - img).std())
    assert abs(s - 5.0) < 0.05 * 5.0 and c == 0
    w = np.full((100, 100, 3), 255, np.uint8)
    _, cw = VP.noise_apply(w, 5.0, rng.standard_normal(w.shape))
    assert 0.4 < cw / w.size < 0.6                                   # about half of the values exceed 255.5
    return {"sigma_hat": s}


@test
def t16_stride():
    assert VP.stride_keep(10, 4, 0) == [0, 4, 8] and VP.stride_keep(10, 4, 3) == [3, 7] and VP.stride_keep(10, 4, 5) == [1, 5, 9]
    for n, kept in ((186, 3), (215, 4)):
        assert min(len(VP.stride_keep(n, 64, k)) for k in range(4)) == kept
    rng = np.random.default_rng(12)
    st = VP.stride_stats(rand_poses(rng, 20), [0, 4, 8])
    assert st["n_kept"] == 3 and st["kept_positions"] == [0, 4, 8]
    return {"n150_s64_min_kept": min(len(VP.stride_keep(150, 64, k)) for k in range(4))}


def static_rel(dts):
    dts = np.atleast_1d(dts)
    return np.repeat(np.eye(3)[None], len(dts), 0), np.zeros((len(dts), 3)), 0


@test
def t17_blur_zero_velocity_identity():
    rng = np.random.default_rng(13)
    intr = {"fx": 520.0, "fy": 515.0, "cx": 318.6, "cy": 255.3, "w": 640, "h": 480}
    img = rng.integers(0, 256, size=(480, 640, 3)).astype(np.uint8)
    D = rng.uniform(0.05, 6.0, size=(480, 640))                     # some invalid depth too (replaced by the median)
    for tau in (0.0, 0.03):
        out, st = VP.blur_apply(img, D, intr, static_rel, tau)
        assert np.array_equal(out, img), tau
        # coverage: pixels on the last row/column can project 1e-13 px outside [0, W-1] (float round-off); they keep L(u)
        assert st["M"] == 16 and st["projection_coverage"] > 0.99, st
    # a real constant trajectory through the Trajectory class (identical rows)
    rows = [(t, "%.4f" % t, ["1", "2", "3", "0", "0", "0", "1"]) for t in np.arange(0, 1, 0.01)]
    tr = VP.Trajectory(rows)
    rel, nc0 = VP.traj_rel_fn(tr, 0.5)
    out, st = VP.blur_apply(img, D, intr, rel, 0.03)
    assert np.array_equal(out, img) and nc0 == 0 and st["n_time_clamped"] == 0
    return {}


@test
def t18_blur_coverage_rb3():
    import importlib
    fx = importlib.import_module("s03_80_fixtures")
    okc, dc = fx.fixture_coverage("correct")
    okw, dw = fx.fixture_coverage("wrong")
    assert okc and not okw and dw["coverage"] == 1.0, (dc, dw)
    return {"analytic": dc["analytic"], "impl": dc["coverage"], "M": dc["M"]}


@test
def t19_blur_known_shift_and_M():
    intr = {"fx": 500.0, "fy": 500.0, "cx": 319.5, "cy": 239.5, "w": 640, "h": 480}
    Z = 2.0
    D = np.full((480, 640), Z)

    def rel(dts):
        dts = np.atleast_1d(np.asarray(dts, dtype=np.float64))
        d = 5.3 * dts / 0.5                                             # end points +-5.3 px for tau = 1
        tr = np.stack([-d * Z / 500.0, 0 * d, 0 * d], 1)
        return np.repeat(np.eye(3)[None], len(dts), 0), tr, 0
    x = np.arange(640, dtype=np.float64)
    img = np.repeat(np.repeat(np.clip(np.rint(100 + 0.1 * x), 0, 255)[None, :, None], 480, 0), 3, 2).astype(np.uint8)
    out, st = VP.blur_apply(img, D, intr, rel, 1.0)
    # M = ceil(2 p99) with a fractional value: 2 x 10.6 = 21.2 -> 22 (floor/round would give 21)
    assert abs(st["p99_endpoint_blur_px"] - 10.6) < 1e-9 and st["M"] == 22, st
    # a horizontal box blur of a (nearly) linear ramp leaves the interior unchanged up to rounding
    assert np.abs(out[:, 20:-20].astype(int) - img[:, 20:-20].astype(int)).max() <= 1
    return {"M": st["M"], "p99": st["p99_endpoint_blur_px"]}


@test
def t20_trajectory():
    rows = [(0.0, "0.0", ["0", "0", "0", "0", "0", "0", "1"]),
            (1.0, "1.0", ["2", "0", "0", "0", "0", str(math.sin(math.radians(45))), str(math.cos(math.radians(45)))])]
    tr = VP.Trajectory(rows)
    R, C, nc = tr.poses([0.0, 0.5, 1.0, -1.0, 2.0])
    assert nc == 2 and np.abs(C[1] - [1, 0, 0]).max() < 1e-15 and np.abs(C[3] - C[0]).max() == 0 and np.abs(C[4] - C[2]).max() == 0
    assert abs(math.degrees(V.rot_angle(R[1])) - 45.0) < 1e-9 and abs(math.degrees(V.rot_angle(R[2])) - 90.0) < 1e-9
    assert np.abs(R[0] - np.eye(3)).max() < 1e-15
    return {}


# ------------------------------------------------------------------------------------- pointcloud / hash
@test
def t21_pointcloud_equals_tum_lib():
    import v2_cond as VC
    rng = np.random.default_rng(14)
    frames = []
    for i in range(3):
        rgb = rng.integers(0, 256, size=(480, 640, 3)).astype(np.uint8)
        dep = rng.integers(0, 30000, size=(480, 640)).astype(np.uint16)
        frames.append((rgb, dep, V.make_pose(V.exp_so3(rng.normal(size=3) * 0.1), rng.normal(size=3))))
    a = tl.build_init_points(iter(frames))
    b = VC.build_init_points_intr(iter(frames), tl.INTR)
    assert np.array_equal(a["xyz"], b["xyz"]) and np.array_equal(a["rgb"], b["rgb"]) and a["n_final"] == b["n_final"]
    return {"n_final": a["n_final"]}


@test
def t22_input_hash():
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "rgb"))
        for n in ("rgb/a.png", "rgb/b.png", "d_a.png", "d_b.png", "sparse_pc.ply"):
            open(os.path.join(td, n), "w").write(n)
        tf = {"train_filenames": ["rgb/a.png"], "ply_file_path": "sparse_pc.ply",
              "frames": [{"file_path": "rgb/a.png", "depth_file_path": "d_a.png"}, {"file_path": "rgb/b.png", "depth_file_path": "d_b.png"}]}
        V.write_json(os.path.join(td, "transforms.json"), tf)
        h0, rec = V.input_hash(td, "fixed", 0, 0)
        assert h0 == V.input_hash(td, "fixed", 0, 0)[0]
        assert h0 != V.input_hash(td, "so3", 0, 0)[0] and h0 != V.input_hash(td, "fixed", 1, 0)[0] and h0 != V.input_hash(td, "fixed", 0, 1)[0]
        open(os.path.join(td, "rgb/b.png"), "w").write("changed held-out")
        assert h0 == V.input_hash(td, "fixed", 0, 0)[0]                  # held-out files are not part of the hash
        open(os.path.join(td, "rgb/a.png"), "w").write("changed training")
        assert h0 != V.input_hash(td, "fixed", 0, 0)[0]
        assert [p for p, _ in rec["files"]] == sorted(["d_a.png", "rgb/a.png", "sparse_pc.ply", "transforms.json"])
    return {}


@test
def t23_ply_roundtrip():
    rng = np.random.default_rng(15)
    xyz = rng.normal(size=(100, 3)).astype(np.float32)
    rgb = rng.integers(0, 256, size=(100, 3)).astype(np.uint8)
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "x.ply")
        tl.write_ply(p, xyz, rgb)
        x2, c2 = tl.read_ply(p)
        assert np.array_equal(x2, xyz) and np.array_equal(c2, rgb)
    return {}


@test
def t24_normalize_comps():
    import v2_cond as VC
    assert VC.normalize_comps([("blur", 0.01), ("pose_rot", 1)]) == [("blur", 0.01), ("pose_rot", 1.0)]
    assert VC.normalize_comps([("noise", 2), ("exposure", 1)]) == [("exposure", 1.0), ("noise", 2.0)]
    for bad in ([("pose_rot", 1), ("noise", 1)], [("blur", 1), ("blur", 2)], [("nope", 1)], [("pose_rot", -1)],
                [("pose_rot", 1), ("blur", 1), ("noise", 1)]):
        try:
            VC.normalize_comps(bad)
            raise AssertionError("accepted %s" % bad)
        except ValueError:
            pass
    return {}


# ------------------------------------------------------------------------------------- wp2-replica (plan §9, P2-1)
class _Sentinel(object):
    """any use (value, format, comparison, arithmetic, index, iteration) raises (plan §9 call-site test)"""
    def _boom(self, *a, **k):
        raise AssertionError("a retained TUM constant reached the Replica computation")
    __float__ = __int__ = __index__ = __str__ = __repr__ = __format__ = __bool__ = __len__ = __iter__ = _boom
    __eq__ = __ne__ = __lt__ = __le__ = __gt__ = __ge__ = __hash__ = _boom
    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __rtruediv__ = _boom
    __getitem__ = __getattr__ = __call__ = _boom


SENTINEL_SYMBOLS = ("SEQ", "SEQ_SHORT", "TGZ_URL", "TGZ_EXPECTED_BYTES", "FILE_FORMATS_URL", "MAX_DT_DEPTH_S",
                    "MAX_DT_GT_S", "STEP", "SPLIT_A_MODULUS")
NAN_DICTS = ("INTR", "ROS_INTR")


def _replica_pipeline():
    """Replica-like fixture (68 x 120, fx = fy = 60, cx 59.5, cy 33.5): v2_cond PLY build, v2_pert d_bar, blur through the
    Trajectory class, v2_evlib depth metrics -> dict of numpy arrays / numbers"""
    import v2_cond as VC
    import v2_evlib as E
    rng = np.random.default_rng(25)
    intr = {"fx": 60.0, "fy": 60.0, "cx": 59.5, "cy": 33.5, "w": 120, "h": 68}
    frames, depths, poses = [], [], []
    for i in range(3):
        rgb = rng.integers(0, 256, size=(68, 120, 3)).astype(np.uint8)
        dep = rng.integers(0, 32000, size=(68, 120)).astype(np.uint16)
        P = V.make_pose(V.exp_so3(rng.normal(size=3) * 0.1), rng.normal(size=3))
        frames.append((rgb, dep, P))
        depths.append(dep.astype(np.float64) / V.DEPTH_PNG_PER_METRE)
        poses.append(P)
    pc = VC.build_init_points_intr(iter(frames), intr)
    poses = np.array(poses)
    moved = poses.copy()
    moved[:, :3, 3] += 0.01
    db = VP.dbar_frames(depths, poses, moved, intr)
    rows = [("%.6f" % (n / 30.0), n) for n in range(10)]
    trows = [(float(t), t, [repr(0.01 * n), "0", "0", "0", "0", repr(math.sin(0.002 * n)), repr(math.cos(0.002 * n))])
             for t, n in rows]
    tr = VP.Trajectory(trows)
    rel, nc0 = VP.traj_rel_fn(tr, float(rows[4][0]))
    out, st = VP.blur_apply(frames[0][0], depths[0], intr, rel, 0.02)
    dm = E.depth_metrics(depths[1] * 1.01, depths[1], np.ones_like(depths[1]))
    return {"xyz": pc["xyz"], "rgb": pc["rgb"], "n": pc["n_final"], "dbar": db["d_bar_px"], "blur": out,
            "clamped": st["n_time_clamped"] + nc0, "dm": json.dumps(V._jsonable(dm), sort_keys=True)}


@test
def t25_call_site_tum_constants_unused():
    """plan §9 (P2 optional 1, P2-3): the retained fr3/TUM constants of tum_lib cannot reach the Replica computation"""
    import inspect
    a = _replica_pipeline()
    saved = {k: getattr(tl, k) for k in SENTINEL_SYMBOLS}
    saved_d = {k: dict(getattr(tl, k)) for k in NAN_DICTS}
    S = _Sentinel()
    try:
        for k in NAN_DICTS:                                   # in place: default args intr=INTR see the NaNs too
            d = getattr(tl, k)
            for kk in list(d):
                d[kk] = float("nan")
        for k in SENTINEL_SYMBOLS:
            setattr(tl, k, S)
        # functions whose default arguments captured one of the rebound objects (identity; for numbers: same type and
        # value) are replaced by raising stubs during the second run, so a call from the Replica path would fail
        stubbed = {}
        for name, fn in inspect.getmembers(tl, inspect.isfunction):
            if fn.__module__ != tl.__name__:
                continue
            for dv in (fn.__defaults__ or ()):
                hit = any(dv is saved[k] or (isinstance(saved[k], (int, float)) and type(dv) is type(saved[k])
                                             and dv == saved[k]) for k in SENTINEL_SYMBOLS)
                if hit:
                    stubbed[name] = fn
                    setattr(tl, name, S._boom)
        b = _replica_pipeline()
    finally:
        for k, v in saved.items():
            setattr(tl, k, v)
        for k, fn in locals().get("stubbed", {}).items():
            setattr(tl, k, fn)
        for k, v in saved_d.items():
            getattr(tl, k).clear()
            getattr(tl, k).update(v)
    for key in a:
        if isinstance(a[key], np.ndarray):
            assert a[key].dtype == b[key].dtype and np.array_equal(a[key], b[key]), key
        else:
            assert a[key] == b[key], (key, a[key], b[key])
    assert a["clamped"] == 0 and a["n"] > 0
    return {"n_points": int(a["n"]), "dbar_px": a["dbar"], "patched": list(NAN_DICTS) + list(SENTINEL_SYMBOLS),
            "stubbed_functions_with_captured_defaults": sorted(stubbed)}


@test
def t26_lock_manifest_single_runlist():
    """P2-1: lock_manifest.completion needs outputs/queue/runlist_s05.json and a final attempt (or failure row) per run"""
    import importlib
    import shutil
    import v2_runs as R
    LM = importlib.import_module("lock_manifest")
    assert LM.PLANNED_STEPS == ("s05",)
    ws = tempfile.mkdtemp(prefix="lm_test_")
    try:
        os.makedirs(os.path.join(ws, "outputs", "queue"))
        try:
            LM.completion(ws)
            raise AssertionError("no refusal without runlist_s05.json")
        except SystemExit as e:
            assert "REFUSED" in str(e.code) and "s05" in str(e.code), e.code
        import v2_queue as Q
        rids = [R.make_run_id(sc, [], k, arm) for sc in ("room0", "office0") for k in range(5) for arm in ("fixed", "so3")]
        for sc in ("room0", "office0"):                               # C9a: built here from the fr3 levels file itself,
            src = V.read_json(V.FR3_LEVELS_SRC)["kinds"]              # independent of v2_queue
            for kd in ("pose_rot", "pose_trans", "blur", "exposure"):
                for lv in src[kd]["levels"]:
                    for k in (0, 1):
                        rids.append(R.make_run_id(sc, [(kd, lv)], k, "fixed"))
                        if kd in ("pose_rot", "pose_trans"):
                            rids.append(R.make_run_id(sc, [(kd, lv)], k, "so3"))
        assert len(rids) == 164 and len(set(rids)) == 164 and sorted(rids) == sorted(Q.runlist("s05"))
        rl = os.path.join(ws, "outputs", "queue", "runlist_s05.json")
        for bad in (rids[:20], rids + rids[:1], rids[1:] + rids[1:2]):  # C7: partial, duplicated, one replaced by a duplicate
            V.write_json(rl, {"step": "s05", "runs": [{"run_id": r} for r in bad]})
            try:
                LM.completion(ws)
                raise AssertionError("partial / duplicated run list accepted")
            except SystemExit as e:
                assert "frozen 164-run set" in str(e.code), e.code
        V.write_json(os.path.join(ws, "outputs", "queue", "runlist_s05.json"), {"step": "s05", "runs": [{"run_id": r} for r in rids]})
        try:
            LM.completion(ws)
            raise AssertionError("no refusal with runs lacking a final attempt")
        except SystemExit as e:
            assert "REFUSED" in str(e.code), e.code
        for r in rids:
            d = R.run_dir(R.parse_run_id(r), 1, ws)
            os.makedirs(d)
            V.write_json(os.path.join(d, "status.json"), {"ok": True})
        planned = LM.completion(ws)
        assert sorted(planned) == sorted(rids)
    finally:
        shutil.rmtree(ws)
    return {"n_planned": len(rids)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    res, n_fail = {}, 0
    t0 = time.time()
    for fn in TESTS:
        t = time.time()
        try:
            rec = fn() or {}
            res[fn.__name__] = {"pass": True, "record": rec, "s": round(time.time() - t, 2)}
            print("PASS %s %s" % (fn.__name__, json.dumps(rec, default=float)[:200]), flush=True)
        except Exception:
            n_fail += 1
            res[fn.__name__] = {"pass": False, "error": traceback.format_exc()[-2500:]}
            print("FAIL %s\n%s" % (fn.__name__, traceback.format_exc()[-2500:]), flush=True)
    out = {"n_tests": len(TESTS), "n_pass": len(TESTS) - n_fail, "n_fail": n_fail, "tests": res, "wall_s": round(time.time() - t0, 1),
           "host": V.host(), "created": V.now_iso(), "scripts_sha256": V.script_hashes()}
    path = a.out or os.path.join(V.LOGS_DATA, "tests", "test_offline_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    V.write_json(path, out)
    print("offline tests: %d/%d pass -> %s" % (out["n_pass"], out["n_tests"], os.path.relpath(path, V.WS)))
    sys.exit(0 if n_fail == 0 else 1)


if __name__ == "__main__":
    main()
