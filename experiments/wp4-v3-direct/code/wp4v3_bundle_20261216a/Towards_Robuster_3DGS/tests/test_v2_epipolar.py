"""Epipolar term (plan §3.3, E3-7 … E3-10, E3-13), geometry metrics (§5) and the SIFT pair filters on synthetic data.
unittest, CPU, float64."""
import os
import random
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import torch  # noqa: E402

from robust3dgs.v2 import epipolar as EP  # noqa: E402
from robust3dgs.v2 import geometry as G  # noqa: E402

K = np.array([[517.3, 0.0, 318.6], [0.0, 516.5, 255.3], [0.0, 0.0, 1.0]])
W, H = 639, 479


def rotvec(r):
    from scipy.spatial.transform import Rotation

    return Rotation.from_rotvec(np.asarray(r, dtype=np.float64)).as_matrix()


def gl_c2w(R_cv, C):
    """OpenGL c2w [3,4] of a camera with OpenCV rotation R_cv (camera->world) and centre C."""
    return np.concatenate([R_cv * np.array([1.0, -1.0, -1.0]), np.asarray(C, dtype=np.float64)[:, None]], 1)


def project(R_cv, C, X):
    x = (X - C) @ R_cv                                       # world -> camera (OpenCV): R^T (X - C)
    uv = x @ K.T
    return uv[:, :2] / uv[:, 2:3], x[:, 2]


def scene(seed=0, n=400, rot_deg=4.0, base=0.12):
    rng = np.random.default_rng(seed)
    Ri = rotvec(rng.normal(size=3) * 0.05)
    Ci = np.zeros(3)
    Rj = rotvec(np.radians(rot_deg) * np.array([0.3, 1.0, -0.2]) / np.linalg.norm([0.3, 1.0, -0.2])) @ Ri
    Cj = np.array([base, 0.02, -0.01])
    X = (np.concatenate([rng.uniform(-1.2, 1.2, (n, 2)), rng.uniform(1.5, 4.0, (n, 1))], 1)) @ Ri.T + Ci
    xi, zi = project(Ri, Ci, X)
    xj, zj = project(Rj, Cj, X)
    keep = (zi > 0) & (zj > 0) & (xi[:, 0] > 0) & (xi[:, 0] < W) & (xi[:, 1] > 0) & (xi[:, 1] < H) & \
           (xj[:, 0] > 0) & (xj[:, 0] < W) & (xj[:, 1] > 0) & (xj[:, 1] < H)
    return Ri, Ci, Rj, Cj, xi[keep], xj[keep]


def t64(x):
    return torch.as_tensor(np.asarray(x), dtype=torch.float64)


