"""Unit tests of the round-4 pilot additions (robust3dgs.v4p back end, package helpers, score_v3 extra exposure gains).
CPU only, synthetic data only:  python -m unittest tests.test_v4p_units"""
import math
import unittest
from pathlib import Path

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


class TestCheckerPilotRules(unittest.TestCase):
    """round-4 pilot rules of check_access: undecodable unfinished call at exit; ENOENT probes of build-time paths."""

    def setUp(self):
        import shutil
        import tempfile
        from pathlib import Path

        self.tmp = Path(tempfile.mkdtemp(prefix="v4pchk_"))
        self.addCleanup(shutil.rmtree, self.tmp)

    def run_log(self, line, prefixes=()):
        from unittest import mock

        from robust3dgs.v3 import check_access as CA
        from test_v3_checker import CLEAN, EXIT, binds

        p = self.tmp / "strace.log"
        p.write_text(CLEAN + line + EXIT)
        with mock.patch.object(CA, "PROBE_ONLY_PREFIXES", tuple(prefixes)):
            return CA.check(p, binds(), {"1305031453.359684.png"}, expected_exit=0)

    def test_undecodable_then_exit_passes(self):
        r = self.run_log("102 ???( <unfinished ...>\n")
        self.assertTrue(r["pass"], r["violations"])
        self.assertEqual(r["n_undecodable_at_exit"], 1)

    def test_undecodable_then_event_fails(self):
        r = self.run_log('102 ???( <unfinished ...>\n102 openat(AT_FDCWD, "/usr/x", O_RDONLY) = -1 ENOENT (No such file or directory)\n')
        self.assertFalse(r["pass"])
        self.assertTrue(any("after its undecodable" in v.get("reason", "") for v in r["violations"]))

    def test_enoent_probe_waived_only_under_listed_prefix(self):
        line = '100 access("/home/conda/feedstock_root/build/x/libexec", F_OK) = -1 ENOENT (No such file or directory)\n'
        r = self.run_log(line, prefixes=("/home/conda/feedstock_root",))
        self.assertTrue(r["pass"], r["violations"])
        self.assertEqual(r["n_waived"], 1)
        r = self.run_log(line)
        self.assertFalse(r["pass"])

    def test_successful_access_not_waived(self):
        r = self.run_log('100 openat(AT_FDCWD, "/home/conda/feedstock_root/x", O_RDONLY) = 3</home/conda/feedstock_root/x>\n',
                         prefixes=("/home/conda/feedstock_root",))
        self.assertFalse(r["pass"])

    def test_split_enoent_probe_waived(self):
        # final experiment (2026-12-22): the probe split across threads gets the resumed call's return value
        lines = ('102 access("/home/conda/feedstock_root/build/x/specs", R_OK <unfinished ...>\n'
                 '101 openat(AT_FDCWD, "/usr/x", O_RDONLY) = -1 ENOENT (No such file or directory)\n'
                 '102 <... access resumed>) = -1 ENOENT (No such file or directory)\n')
        r = self.run_log(lines, prefixes=("/home/conda/feedstock_root",))
        self.assertTrue(r["pass"], r["violations"])
        self.assertEqual(r["n_waived"], 1)
        r = self.run_log(lines)
        self.assertFalse(r["pass"])

    def test_split_successful_access_not_waived(self):
        lines = ('102 access("/home/conda/feedstock_root/build/x/specs", R_OK <unfinished ...>\n'
                 '102 <... access resumed>) = 0\n')
        r = self.run_log(lines, prefixes=("/home/conda/feedstock_root",))
        self.assertFalse(r["pass"])

    def test_split_never_resumed_not_waived(self):
        lines = '102 access("/home/conda/feedstock_root/build/x/specs", R_OK <unfinished ...>\n'   # 102 exits in EXIT
        r = self.run_log(lines, prefixes=("/home/conda/feedstock_root",))
        self.assertFalse(r["pass"])

    def test_deny_pattern_still_applies(self):
        r = self.run_log('100 openat(AT_FDCWD, "/home/conda/feedstock_root/groundtruth.txt", O_RDONLY) = -1 ENOENT (No such file or directory)\n',
                         prefixes=("/home/conda/feedstock_root",))
        self.assertFalse(r["pass"])
        self.assertTrue(any("groundtruth" in v.get("reason", "") for v in r["violations"]))


