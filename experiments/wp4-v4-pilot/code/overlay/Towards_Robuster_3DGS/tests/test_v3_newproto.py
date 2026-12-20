"""s04 tests: methods file (N6), run naming / command (D10, N11, N12), packages (N2, N13, K4 helpers), sandbox profiles
(N1), scorer helpers (N3, N15, R9), exports (N11).  CPU only; no GT, no real data."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import sandbox_v3 as SV
from robust3dgs.v3 import score_v3 as SC
from robust3dgs.v3 import train_v3 as TV

REPO = Path(__file__).resolve().parents[1]


class TestMethods(unittest.TestCase):
    def setUp(self):
        import yaml

        self.m = TV.load_methods()
        self.wp2 = yaml.safe_load(open(REPO / "configs" / "wp2" / "methods.yaml"))["methods"]
        self.v2 = yaml.safe_load(open(REPO / "configs" / "wp4v2" / "methods.yaml"))["methods"]

    def test_set(self):
        # round-4 pilot: round 3's eight methods unchanged plus the pilot's six (FROZEN_RULES_v4_pose.md section 9)
        self.assertEqual(sorted(self.m), sorted(["frozen", "nf", "robust", "robust_origpc", "robust_nf", "cf", "cl", "robust_ks",
                                                 "plain", "robust_plain", "b3", "b3_plain", "e1", "e1_plain"]))

    def test_pilot_methods(self):
        for k in ("plain", "robust_plain", "b3_plain", "e1_plain"):
            self.assertEqual(self.m[k]["flags"], {})
            self.assertEqual(self.m[k]["resolved"]["exposure"], "none")
            self.assertEqual(self.m[k]["resolved"]["pose_opt"], "off")
        for k in ("b3", "e1"):
            self.assertEqual(self.m[k]["flags"], self.m["frozen"]["flags"])
        for k, solve in (("robust_plain", "robust"), ("b3", "b3"), ("b3_plain", "b3"), ("e1", "e1"), ("e1_plain", "e1")):
            self.assertEqual(self.m[k]["solve"], solve)
            self.assertEqual(self.m[k]["input"], ["Y"])
            self.assertEqual(self.m[k]["cloud"], "Y")
        self.assertEqual(self.m["plain"]["input"], ["N"])
        self.assertEqual(self.m["plain"]["cloud"], "X")

    def test_flags_equal_sources(self):
        self.assertEqual(self.m["frozen"]["flags"], self.wp2["exp_linear"]["flags"])
        self.assertEqual(self.m["nf"]["flags"], self.v2["H"]["flags"])
        for k in ("robust", "robust_origpc", "robust_ks"):
            self.assertEqual(self.m[k]["flags"], self.m["frozen"]["flags"])
        for k in ("robust_nf", "cf", "cl"):
            self.assertEqual(self.m[k]["flags"], self.m["nf"]["flags"])
        self.assertEqual([k for k in self.m if self.m[k]["lock_first_frame"]], ["cl"])

    def test_inputs(self):
        self.assertEqual(self.m["robust"]["cloud"], "Y")
        self.assertEqual(self.m["robust_origpc"]["cloud"], "X")
        self.assertEqual(self.m["robust_ks"]["solve"], "robust_ks")
        self.assertEqual(self.m["frozen"]["input"], ["N"])

    def test_command(self):
        rd = Path("/x/run")
        for name in self.m:
            cmd = TV.ns_command(rd, "r", Path("/p/train"), 0.5, 3, self.m[name], 30000, 100)
            for flag in ("--steps-per-eval-batch", "--steps-per-eval-image", "--steps-per-eval-all-images"):
                self.assertEqual(cmd[cmd.index(flag) + 1], "1000000000")
            self.assertEqual(cmd[cmd.index("--machine.seed") + 1], "3")
            self.assertEqual(cmd[cmd.index("--pipeline.datamanager.train-cameras-sampling-seed") + 1], "3")
            self.assertEqual(cmd[cmd.index("--scale-factor") + 1], "0.5")
            self.assertEqual("--lock-first-frame" in cmd, name == "cl")
            self.assertNotIn("--max-num-iterations", cmd)
            self.assertEqual(cmd[cmd.index("--data") + 1], "/p/train")
            self.assertEqual("--pipeline.model.camera-optimizer.split-groups" in cmd, self.m[name]["resolved"]["pose_split"])

    def test_run_id(self):
        self.assertEqual(TV.run_id("fr1_clean", 3, "frozen"), "fr1_clean_k3_frozen")
        self.assertEqual(TV.run_id("fr1_pose_rot_7p34deg_k4", 4, "nf"), "fr1_pose_rot_7p34deg_k4_nf")
        with self.assertRaises(ValueError):
            TV.run_id("fr1_pose_rot_7p34deg_k4", 3, "nf")

    def test_method_pkg(self):
        self.assertEqual(TV.check_method_pkg(self.m["frozen"], {"kind": "N"}), [])
        self.assertTrue(TV.check_method_pkg(self.m["frozen"], {"kind": "Y"}))
        self.assertEqual(TV.check_method_pkg(self.m["cl"], {"kind": "C"}), [])

    def test_n13_lineage(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            n = {"kind": "N", "cell": "fr1_pose_rot_7p34deg_k3"}
            (root / "fr1" / n["cell"] / "train").mkdir(parents=True)
            PR.write_json(root / "fr1" / n["cell"] / "train" / "PKG_MANIFEST.json", n)
            y_n = {"kind": "Y", "n_cell": n["cell"], "solve_package_kind": "N"}
            ks, cl = self.m["robust_ks"], self.m["cl"]
            self.assertEqual(TV.n13_lineage(root, "fr1", y_n, ks, "robust_ks", 3), [])      # no C package (yet)
            self.assertEqual(TV.n13_lineage(root, "fr1", n, cl, "cl", 3), [])
            (root / "fr1" / "fr1_pose_rot_7p34deg_k3_C").mkdir()
            self.assertTrue(TV.n13_lineage(root, "fr1", y_n, ks, "robust_ks", 3))           # C exists: refused
            self.assertTrue(TV.n13_lineage(root, "fr1", n, cl, "cl", 3))
            self.assertEqual(TV.n13_lineage(root, "fr1", dict(y_n, solve_package_kind="C"), ks, "robust_ks", 3), [])
            self.assertTrue(TV.n13_lineage(root, "fr1", {"kind": "Y", "n_cell": n["cell"]}, ks, "robust_ks", 3))
            self.assertEqual(TV.n13_lineage(root, "fr1", n, self.m["nf"], "nf", 3), [])


class TestExports(unittest.TestCase):
    def test_points(self):
        self.assertEqual(PR.export_points_v3(30000), [0, 300, 1500, 3000, 9000, 30000])
        self.assertEqual(PR.export_points_v3(300), [0, 3, 15, 30, 90, 300])

    def test_patch(self):
        from robust3dgs.v2 import record as R

        orig = R.export_points
        try:
            R.export_points = PR.export_points_v3
            self.assertEqual(R.export_points(30000), [0, 300, 1500, 3000, 9000, 30000])
        finally:
            R.export_points = orig


class TestPackage(unittest.TestCase):
    def test_c_input(self):
        X = np.tile(np.eye(4), (5, 1, 1))
        X[:, 0, 3] = np.arange(5) * 0.1
        G = X.copy()
        G[0, 1, 3] = 0.5
        XC = PK.c_input(X, G)
        chk = PK.c_checks(X, XC, G)
        self.assertTrue(all(chk.values()))
        self.assertFalse(PK.c_checks(X, PK.c_input(X, X), X)["row0_changed"])

    def test_cond_base(self):
        self.assertEqual(PK.cond_base("fr1_pose_rot_2deg__pose_trans_3cm_k3"), ("fr1_pose_rot_2deg__pose_trans_3cm", 3))
        self.assertEqual(PK.cond_base("fr1_clean"), ("fr1_clean", -1))

    def test_norm_roundtrip(self):
        T = np.arange(12, dtype=np.float32).reshape(3, 4) / 7.0
        doc = PK.norm_doc(T, 0.123456789, np.eye(4)[None], {"x": 1})
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "norm_cell.json"
            PR.write_json(p, doc)
            T2, s2 = PK.load_norm_cell(p)
            self.assertEqual(T2.tobytes(), T.tobytes())
            self.assertEqual(s2, 0.123456789)
            doc["scale_repr"] = "0.5"
            PR.write_json(p, doc)
            with self.assertRaises(RuntimeError):
                PK.load_norm_cell(p)

    def test_safe_name(self):
        self.assertEqual(PK.safe_name("fr1_clean_k3_robust"), "fr1_clean_k3_robust")
        for bad in ("../x", "/abs", "a/b", "..", ".hidden", ""):
            with self.assertRaises(ValueError):
                PK.safe_name(bad)

    @staticmethod
    def _fixture(td: Path, X=None):
        """synthetic scene (1 train, 1 val frame), pool and N package built with the packager's own helpers."""
        rgb, dep = b"rgb-bytes", b"depth-bytes"
        split = {"frames": [{"split": "train", "rgb": "rgb/1.0.png", "depth": "depth/1.1.png", "c2w_cv": np.eye(4).tolist(),
                             "rgb_sha256": PR.sha256_bytes(rgb), "depth_sha256": PR.sha256_bytes(dep)},
                            {"split": "val", "rgb": "rgb/2.5.png", "depth": "depth/2.6.png", "c2w_cv": np.eye(4).tolist()}]}
        split["frames"][1]["c2w_cv"][0][3] = 3.0
        (td / "scene").mkdir()
        PR.write_json(td / "scene" / "split.json", split)
        pool = td / PR.POOL_DIR
        (pool / "rgb").mkdir(parents=True)
        (pool / "depth").mkdir()
        (pool / "rgb" / "1.0.png").write_bytes(rgb)
        (pool / "depth" / "1.1.png").write_bytes(dep)
        PR.write_json(pool / "POOL_MANIFEST.json", {"frames": [{"rgb": "rgb/1.0.png", "depth": "depth/1.1.png"}]})
        tr = td / "pkg" / "train"
        tr.mkdir(parents=True)
        X = np.eye(4)[None] if X is None else X
        T = np.eye(4, dtype=np.float32)[:3]
        intr = {"fx": 1.0, "fy": 1.0, "cx": 0.5, "cy": 0.5, "w": 2, "h": 2}
        PR.write_json(tr / "transforms.json", PK.make_transforms(T, X, ["rgb/1.0.png"], intr, ["depth/1.1.png"]))
        np.savez(str(tr / "X.npz"), X=X, names=np.array(["rgb/1.0.png"]), timestamps=np.array([1.0]))
        PR.write_json(tr / "norm_cell.json", PK.norm_doc(T, 1.0, X, {}))
        (tr / "sparse_pc.ply").write_bytes(b"ply\n")
        PK._write_manifest(tr, {"kind": "N", "X_sha256": PR.arr_sha(X), "poses_sha256": PR.arr_sha(X),
                                "cloud": {"sha256": PR.sha256_bytes(b"ply\n")}})
        return tr

    def test_verify_rejects(self):
        """N2 scan on a synthetic package: extra file, symlink, held-out name in a file, forged X, held-out pose in X,
        pool file changed, symlinked package root."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            tr = self._fixture(td)
            r = PK.verify_pkg(td / "pkg", td / "scene")
            self.assertTrue(r["pass"], r["problems"])
            (tr / "extra.txt").write_text("2.5")
            r = PK.verify_pkg(td / "pkg", td / "scene")
            self.assertFalse(r["pass"])
            self.assertTrue(any("2.5" in p for p in r["problems"]))
            (tr / "extra.txt").unlink()
            os.symlink(str(td / "scene" / "split.json"), str(tr / "link.json"))
            r = PK.verify_pkg(td / "pkg", td / "scene")
            self.assertTrue(any("symlink" in p for p in r["problems"]))
            (tr / "link.json").unlink()
            # X.npz replaced (manifest rewritten to match): matrices no longer T . X, X no longer the manifest's X
            X2 = np.eye(4)[None].copy()
            X2[0, 1, 3] = 0.2
            np.savez(str(tr / "X.npz"), X=X2, names=np.array(["rgb/1.0.png"]), timestamps=np.array([1.0]))
            PK._write_manifest(tr, {"kind": "N", "X_sha256": PR.arr_sha(np.eye(4)[None]), "poses_sha256": PR.arr_sha(np.eye(4)[None]),
                                    "cloud": {"sha256": PR.sha256_bytes(b"ply\n")}})
            r = PK.verify_pkg(td / "pkg", td / "scene")
            self.assertTrue(any("T_cell . c2w_gl" in p for p in r["problems"]), r["problems"])
            self.assertTrue(any("X_sha256" in p for p in r["problems"]), r["problems"])
            (tr / "sparse_pc.ply").write_bytes(b"other cloud\n")              # cloud swapped, file list rewritten
            PK._write_manifest(tr, {"kind": "N", "X_sha256": PR.arr_sha(np.eye(4)[None]), "poses_sha256": PR.arr_sha(np.eye(4)[None]),
                                    "cloud": {"sha256": PR.sha256_bytes(b"ply\n")}})
            r = PK.verify_pkg(td / "pkg", td / "scene")
            self.assertTrue(any("cloud record" in p for p in r["problems"]), r["problems"])
            os.symlink(str(td / "pkg"), str(td / "pkglink"))
            r = PK.verify_pkg(td / "pkglink", td / "scene")
            self.assertTrue(any("is a symlink" in p for p in r["problems"]), r["problems"])
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            G_val = np.eye(4)[None].copy()
            G_val[0, 0, 3] = 3.0
            self._fixture(td, X=G_val)                       # a held-out pose hidden as the training pose
            r = PK.verify_pkg(td / "pkg", td / "scene")
            self.assertTrue(any("equals a held-out pose" in p for p in r["problems"]), r["problems"])
            pool = td / PR.POOL_DIR
            os.rename(str(pool), str(td / "pool_elsewhere"))               # pool root replaced by a symlink
            os.symlink(str(td / "pool_elsewhere"), str(pool))
            r = PK.verify_pkg(td / "pkg", td / "scene")
            self.assertTrue(any("frame pool" in p for p in r["problems"]), r["problems"])
            os.unlink(str(pool))
            os.rename(str(td / "pool_elsewhere"), str(pool))
            self.assertFalse(any("frame pool" in p for p in PK.verify_pkg(td / "pkg", td / "scene")["problems"]))
            (pool / "rgb" / "1.0.png").write_bytes(b"changed")
            r = PK.verify_pkg(td / "pkg", td / "scene")
            self.assertTrue(any("frame pool" in p for p in r["problems"]), r["problems"])

    def test_stage_commit(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            st, fin = PK._stage(td, "fr1", "cellA")
            (st / "f").write_text("x")
            self.assertFalse(fin.exists())
            PK._commit(st, fin)
            self.assertTrue((fin / "f").exists() and not st.exists())
            with self.assertRaises(FileExistsError):
                PK._stage(td, "fr1", "cellA")
            with self.assertRaises(ValueError):
                PK._stage(td, "fr1", "../escape")
            for dp, dns, fns in os.walk(str(fin)):
                os.chmod(dp, 0o755)


class TestSandboxProfiles(unittest.TestCase):
    def test_binds(self):
        ro = SV.profile_binds("psolve", Path("/p/train"), Path("/p/pool"))
        roles = {str(p): r for p, r in ro}
        self.assertEqual(roles["/p/train"], "input")
        self.assertEqual(roles["/p/pool"], "input")
        self.assertNotIn(SV.NERFSTUDIO_TREE, roles)
        rm = {str(p): r for p, r in SV.profile_binds("pmap", Path("/p/train"), Path("/p/pool"))}
        self.assertEqual(rm[SV.TORCH_EXT_V3], "cache")
        self.assertNotIn(SV.TORCH_HUB_V3, rm)
        self.assertEqual(rm[SV.NERFSTUDIO_TREE], "code")
        with self.assertRaises(ValueError):
            SV.profile_binds("pest", Path("/a"), Path("/b"))

    def test_env(self):
        e = SV.base_env(Path("/o"), False)
        self.assertEqual(e["CUDA_VISIBLE_DEVICES"], "")
        self.assertNotIn("TORCH_EXTENSIONS_DIR", e)
        g = SV.base_env(Path("/o"), True)
        self.assertEqual(g["TORCH_EXTENSIONS_DIR"], SV.TORCH_EXT_V3)
        self.assertNotIn("CUDA_VISIBLE_DEVICES", g)
        self.assertTrue(g["CUDA_CACHE_PATH"].startswith("/o/"))
        self.assertEqual(g["TORCH_HOME"], "/o/.cache/torch")
        for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "MPLCONFIGDIR", "FONTCONFIG_FILE", "ROCM_HOME"):
            self.assertTrue(g[key].startswith("/o/"), key)
        self.assertTrue(e["HOME"].startswith("/o/") and e["TORCH_HOME"].startswith("/o/"))

    def test_out_root(self):
        self.assertFalse(SV.out_allowed(Path("/tmp/x")))

    def test_deny_names_cover_package_file_names(self):
        from robust3dgs.v3 import check_access as CA

        self.assertFalse(any(p in "norm_cell.json" for p in CA.DENY_PATTERNS))
        self.assertFalse(any(p in "PKG_MANIFEST.json" for p in CA.DENY_PATTERNS))
        self.assertTrue(any(p in "/x/fr1_clean/score/heldout.npz" for p in CA.DENY_PATTERNS))


class TestScorerHelpers(unittest.TestCase):
    def test_scene_query_independent(self):
        r = np.random.default_rng(1)
        G = np.tile(np.eye(4), (6, 1, 1))
        for i in range(6):
            G[i][:3, :3] = PR.so3_exp(r.normal(size=3))
            G[i][:3, 3] = r.normal(size=3)
        T = np.hstack([PR.so3_exp(r.normal(size=3)), r.normal(size=(3, 1))]).astype(np.float32)
        a = SC.scene_query(G, T, 0.37)
        b = SC.scene_query_independent(G, T, 0.37)
        self.assertLess(np.abs(a - b).max(), 1e-12)

    def test_edge_errors(self):
        r = np.random.default_rng(2)
        Gi, Gj = np.eye(4), np.eye(4)
        Gj[:3, :3] = PR.so3_exp(r.normal(size=3) * 0.1)
        Gj[:3, 3] = [0.1, 0, 0]
        Z = np.linalg.inv(Gj) @ Gi
        t, a = SC.edge_errors(Z, Gi, Gj)
        self.assertLess(t, 1e-12)
        self.assertLess(a, 1e-6)

    def test_common_support(self):
        sa = np.array([[[True, True], [False, False]], [[False, False], [False, False]]])
        sb = np.array([[[True, False], [True, False]], [[True, True], [False, False]]])
        ea = np.where(sa, 0.1, np.nan).astype(np.float32)
        eb = np.where(sb, 0.3, np.nan).astype(np.float32)
        r = SC.common_support(sa, ea, sb, eb, ["v0", "v1"])
        self.assertEqual(r["n_views_used"], 1)
        self.assertEqual(r["views_missing"], ["v1"])
        self.assertEqual(r["per_view"]["v0"]["n_common"], 1)
        self.assertAlmostEqual(r["mae_a_m"], 0.1, places=6)
        self.assertAlmostEqual(r["mae_b_minus_a_m"], 0.2, places=6)
        json.dumps(r, allow_nan=False)

    def test_missing_is_null_and_cost_merge(self):
        self.assertIsNone(SC._fin(float("nan")))
        self.assertIsNone(SC._mean([None, None]))
        self.assertEqual(SC._mean([1.0, None, 3.0]), 2.0)
        with tempfile.TemporaryDirectory() as td:
            PR.write_json(Path(td) / "cost.json", {"train_wall_s": 1.0})
            SC.add_scoring_cost(Path(td), "val", {"scoring_wall_s": 2.0})
            c = PR.read_json(Path(td) / "cost.json")
            self.assertEqual(c["train_wall_s"], 1.0)
            self.assertEqual(c["scoring"]["val"]["scoring_wall_s"], 2.0)
            out = Path(td) / "eval_v3"
            out.mkdir()
            rc = SC._refuse(out, "val", {"x": 1}, {"a": {"pass": True}, "b": {"pass": False}}, "test")
            self.assertEqual(rc, 5)
            self.assertEqual(PR.read_json(out / "val_record.json")["checks_failed"], ["b"])

    def test_path_segments_empty_is_null(self):
        G = np.tile(np.eye(4), (3, 1, 1))
        s = SC.path_segments(G.copy(), G)
        json.dumps(s, allow_nan=False)

    def test_path_segments(self):
        G = np.tile(np.eye(4), (9, 1, 1))
        G[:, 0, 3] = np.arange(9) * 0.1
        P = G.copy()
        P[:, 1, 3] += 0.01
        s = SC.path_segments(P, G)
        self.assertEqual(sum(x["n"] for x in s["segments"]), 8)
        self.assertAlmostEqual(s["segments"][0]["centre_err_mean_cm"], 1.0)
        self.assertAlmostEqual(s["path_length_m"], 0.8)


if __name__ == "__main__":
    unittest.main()
