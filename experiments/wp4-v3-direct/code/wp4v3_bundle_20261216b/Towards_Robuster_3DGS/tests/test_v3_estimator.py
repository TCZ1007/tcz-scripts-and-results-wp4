"""WP4 v3 experiment-1 estimator: DECISIONS E1-E3, E4 (a)-(c), E6 (CPU, float64).

E4 tolerances (frozen): (a) shift test 1e-5 m (identity case 1e-9 m); (b) R test 1e-8 rad and 1e-8 m; (c) relative-motion
invariance 1e-9 m / 1e-9 deg; E6 A_T, A_S bitwise identity and A_R within 1e-9; E2 det R = +1 within 1e-9."""
from __future__ import annotations

import json
import math
import os
import sys
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_estimate as EST
from robust3dgs.v3 import exp1_math as M
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3_common as C  # noqa: E402

REAL = "fr1_clean_k1_H"           # E4 (a): "fr1 Clean k1 H" (non-collinear TUM training trajectory)
REAL_ROT = "fr1_pose_rot_7p34deg_k1_H"


def shift(P, v):
    Q = np.array(P, copy=True)
    Q[:, :3, 3] += v
    return Q


def angle_between(R1, R2):
    return float(M.rot_angle((R1.T @ R2)[None])[0])


class TestWeiszfeldAndT(unittest.TestCase):
    def test_median_of_identical_rows_is_exact(self):
        d = np.tile([0.1, -0.2, 0.3], (7, 1))
        y, info = M.weiszfeld(d)
        self.assertTrue(np.array_equal(y, d[0]))
        self.assertTrue(info["converged"])

    def test_robust_to_outliers(self):
        rng = np.random.default_rng(C.SEED)
        d = np.tile([0.05, 0.0, -0.02], (40, 1)) + 1e-4 * rng.standard_normal((40, 3))
        d[:8] += [1.0, 2.0, -1.5]                                  # 20 % gross outliers
        y, _ = M.weiszfeld(d)
        self.assertLess(np.linalg.norm(y - [0.05, 0.0, -0.02]), 5e-3)

    def test_iteration_cap(self):
        rng = np.random.default_rng(1)
        d = rng.standard_normal((50, 3))
        _, info = M.weiszfeld(d)
        self.assertLessEqual(info["iterations"], M.WEISZFELD_MAX_IT)

    def test_E4a_shift_identity_case(self):
        P, X, _, _ = C.load_real(REAL)
        Ps = shift(X, np.array([0.10, 0.0, 0.0]))                   # P = X, then shifted by +0.10 m e_x
        A_T, _ = M.estimate_T(Ps, X)
        self.assertLessEqual(np.abs(A_T[:3, 3] - np.array([-0.10, 0, 0])).max(), 1e-9)
        self.assertTrue(np.array_equal(A_T[:3, :3], np.eye(3)))

    def test_E4a_shift_real(self):
        P, X, _, _ = C.load_real(REAL)
        A0, _ = M.estimate_T(P, X)
        A1, _ = M.estimate_T(shift(P, np.array([0.10, 0.0, 0.0])), X)
        self.assertLessEqual(np.abs(A1[:3, 3] - (A0[:3, 3] - np.array([0.10, 0, 0]))).max(), 1e-5)

    def test_E4a_shift_real_rotation_condition(self):
        P, X, _, _ = C.load_real(REAL_ROT)
        A0, _ = M.estimate_T(P, X)
        A1, _ = M.estimate_T(shift(P, np.array([0.10, 0.0, 0.0])), X)
        self.assertLessEqual(np.abs(A1[:3, 3] - (A0[:3, 3] - np.array([0.10, 0, 0]))).max(), 1e-5)