class TestExternal(unittest.TestCase):
    """final experiment 23.5: robust3dgs.v4p.ext_place (placement, interpolation) and ext_slam.associate."""

    def test_placement_recovers_rigid_transform(self):
        from robust3dgs.v4p import ext_place as EP
        G = trajectory(40)
        T0 = np.eye(4)
        T0[:3, :3] = F.so3_exp(np.array([0.3, -0.2, 0.5]))
        T0[:3, 3] = [1.0, -2.0, 0.5]
        E = np.einsum("ij,njk->nik", np.linalg.inv(T0), G)          # the external frame: G seen through T0^-1
        t = 1000.0 + np.arange(40) / 15.0
        keep = np.ones(40, dtype=bool)
        keep[[0, 7, 8, 39]] = False                                    # untracked: one interior gap, both ends
        Y, info = EP.place(G, t, t[keep], E[keep])
        self.assertEqual(info["n_tracked"], 36)
        self.assertEqual(info["n_interpolated"], 2)
        self.assertEqual(info["n_held_at_ends"], 2)
        self.assertTrue(np.allclose(Y[keep], G[keep], atol=1e-9))
        self.assertLess(info["fit_residual_rms_cm"], 1e-6)
        # interpolated frame between tracked neighbours: centre on the segment
        u = (t[7] - t[6]) / (t[9] - t[6])
        self.assertTrue(np.allclose(Y[7, :3, 3], (1 - u) * G[6, :3, 3] + u * G[9, :3, 3], atol=1e-9))

    def test_timestamps_must_match(self):
        from robust3dgs.v4p import ext_place as EP
        G = trajectory(10)
        t = 1000.0 + np.arange(10) / 15.0
        with self.assertRaises(RuntimeError):
            EP.place(G, t, t + 0.01, G)                                # no external timestamp within tolerance

    def test_tum_associate_one_to_one(self):
        from robust3dgs.v4p import ext_slam as ES
        rgb = [("1.000", "rgb/a.png"), ("1.033", "rgb/b.png"), ("1.066", "rgb/c.png")]
        depth = [("1.005", "depth/a.png"), ("1.030", "depth/b.png"), ("1.100", "depth/c.png")]
        self.assertEqual(ES.associate(rgb, depth), [(0, 0), (1, 1)])    # c: nearest depth 0.034 s away > 0.02 s

    def test_orbslam3_map_stats_and_biggest_map_conversion(self):
        """23.13: ORB-SLAM3's own messages -> maps created / merges / resets / atlas at the end; EuRoC save -> TUM"""
        import tempfile
        from robust3dgs.v4p import ext_slam as ES
        text = ("Creation of new map with id: 0\nCreation of new map with last KF id: 0\nNew Map created with 946 points\n"
                "Fail to track local map!\nFail to track local map!\nTRACK_REF_KF: Less than 15 matches!!\n"
                "Creation of new map with id: 1\nCreation of new map with last KF id: 48\nNew Map created with 773 points\n"
                "*Merge detected\nMerge finished!\nThere are 1 maps in the atlas\n  Map 0 has 97 KFs\n")
        st = ES.map_stats(text)
        self.assertEqual((st["n_maps_created"], st["n_merges"], st["n_resets"], st["n_maps_at_end"]), (2, 1, 0, 1))
        self.assertEqual((st["n_fail_track_local_map"], st["keyframes_per_map_at_end"]), (2, {0: 97}))
        self.assertIsNone(ES.map_stats("Creation of new map with id: 0\n")["n_maps_at_end"])   # binary before 23.13
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "e.txt", Path(d) / "t.txt"
            src.write_text("%.6f 0.100000000 -0.2 0.3 0.0 0.0 0.0 1.0\n" % (1e9 * 1305031453.359684))
            self.assertEqual(ES.euroc_to_tum(src, dst), 1)
            self.assertEqual(dst.read_text().split(), ["1305031453.359684", "0.100000000", "-0.2", "0.3", "0.0", "0.0",
                                                       "0.0", "1.0"])

    def test_open3d_log_to_tum_round_trip(self):
        """23.13: Open3D trajectory.log -> TUM CameraTrajectory.txt -> ext_place.read_tum gives the same poses"""
        import tempfile
        from robust3dgs.v4p import ext_o3d as EO, ext_place as EP
        G = trajectory(12)
        ts = ["%.6f" % (1305031453.359684 + i / 30.0) for i in range(12)]
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "trajectory.log"
            with open(log, "w") as fh:                                 # open3d_example.write_poses_to_log format
                for i, T in enumerate(G):
                    fh.write("%d %d %d\n" % (i, i, i + 1))
                    for r in range(4):
                        fh.write("%.8f %.8f %.8f %.8f\n" % tuple(T[r]))
            P = EO.log_poses(log)
            self.assertEqual(P.shape, (12, 4, 4))
            EO.write_tum(Path(d) / "CameraTrajectory.txt", ts, P)
            t2, P2 = EP.read_tum(Path(d) / "CameraTrajectory.txt")
        self.assertTrue(np.allclose(P2, G, atol=1e-7))
        self.assertTrue(np.allclose(t2, [float(t) for t in ts], atol=1e-6))
        self.assertEqual(EO.o3d_intrinsic({"fx": 1.0, "fy": 2.0, "cx": 3.0, "cy": 4.0, "w": 5, "h": 6})["intrinsic_matrix"],
                         [1.0, 0.0, 0.0, 0.0, 2.0, 0.0, 3.0, 4.0, 1.0])   # column-major


