"""s04 tests: pose graph (R4-R6), RANSAC / Uniform (R3, R7), R8 cases on a synthetic trajectory (the real fr1 run is
robust3dgs.v3.r8_known_answer, executed by the s04 check script).  CPU only."""
from __future__ import annotations

import math
import unittest

import numpy as np

from robust3dgs.v3 import pose_graph as PG
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import r8_known_answer as R8
from robust3dgs.v3 import ransac as RS


def synthetic(n=30):
    G = np.zeros((n, 4, 4))
    for i in range(n):
        G[i] = np.eye(4)
        G[i][:3, :3] = PR.so3_exp(np.array([0.02 * i, 0.3 + 0.01 * i, 0.05]))
        G[i][:3, 3] = [0.05 * i, 0.1 * math.sin(i / 5.0), 1 + 0.02 * i]
    return G


class TestSE3(unittest.TestCase):
    def test_log_exp_roundtrip(self):
        r = np.random.default_rng(0)
        for _ in range(200):
            xi = np.concatenate([r.normal(size=3), r.normal(size=3) * r.uniform(0, 3.0)])
            M = PR.se3_exp(xi)
            self.assertLess(np.abs(PR.se3_log(M) - xi).max() if np.linalg.norm(xi[3:]) < math.pi - 1e-3 else 0, 1e-9)
            self.assertLess(np.abs(PG.se3_log(M) - PR.se3_log(M)).max(), 1e-10)

    def test_small_angles(self):
        for th in (0.0, 1e-12, 1e-8, 1e-5, 1e-3):
            xi = np.array([0.1, -0.2, 0.3, th, 0.0, 0.0])
            self.assertLess(np.abs(PG.se3_log(PR.se3_exp(xi)) - xi).max(), 1e-12)

    def test_near_pi(self):
        r = np.random.default_rng(1)
        for th in (math.pi - 1e-2, math.pi - 1e-4 + 1e-9, math.pi - 1e-5, math.pi - 1e-7, math.pi):
            for _ in range(20):
                ax = r.normal(size=3)
                ax /= np.linalg.norm(ax)
                R = PR.so3_exp(th * ax)
                w = PR.so3_log(R)
                self.assertAlmostEqual(float(np.linalg.norm(w)), th, delta=1e-7)
                self.assertLess(np.abs(PR.so3_exp(w) - R).max(), 1e-9)
                if th < math.pi - 1e-6:
                    self.assertLess(np.abs(w - th * ax).max(), 1e-6)
                M = PR.se3_exp(np.concatenate([r.normal(size=3), th * ax]))
                self.assertLess(np.abs(PR.se3_exp(PR.se3_log(M)) - M).max(), 1e-8)
                self.assertLess(np.abs(PR.se3_exp(PG.se3_log(M)) - M).max(), 1e-8)

    def test_huber(self):
        self.assertEqual(PG.huber(0.5), (0.125, 1.0))
        self.assertEqual(PG.huber(2.0), (1.5, 0.5))
        self.assertEqual(PG.huber(2.0, on=False), (2.0, 1.0))


class TestPoseGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.G = synthetic(40)
        cls.res = R8.run_all(cls.G, {"synthetic": len(cls.G)})

    def test_cases_a_to_g(self):
        for c in "abcdefg":
            self.assertTrue(self.res[c]["pass"], (c, self.res[c]))

    def test_no_edges_is_identity(self):
        X = synthetic(5)
        Y, rec = PG.solve(X, [])
        self.assertTrue(np.array_equal(Y, X))
        self.assertEqual(rec["fallback_fraction"], 1.0)
        self.assertEqual(rec["end_state"], "converged")

    def test_exact_start_converges_without_moving(self):
        G = synthetic(10)
        Y, rec = PG.solve(G, R8.exact_edges(G))
        self.assertEqual(rec["end_state"], "converged")
        self.assertLess(R8.max_err(Y, G)["centre_max_m"], 1e-12)

    def test_components(self):
        c = PG.components(6, [(0, 1), (1, 2), (4, 5)])
        self.assertEqual(c["components"], [[0, 1, 2], [4, 5]])
        self.assertEqual(c["isolated_frames"], [3])
        self.assertTrue(c["more_than_one"])

    def test_max_iter_end_state(self):
        G = synthetic(10)
        Y0 = R8.perturb_fixed(G, 5.0, 0.1, R8.rng(1))
        Y, rec = PG.solve(G, R8.exact_edges(G), Y_init=Y0, max_iters=1)
        self.assertEqual(rec["end_state"], "max_iter")
        self.assertLessEqual(rec["final_cost"], rec["initial_cost"])

    def test_frozen_parameters(self):
        self.assertEqual((PR.EDGE_SIGMA_T_M, PR.EDGE_SIGMA_R_DEG, PR.PRIOR_SIGMA_T_M, PR.PRIOR_SIGMA_R_DEG), (0.05, 3.0, 0.20, 10.0))
        self.assertEqual((PR.HUBER_DELTA, PR.JAC_STEP, PR.LM_LAMBDA0_REL, PR.LM_MAX_RETRIES, PR.MAX_ITERS), (1.0, 1e-6, 1e-4, 10, 30))
        self.assertEqual((PR.CONV_STEP, PR.CONV_REL_COST), (1e-10, 1e-12))


class TestRansac(unittest.TestCase):
    def _pts(self, n, seed=0):
        r = np.random.default_rng(seed)
        return np.column_stack([r.uniform(-1.5, 1.5, n), r.uniform(-1, 1, n), r.uniform(1, 4, n)])

    def test_case_d(self):
        self.assertTrue(R8.case_d()["pass"])

    def test_reasons(self):
        Pi = self._pts(10)
        self.assertEqual(RS.ransac(Pi, Pi, RS.edge_rng(1, 3, 0, 1))["reason"], "few_candidates")
        Pi = self._pts(64)
        noise = self._pts(64, seed=9)
        self.assertEqual(RS.ransac(Pi, noise, RS.edge_rng(1, 3, 0, 1))["reason"], "few_inliers")
        line = np.column_stack([np.linspace(0, 1, 40), np.zeros(40), np.full(40, 2.0)])
        r = RS.ransac(line, line + 0.1, RS.edge_rng(1, 3, 0, 1))
        self.assertFalse(r["accepted"])
        self.assertIn(r["reason"], ("few_inliers", "collinear"))
        self.assertEqual(RS.uniform(line, line + 0.1)["reason"], "collinear")

    def test_deterministic(self):
        Pi = self._pts(100)
        Pj = Pi + np.array([0.1, 0, 0])
        Pj[:20] = self._pts(20, seed=3)
        a = RS.ransac(Pi, Pj, RS.edge_rng(1, 4, 5, 6))
        b = RS.ransac(Pi, Pj, RS.edge_rng(1, 4, 5, 6))
        self.assertTrue(np.array_equal(a["Z"], b["Z"]))
        self.assertEqual(a["best_iteration"], b["best_iteration"])

    def test_uniform_exact(self):
        Pi = self._pts(50)
        R = PR.so3_exp(np.array([0.1, -0.2, 0.05]))
        res = RS.uniform(Pi, Pi @ R.T + np.array([0.1, 0.2, -0.1]))
        self.assertTrue(res["accepted"])
        self.assertLess(np.abs(res["Z"][:3, :3] - R).max(), 1e-12)

    def test_frozen_constants(self):
        self.assertEqual((PR.RANSAC_ITERS, PR.RANSAC_INLIER_M, PR.MIN_CAND, PR.MIN_INLIERS, PR.NONCOLLINEAR_RATIO, PR.SVD_RATIO),
                         (512, 0.05, 16, 16, 1e-2, 1e-12))


if __name__ == "__main__":
    unittest.main()
