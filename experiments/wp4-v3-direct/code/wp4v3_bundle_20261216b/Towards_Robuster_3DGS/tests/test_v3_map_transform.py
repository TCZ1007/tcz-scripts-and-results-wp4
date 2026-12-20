"""WP4 v3 explicit map transform (DECISIONS E4): SH rotation unit test with the frozen tolerances, quaternion and
covariance algebra, and a CPU projection-level equivalence test with gsplat's own torch reference functions:
the original map seen from A^-1 . G and the moved map seen from G give the same 2D means, conics, depths and SH colours
(what gsplat's rasteriser consumes).  The GPU render check (<= 1/255, >= 60 dB, depth 1e-4) is s03's exp1_explicit run.

Frozen (E4): D_l orthogonal, max |D_l^T D_l - I| <= 1e-10; max |SH(R^T d; c) - SH(d; D c)| <= 1e-10 on 1000 random unit
directions and coefficients uniform in [-1, 1] from numpy default_rng(20261216), float64."""
from __future__ import annotations

import json
import math
import os
import sys
import unittest

import numpy as np
import torch

from robust3dgs.v3 import exp1_math as M
from robust3dgs.v3 import map_transform as MT
from robust3dgs.wp2 import protocol as P

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3_common as C  # noqa: E402


def test_rotations():
    rng = np.random.default_rng(C.SEED)
    Rs = {"5deg_111": C.rot_axis_angle([1, 1, 1], 5.0), "90deg_z": C.rot_axis_angle([0, 0, 1], 90.0),
          "180deg_x": C.rot_axis_angle([1, 0, 0], 180.0), "identity": np.eye(3)}
    for i in range(3):
        Rs["random%d" % i] = C.random_rotation(rng)
    return Rs