class TestSplitPrior(unittest.TestCase):
    """robust3dgs.v4p.splitprior (B3s, FROZEN_RULES_v4_pose.md section 16), synthetic data."""

    @staticmethod
    def rot_jitter(deg=5.0, seed=2):
        G = trajectory(40)
        rng = np.random.default_rng(seed)
        X = G.copy()
        for i in range(len(X)):
            X[i, :3, :3] = X[i, :3, :3] @ F.so3_exp(np.radians(deg) * rng.standard_normal(3) / math.sqrt(3))
        return G, X

    def test_prior_residual_is_zero_at_the_input(self):
        from robust3dgs.v4p import splitprior as SP
        X = trajectory(20)
        _, ep = SP.SplitProblem(X, edges_from(X), 0.01, 0.01).residuals(X)
        self.assertLess(float(np.abs(ep).max()), 1e-9)

    def test_clean_component_kept_jittered_component_corrected(self):
        from robust3dgs.v4p import splitprior as SP
        G, X = self.rot_jitter()
        jt = {"ratio_trans": 2.0, "ratio_rot": 40.0, "median_gap1_X": [0.004, 2.175 * 5.0 / math.sqrt(3)]}
        Y, rec = SP.b1s(X, edges_from(G), jt)
        self.assertFalse(rec["jit_c"])
        self.assertTrue(rec["jit_r"])
        self.assertLessEqual(rec["n_grid_solves"], len(SP.GRID))
        self.assertLess(float(np.abs(Y[:, :3, 3] - X[:, :3, 3]).max()), 2e-3)     # centre prior 1 mm per axis
        self.assertLess(F.metrics(Y, G)[1], 0.5 * F.metrics(X, G)[1])

    def test_sure_divergence_is_within_bounds(self):
        from robust3dgs.v4p import splitprior as SP
        G, X = self.rot_jitter()
        Y, _, P = SP.solve_split(X, edges_from(G), 0.05, math.radians(5.0))
        s = SP.sure(P, Y, X, 0.001, math.radians(3.0))
        self.assertTrue(0.0 < s["tr_r"] < 3 * len(X))
        self.assertTrue(0.0 < s["tr_c"] <= 3 * len(X))


class TestDriftT(unittest.TestCase):
    """robust3dgs.v4p.drift_t (E1t / C1g, FROZEN_RULES_v4_pose.md 18.5), synthetic data."""

    def test_zero_drift_is_identity(self):
        from robust3dgs.v4p import drift_t as DT
        X = trajectory()
        self.assertTrue(np.allclose(DT.apply_wv(X, np.zeros(3), np.zeros(3), BE.path_s(X)), X, atol=1e-14))

    def test_translation_drift_is_found_and_removed(self):
        from robust3dgs.v4p import drift_t as DT
        G = trajectory(60)
        X = DT.apply_wv(G, np.zeros(3), np.array([0.05, -0.03, 0.02]), BE.path_s(G))
        Y, rec = DT.c1g(X, edges_from(G, gaps=(1, 3, 10, 20, 30, 45)))
        self.assertEqual(rec["branch"], "joint (w, v)")
        self.assertLess(F.metrics(Y, G)[0], 0.2 * F.metrics(X, G)[0])

    def test_consistent_input_is_kept(self):
        from robust3dgs.v4p import drift_t as DT
        X = trajectory(60)
        Y, rec = DT.c1g(X, edges_from(X, gaps=(1, 3, 10, 20, 30, 45)))
        self.assertEqual(rec["branch"], "input")
        self.assertTrue(np.array_equal(Y, X))


