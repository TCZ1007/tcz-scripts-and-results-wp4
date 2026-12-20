"""Four-cell scorer pieces (plan §3.1, E1-1 … E1-7): cell definitions, the identities the scorer relies on (global rigid
offset -> local = global; no / zero exposure -> P01 = P00, P11 = P10), the exposure neighbour record, localw weights.
unittest, CPU (rendering itself is checked at run time by the scorer's own identity checks)."""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import torch  # noqa: E402

from robust3dgs.v2 import score as SC  # noqa: E402
from robust3dgs.wp2 import evaluate as E  # noqa: E402
from robust3dgs.wp2 import protocol as P  # noqa: E402


def rotvec(r):
    from scipy.spatial.transform import Rotation

    return Rotation.from_rotvec(np.asarray(r, dtype=np.float64)).as_matrix()


def pose(r, c):
    M = np.eye(4)
    M[:3, :3] = rotvec(r)
    M[:3, 3] = c
    return M


class Cells(unittest.TestCase):
    def test_definitions(self):
        self.assertEqual(SC.CELLS, ("P00", "P01", "P10", "P11"))
        for c in SC.CELLS:                                   # first digit = pose (0 global, 1 local), second = exposure
            self.assertEqual(SC.POSE_OF[c], "localw" if c[1] == "1" else "aligned")
            self.assertEqual(SC.GAIN_OF[c], c[2] == "1")

    def traj(self, n=30):
        tt = np.arange(n) * 0.1 + 100.0
        Q = np.stack([pose([0.0, 0.03 * i, 0.0], [0.04 * i, 0.01 * np.sin(i), 0.0]) for i in range(n)])
        G = np.stack([pose([0.01, 0.03 * i + 0.015, 0.0], [0.04 * i + 0.02, 0.0, 0.01]) for i in range(5, 10)])
        th = tt[5:10] + 0.05
        return tt, Q, G, th

    def test_global_offset_local_equals_global(self):
        tt, Q, G, th = self.traj()
        A = pose([0.2, -0.1, 0.3], [1.0, -2.0, 0.5])
        P_used = np.einsum("ij,njk->nik", A, Q)                  # a pure global rigid offset of the trajectory
        Aest, _ = P.align_se3(P_used, Q)
        glob = P.aligned_heldout(G, Aest)
        loc = P.local_heldout_window(G, th, P_used, Q, tt)
        np.testing.assert_allclose(loc, glob, rtol=0, atol=1e-9)
        same = P.local_heldout_window(G, th, Q, Q, tt)           # refined = ground truth: local = the clean cameras
        np.testing.assert_allclose(same, G, rtol=0, atol=1e-12)

    def test_exposure_identities(self):
        rgb = torch.rand(6, 5, 3)
        none_model = types.SimpleNamespace(config=types.SimpleNamespace(exposure="none"))
        self.assertIsNone(E.heldout_exposure(none_model, [0.0, 1.0], [0.5]))
        self.assertTrue(torch.equal(E.apply_gain(none_model, rgb, None), rgb))          # P01 = P00 exactly
        lin = types.SimpleNamespace(config=types.SimpleNamespace(exposure="linear"),
                                    exposure_log_gain=torch.zeros(4, 1), exposure_offset=None)
        gains = E.heldout_exposure(lin, [0.0, 1.0, 2.0, 3.0], [0.5, 2.9])
        self.assertTrue(all(float(g[0].abs().max()) == 0.0 for g in gains))
        self.assertLess(float((E.apply_gain(lin, rgb, gains[0]) - rgb).abs().max()), 1e-5)   # zero gain = identity

    def test_neighbours_match_interp(self):
        rng = np.random.default_rng(0)
        tt = np.sort(rng.uniform(0, 10, 40))
        y = rng.normal(size=40)
        for t in list(rng.uniform(-1, 11, 50)) + [tt[0], tt[-1], tt[7]]:
            a, b, al = SC.interp_neighbours(t, tt)
            self.assertAlmostEqual((1 - al) * y[a] + al * y[b], float(np.interp(t, tt, y)), places=12)
            self.assertTrue(0.0 <= al <= 1.0)

    def test_gain_interp_record(self):
        """the gain the scorer applies to a held-out view = the recorded two neighbours and weight"""
        rng = np.random.default_rng(1)
        tt = rng.uniform(0, 10, 12)                                # model order, not sorted
        g = torch.as_tensor(rng.normal(size=(12, 1)) * 0.2, dtype=torch.float32)
        lin = types.SimpleNamespace(config=types.SimpleNamespace(exposure="linear"), exposure_log_gain=g, exposure_offset=None)
        th = [1.3, 5.55, 9.9]
        gains = E.heldout_exposure(lin, tt, th)
        order = np.argsort(tt)
        for t, gg in zip(th, gains):
            a, b, al = SC.interp_neighbours(t, tt[order])
            want = (1 - al) * g.double().numpy()[order[a], 0] + al * g.double().numpy()[order[b], 0]
            self.assertAlmostEqual(float(gg[0][0]), want, places=6)

    def test_localw_weights(self):
        tt = np.arange(20) * 0.1
        w = SC.localw_weights(0.55, tt)
        self.assertAlmostEqual(float(w.sum()), 1.0, places=12)
        self.assertEqual(int(np.argmax(w)) in (5, 6), True)
        self.assertAlmostEqual(w[5], w[6], places=12)

    def test_median_view(self):
        """E1-10: the view whose P11 - P01 is the median (lower middle for an even count); ties -> lower index"""
        names = ["a", "b", "c", "d", "e"]
        d = [0.3, 0.1, 0.2, 0.2, 0.5]
        tab = {"P01": {n: {"psnr": 20.0} for n in names}, "P11": {n: {"psnr": 20.0 + x} for n, x in zip(names, d)}}
        self.assertEqual(SC.median_view(names, tab), 2)
        tab["P11"]["e"]["psnr"] = 20.0                                  # values 0.3 0.1 0.2 0.2 0.0 -> median 0.2 (c)
        self.assertEqual(SC.median_view(names, tab), 2)
        self.assertEqual(SC.median_view(names[:4], {"P01": tab["P01"], "P11": {"a": {"psnr": 21.0}, "b": {"psnr": 20.4},
                                                                                "c": {"psnr": 20.2}, "d": {"psnr": 20.6}}}), 1)

    def test_check_frames(self):
        self.assertEqual(SC.check_frames(100), [0, 11, 22, 33, 44, 55, 66, 77, 88, 99])
        from robust3dgs.v2.record import check_frames
        self.assertEqual(check_frames(100), SC.check_frames(100))


if __name__ == "__main__":
    unittest.main()
