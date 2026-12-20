"""Unit tests of the round-4 pilot additions (robust3dgs.v4p back end, package helpers, score_v3 extra exposure gains).
CPU only, synthetic data only:  python -m unittest tests.test_v4p_units"""
import math
import unittest

import numpy as np

from robust3dgs.v4p import backend as BE
from robust3dgs.v4p import fastpg as F


def trajectory(n=60, seed=0):
    rng = np.random.default_rng(seed)
    X = np.tile(np.eye(4), (n, 1, 1))
    c = np.zeros(3)
    for i in range(n):
        c = c + np.array([0.02, 0.005 * math.sin(i / 7.0), 0.003])
        X[i, :3, :3] = F.so3_exp(np.array([0.0, 0.01 * i, 0.002 * i]))
        X[i, :3, 3] = c + 0.0005 * rng.standard_normal(3)
    return X


def edges_from(Y, gaps=(1, 3, 10)):
    n = len(Y)
    return [(i, i + g, F.inv(Y[i + g]) @ Y[i]) for g in gaps for i in range(n - g)]


class TestDrift(unittest.TestCase):
    def test_zero_drift_is_identity(self):
        X = trajectory()
        self.assertTrue(np.allclose(BE.apply_drift(X, np.zeros(4), BE.path_s(X)), X, atol=1e-14))

    def test_kappa_zero_keeps_step_lengths(self):
        X = trajectory()
        Y = BE.apply_drift(X, np.array([0.0, 0.01, -0.02, 0.03]), BE.path_s(X))
        a = np.linalg.norm(np.diff(X[:, :3, 3], axis=0), axis=1)
        b = np.linalg.norm(np.diff(Y[:, :3, 3], axis=0), axis=1)
        self.assertTrue(np.allclose(a, b, atol=1e-12))
        self.assertTrue(np.array_equal(Y[0, :3, 3], X[0, :3, 3]))

    def test_rot_fit_recovers_known_drift(self):
        # E1 runs only with >= 10 loops: long-gap edges (like loop closures) make the data term dominate the prior
        X = trajectory()
        w_true = np.radians([0.2, -0.5, 1.0])
        Y = BE.apply_drift(X, np.concatenate([[0.0], w_true]), BE.path_s(X))
        w, Yf = BE.fit_rot_drift(X, edges_from(Y, gaps=(1, 3, 10, 20, 30, 40, 50)))
        self.assertLess(float(np.abs(np.degrees(w - w_true)).max()), 0.02)   # the shrinkage prior biases slightly
        self.assertLess(float(np.abs(Yf[:, :3, 3] - Y[:, :3, 3]).max()), 1e-3)

    def test_rot_fit_shrinks_without_long_edges(self):
        # without loops the fit is weak and shrinks toward 0 (why E1 needs >= 10 loops): never overshoots
        X = trajectory()
        w_true = np.radians([0.2, -0.5, 1.0])
        Y = BE.apply_drift(X, np.concatenate([[0.0], w_true]), BE.path_s(X))
        w, _ = BE.fit_rot_drift(X, edges_from(Y))
        self.assertTrue(np.all(np.abs(w) <= np.abs(w_true) + 1e-6))


class TestJitter(unittest.TestCase):
    def test_consistent_input_is_not_jitter(self):
        X = trajectory()
        r = BE.jitter_test(X, edges_from(X))
        self.assertFalse(r["jitter"])

    def test_jittered_input_is_detected(self):
        G = trajectory()
        rng = np.random.default_rng(1)
        X = G.copy()
        for i in range(len(X)):
            X[i, :3, :3] = X[i, :3, :3] @ F.so3_exp(np.radians(2.0) * rng.standard_normal(3) / math.sqrt(3))
            X[i, :3, 3] += 0.03 * rng.standard_normal(3) / math.sqrt(3)
        r = BE.jitter_test(X, edges_from(G))
        self.assertTrue(r["jitter"])
        self.assertGreater(max(r["ratio_trans"], r["ratio_rot"]), BE.JIT_THR)

    def test_b1_returns_shapes(self):
        X = trajectory(30)
        Y, rec = BE.b1(X, edges_from(X))
        self.assertEqual(Y.shape, X.shape)
        self.assertIn("end_state", rec)


class TestPackageHelpers(unittest.TestCase):
    def test_frames_rel_and_default_pool(self):
        from pathlib import Path

        from robust3dgs.v3 import package as PK

        self.assertEqual(PK.frames_rel(Path("/x/fr1/frames_train")), "../../frames_train/")
        self.assertEqual(PK.pool_of(Path("/p"), "fr1", {}), Path("/p/fr1/frames_train"))
        self.assertEqual(PK.pool_of(Path("/p"), "fr1", {"pool": "frames_train__c"}), Path("/p/fr1/frames_train__c"))
        with self.assertRaises(ValueError):
            PK.pool_of(Path("/p"), "fr1", {"pool": "../escape"})


class TestExtraExposure(unittest.TestCase):
    def test_flat_gains_choose_zero(self):
        from robust3dgs.v3 import score_v3 as S

        t = np.arange(50) * 0.1
        (name, h), cv, dt = S.smooth_gain_choice(t, np.zeros(50))
        self.assertEqual(name, "zero")
        self.assertIsNone(h)

    def test_smooth_trend_chooses_short_bandwidth(self):
        from robust3dgs.v3 import score_v3 as S

        t = np.arange(200) * 0.1
        a = 0.3 * np.sin(t / 2.0)
        (name, h), cv, dt = S.smooth_gain_choice(t, a)
        self.assertEqual(name, "1x")
        self.assertAlmostEqual(dt, 0.1)

    def test_white_noise_prefers_wide_or_zero(self):
        from robust3dgs.v3 import score_v3 as S

        rng = np.random.default_rng(0)
        t = np.arange(200) * 0.1
        (name, h), cv, dt = S.smooth_gain_choice(t, rng.standard_normal(200))
        self.assertIn(name, ("zero", "16x", "32x"))

    def test_interp_is_constant_outside(self):
        t = np.array([1.0, 2.0, 3.0])
        a = np.array([0.0, 1.0, 0.0])
        self.assertTrue(np.allclose(np.interp([0.0, 1.5, 4.0], t, a), [0.0, 0.5, 0.0]))


if __name__ == "__main__":
    unittest.main()