class Fundamental(unittest.TestCase):
    def test_true_poses_zero_residual(self):
        Ri, Ci, Rj, Cj, xi, xj = scene()
        F, base = G.fundamental_ji(t64(gl_c2w(Ri, Ci)), t64(gl_c2w(Rj, Cj)), t64(K))
        r, valid = G.symmetric_residuals(F, t64(xi), t64(xj))
        self.assertTrue(bool(valid.all()))
        self.assertLess(float(r.max()), 1e-8)
        self.assertAlmostEqual(float(base), float(np.linalg.norm(Ci - Cj)), places=12)
        # x_j^T F x_i = 0 also for the OpenCV fundamental matrix from the same poses
        import cv2

        Fc, _ = cv2.findFundamentalMat(xi, xj, cv2.FM_8POINT)
        Fn = F.numpy() / np.linalg.norm(F.numpy())
        Fc = Fc / np.linalg.norm(Fc)
        self.assertLess(min(np.abs(Fn - Fc).max(), np.abs(Fn + Fc).max()), 1e-6)

    def test_wrong_pose_nonzero(self):
        Ri, Ci, Rj, Cj, xi, xj = scene()
        F, _ = G.fundamental_ji(t64(gl_c2w(rotvec([0.0, 0.02, 0.0]) @ Ri, Ci)), t64(gl_c2w(Rj, Cj)), t64(K))
        r, _ = G.symmetric_residuals(F, t64(xi), t64(xj))
        self.assertGreater(float(r.mean()), 0.5)

    def test_scale_negative_control(self):
        """E3-13: centres scaled about frame 0 by 0.98 / 1.00 / 1.02 -> every r unchanged within 1e-9 (1 + |r|) px."""
        Ri, Ci, Rj, Cj, xi, xj = scene()
        rng = np.random.default_rng(5)
        Ri2 = rotvec([0.0, 0.01, 0.003]) @ Ri                            # a wrong pose too, so that r != 0 is covered
        ref = None
        for s in (1.00, 0.98, 1.02):
            Pi = gl_c2w(Ri2, Ci + rng.normal(size=3) * 0)               # frame 0 = camera i: its centre stays
            Pj = gl_c2w(Rj, Ci + s * (Cj - Ci))
            F, _ = G.fundamental_ji(t64(Pi), t64(Pj), t64(K))
            r, _ = G.symmetric_residuals(F, t64(xi), t64(xj))
            r = r.numpy()
            if ref is None:
                ref = r
                self.assertGreater(r.max(), 0.1)
            np.testing.assert_array_less(np.abs(r - ref), 1e-9 * (1 + np.abs(ref)) + 1e-300)

    def test_skips(self):
        Ri, Ci, Rj, Cj, xi, xj = scene()
        scale = 0.77
        loss, info = G.pair_loss(t64(gl_c2w(Ri, Ci)), t64(gl_c2w(Rj, Ci + [0.0005 * scale, 0, 0])), t64(K), t64(xi), t64(xj), scale)
        self.assertIsNone(loss)
        self.assertEqual(info["skip_pair"], 1)                           # 0.5 mm < 1 mm
        loss, info = G.pair_loss(t64(gl_c2w(Ri, Ci)), t64(gl_c2w(Rj, Cj)), t64(K), t64(xi), t64(xj), scale)
        self.assertEqual(info["skip_pair"], 0)
        self.assertLess(float(loss), 1e-12)
        x = t64([-2.0, -0.5, 0.0, 0.5, 2.0])
        np.testing.assert_allclose(G.huber(x).numpy(), [1.5, 0.125, 0.0, 0.125, 1.5])


def synthetic_cache(n_frames=6, seed=1):
    """A match cache (as matches.build writes it) of a short synthetic sequence: pairs (gap 1 and 3), 60 inliers each."""
    rng = np.random.default_rng(seed)
    X = np.concatenate([rng.uniform(-1.5, 1.5, (3000, 2)), rng.uniform(1.5, 4.0, (3000, 1))], 1)
    Rs = [rotvec([0.0, 0.03 * f, 0.0]) for f in range(n_frames)]
    Cs = [np.array([0.04 * f, 0.0, 0.0]) for f in range(n_frames)]
    pairs, off, ia, ib = [], [0], [], []
    for g in (1, 3):
        for a in range(n_frames - g):
            b = a + g
            pa, za = project(Rs[a], Cs[a], X)
            pb, zb = project(Rs[b], Cs[b], X)
            ok = np.flatnonzero((za > 0) & (zb > 0) & (pa[:, 0] > 0) & (pa[:, 0] < W) & (pa[:, 1] > 0) & (pa[:, 1] < H)
                                & (pb[:, 0] > 0) & (pb[:, 0] < W) & (pb[:, 1] > 0) & (pb[:, 1] < H))[:60]
            pairs.append((a, b, g))
            ia.append(pa[ok])
            ib.append(pb[ok])
            off.append(off[-1] + len(ok))
    names = np.array(["rgb/%d.png" % (1000 + f) for f in range(n_frames)])
    cache = {"names": names, "K": K, "wh": np.array([W, H]), "pairs": np.array(pairs, np.int64),
             "inl_offsets": np.array(off, np.int64), "inl_a": np.concatenate(ia), "inl_b": np.concatenate(ib)}
    c2w = np.stack([gl_c2w(Rs[f], Cs[f]) for f in range(n_frames)])
    return cache, c2w