class TestHeldoutDecide(unittest.TestCase):
    """robust3dgs.v4p.heldout_decide (e1h, FROZEN_RULES_v4_pose.md 23.24 / 23.25), synthetic data with measurement noise."""

    @staticmethod
    def noisy(E, deg=0.2, m=0.003, seed=5):
        rng = np.random.default_rng(seed)
        out = []
        for i, j, Z in E:
            N = np.eye(4)
            N[:3, :3] = F.so3_exp(np.radians(deg) * rng.standard_normal(3) / math.sqrt(3))
            N[:3, 3] = m * rng.standard_normal(3) / math.sqrt(3)
            out.append((i, j, N @ Z))
        return out

    def measured(self, G):
        return self.noisy(edges_from(G)), self.noisy(edges_from(G, gaps=(15, 25, 40)), seed=6)

    def test_file_is_the_tested_one(self):
        import hashlib
        from robust3dgs.v4p import heldout_decide as HD
        self.assertEqual(hashlib.sha256(Path(HD.__file__).read_bytes()).hexdigest()[:16], "21d6c4fd7ff69883")
        self.assertEqual((HD.JITTER_GAIN, HD.DRIFT_GAIN, HD.MIN_LOOPS, HD.MAX_LOOPS, HD.BLOCKS), (0.25, 0.15, 10, 1500, 10))

    def test_exact_input_is_returned_bitwise(self):
        from robust3dgs.v4p import heldout_decide as HD
        G = trajectory(60)
        gap, loops = self.measured(G)
        d, Y, g = HD.decide(G, gap, loops)
        self.assertEqual(d, "returns the input")
        self.assertTrue(np.array_equal(Y, G))
        self.assertEqual(g["loops"], len(loops))

    def test_rotation_jitter_is_corrected_and_named(self):
        from robust3dgs.v4p import heldout_decide as HD
        G = trajectory(60)
        rng = np.random.default_rng(2)
        X = G.copy()
        for i in range(len(X)):
            X[i, :3, :3] = X[i, :3, :3] @ F.so3_exp(np.radians(5.0) * rng.standard_normal(3) / math.sqrt(3))
        d, Y, g = HD.decide(X, *self.measured(G))
        self.assertEqual((d, g["part"]), ("corrects jitter", "r"))
        self.assertLess(F.metrics(Y, G)[1], 0.5 * F.metrics(X, G)[1])

    def test_translation_drift_is_corrected(self):
        from robust3dgs.v4p import drift_t as DT
        from robust3dgs.v4p import heldout_decide as HD
        G = trajectory(60)
        X = DT.apply_wv(G, np.zeros(3), np.array([0.15, -0.10, 0.05]), BE.path_s(G))
        d, Y, _ = HD.decide(X, *self.measured(G))
        self.assertEqual(d, "corrects drift")
        self.assertLess(F.metrics(Y, G)[0], 0.3 * F.metrics(X, G)[0])

    def test_nothing_is_changed_without_a_check(self):
        from robust3dgs.v4p import heldout_decide as HD
        G = trajectory(60)
        X = G.copy()
        X[::2, :3, 3] += 0.05
        gap, loops = self.measured(G)
        for g_, l_ in ((gap, loops[:9]), ([e for e in gap if e[1] - e[0] > 1], loops)):
            d, Y, _ = HD.decide(X, g_, l_)
            self.assertEqual(d, "returns the input")
            self.assertTrue(np.array_equal(Y, X))

    def test_trained_exactly_as_e1s(self):
        from robust3dgs.v3 import train_v3 as TV
        ms = TV.load_methods()
        cmds = [TV.ns_command(Path("/r"), "rid", Path("/p"), 0.25, 4, ms[n], TV.MAX_ITERS, 100) for n in ("e1s", "e1h", "e1hqs", "b6")]
        self.assertEqual(cmds[0], cmds[1])
        self.assertEqual(cmds[0], cmds[2])
        self.assertEqual(cmds[0], cmds[3])
        for n in ("e1h", "e1hqs", "b6"):
            self.assertEqual({k: v for k, v in ms[n].items() if k not in ("solve", "name")},
                             {k: v for k, v in ms["e1s"].items() if k not in ("solve", "name")})
            self.assertEqual(ms[n]["solve"], n)


