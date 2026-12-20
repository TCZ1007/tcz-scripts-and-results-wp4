"""WP4 v3 experiment-1 scorer, CPU part (``--pose-only``): A-file verification, E5 order, E1 export check, query
construction (U = G bitwise), S1 trajectory metrics, E4c invariance, E4 (d) GT-swap invariance (A files and ckpt hash
unchanged, only scores change), refusal to write into a historical run folder."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_estimate as EST
from robust3dgs.v3 import exp1_math as M
from robust3dgs.v3 import exp1_score as SC
from robust3dgs.wp2 import protocol as P

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3_common as C  # noqa: E402

RID = "fr1_pose_rot_7p34deg_k1_H"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class TestScorePoseOnly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v3score_"))
        cls.est = cls.tmp / "fr1" / RID
        assert EST.main(["--run-dir", str(C.run_dir(RID)), "--out-dir", str(cls.est), "--method", "H"] + C.est_hashes(RID)) == 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def score(self, out_root, extra=()):
        return SC.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(C.run_dir(RID)), "--out-root", str(out_root),
                        "--method", "H", "--pose-only"] + list(extra))

    def test_pose_only_passes(self):
        self.assertEqual(self.score(self.est), 0)
        rec = json.loads((self.est / "eval_v3" / "val_pose_record.json").read_text())
        self.assertTrue(rec["checks_pass"], [k for k, v in rec["checks"].items() if not v["pass"]])
        self.assertTrue(rec["checks"]["U_query_equals_G_bitwise"]["pass"])
        self.assertLessEqual(rec["checks"]["export_vs_P_used"]["max_abs"], 1e-5)
        self.assertEqual(len(rec["views"]), 36)
        # U trajectory = the model's own training cameras vs GT (unaligned): same as computing it directly
        Pm, X, _, G = C.load_real(RID)
        self.assertAlmostEqual(rec["trajectory"]["U"]["centre_rmse_cm"], M.unaligned_metrics(Pm, G)["centre_rmse_cm"], places=12)

    def test_queries_and_hashes(self):
        a = type("A", (), {"run_dir": C.run_dir(RID), "wp2_root": C.WP2_ROOT, "out_root": self.est, "method": "H",
                           "split": "val", "split_json": None})()
        st = SC.prepare(a, 1e18)
        A = st["A"]
        split = json.loads((C.WP2_ROOT / "data" / "fr1_desk" / "split.json").read_text())
        G = np.array([f["c2w_cv"] for f in split["frames"] if f["split"] == "val"], dtype=np.float64)
        T34, s = P.load_norm(C.WP2_ROOT, "fr1")
        for b in M.BRANCHES:
            expect = P.metric_to_scene64(np.einsum("ij,njk->nik", np.linalg.inv(A[b]), G), T34, s)
            self.assertLessEqual(np.abs(st["S_q"][b] - expect).max(), 1e-12)
        self.assertEqual(st["S_q"]["U"].tobytes(), P.metric_to_scene64(G, T34, s).tobytes())
        self.assertEqual(st["rec"]["query_hash"]["G_metric_sha256"], SC.arr_sha(G))

    def test_queries_independent_conversion(self):
        """independent oracle (SOURCE_FACTS §2: scene = T . c2w_cv . diag(1,-1,-1,1), centre x s; A^-1 = [R^T, -R^T t]),
        written without protocol.py; and the U camera equals the dataparser's source (transforms.json, translation x s)."""
        a = type("A", (), {"run_dir": C.run_dir(RID), "wp2_root": C.WP2_ROOT, "out_root": self.est, "method": "H",
                           "split": "val", "split_json": None})()
        st = SC.prepare(a, 1e18)
        norm = json.loads((C.WP2_ROOT / "data" / "fr1_desk" / "norm.json").read_text())
        T = np.array(norm["T"], dtype=np.float32).astype(np.float64)
        s = float(norm["scale"])
        split = json.loads((C.WP2_ROOT / "data" / "fr1_desk" / "split.json").read_text())
        val = [f for f in split["frames"] if f["split"] == "val"]
        flip = np.diag([1.0, -1.0, -1.0, 1.0])
        for b in M.BRANCHES:
            A = np.array(json.loads((self.est / ("A_%s.json" % b)).read_text())["A"], dtype=np.float64)
            Ai = np.eye(4)
            Ai[:3, :3] = A[:3, :3].T
            Ai[:3, 3] = -A[:3, :3].T @ A[:3, 3]
            for i, f in enumerate(val):
                q = Ai @ np.array(f["c2w_cv"], dtype=np.float64)
                sc = T @ (q @ flip)
                sc[:, 3] *= s
                self.assertLessEqual(np.abs(st["S_q"][b][i] - sc).max(), 1e-12, (b, i))
        meta = json.loads((C.run_dir(RID) / "run_meta.json").read_text())
        tj = json.loads((C.WP2_ROOT / meta["cond_dir"] / "transforms.json").read_text())
        tm = {f["file_path"].split("frames/")[-1]: np.array(f["transform_matrix"], dtype=np.float64)[:3] for f in tj["frames"]}
        dev = 0.0
        for i, f in enumerate(val):
            c = tm[f["rgb"]].copy()
            c[:, 3] *= s
            dev = max(dev, float(np.abs(st["S_q"]["U"][i] - c).max()))
        print("U query vs transforms.json camera (x s): max abs %.3g" % dev)
        self.assertLessEqual(dev, SC.U_CAMERA_TOL)

    def fake_run(self, tag, p00_mutate=None):
        """a stand-in run folder (symlinks to the real model's files; eval_v2 with a modified or missing P00 file)."""
        src = C.run_dir(RID)
        fake = self.tmp / ("fake_" + tag) / RID
        fake.mkdir(parents=True)
        for n in ("run_meta.json", "slim.ckpt", "v2rec", "ns"):
            (fake / n).symlink_to(src / n)
        (fake / "eval_v2").mkdir()
        (fake / "eval_v2" / "val_exp1_cameras.npz").symlink_to(src / "eval_v2" / "val_exp1_cameras.npz")
        if p00_mutate is not None:
            doc = json.loads((src / "eval_v2" / "val_metrics.json").read_text())
            p00_mutate(doc)
            (fake / "eval_v2" / "val_metrics.json").write_text(json.dumps(doc))
        out = self.tmp / ("fakeout_" + tag) / RID
        shutil.copytree(self.est, out, ignore=shutil.ignore_patterns("eval_v3"))
        return fake, out

    def test_P00_missing_or_incomplete_fails(self):
        def drop_one(doc):
            del doc["cells"]["P00"][doc["views"][3]]

        def nan_one(doc):
            doc["cells"]["P00"][doc["views"][5]]["psnr"] = float("nan")

        for tag, mut in (("missing", None), ("drop", drop_one), ("nan", nan_one)):
            fake, out = self.fake_run(tag, mut)
            rc = SC.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(fake), "--out-root", str(out), "--method", "H",
                          "--pose-only"])
            self.assertEqual(rc, 5, tag)
            rec = json.loads((out / "eval_v3" / "val_pose_record.json").read_text())
            self.assertFalse(rec["checks"]["P00_present"]["pass"], tag)
        fake, out = self.fake_run("ok", lambda doc: None)                # the same stand-in with the true file passes
        self.assertEqual(SC.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(fake), "--out-root", str(out),
                                  "--method", "H", "--pose-only"]), 0)

    def test_split_override_cannot_relabel(self):
        split = json.loads((C.WP2_ROOT / "data" / "fr1_desk" / "split.json").read_text())
        t = [f for f in split["frames"] if f["split"] == "test"][0]
        t["split"] = "val"                                           # a test frame relabelled as val
        sj = self.tmp / "split_relabel.json"
        sj.write_text(json.dumps(split))
        out = self.tmp / "relabel" / RID
        shutil.copytree(self.est, out, ignore=shutil.ignore_patterns("eval_v3"))
        self.assertEqual(self.score(out, ["--split-json", str(sj)]), 5)
        self.assertFalse((out / "eval_v3" / "val_pose_record.json").exists())
        split = json.loads((C.WP2_ROOT / "data" / "fr1_desk" / "split.json").read_text())
        split["frames"].append(dict(split["frames"][0], rgb="rgb/0.png"))   # an extra frame
        sj.write_text(json.dumps(split))
        self.assertEqual(self.score(out, ["--split-json", str(sj)]), 5)

    def test_out_root_confined(self):
        with self.assertRaises(SystemExit):                          # outside the allowed roots
            SC.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(C.run_dir(RID)),
                     "--out-root", str(Path("/tmp/wp4v3_not_allowed") / RID), "--method", "H", "--pose-only"])
        with self.assertRaises(SystemExit):                          # folder not named like the run
            SC.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(C.run_dir(RID)),
                     "--out-root", str(self.tmp / "fr1" / "other_run"), "--method", "H", "--pose-only"])

    def test_E4d_gt_swap(self):
        """the scorer with a swapped GT file leaves the A files and the ckpt hash unchanged; only scores change"""
        before = {f.name: sha(f) for f in self.est.glob("A_*")}
        split = json.loads((C.WP2_ROOT / "data" / "fr1_desk" / "split.json").read_text())
        for f in split["frames"]:
            if f["split"] == "val":
                f["c2w_cv"][0][3] += 0.05                           # G changed: every val centre moved by 5 cm in x
        sj = self.tmp / "split_swapped.json"
        sj.write_text(json.dumps(split))
        out2 = self.tmp / "swap" / RID
        shutil.copytree(self.est, out2, ignore=shutil.ignore_patterns("eval_v3"))
        self.assertEqual(self.score(self.est), 0)
        self.assertEqual(self.score(out2, ["--split-json", str(sj)]), 0)
        r1 = json.loads((self.est / "eval_v3" / "val_pose_record.json").read_text())
        r2 = json.loads((out2 / "eval_v3" / "val_pose_record.json").read_text())
        self.assertEqual(before, {f.name: sha(f) for f in self.est.glob("A_*")})
        self.assertEqual(before, {f.name: sha(f) for f in out2.glob("A_*")})
        self.assertEqual(r1["checks"]["ckpt_sha256_equal_estimator"]["slim_ckpt_sha256"],
                         r2["checks"]["ckpt_sha256_equal_estimator"]["slim_ckpt_sha256"])
        self.assertEqual(r1["A"], r2["A"])
        self.assertNotEqual(r1["query_hash"]["G_metric_sha256"], r2["query_hash"]["G_metric_sha256"])
        self.assertTrue(r2["split_json"]["override"])

    def test_order_violation(self):
        out = self.tmp / "late" / RID
        shutil.copytree(self.est, out, ignore=shutil.ignore_patterns("eval_v3"))
        t = json.loads((out / "timing.json").read_text())
        t["end_unix"] = 4e9                                          # estimator "ends" after the scorer starts
        (out / "timing.json").write_text(json.dumps(t))
        self.assertEqual(self.score(out), 6)

    def test_tampered_A(self):
        out = self.tmp / "tamper" / RID
        shutil.copytree(self.est, out, ignore=shutil.ignore_patterns("eval_v3"))
        a = np.load(out / "A_R.npy")
        a[0, 3] += 1e-9
        np.save(out / "A_R.npy", a)
        self.assertEqual(self.score(out), 5)
        rec = json.loads((out / "eval_v3" / "val_pose_record.json").read_text())
        self.assertFalse(rec["checks"]["A_files_verified"]["pass"])

    def test_refuse_run_dir_and_test_split(self):
        with self.assertRaises(SystemExit):
            SC.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(C.run_dir(RID)),
                     "--out-root", str(C.run_dir(RID) / "x"), "--method", "H", "--pose-only"])
        with self.assertRaises(SystemExit):
            SC.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(C.run_dir(RID)), "--out-root", str(self.est),
                     "--method", "H", "--pose-only", "--split", "test"])

    def test_fixed_model_branches(self):
        rid = "fr1_clean_k1_fixed"
        out = self.tmp / "fr1" / rid
        self.assertEqual(EST.main(["--run-dir", str(C.run_dir(rid)), "--out-dir", str(out), "--method", "fixed"] + C.est_hashes(rid)), 0)
        self.assertEqual(SC.main(["--wp2-root", str(C.WP2_ROOT), "--run-dir", str(C.run_dir(rid)), "--out-root", str(out),
                                  "--method", "fixed", "--pose-only"]), 0)
        rec = json.loads((out / "eval_v3" / "val_pose_record.json").read_text())
        self.assertEqual(rec["branches"], ["U"])
        self.assertTrue(rec["checks"]["E6"]["pass"])
        self.assertTrue(rec["P00_stored"]["aligned_is_identity"])