class Term(unittest.TestCase):
    def make(self, perm=None):
        cache, c2w = synthetic_cache()
        n = len(c2w)
        perm = list(range(n)) if perm is None else perm                  # model camera order may differ from time order
        cam_names = ["/x/y/rgb/%d.png" % (1000 + f) for f in perm]
        return EP.EpipolarTerm(cache, cam_names, K, 1.0, seed=0), c2w[perm]

    def test_rng_isolated(self):
        term, c2w = self.make()
        torch.manual_seed(123)
        np.random.seed(123)
        random.seed(123)
        st = (torch.get_rng_state().clone(), np.random.get_state(), random.getstate())
        pose = lambda ix: t64(c2w[ix])
        for i in range(30):
            term(i % len(c2w), pose)
        self.assertTrue(torch.equal(st[0], torch.get_rng_state()))
        a, b = st[1], np.random.get_state()
        self.assertTrue(a[0] == b[0] and np.array_equal(a[1], b[1]) and a[2:] == b[2:])
        self.assertEqual(st[2], random.getstate())

    def test_rng_reproducible_and_seeded(self):
        draws = []
        for _ in range(2):
            term, _ = self.make()
            draws.append([(d["j"], tuple(d["points"])) for d in (term.draw(i % 6) for i in range(20))])
        self.assertEqual(draws[0], draws[1])
        cache, _ = synthetic_cache()
        other = EP.EpipolarTerm(cache, ["rgb/%d.png" % (1000 + f) for f in range(6)], K, 1.0, seed=1)
        self.assertNotEqual(draws[0], [(d["j"], tuple(d["points"])) for d in (other.draw(i % 6) for i in range(20))])

    def test_stratified(self):
        rng = EP.term_rng(0)
        xy = np.concatenate([np.random.default_rng(0).uniform(0, 100, (50, 2)), np.random.default_rng(1).uniform(500, 600, (10, 2))])
        idx = EP.stratified(xy, W, H, 32, rng)
        self.assertEqual(len(set(idx.tolist())), 32)
        cells = EP.cell_ids(xy[idx], W, H)
        self.assertEqual(len(np.unique(cells)), len(np.unique(EP.cell_ids(xy, W, H))))   # every occupied cell used
        self.assertEqual(sorted(EP.stratified(xy[:32], W, H, 32, EP.term_rng(3)).tolist()), list(range(32)))
        with self.assertRaises(ValueError):
            EP.stratified(xy[:31], W, H, 32, rng)

    def test_camera_order_and_swap(self):
        term, c2w = self.make(perm=[3, 0, 5, 1, 4, 2])
        pose = lambda ix: t64(c2w[ix])
        for i in range(6):
            for _ in range(5):
                loss, info = term(i, pose)
                self.assertIsNotNone(loss)
                self.assertLess(float(loss), 1e-12)                     # true poses: both directions consistent
        self.assertEqual(term.stats["no_partner"], 0)

    def test_gradient_routing(self):
        """E3-10: through the model's own hook (RobustSplatfactoModel._epipolar_term / epipolar_pose) with the real
        split camera optimizer: finite non-zero gradients on both cameras' rotation and translation, none on others,
        on Gaussian or exposure parameters."""
        from robust3dgs.methods.camera import RobustCameraOptimizerConfig
        from robust3dgs.methods.model import RobustSplatfactoModel as M

        cache, c2w = synthetic_cache()
        opt = RobustCameraOptimizerConfig(mode="SO3xR3", split_groups=True).setup(num_cameras=6, device="cpu")
        with torch.no_grad():
            opt.pose_rot.copy_(torch.as_tensor(np.random.default_rng(4).normal(size=(6, 3)) * 0.01))
            opt.pose_trans.copy_(torch.as_tensor(np.random.default_rng(5).normal(size=(6, 3)) * 0.01))
        means = torch.nn.Parameter(torch.randn(10, 3))
        exposure = torch.nn.Parameter(torch.zeros(6, 1))
        fake = types.SimpleNamespace(config=types.SimpleNamespace(epipolar_weight=0.7, epipolar_w_start=3000, epipolar_w_end=9000),
                                     step=10, camera_optimizer=opt, _epi_c2w=t64(c2w), _cam_idx=2,
                                     _epi=EP.EpipolarTerm(cache, ["rgb/%d.png" % (1000 + f) for f in range(6)], K, 1.0, seed=0))
        fake.epipolar_pose = lambda idx: M.epipolar_pose(fake, idx)
        ld = {"main_loss": (means ** 2).sum() * 0 + exposure.sum() * 0}
        M._epipolar_term(fake, ld)
        self.assertIn("epipolar", ld)
        means.grad = exposure.grad = None
        ld["epipolar"].backward()
        rows = set(np.flatnonzero(opt.pose_rot.grad.abs().sum(1).numpy() > 0).tolist())
        self.assertEqual(len(rows), 2)
        self.assertIn(2, rows)
        for g in (opt.pose_rot.grad, opt.pose_trans.grad):
            self.assertTrue(bool(torch.isfinite(g).all()))
            for r in rows:
                self.assertGreater(float(g[r].abs().sum()), 0.0)
            self.assertEqual(set(np.flatnonzero(g.abs().sum(1).numpy() > 0).tolist()), rows)
        self.assertIsNone(means.grad)
        self.assertIsNone(exposure.grad)
        # lambda * w == 0 (K3 path): the term is evaluated (stats move) but not added and builds no graph
        fake.config.epipolar_weight = 0.0
        calls = fake._epi.stats["calls"]
        ld2 = {}
        M._epipolar_term(fake, ld2)
        self.assertEqual(ld2, {})
        self.assertEqual(fake._epi.stats["calls"], calls + 1)
        fake.step = 9000                                                 # w = 0: not evaluated at all
        M._epipolar_term(fake, ld2)
        self.assertEqual(fake._epi.stats["calls"], calls + 1)

    def test_finite_difference(self):
        """E3-10: float64 finite-difference check of d r / d (6 pose parameters of i and j) through the exp map."""
        from nerfstudio.cameras.lie_groups import exp_map_SO3xR3

        Ri, Ci, Rj, Cj, xi, xj = scene(n=60)
        base = t64(np.stack([gl_c2w(Ri, Ci), gl_c2w(Rj, Cj)]))

        def r_of(params):
            adj = exp_map_SO3xR3(params.view(2, 6))
            c2w = torch.cat([adj[:, :3, :3] @ base[:, :, :3], base[:, :, 3:] + adj[:, :3, 3:]], -1)
            F, _ = G.fundamental_ji(c2w[0], c2w[1], t64(K))
            r, _ = G.symmetric_residuals(F, t64(xi[:20]), t64(xj[:20]))
            return r

        p = t64(np.random.default_rng(7).normal(size=12) * 0.05).requires_grad_(True)   # angles > clamp
        self.assertTrue(torch.autograd.gradcheck(r_of, (p,), eps=1e-6, atol=1e-6, rtol=1e-4))