class TestRobustRigid(unittest.TestCase):
    def A_true(self):
        return M.make_A(C.rot_axis_angle([1, 1, 1], 5.0), np.array([0.10, 0.0, 0.0]))   # 5 deg about (1,1,1)/sqrt3, 0.10 m

    def check_R_equivariance(self, P, X):
        At = self.A_true()
        A0, i0 = M.estimate_R(P, X)
        A1, i1 = M.estimate_R(M.apply_A(At, P), X)
        self.assertFalse(i0["R_fallback_T"])
        expect = A0 @ np.linalg.inv(At)
        self.assertLessEqual(angle_between(A1[:3, :3], expect[:3, :3]), 1e-8)
        self.assertLessEqual(np.abs(A1[:3, 3] - expect[:3, 3]).max(), 1e-8)
        self.assertAlmostEqual(i0["delta_m"], i1["delta_m"], delta=1e-9)

    def test_E4b_real_clean(self):
        P, X, _, _ = C.load_real(REAL)
        self.check_R_equivariance(P, X)

    def test_E4b_real_rotation(self):
        P, X, _, _ = C.load_real(REAL_ROT)
        self.check_R_equivariance(P, X)

    def test_E4b_identity_input(self):
        P, X, _, _ = C.load_real(REAL)
        self.check_R_equivariance(X, X)

    def test_recovers_known_transform_with_outliers(self):
        rng = np.random.default_rng(C.SEED)
        P, X, _, _ = C.load_real(REAL)
        At = self.A_true()
        Xs = M.apply_A(At, P)
        Xs[:, :3, 3] += 0.002 * rng.standard_normal((len(P), 3))
        Xs[::10, :3, 3] += 0.5                                     # 10 % outliers of 0.5 m
        A, info = M.estimate_R(P, Xs)
        R0, t0 = M.weighted_kabsch(M.centres(P), M.centres(Xs), np.ones(len(P)))      # unweighted fit, same data
        e_rob = np.abs(A[:3, 3] - At[:3, 3]).max()
        e_ls = np.abs(t0 - At[:3, 3]).max()
        self.assertLess(e_rob, 0.5 * e_ls)                           # Huber IRLS reduces the outlier bias
        self.assertLess(e_rob, 0.02)                                 # sanity bound (not a frozen value)
        self.assertLess(angle_between(A[:3, :3], At[:3, :3]), angle_between(R0, At[:3, :3]))
        self.assertGreater(info["n_downweighted"], 0)

    def test_delta_rule_and_floor(self):
        P, X, _, _ = C.load_real(REAL)
        _, info = M.estimate_R(P, X)
        self.assertGreaterEqual(info["delta_m"], M.HUBER_FLOOR_M)
        self.assertAlmostEqual(info["delta_m"], max(1.5 * info["r0_median_m"], 0.01), places=15)
        self.assertEqual(info["refits"], 10)
        self.assertLessEqual(abs(info["det"] - 1.0), 1e-9)

    def test_fallback_collinear_and_small(self):
        P = np.tile(np.eye(4), (6, 1, 1))
        P[:, 0, 3] = np.arange(6) * 0.1                             # collinear centres
        X = shift(P, np.array([0.01, 0.02, 0.03]))
        A, info = M.estimate_R(P, X)
        self.assertTrue(info["R_fallback_T"])
        At, _ = M.estimate_T(P, X)
        self.assertTrue(np.array_equal(A, At))
        A2, i2 = M.estimate_R(P[:2], X[:2])
        self.assertTrue(i2["R_fallback_T"])
        self.assertEqual(i2["reason"], "n < 3")

    def test_reflection_corrected(self):
        rng = np.random.default_rng(3)
        P = np.tile(np.eye(4), (20, 1, 1))
        P[:, :3, 3] = rng.standard_normal((20, 3))
        X = np.array(P, copy=True)
        X[:, 2, 3] *= -1.0                                           # mirrored targets: best fit would be a reflection
        A, info = M.estimate_R(P, X)
        self.assertAlmostEqual(np.linalg.det(A[:3, :3]), 1.0, delta=1e-9)