class TestB6(unittest.TestCase):
    """robust3dgs.v4p.real_errors_v6 (b6, FROZEN_RULES_v4_pose.md 23.40 / 23.42), synthetic data with measurement noise."""
    LAW = [{"still": 0.3, "view": [0.0, 0.0]}, {"still": 0.2, "view": [0.0, 0.0]}]      # cm, deg

    def run_b6(self, G, X):
        from robust3dgs.v4p import real_errors_v6 as R6
        gap, loops = TestHeldoutDecide().measured(G)
        points = {(i, j): np.array([0.0, 0.0, 200.0]) for i, j, _ in gap + loops}
        return R6.decide(X, gap, loops, [1.0] * len(loops), points, self.LAW)

    def test_exact_input_is_returned_bitwise(self):
        G = trajectory(60)
        dec, _, Y, g = self.run_b6(G, G)
        self.assertTrue(g["scope"])
        self.assertEqual((dec, g["used"]), ("returns the input", False))
        self.assertTrue(np.array_equal(Y, G))

    def test_drift_is_corrected_without_its_form(self):
        from robust3dgs.v4p import drift_t as DT
        G = trajectory(60)
        X = DT.apply_wv(G, np.zeros(3), np.array([0.15, -0.10, 0.05]), BE.path_s(G))
        _, _, Y, g = self.run_b6(G, X)
        self.assertTrue(g["used"])
        self.assertLess(F.metrics(Y, G)[0], 0.4 * F.metrics(X, G)[0])

    def test_jitter_is_that_of_e1h(self):
        from robust3dgs.v4p import heldout_decide as HD
        G = trajectory(60)
        rng = np.random.default_rng(2)
        X = G.copy()
        for i in range(len(X)):
            X[i, :3, :3] = X[i, :3, :3] @ F.so3_exp(np.radians(5.0) * rng.standard_normal(3) / math.sqrt(3))
        dec, Y, _, g = self.run_b6(G, X)
        d, Yh, h = HD.decide(X, *TestHeldoutDecide().measured(G))
        self.assertEqual((dec, g["heldout"]["part"]), (d, h["part"]))
        self.assertTrue(np.array_equal(Y, Yh))

    def test_laws_are_those_of_the_two_recordings(self):
        from robust3dgs.v3 import proto as PR
        from robust3dgs.v4p import real_errors_v6 as R6
        self.assertEqual(sorted(PR.read_json(Path(R6.__file__).parent / "image_error_laws.json")), ["desk", "office"])


class TestDepthUnit(unittest.TestCase):
    """23.21: every method that reads the sensor depth must tell the dataparser that a TUM depth PNG has 5000 units per
    metre (Nerfstudio's default is 1000); the commands of all other methods stay without the option."""

    def test_depth_methods_pass_the_tum_unit(self):
        from robust3dgs.v3 import train_v3 as TV
        seen = {True: [], False: []}
        for name, m in TV.load_methods().items():
            cmd = TV.ns_command(Path("/r"), "rid", Path("/p"), 0.25, 4, m, TV.MAX_ITERS, 100)
            reads = cmd[cmd.index("--pipeline.datamanager.load-depth") + 1] == "True"
            seen[reads].append(name)
            if reads:
                i = cmd.index("--depth-unit-scale-factor")
                self.assertGreater(i, cmd.index("nerfstudio-data"))
                self.assertAlmostEqual(float(cmd[i + 1]), 1.0 / 5000.0, places=12)
            else:
                self.assertNotIn("--depth-unit-scale-factor", cmd)
        self.assertLessEqual({"nf_depth", "frozen_depth", "nf_depth_e", "nfL_depth_e", "nfS_depth_e", "nfD_depth_e"}, set(seen[True]))
        self.assertLessEqual({"frozen", "e1s", "e1h", "e1hqs", "b6", "nf", "nf_e", "robust", "ext"}, set(seen[False]))


if __name__ == "__main__":
    unittest.main()