class Trajectory(unittest.TestCase):
    def traj(self, n=40):
        rng = np.random.default_rng(0)
        Q = np.tile(np.eye(4), (n, 1, 1))
        for i in range(n):
            Q[i, :3, :3] = rotvec([0.0, 0.05 * i, 0.01 * np.sin(i)])
            Q[i, :3, 3] = [0.05 * i, 0.3 * np.sin(0.2 * i), 0.02 * i + rng.normal() * 0.01]
        return Q

    def test_identity_and_rigid(self):
        Q = self.traj()
        m = G.trajectory_metrics(Q, Q)
        self.assertLess(m["ate_cm"], 1e-9)
        self.assertLess(m["rot_err_mean_deg"], 1e-6)
        self.assertAlmostEqual(m["sim3_scale"], 1.0, places=9)
        A = np.eye(4)
        A[:3, :3] = rotvec([0.3, -0.2, 0.5])
        A[:3, 3] = [1.0, 2.0, -0.5]
        m2 = G.trajectory_metrics(A @ Q, Q)                                     # global rigid motion: aligned away
        self.assertLess(m2["ate_cm"], 1e-6)
        self.assertLess(m2["rot_err_mean_deg"], 1e-6)
        self.assertLess(m2["rpe1"]["trans_rms_cm"], 1e-6)

    def test_scale_diagnostic(self):
        Q = self.traj()
        for s in (0.98, 1.00, 1.02):
            P = Q.copy()
            P[:, :3, 3] = Q[0, :3, 3] + s * (Q[:, :3, 3] - Q[0, :3, 3])
            m = G.trajectory_metrics(P, Q)
            self.assertAlmostEqual(1.0 / m["sim3_scale"], s, places=9)
            self.assertLess(m["sim3_ate_cm"], 1e-6)
            if s != 1.0:
                self.assertGreater(m["ate_cm"], 0.1)

    def test_rpe_and_perturbation(self):
        Q = self.traj()
        P = Q.copy()
        P[7, :3, 3] += [0.01, 0, 0]                                              # one frame off by 1 cm
        r = G.rpe(P, Q, 1)
        self.assertEqual(r["n"], len(Q) - 1)
        self.assertAlmostEqual(r["trans_rms_cm"], np.sqrt(2.0 / (len(Q) - 1)) * 1.0, delta=0.05)
        mp = G.measured_perturbation(P, Q)
        self.assertAlmostEqual(mp["centre_rms_cm"], np.sqrt(1.0 / len(Q)), places=9)
        self.assertEqual(mp["rot_rms_deg"], 0.0)

    def test_common_support(self):
        ea = np.ones((2, 4, 4))
        eb = 2 * np.ones((2, 4, 4))
        sa = np.zeros((2, 4, 4), bool)
        sb = np.zeros((2, 4, 4), bool)
        sa[0, :2] = True
        sb[0, 1:] = True
        d = G.common_support_depth(ea, sa, eb, sb)
        self.assertEqual((d["mae_a"], d["mae_b"], d["n_views"], d["n_pixels"]), (1.0, 2.0, 1, 4))
        self.assertTrue(np.isnan(G.common_support_depth(ea, sa, eb, ~sa)["mae_a"]))