class TestFirstFrame(unittest.TestCase):
    def test_S_exact_on_orthonormal_input(self):
        """golden: for exactly orthonormal float64 poses A_S = X_0 P_0^-1 (literal E3) to round-off, and frame 0 is used."""
        rng = np.random.default_rng(C.SEED)
        P = np.stack([M.make_A(C.random_rotation(rng), rng.standard_normal(3)) for _ in range(5)])
        X = np.stack([M.make_A(C.random_rotation(rng), rng.standard_normal(3)) for _ in range(5)])
        A, info = M.estimate_S(P, X)
        lit = X[0] @ np.linalg.inv(P[0])
        self.assertLessEqual(np.abs(A - lit).max(), 1e-13)
        self.assertLessEqual(np.abs(A @ P[0] - X[0]).max(), 1e-13)
        self.assertGreater(np.abs(A - X[1] @ np.linalg.inv(P[1])).max(), 1e-3)     # not another frame
        self.assertEqual(info["frame_index"], 0)

    def test_S_real_deviation_recorded_and_needed(self):
        """real float32-derived poses: A_S differs from the literal X_0 P_0^-1 only by the rigid projection (recorded), and
        the literal matrix would break the frozen E4 (c) tolerance 1e-9 m (why the projection is used)."""
        P, X, _, G = C.load_real(REAL_ROT)
        A, info = M.estimate_S(P, X)
        lit = X[0] @ np.linalg.inv(P[0])
        self.assertEqual(info["dev_from_X0_invP0_max"], float(np.abs(A - lit).max()))
        self.assertLessEqual(info["dev_from_X0_invP0_max"], 1e-5)     # within E1's orthonormality bound
        self.assertLessEqual(np.abs(A[:3, :3].T @ A[:3, :3] - np.eye(3)).max(), 1e-14)
        self.assertLessEqual(np.abs(A @ P[0] - X[0])[:3, 3].max(), 1e-12)
        self.assertLessEqual(M.invariance_check(A, P, G)["pairwise_centre_dist_maxdiff_m"], 1e-9)
        self.assertGreater(M.invariance_check(lit, P, G)["pairwise_centre_dist_maxdiff_m"], 1e-9)


def ref_weiszfeld(d):
    """independent transcription of DECISIONS E2 (T), plain Python loops."""
    d = [list(map(float, r)) for r in d]
    y = [float(np.median([r[k] for r in d])) for k in range(3)]
    for it in range(1, 51):
        ws = [1.0 / max(math.sqrt(sum((r[k] - y[k]) ** 2 for k in range(3))), 1e-6) for r in d]
        yn = [sum(w * r[k] for w, r in zip(ws, d)) / sum(ws) for k in range(3)]
        step = math.sqrt(sum((a - b) ** 2 for a, b in zip(yn, y)))
        y = yn
        if step < 1e-6:
            break
    return np.array(y), it


def ref_umeyama(Cp, Cx, w):
    """independent weighted rigid fit (Umeyama 1991, no scale) via the 4x4 quaternion eigenproblem (Horn 1987)."""
    w = w / w.sum()
    mp, mx = w @ Cp, w @ Cx
    S = (Cp - mp).T @ ((Cx - mx) * w[:, None])                    # sum w p x^T
    Sxx, Sxy, Sxz, Syx, Syy, Syz, Szx, Szy, Szz = S.ravel()
    N = np.array([[Sxx + Syy + Szz, Syz - Szy, Szx - Sxz, Sxy - Syx],
                  [Syz - Szy, Sxx - Syy - Szz, Sxy + Syx, Szx + Sxz],
                  [Szx - Sxz, Sxy + Syx, -Sxx + Syy - Szz, Syz + Szy],
                  [Sxy - Syx, Szx + Sxz, Syz + Szy, -Sxx - Syy + Szz]])
    q = np.linalg.eigh(N)[1][:, -1]
    a, b, c, d = q
    R = np.array([[a*a+b*b-c*c-d*d, 2*(b*c-a*d), 2*(b*d+a*c)],
                  [2*(b*c+a*d), a*a-b*b+c*c-d*d, 2*(c*d-a*b)],
                  [2*(b*d-a*c), 2*(c*d+a*b), a*a-b*b-c*c+d*d]])
    return R, mx - R @ mp


def ref_robust_R(Cp, Cx):
    """independent transcription of DECISIONS E2 (R): unweighted fit, delta = max(1.5 median r0, 0.01), 10 refits."""
    R, t = ref_umeyama(Cp, Cx, np.ones(len(Cp)))
    r = np.linalg.norm(Cp @ R.T + t - Cx, axis=1)
    delta = max(1.5 * float(np.median(r)), 0.01)
    for _ in range(10):
        w = np.array([1.0 if ri <= delta else delta / ri for ri in r])
        R, t = ref_umeyama(Cp, Cx, w)
        r = np.linalg.norm(Cp @ R.T + t - Cx, axis=1)
    return R, t, delta