class TestSHRotation(unittest.TestCase):
    def test_blocks_orthogonal(self):
        for name, R in test_rotations().items():
            for l, D in enumerate(MT.sh_rotation_blocks(R), start=1):
                self.assertEqual(D.shape, (2 * l + 1, 2 * l + 1))
                dev = np.abs(D.T @ D - np.eye(2 * l + 1)).max()
                self.assertLessEqual(dev, MT.ORTHO_TOL, "%s l=%d %g" % (name, l, dev))

    def test_sh_equality_1000_dirs(self):
        rng = np.random.default_rng(C.SEED)
        d = rng.standard_normal((1000, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        c = rng.uniform(-1.0, 1.0, size=(1000, 16))
        worst = 0.0
        for name, R in test_rotations().items():
            blocks = MT.sh_rotation_blocks(R)
            lhs = MT.sh_eval(d @ R, c)                             # SH(R^T d; c)
            rhs = MT.sh_eval(d, MT.rotate_sh(c, blocks))           # SH(d; D c)
            err = float(np.abs(lhs - rhs).max())
            worst = max(worst, err)
            self.assertLessEqual(err, MT.SH_TOL, "%s %g" % (name, err))
        print("SH rotation: worst |SH(R^T d; c) - SH(d; D c)| = %.3g over %d rotations" % (worst, len(test_rotations())))

    def test_identity_and_dc(self):
        for D in MT.sh_rotation_blocks(np.eye(3)):
            self.assertLessEqual(np.abs(D - np.eye(len(D))).max(), 1e-12)
        c = np.random.default_rng(1).uniform(-1, 1, (5, 16, 3))
        r = MT.rotate_sh(c, MT.sh_rotation_blocks(C.rot_axis_angle([0, 1, 0], 30)))
        self.assertTrue(np.array_equal(r[:, 0], c[:, 0]))         # degree 0 unchanged

    def test_basis_is_gsplat(self):
        """sh_eval == gsplat's _spherical_harmonics (the renderer's own contraction) in float64."""
        from gsplat.cuda._torch_impl import _spherical_harmonics

        rng = np.random.default_rng(2)
        d = rng.standard_normal((50, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        c = rng.uniform(-1, 1, (50, 16, 3))
        ref = _spherical_harmonics(3, torch.from_numpy(d), torch.from_numpy(c)).numpy()
        self.assertLessEqual(np.abs(MT.sh_eval(d, c) - ref).max(), 1e-12)


class TestAlgebra(unittest.TestCase):
    def test_quat_roundtrip_and_product(self):
        from gsplat.cuda._torch_impl import _quat_to_rotmat

        rng = np.random.default_rng(4)
        for _ in range(20):
            R = C.random_rotation(rng)
            q = MT.rotmat_to_quat(R)
            Rq = _quat_to_rotmat(torch.from_numpy(q[None])).numpy()[0]
            self.assertLessEqual(np.abs(Rq - R).max(), 1e-12)
            q2 = rng.standard_normal(4) * 3.0                      # unnormalised, as splatfacto stores them
            R2 = _quat_to_rotmat(torch.from_numpy(q2[None])).numpy()[0]
            qp = MT.quat_mul(q, q2)
            self.assertAlmostEqual(np.linalg.norm(qp), np.linalg.norm(q2), places=12)
            Rp = _quat_to_rotmat(torch.from_numpy(qp[None])).numpy()[0]
            self.assertLessEqual(np.abs(Rp - R @ R2).max(), 1e-12)

    def test_scene_transform_matches_camera_conversion(self):
        """M_s . metric_to_scene(A^-1 G) = metric_to_scene(G) (centres exactly, rotations up to the float32 T)."""
        T34, s = P.load_norm(C.WP2_ROOT, "fr1")
        A = M.make_A(C.rot_axis_angle([1, 1, 1], 5.0), np.array([0.1, -0.05, 0.02]))
        G = np.tile(np.eye(4), (3, 1, 1))
        G[:, :3, 3] = [[1.0, 0.5, 1.2], [0.2, -0.3, 1.5], [1.4, 1.1, 0.8]]
        tf = MT.scene_transform(A, T34, s)
        Sq = P.metric_to_scene64(np.einsum("ij,njk->nik", np.linalg.inv(A), G), T34, s)
        Su = P.metric_to_scene64(G, T34, s)
        moved_centres = Sq[:, :, 3] @ tf["M_s"][:3, :3].T + tf["M_s"][:3, 3]
        self.assertLessEqual(np.abs(moved_centres - Su[:, :, 3]).max(), 1e-12)
        self.assertLessEqual(tf["rot_block_dev_from_SO3"], 1e-6)


def project(params, c2w_scene_gl, K, W, H):
    """gsplat torch-reference projection of splatfacto params (float64) for one camera; colours by SH degree 3."""
    from gsplat.cuda._torch_impl import _fully_fused_projection, _quat_scale_to_covar_preci, _spherical_harmonics
    from nerfstudio.models.splatfacto import get_viewmat

    t = {k: torch.from_numpy(np.asarray(v, dtype=np.float64)) for k, v in params.items()}
    view = get_viewmat(torch.from_numpy(np.asarray(c2w_scene_gl, dtype=np.float64))[None])
    covars, _ = _quat_scale_to_covar_preci(t["quats"], torch.exp(t["scales"]), compute_preci=False)
    radii, means2d, depths, conics, _ = _fully_fused_projection(t["means"], covars, view,
                                                                torch.from_numpy(K)[None], W, H)
    campos = torch.linalg.inv(view)[0, :3, 3]
    colors = _spherical_harmonics(3, t["means"] - campos[None], torch.cat([t["features_dc"][:, None], t["features_rest"]], 1))
    return {"radii": radii[0].numpy(), "means2d": means2d[0].numpy(), "depths": depths[0].numpy(),
            "conics": conics[0].numpy(), "colors": colors.numpy()}


class TestProjectionEquivalence(unittest.TestCase):
    """render(map, A^-1 G) vs render(A . map, G) at the level of gsplat's projection + SH colours."""

    def run_case(self, T34, s, tol):
        rng = np.random.default_rng(C.SEED)
        split = json.loads((C.WP2_ROOT / "data" / "fr1_desk" / "split.json").read_text())
        fr = [f for f in split["frames"] if f["split"] == "val"][5]
        G = np.array(fr["c2w_cv"], dtype=np.float64)
        K = np.array([[546.7549413076727, 0, 320.084442624896], [0, 543.0868636620319, 251.85480117342556], [0, 0, 1.0]])
        W, H = 639, 479
        A = M.make_A(C.rot_axis_angle([1, 1, 1], 5.0), np.array([0.10, 0.0, 0.0]))
        Aq = np.linalg.inv(A)
        # Gaussians placed in front of the query camera A^-1 G (metric), then put in the scene frame of the old map
        Q = Aq @ G
        n = 300
        pc = np.stack([rng.uniform(-0.6, 0.6, n), rng.uniform(-0.4, 0.4, n), rng.uniform(0.8, 3.0, n)], 1)
        pw = pc @ Q[:3, :3].T + Q[:3, 3]
        S = MT.scene_matrix(T34, s)
        params = {"means": pw @ S[:3, :3].T + S[:3, 3], "quats": rng.standard_normal((n, 4)) * 2.0,
                  "scales": np.log(rng.uniform(0.005, 0.05, (n, 3)) * s), "opacities": rng.uniform(-2, 2, (n, 1)),
                  "features_dc": rng.uniform(-1, 1, (n, 3)), "features_rest": rng.uniform(-0.3, 0.3, (n, 15, 3))}
        a = project(params, P.metric_to_scene64(Q[None], T34, s)[0], K, W, H)
        moved = MT.transform_gaussians(params, A, T34, s)
        b = project(moved, P.metric_to_scene64(G[None], T34, s)[0], K, W, H)
        vis = a["radii"] > 0
        self.assertGreater(vis.sum(), 100)
        self.assertTrue(np.array_equal(a["radii"] > 0, b["radii"] > 0))
        err = {"means2d_px": float(np.abs(a["means2d"] - b["means2d"])[vis].max()),
               "depth_rel": float((np.abs(a["depths"] - b["depths"]) / np.abs(a["depths"]))[vis].max()),
               "conic_rel": float((np.abs(a["conics"] - b["conics"]) / np.abs(a["conics"]).max(1, keepdims=True))[vis].max()),
               "color": float(np.abs(a["colors"] - b["colors"]).max())}
        for k, v in err.items():
            self.assertLessEqual(v, tol[k], "%s %g" % (k, v))
        return err

    def test_exact_orthonormal_T(self):
        T34, s = P.load_norm(C.WP2_ROOT, "fr1")
        T = np.array(T34, dtype=np.float64)
        T[:, :3] = MT.proj_so3(T[:, :3])
        err = self.run_case(T, s, {"means2d_px": 1e-8, "depth_rel": 1e-12, "conic_rel": 1e-9, "color": 1e-12})
        print("projection equivalence (orthonormal T): %s" % err)

    def test_real_float32_T(self):
        T34, s = P.load_norm(C.WP2_ROOT, "fr1")
        err = self.run_case(T34, s, {"means2d_px": 1e-3, "depth_rel": 1e-6, "conic_rel": 1e-5, "color": 1e-6})
        print("projection equivalence (stored float32 T): %s" % err)



class TestFrozenConstants(unittest.TestCase):
    """the frozen E4 / JC10 values as literals (a changed constant fails here, not silently in the other tests)."""

    def test_values(self):
        from robust3dgs.v3 import exp1_explicit as EX

        self.assertEqual(MT.ORTHO_TOL, 1e-10)
        self.assertEqual(MT.SH_TOL, 1e-10)
        self.assertEqual(MT.N_FIT_DIRS, 64)
        self.assertEqual(C.SEED, 20261216)
        self.assertEqual(EX.RGB_TOL, 1.0 / 255.0)
        self.assertEqual(EX.PSNR_MIN_DB, 60.0)
        self.assertEqual(EX.DEPTH_REL_TOL, 1e-4)
        self.assertEqual(EX.QUANTILE, 0.999)                               # plan revision V1 (s03)
        self.assertEqual(EX.N_VIEWS, 5)
        self.assertEqual(EX.view_indices(36), [0, 9, 18, 26, 35])          # round(linspace(0, 35, 5)), 5 distinct

    def test_rot_block_bound_real_T(self):
        from robust3dgs.v3 import exp1_explicit as EX

        A = M.make_A(C.rot_axis_angle([1, 1, 1], 5.0), np.array([0.10, 0.0, 0.0]))
        for sc in ("fr1", "fr3"):
            T34, s = P.load_norm(C.WP2_ROOT, sc)
            dev = MT.scene_transform(A, T34, s)["rot_block_dev_from_SO3"]
            print("%s scene rotation block vs SO(3): %.3g" % (sc, dev))
            self.assertLessEqual(dev, EX.ROT_BLOCK_TOL)


class TestCompare(unittest.TestCase):
    """exp1_explicit.compare: the E4 / JC10 per-view rule on known inputs, as revised by V1 (s03): PSNR >= 60 dB, p99.9 of
    the per-pixel |dRGB| <= 1/255, p99.9 of the depth relative difference on the frozen support <= 1e-4; the maxima of the
    frozen rule are still reported (pass_frozen_max_rule)."""

    N = 100                                                            # 100 x 100 = 10000 pixels

    def setUp(self):
        from robust3dgs.v3 import exp1_explicit as EX

        self.EX = EX
        self.rgb = np.zeros((self.N, self.N, 3))
        self.d = np.full((self.N, self.N), 1.0)
        self.a = np.ones((self.N, self.N))

    def cmp(self, q=None, dq=None, aq=None):
        return self.EX.compare(self.rgb if q is None else q, self.rgb, self.d if dq is None else dq, self.d,
                               self.a if aq is None else aq, self.a)

    def flat(self, arr, k, v, ch=None):
        """copy of arr with the first k pixels (row-major) set to v (in channel ch for RGB)."""
        out = arr.copy()
        idx = np.unravel_index(np.arange(k), arr.shape[:2])
        if ch is None:
            out[idx] = v
        else:
            out[idx[0], idx[1], ch] = v
        return out

    def test_identical_passes(self):
        c = self.cmp()
        self.assertTrue(c["pass"])
        self.assertTrue(c["pass_frozen_max_rule"])
        self.assertEqual(c["psnr_db"], float("inf"))
        self.assertEqual(c["rgb_p999_abs"], 0.0)
        self.assertEqual(c["depth_rel_p999"], 0.0)

    def test_isolated_rgb_outlier_passes_v1_not_max_rule(self):
        q = self.flat(self.rgb, 1, 0.05, ch=0)                       # one pixel 0.05 > 1/255; PSNR 70.8 dB
        c = self.cmp(q=q)
        self.assertGreater(c["psnr_db"], 60.0)
        self.assertEqual(c["rgb_max_abs"], 0.05)
        self.assertEqual(c["n_pix_rgb_gt_tol"], 1)
        self.assertTrue(c["pass"])
        self.assertFalse(c["pass_frozen_max_rule"])

    def test_rgb_p999_bound(self):
        q = self.flat(self.rgb, 100, 0.99 / 255, ch=1)                 # 1 % of the pixels just below 1/255 -> p99.9 below
        c = self.cmp(q=q)
        self.assertAlmostEqual(c["rgb_p999_abs"], 0.99 / 255, places=15)
        self.assertGreater(c["psnr_db"], 60.0)
        self.assertTrue(c["pass"])
        q = self.flat(self.rgb, 100, 1.01 / 255, ch=1)                 # just above -> fail
        c = self.cmp(q=q)
        self.assertGreater(c["psnr_db"], 60.0)
        self.assertFalse(c["pass"])

    def test_rgb_per_pixel_is_largest_channel(self):
        q = self.flat(self.rgb, 100, 1.01 / 255, ch=2)                 # only the third channel differs
        self.assertFalse(self.cmp(q=q)["pass"])

    def test_psnr_rule(self):
        q = self.rgb + 0.002                                          # every pixel 0.002 < 1/255, PSNR = 53.98 dB < 60
        c = self.cmp(q=q)
        self.assertAlmostEqual(c["psnr_db"], 10 * math.log10(1 / 0.002 ** 2), places=9)
        self.assertLessEqual(c["rgb_p999_abs"], 1 / 255)
        self.assertFalse(c["pass"])

    def test_quantile_definition_linear(self):
        """numpy's linear p99.9 of 10000 values: position 0.999 * 9999 = 9989.001, so 9 outliers leave it at 0 and the
        10th puts it at 0.001 of the outlier value."""
        dq = self.flat(self.d, 9, 1.5)                                 # 9 pixels with rel 0.5
        c = self.cmp(dq=dq)
        self.assertEqual(c["depth_rel_p999"], 0.0)
        self.assertEqual(c["depth_rel_max"], 0.5)
        self.assertTrue(c["pass"])
        self.assertFalse(c["pass_frozen_max_rule"])
        dq = self.flat(self.d, 10, 1.5)                                # 10 pixels: p99.9 = 0.001 * 0.5 = 5e-4 > 1e-4
        c = self.cmp(dq=dq)
        self.assertAlmostEqual(c["depth_rel_p999"], 5e-4, places=12)
        self.assertEqual(c["n_depth_rel_gt_tol"], 10)
        self.assertFalse(c["pass"])

    def test_inclusive_boundaries(self):
        """p99.9 exactly at the tolerance passes (<=); values chosen so the differences are exact in float64."""
        q = self.flat(self.rgb, 100, 1.0 / 255.0, ch=0)               # |0 - 1/255| = 1/255 exactly, 1 % of the pixels
        c = self.cmp(q=q)
        self.assertEqual(c["rgb_p999_abs"], 1.0 / 255.0)
        self.assertGreater(c["psnr_db"], 60.0)
        self.assertTrue(c["pass"])
        q = self.flat(self.rgb, 100, np.nextafter(1.0 / 255.0, 1.0), ch=0)
        self.assertFalse(self.cmp(q=q)["pass"])
        dm = np.full((self.N, self.N), 10000.0)
        dq = self.flat(dm, 100, 10001.0)                               # rel = 1 / 10000 == 1e-4 (correctly rounded)
        c = self.EX.compare(self.rgb, self.rgb, dq, dm, self.a, self.a)
        self.assertEqual(c["depth_rel_p999"], 1e-4)
        self.assertTrue(c["pass"])
        dq = self.flat(dm, 100, np.nextafter(10001.0, 2e4))
        self.assertFalse(self.EX.compare(self.rgb, self.rgb, dq, dm, self.a, self.a)["pass"])

    def test_depth_p999_bound_and_support(self):
        dq = self.flat(self.d, 100, 1.0 + 0.99e-4)                     # 1 % of pixels just below 1e-4 -> pass
        self.assertTrue(self.cmp(dq=dq)["pass"])
        dq = self.flat(self.d, 100, 1.0 + 1.01e-4)                     # just above -> fail
        self.assertFalse(self.cmp(dq=dq)["pass"])
        aq = self.flat(self.a, 100, np.nextafter(0.5, 0.0))           # those pixels leave the support -> pass again
        c = self.cmp(dq=dq, aq=aq)
        self.assertEqual(c["depth_pixels"], self.N * self.N - 100)
        self.assertTrue(c["pass"])
        dn = self.flat(self.d, 100, np.nan)                            # non-finite depth leaves the support
        self.assertTrue(self.cmp(dq=dn)["pass"])
        c = self.cmp(aq=self.a * 0.4)                                  # no supported pixel -> fail
        self.assertEqual(c["depth_pixels"], 0)
        self.assertFalse(c["pass"])


class TestExplicitGate(unittest.TestCase):
    """exp1_explicit refuses to render (record + exit 5) when an input check fails: E5 order and a tampered A file (CPU)."""

    def test_gate(self):
        import shutil
        import tempfile
        from pathlib import Path

        from robust3dgs.v3 import exp1_estimate as EST
        from robust3dgs.v3 import exp1_explicit as EX

        rid = "fr1_pose_rot_7p34deg_k1_H"
        tmp = Path(tempfile.mkdtemp(prefix="v3expl_"))
        try:
            est = tmp / "est" / rid
            self.assertEqual(EST.main(["--run-dir", str(C.run_dir(rid)), "--out-dir", str(est), "--method", "H"]
                                      + C.est_hashes(rid)), 0)
            late = tmp / "late" / rid
            shutil.copytree(est, late)
            t = json.loads((late / "timing.json").read_text())
            t["end_unix"] = 4e9
            (late / "timing.json").write_text(json.dumps(t))
            bad = tmp / "bad" / rid
            shutil.copytree(est, bad)
            arr = np.load(bad / "A_R.npy")
            arr[0, 3] += 1e-9
            np.save(bad / "A_R.npy", arr)
            for out, why in ((late, "OrderError"), (bad, "A_files_verified")):
                rc = EX.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(C.run_dir(rid)), "--out-root", str(out)])
                self.assertEqual(rc, 5)
                doc = json.loads((out / "eval_v3" / "val_explicit_R.json").read_text())
                self.assertFalse(doc["pass"])
                self.assertIn(why, doc["prep_checks_failed"])
        finally:
            shutil.rmtree(tmp)


class TestApplyRestore(unittest.TestCase):
    """apply_to_model / restore_model on a stand-in model (CPU, float32 Parameters as splatfacto's gauss_params)."""

    def test_apply_and_restore(self):
        import types

        rng = np.random.default_rng(C.SEED)
        n = 50
        raw = {"means": rng.standard_normal((n, 3)), "quats": rng.standard_normal((n, 4)), "scales": rng.standard_normal((n, 3)),
               "opacities": rng.standard_normal((n, 1)), "features_dc": rng.standard_normal((n, 3)),
               "features_rest": rng.standard_normal((n, 15, 3))}
        gp = torch.nn.ParameterDict({k: torch.nn.Parameter(torch.from_numpy(v).float()) for k, v in raw.items()})
        for k in gp:
            gp[k].grad = torch.full_like(gp[k], 7.0)
        model = types.SimpleNamespace(gauss_params=gp)
        ids = {k: id(gp[k]) for k in gp}
        before = {k: gp[k].detach().clone() for k in gp}
        T34, s = P.load_norm(C.WP2_ROOT, "fr1")
        A = M.make_A(C.rot_axis_angle([1, 1, 1], 5.0), np.array([0.10, 0.0, 0.0]))
        orig = MT.apply_to_model(model, A, T34, s)
        expect = MT.transform_gaussians({k: before[k].double().numpy() for k in gp}, A, T34, s)
        for k in gp:
            self.assertEqual(id(gp[k]), ids[k])                            # same Parameter objects
            self.assertEqual(gp[k].dtype, torch.float32)
            self.assertTrue(gp[k].requires_grad)
            self.assertTrue(torch.equal(gp[k].grad, torch.full_like(gp[k], 7.0)))   # gradients untouched
            self.assertTrue(torch.equal(gp[k].detach(), torch.from_numpy(expect[k]).float()), k)
        self.assertFalse(torch.equal(gp["means"].detach(), before["means"]))
        self.assertTrue(torch.equal(gp["scales"].detach(), before["scales"]))        # scales unchanged
        self.assertTrue(torch.equal(gp["opacities"].detach(), before["opacities"]))
        self.assertTrue(torch.equal(gp["features_dc"].detach(), before["features_dc"]))   # DC untouched
        MT.restore_model(model, orig)
        for k in gp:
            self.assertTrue(torch.equal(gp[k].detach(), before[k]), k)     # bitwise restored
            self.assertEqual(id(gp[k]), ids[k])


if __name__ == "__main__":
    unittest.main()