class TestQueryCamera(unittest.TestCase):
    """render()'s camera selection (CPU): U keeps the dataparser camera bitwise, T / R / S get their query."""

    def test_selection(self):
        import types

        import torch

        rng = np.random.default_rng(C.SEED)
        orig = rng.standard_normal((1, 3, 4)).astype(np.float32)
        q = orig[0].astype(np.float64) + 1e-7                        # recomputed U query, float64
        cam = types.SimpleNamespace(camera_to_worlds=torch.from_numpy(orig.copy()))
        d = SC.set_query_camera(cam, "U", q)
        self.assertEqual(cam.camera_to_worlds.numpy().tobytes(), orig.tobytes())
        self.assertAlmostEqual(d, float(np.abs(orig[0].astype(np.float64) - q).max()), places=15)
        qr = rng.standard_normal((3, 4))
        for b in ("T", "R", "S"):
            cam = types.SimpleNamespace(camera_to_worlds=torch.from_numpy(orig.copy()))
            d = SC.set_query_camera(cam, b, qr)
            self.assertEqual(cam.camera_to_worlds.numpy()[0].tobytes(), qr.astype(np.float32).tobytes())
            self.assertLessEqual(d, 1e-6)


class TestSupportMasks(unittest.TestCase):
    """S2 own support and common support on adversarial pixels (known answers)."""

    def test_own_support(self):
        nan, inf = float("nan"), float("inf")
        gtd = np.array([1.0, 0.0, -1.0, nan, inf, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 2.0])
        dep = np.array([1.0, 1.0, 1.0, 1.0, 1.0, nan, inf, 1.0, 1.0, 1.0, 1.0, 2.5])
        acc = np.array([1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.5, np.nextafter(0.5, 0.0), nan, inf, 0.9])
        expect = [True, False, False, False, False, False, False, True, False, False, False, True]
        self.assertEqual(SC.own_support(dep, gtd, acc).tolist(), expect)
        self.assertEqual(P.depth_metrics(dep, gtd, acc)["n_sup"], int(np.sum(expect)))   # same mask as v2's metrics

    def test_common_support(self):
        sb = np.array([True, True, False, True, False])
        sU = np.array([True, False, True, True, False])
        eb = np.array([0.1, 9.0, 9.0, 0.3, 9.0], np.float32)
        eU = np.array([0.2, 9.0, 9.0, 0.6, 9.0], np.float32)
        n, mb, mU = SC.common_support_mae(sb, eb, sU, eU)
        self.assertEqual(n, 2)
        self.assertAlmostEqual(mb, 0.2, places=6)
        self.assertAlmostEqual(mU, 0.4, places=6)
        n, mb, mU = SC.common_support_mae(sb & ~sU, eb, sU, eU)
        self.assertEqual(n, 0)
        self.assertTrue(np.isnan(mb) and np.isnan(mU))