class TestGolden(unittest.TestCase):
    """known answers and independent re-implementations of E2 / E3 (not the module's own metadata)."""

    def test_weiszfeld_start_floor_stop_closed_form(self):
        # 3 rows at 0 (the coordinate-wise median start coincides with data rows -> floor 1e-6 m), rows at 1 and 10 on x.
        # first update: x1 = (1/1 + 10/10) / (3e6 + 1/1 + 1/10) = 2 / (3e6 + 1.1) < 1e-6 -> stop after iteration 1.
        d = np.zeros((5, 3))
        d[3, 0], d[4, 0] = 1.0, 10.0
        y, info = M.weiszfeld(d)
        self.assertAlmostEqual(y[0], 2.0 / (3e6 + 1.1), delta=1e-18)
        self.assertEqual(info["iterations"], 1)
        self.assertTrue(info["converged"])
        self.assertTrue(np.all(np.isfinite(y)))
        self.assertEqual(float(y[1]), 0.0)

    def test_weiszfeld_fermat_point(self):
        # equilateral triangle: geometric median = centroid (0.5, sqrt(3)/6); start = coordinate median (0.5, 0)
        d = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.5, math.sqrt(3) / 2, 0.0]])
        y, info = M.weiszfeld(d)
        self.assertTrue(info["converged"])
        self.assertLessEqual(np.abs(y - [0.5, math.sqrt(3) / 6, 0.0]).max(), 1e-5)   # stop rule 1e-6 m per update

    def test_weiszfeld_matches_reference(self):
        rng = np.random.default_rng(C.SEED)
        P, X, _, _ = C.load_real(REAL_ROT)
        cases = [M.centres(X) - M.centres(P), rng.standard_normal((50, 3)), rng.standard_normal((7, 3)) * 0.01]
        for d in cases:
            y, info = M.weiszfeld(d)
            yr, itr = ref_weiszfeld(d)
            self.assertEqual(info["iterations"], itr)
            self.assertLessEqual(np.abs(y - yr).max(), 1e-12)
        A_T, _ = M.estimate_T(P, X)
        self.assertLessEqual(np.abs(A_T[:3, 3] - ref_weiszfeld(cases[0])[0]).max(), 1e-12)

    def test_kabsch_exact_weighted(self):
        rng = np.random.default_rng(C.SEED + 1)
        Cp = rng.standard_normal((30, 3))
        Rt, tt = C.random_rotation(rng), rng.standard_normal(3)
        R, t = M.weighted_kabsch(Cp, Cp @ Rt.T + tt, rng.uniform(0.1, 1.0, 30))
        self.assertLessEqual(np.abs(R - Rt).max(), 1e-12)
        self.assertLessEqual(np.abs(t - tt).max(), 1e-12)

    def test_robust_R_matches_reference(self):
        rng = np.random.default_rng(C.SEED + 2)
        P, X, _, _ = C.load_real(REAL_ROT)
        Xo = np.array(X, copy=True)
        Xo[::7, :3, 3] += 0.3 * rng.standard_normal((len(Xo[::7]), 3))  # outliers so that the Huber weights act
        for Xc in (X, Xo):
            A, info = M.estimate_R(P, Xc)
            R, t, delta = ref_robust_R(M.centres(P), M.centres(Xc))
            self.assertLessEqual(np.abs(A[:3, :3] - R).max(), 1e-10)
            self.assertLessEqual(np.abs(A[:3, 3] - t).max(), 1e-10)
            self.assertAlmostEqual(info["delta_m"], delta, delta=1e-12)
        self.assertGreater(info["n_downweighted"], 0)

    def test_fallback_boundary(self):
        # centred centres x = (-1, 1, -1, 1), y = c (-1, -1, 1, 1): singular values 2, 2c, 0 -> sv2/sv1 = c.
        # c = 1e-3 gives sv = (2.0, 0.002) exactly in float64 (asserted): the rule is strict (< 1e-3 -> fallback).
        Rt = C.rot_axis_angle([0, 0, 1], 10.0)
        for c, expect in ((0.999e-3, True), (1e-3, False), (1.001e-3, False)):
            P = np.tile(np.eye(4), (4, 1, 1))
            P[:, 0, 3] = [-1.0, 1.0, -1.0, 1.0]
            P[:, 1, 3] = c * np.array([-1.0, -1.0, 1.0, 1.0])
            X = M.apply_A(M.make_A(Rt, np.array([0.1, 0.0, 0.0])), P)
            A, info = M.estimate_R(P, X)
            if c == 1e-3:
                self.assertEqual(info["sv"][1], M.COLLINEAR_SV_RATIO * info["sv"][0])
            self.assertEqual(info["R_fallback_T"], expect, c)
            if expect:
                self.assertTrue(np.array_equal(A, M.estimate_T(P, X)[0]))
            else:
                self.assertLessEqual(np.abs(A[:3, :3] - Rt).max(), 1e-9)