class PairFilters(unittest.TestCase):
    """matches.evaluate_pair on synthetic correspondences: the OpenCV calls (findFundamentalMat, recoverPose) work in
    this OpenCV, a good pair is kept, a pure rotation fails the parallax filter, few matches fail early."""

    def descriptors(self, n, seed):
        d = np.random.default_rng(seed).uniform(0, 255, (n, 128)).astype(np.float32)
        return d

    def test_filters(self):
        from robust3dgs.v2 import matches as Mt

        Ri, Ci, Rj, Cj, xi, xj = scene(n=600, rot_deg=3.0, base=0.15)
        d = self.descriptors(len(xi), 0)
        out = Mt.evaluate_pair(xi, d, xj, d.copy(), K, (W, H), 0)
        self.assertEqual(out["status"], "ok", out)
        self.assertEqual(out["n_matches"], len(xi))
        self.assertGreaterEqual(out["cheirality_frac"], 0.99)
        self.assertGreater(out["parallax_deg"], 0.5)
        again = Mt.evaluate_pair(xi, d, xj, d.copy(), K, (W, H), 0)
        self.assertTrue(np.array_equal(out["inl_a"], again["inl_a"]))      # cv2.setRNGSeed: repeatable
        Ri, Ci, Rj, Cj, xi, xj = scene(n=600, rot_deg=0.2, base=0.0005)
        d = self.descriptors(len(xi), 1)
        self.assertNotEqual(Mt.evaluate_pair(xi, d, xj, d.copy(), K, (W, H), 1)["status"], "ok")
        self.assertEqual(Mt.evaluate_pair(xi[:5], d[:5], xj[:5], d[:5].copy(), K, (W, H), 2)["status"], "few_matches")

    def test_key_and_candidates(self):
        from robust3dgs.v2 import matches as Mt

        inp = {"names": ["rgb/1.png", "rgb/2.png"], "png_sha256": ["a", "b"], "K": K, "wh": [W, H]}
        k = Mt.cache_key(inp)
        self.assertEqual(k, Mt.cache_key(dict(inp)))
        self.assertNotEqual(k, Mt.cache_key(dict(inp, png_sha256=["a", "c"])))
        self.assertNotEqual(k, Mt.cache_key(dict(inp, K=K * 1.001)))
        c = Mt.candidates(12)
        self.assertEqual([x[3] for x in c], [1] * 11 + [3] * 9 + [10] * 2)
        self.assertEqual([x[0] for x in c], list(range(len(c))))


if __name__ == "__main__":
    unittest.main()