class TestSummaryHelpers(unittest.TestCase):
    def test_common_support_and_deltas(self):
        names = ["a", "b"]
        tables = {"U": {"a": {"psnr": 20.0, "ssim": 0.5, "lpips": 0.3, "mae": 0.1, "cov": 0.9},
                        "b": {"psnr": 22.0, "ssim": 0.6, "lpips": 0.2, "mae": 0.2, "cov": 0.8}},
                  "R": {"a": {"psnr": 21.0, "ssim": 0.55, "lpips": 0.3, "mae": 0.1, "cov": 0.9, "cs_n": 10, "cs_mae": 0.05, "cs_mae_U": 0.07},
                        "b": {"psnr": 22.4, "ssim": 0.6, "lpips": 0.2, "mae": 0.2, "cov": 0.8, "cs_n": 0, "cs_mae": float("nan"), "cs_mae_U": float("nan")}}}
        st = {"branches": ("U", "R"), "names": names, "p00": {"a": 20.5, "b": 22.0},
              "rec": {"run_id": "x", "R_fallback_T": False, "checks": {}, "trajectory": {"U": {}, "R": {}},
                      "P00_stored": {"aligned_is_identity": False}}}
        a = type("A", (), {"method": "H", "split": "val"})()
        s = SC.summarise(a, st, {"tables": tables})
        self.assertAlmostEqual(s["R"]["dpsnr_vs_U"], 0.7)
        self.assertAlmostEqual(s["R"]["minus_P00_db"], 0.45)
        self.assertEqual(s["R"]["common_support"]["n_views"], 1)
        self.assertEqual(s["R"]["common_support"]["n_views_empty"], 1)
        self.assertAlmostEqual(s["R"]["common_support"]["dmae_b_minus_U_m"], -0.02)
        self.assertTrue(s["checks_pass"])

    def test_E7_identity_check(self):
        names = ["a"]
        tables = {"U": {"a": {"psnr": 20.03, "ssim": 0.5, "lpips": 0.3, "mae": 0.1, "cov": 0.9}}}
        st = {"branches": ("U",), "names": names, "p00": {"a": 20.0},
              "rec": {"run_id": "x", "R_fallback_T": False, "checks": {}, "trajectory": {"U": {}},
                      "P00_stored": {"aligned_is_identity": True}, "E7_applicable": True}}
        a = type("A", (), {"method": "fixed", "split": "val"})()
        s = SC.summarise(a, st, {"tables": tables})
        self.assertFalse(s["checks_pass"])
        self.assertIn("E7_U_equals_P00_identity", s["checks_failed"])


if __name__ == "__main__":
    unittest.main()