class TestInvariance(unittest.TestCase):
    """E4 (c): every branch is rigid, so relative motion is unchanged (1e-9 m / 1e-9 deg)."""

    def check(self, run):
        P, X, _, G = C.load_real(run)
        A, _ = M.estimate_all(P, X)
        for b in M.BRANCHES:
            iv = M.invariance_check(A[b], P, G)
            for k, v in iv.items():
                self.assertLessEqual(v, 1e-9, "%s %s %s = %g" % (run, b, k, v))

    def test_E4c_clean(self):
        self.check(REAL)

    def test_E4c_rotation(self):
        self.check(REAL_ROT)

    def test_E4c_translation_fr3(self):
        self.check("fr3_pose_trans_12p6cm_k1_H")

    def test_E4c_yaw_fr3(self):
        self.check("fr3_drift_yaw_0p0981degpm_k1_H")


class TestE6Identity(unittest.TestCase):
    def test_E6_on_identity_input(self):
        _, X, _, _ = C.load_real(REAL)
        A, _ = M.estimate_all(X, np.array(X, copy=True))
        e6 = M.e6_check(A)
        self.assertTrue(e6["pass"], e6)
        self.assertEqual(A["T"].tobytes(), np.eye(4).tobytes())
        self.assertEqual(A["S"].tobytes(), np.eye(4).tobytes())

    def test_E6_detects_violation(self):
        A = {"U": np.eye(4), "T": np.eye(4), "R": np.eye(4), "S": np.eye(4)}
        A["T"] = np.array(A["T"])
        A["T"][0, 3] = 1e-12
        self.assertFalse(M.e6_check(A)["pass"])
        A["T"] = np.eye(4)
        A["R"] = M.make_A(C.rot_axis_angle([0, 0, 1], 1e-6), np.zeros(3))
        self.assertFalse(M.e6_check(A)["pass"])


class TestUnitChecks(unittest.TestCase):
    def test_accepts_real(self):
        P, X, _, _ = C.load_real(REAL)
        M.unit_checks(P, X)

    def test_rejects(self):
        P, X, _, _ = C.load_real(REAL)
        bad = np.array(P, copy=True)
        bad[0, :3, :3] *= 1.001
        with self.assertRaises(M.EstimatorInputError):
            M.unit_checks(bad, X)
        bad = np.array(P, copy=True)
        bad[0, 3, 0] = 1e-12
        with self.assertRaises(M.EstimatorInputError):
            M.unit_checks(bad, X)
        bad = np.array(P, copy=True)
        bad[3, :3, :3] = bad[3, :3, :3] @ np.diag([1.0, 1.0, -1.0])    # det -1
        with self.assertRaises(M.EstimatorInputError):
            M.unit_checks(bad, X)
        bad = np.array(P, copy=True)
        bad[:, :3, 3] *= 1000.0                                        # millimetres instead of metres
        with self.assertRaises(M.EstimatorInputError):
            M.unit_checks(bad, X)
        with self.assertRaises(M.EstimatorInputError):
            M.unit_checks(P.astype(np.float32), X)


