"""s04 tests: R1 / R2 matching helpers (grid sampling, nearest-pixel depth, back-projection, candidates, cache key)."""
from __future__ import annotations

import unittest

import numpy as np

from robust3dgs.v3 import match_v3 as MV
from robust3dgs.v3 import proto as PR


class TestMatch(unittest.TestCase):
    def test_candidates(self):
        c = MV.candidates(12)
        self.assertEqual(len(c), 11 + 9 + 2)
        self.assertIn((0, 10), c)
        self.assertIn((1, 11), c)
        self.assertNotIn((2, 12), c)

    def test_depth_nearest(self):
        d = np.zeros((4, 5), np.uint16)
        d[1, 2] = 5000
        d[2, 3] = 25000
        uv = np.array([[2.4, 1.4], [2.6, 1.6], [3.0, 2.0], [-0.6, 0.0], [4.6, 0.0]])
        z = MV.depth_at(d, uv)
        self.assertEqual(z[0], 1.0)
        self.assertEqual(z[1], 5.0)
        self.assertEqual(z[2], 5.0)
        self.assertTrue(np.isnan(z[3]) and np.isnan(z[4]))
        self.assertTrue(list(MV.valid_depth(np.array([0.09, 0.1, 5.0, 5.01, np.nan]))) == [False, True, True, False, False])

    def test_backproject(self):
        K = np.array([[500.0, 0, 320], [0, 400.0, 240], [0, 0, 1]])
        p = MV.backproject(np.array([[320.0, 240.0], [820.0, 640.0]]), np.array([2.0, 1.0]), K)
        self.assertTrue(np.allclose(p, [[0, 0, 2.0], [1.0, 1.0, 1.0]]))

    def test_grid_sample(self):
        r = np.random.default_rng(0)
        uv = np.column_stack([r.uniform(0, 160, 300), r.uniform(0, 120, 300)])      # all in the top-left quarter
        uv = np.vstack([uv, [[630.0, 470.0]]])                                        # one in the last cell
        rng = lambda: np.random.Generator(np.random.PCG64(np.random.SeedSequence([PR.ENTROPY_V3, 1, 0, 1])))
        a = MV.grid_sample(uv, 640, 480, rng())
        b = MV.grid_sample(uv, 640, 480, rng())
        self.assertTrue(np.array_equal(a, b))
        self.assertEqual(len(a), 128)
        self.assertEqual(len(set(a.tolist())), 128)
        self.assertIn(300, a[:2].tolist())                    # round 1 visits the last cell
        small = MV.grid_sample(uv[:10], 640, 480, rng())
        self.assertEqual(sorted(small.tolist()), list(range(10)))

    def test_constants(self):
        self.assertEqual((PR.GAPS, PR.RATIO, PR.DEPTH_MIN_M, PR.DEPTH_MAX_M, PR.GRID, PR.MAX_SAMPLE), ((1, 3, 10), 0.8, 0.1, 5.0, 4, 128))

    def test_cache_key_changes(self):
        inp = {"frames": [["rgb/a.png", "x", "depth/a.png", "y"]], "intrinsics": {"fx": 1}, "params": MV.PARAMS}
        k1 = MV.cache_key(inp)
        inp["frames"][0][1] = "z"
        self.assertNotEqual(k1, MV.cache_key(inp))
        k2 = MV.cache_key(inp)
        inp["scene"], inp["scene_id"] = "fr3", 2
        self.assertNotEqual(k2, MV.cache_key(inp))

    def test_svd_failure_is_rejected_not_raised(self):
        from unittest import mock

        from robust3dgs.v3 import ransac as RS

        rng = np.random.default_rng(0)
        P = rng.normal(size=(40, 3))
        with mock.patch.object(np.linalg, "svd", side_effect=np.linalg.LinAlgError("forced")):
            u = RS.uniform(P, P + 0.1)
            r = RS.ransac(P, P + 0.1, RS.edge_rng(1, 3, 0, 1), iters=8)
        self.assertFalse(u["accepted"])
        self.assertFalse(r["accepted"])


if __name__ == "__main__":
    unittest.main()