class TestEstimatorCLI(unittest.TestCase):
    """E1 key list, E5 file set, byte-identical rerun, refusal to overwrite."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v3est_"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_files_deterministic_and_refuse_overwrite(self):
        rd = C.run_dir(REAL_ROT)
        o1, o2 = self.tmp / "a", self.tmp / "b"
        self.assertEqual(EST.main(["--run-dir", str(rd), "--out-dir", str(o1), "--method", "H"] + C.est_hashes(REAL_ROT)), 0)
        self.assertEqual(EST.main(["--run-dir", str(rd), "--out-dir", str(o2), "--method", "H"] + C.est_hashes(REAL_ROT)), 0)
        for f in ["A_%s.%s" % (b, e) for b in M.BRANCHES for e in ("json", "npy")] + ["A_index.json", "estimate_record.json"]:
            self.assertEqual((o1 / f).read_bytes(), (o2 / f).read_bytes(), f)
        self.assertEqual(EST.main(["--run-dir", str(rd), "--out-dir", str(o1), "--method", "H"] + C.est_hashes(REAL_ROT)), 2)
        idx = json.loads((o1 / "A_index.json").read_text())
        for b in M.BRANCHES:
            a = np.load(o1 / ("A_%s.npy" % b))
            doc = json.loads((o1 / ("A_%s.json" % b)).read_text())
            self.assertEqual(np.array(doc["A"]).tobytes(), a.tobytes())         # JSON floats round-trip exactly
            self.assertEqual(doc["A_float64_hex"], a.tobytes().hex())
        self.assertIn("slim_ckpt_sha256", idx["inputs"])
        t = json.loads((o1 / "timing.json").read_text())
        self.assertLess(t["start_unix"], t["end_unix"])

    def test_fixed_requires_bitwise_equal(self):
        self.assertEqual(EST.main(["--run-dir", str(C.run_dir(REAL_ROT)), "--out-dir", str(self.tmp / "c"),
                                   "--method", "fixed"] + C.est_hashes(REAL_ROT)), 4)

    def test_names_hash_mismatch(self):
        self.assertEqual(EST.main(["--run-dir", str(C.run_dir(REAL)), "--out-dir", str(self.tmp / "d"), "--method", "H",
                                   "--expect-names-sha256", "0" * 64, "--expect-ckpt-sha256",
                                   C.est_hashes(REAL)[3]]), 5)
        self.assertEqual(EST.main(["--run-dir", str(C.run_dir(REAL)), "--out-dir", str(self.tmp / "d2"), "--method", "H",
                                   "--expect-names-sha256", C.est_hashes(REAL)[1], "--expect-ckpt-sha256", "0" * 64]), 5)
        self.assertEqual([p for d in ("d", "d2") for p in (self.tmp / d).glob("A_*")], [])

    def test_hashes_required(self):
        with self.assertRaises(SystemExit) as cm:                     # argparse: both expected hashes are required
            EST.main(["--run-dir", str(C.run_dir(REAL)), "--out-dir", str(self.tmp / "e"), "--method", "H"])
        self.assertEqual(cm.exception.code, 2)

    def test_sandbox_refuses_without_hashes_before_any_state(self):
        from robust3dgs.v3 import sandbox as SB
        out = self.tmp / "sbx"
        self.assertEqual(SB.main(["pest", "--run-dir", str(C.run_dir(REAL)), "--out-dir", str(out), "--method", "H",
                                  "--deny-split-json", str(self.tmp / "unused.json")]), 2)
        self.assertFalse(out.exists())

    def test_missing_input_exit_3(self):
        self.assertEqual(EST.main(["--run-dir", str(self.tmp / "nonexistent"), "--out-dir", str(self.tmp / "f"),
                                   "--method", "H"] + C.est_hashes(REAL)), 3)

    def test_E6_failure_writes_nothing(self):
        orig = M.e6_check
        M.e6_check = lambda A: dict(orig(A), **{"pass": False})       # force an E6 failure on a fixed model
        try:
            rid = "fr1_clean_k1_fixed"
            out = self.tmp / "g"
            self.assertEqual(EST.main(["--run-dir", str(C.run_dir(rid)), "--out-dir", str(out), "--method", "fixed"]
                                      + C.est_hashes(rid)), 4)
        finally:
            M.e6_check = orig
        self.assertEqual(sorted(p.name for p in out.iterdir()), [])

    def test_extra_key_refused(self):
        z = dict(np.load(C.run_dir(REAL) / "v2rec" / "cameras" / "step-030000.npz"))
        z["c2w_clean"] = z["c2w_metric_cv"]                          # a GT-like extra key must be refused (E1)
        p = self.tmp / "x.npz"
        np.savez(p, **z)
        with self.assertRaises(M.EstimatorInputError):
            EST.load_export(p)


if __name__ == "__main__":
    unittest.main()
