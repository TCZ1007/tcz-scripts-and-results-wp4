"""WP4 v3 gate G1 (DECISIONS K1, JC1, E2): known-answer tests on synthetic score files in the scorer's format
(val_metrics.json per-view table + val_summary.json completion record, as exp1_score.summarise writes them)."""
from __future__ import annotations

import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

from robust3dgs.v3 import g1 as G1

VIEWS = ["rgb/%d.png" % i for i in range(4)]


def write(root: Path, scene: str, rid: str, dT, dR, u=0.0, views=VIEWS, drop=None, nan=False, fallback=False,
          checks_pass=True, method="H", summary=True, summ_patch=None):
    """per-view PSNR: U = u, T = u + dT, R = u + dR (dT, dR scalars or per-view lists); u = 0 keeps the boundary values
    exact in float (0.3 - 0 == 0.3), so the 0.3 dB tests check the inclusive rule itself."""
    f = lambda d, i: d[i] if isinstance(d, list) else d
    br = {"U": {v: {"psnr": u} for v in views},
          "T": {v: {"psnr": u + f(dT, i)} for i, v in enumerate(views)},
          "R": {v: {"psnr": (float("nan") if nan else u + f(dR, i))} for i, v in enumerate(views)},
          "S": {v: {"psnr": u} for v in views}}
    p = root / scene / rid / "eval_v3"
    p.mkdir(parents=True, exist_ok=True)
    summ = {"run_id": rid, "method": method, "split": "val", "branches": ["U", "T", "R", "S"], "n_views": len(views),
            "R_fallback_T": fallback, "checks_pass": checks_pass, "checks_failed": [] if checks_pass else ["x"]}
    for b in ("T", "R", "S"):
        summ[b] = {"dpsnr_vs_U": float(np.mean([br[b][v]["psnr"] - br["U"][v]["psnr"] for v in views]))}
    summ.update(summ_patch or {})
    if drop:
        br.pop(drop)
    (p / "val_metrics.json").write_text(json.dumps({"split": "val", "views": views, "branches": br}))
    if summary:
        (p / "val_summary.json").write_text(json.dumps(summ))
    elif (p / "val_summary.json").exists():
        (p / "val_summary.json").unlink()


class TestG1(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="v3g1_"))

    def tearDown(self):
        shutil.rmtree(self.root)

    def fill(self, cond, fr1, fr3, **kw):
        """fr1/fr3: (dT_k1, dR_k1, dT_k2, dR_k2)"""
        for sc, v in (("fr1", fr1), ("fr3", fr3)):
            b = G1.CONDITIONS[cond][sc]
            write(self.root, sc, G1.run_id(b, 1), v[0], v[1], **kw)
            write(self.root, sc, G1.run_id(b, 2), v[2], v[3], **kw)

    def fill_all_zero(self):
        for c in G1.CONDITIONS:
            self.fill(c, (0, 0, 0, 0), (0, 0, 0, 0))

    def undecided(self, needle):
        d = G1.evaluate(self.root)
        self.assertIsNone(d["G1"])
        self.assertFalse(d["decided"])
        self.assertEqual(d["fired_conditions"], [])
        self.assertTrue(any(needle in p["problem"] for p in d["problems"]), d["problems"])
        return d

    def test_false_when_nothing(self):
        self.fill_all_zero()
        d = G1.evaluate(self.root)
        self.assertIs(d["G1"], False)
        self.assertTrue(d["decided"])
        self.assertEqual(d["problems"], [])

    def test_true_by_R_in_both(self):
        self.fill_all_zero()
        self.fill("Rotation L5", (0, 0.5, 0, 0.4), (0, 0.3, 0, 0.3))      # fr3 median exactly 0.3 -> inclusive
        d = G1.evaluate(self.root)
        self.assertIs(d["G1"], True)
        self.assertEqual(d["fired_conditions"], ["Rotation L5"])
        self.assertTrue(d["conditions"]["Rotation L5"]["fr3"]["meets_R"])
        self.assertFalse(d["conditions"]["Rotation L5"]["fr3"]["meets_T"])

    def test_just_below_threshold(self):
        self.fill_all_zero()
        self.fill("Rotation L5", (0, 0.5, 0, 0.5), (0.2999999, 0.2999999, 0.2999999, 0.2999999))
        self.assertIs(G1.evaluate(self.root)["G1"], False)

    def test_branch_may_differ_between_scenes(self):           # JC1: per scene R or T
        self.fill_all_zero()
        self.fill("Translation L5", (0.4, 0.0, 0.4, 0.0), (0.0, 0.6, 0.0, 0.6))
        self.assertEqual(G1.evaluate(self.root)["fired_conditions"], ["Translation L5"])

    def test_conditions_do_not_mix(self):                      # fr1 meets in one condition, fr3 in another -> false
        self.fill_all_zero()
        self.fill("Clean", (0.9, 0.9, 0.9, 0.9), (0, 0, 0, 0))
        self.fill("Rotation L5", (0, 0, 0, 0), (0.9, 0.9, 0.9, 0.9))
        self.assertIs(G1.evaluate(self.root)["G1"], False)

    def test_one_scene_only(self):
        self.fill_all_zero()
        self.fill("Clean", (0.9, 0.9, 0.9, 0.9), (0.29, 0.29, 0.29, 0.29))
        self.assertIs(G1.evaluate(self.root)["G1"], False)

    def test_median_is_mean_of_two(self):
        self.fill_all_zero()
        self.fill("Clean", (0.5, 0, 0.1, 0), (0.5, 0, 0.1, 0))                # median 0.3 -> true
        d = G1.evaluate(self.root)
        self.assertAlmostEqual(d["conditions"]["Clean"]["fr1"]["median_T_minus_U_db"], 0.3, places=12)
        self.assertIs(d["G1"], True)
        self.fill("Clean", (0.5, 0, 0.09, 0), (0.5, 0, 0.09, 0))              # median 0.295 -> false
        self.assertIs(G1.evaluate(self.root)["G1"], False)

    def test_per_view_mean(self):
        self.fill_all_zero()
        b = G1.CONDITIONS["Clean"]
        for sc in ("fr1", "fr3"):
            for k in (1, 2):
                write(self.root, sc, G1.run_id(b[sc], k), [1.2, 0.0, 0.0, 0.0], 0.0)       # mean 0.3
        d = G1.evaluate(self.root)
        self.assertIs(d["G1"], True)
        self.assertEqual(d["models"][G1.run_id(b["fr1"], 1)]["inputs"]["per_view_T_minus_U"], [1.2, 0.0, 0.0, 0.0])

    def test_R_fallback_uses_T(self):                         # E2: R falls back to T and is used as such
        self.fill_all_zero()
        self.fill("Clean", (0.0, 0.9, 0.0, 0.9), (0.0, 0.9, 0.0, 0.9), fallback=True)   # R render ignored
        d = G1.evaluate(self.root)
        self.assertIs(d["G1"], False)
        m = d["models"][G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1)]["inputs"]
        self.assertEqual(m["delta_R_db"], m["delta_T_db"])
        self.assertAlmostEqual(m["max_abs_R_minus_T_render_db"], 0.9)
        self.fill("Clean", (0.4, 0.0, 0.4, 0.0), (0.4, 0.0, 0.4, 0.0), fallback=True)
        self.assertEqual(G1.evaluate(self.root)["conditions"]["Clean"]["fr1"]["median_R_minus_U_db"], 0.4)

    def test_missing_model_undecided(self):
        self.fill_all_zero()
        self.fill("Clean", (0, 1, 0, 1), (0, 1, 0, 1))                       # would be true
        shutil.rmtree(self.root / "fr3" / G1.run_id(G1.CONDITIONS["Rotation L5"]["fr3"], 2))
        d = self.undecided("file missing")
        self.assertEqual(len(d["problems"]), 2)                                # summary and metrics
        self.assertIsNone(d["conditions"]["Rotation L5"]["both_scenes"])

    def test_missing_summary_undecided(self):                 # metrics without the completion record
        self.fill_all_zero()
        write(self.root, "fr1", G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1), 0, 0, summary=False)
        self.undecided("summary file missing")

    def test_failed_checks_undecided(self):
        self.fill_all_zero()
        write(self.root, "fr1", G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1), 0, 0, checks_pass=False)
        self.undecided("scorer checks failed")

    def test_identity_fields(self):
        for patch, needle in (({"run_id": "other"}, "run_id"), ({"split": "test"}, "split"),
                              ({"branches": ["U", "T", "R"]}, "branches"), ({"n_views": 3}, "n_views"),
                              ({"R_fallback_T": None}, "R_fallback_T"),
                              ({"T": {"dpsnr_vs_U": 0.5}}, "dpsnr_vs_U")):
            self.fill_all_zero()
            write(self.root, "fr3", G1.run_id(G1.CONDITIONS["Clean"]["fr3"], 2), 0, 0, summ_patch=patch)
            self.undecided(needle)
        self.fill_all_zero()
        write(self.root, "fr3", G1.run_id(G1.CONDITIONS["Clean"]["fr3"], 2), 0, 0, method="HE")
        self.undecided("method")

    def test_nan_and_missing_branch(self):
        self.fill_all_zero()
        write(self.root, "fr3", G1.run_id(G1.CONDITIONS["Clean"]["fr3"], 2), 1.0, 1.0, nan=True)
        self.undecided("non-finite")
        write(self.root, "fr3", G1.run_id(G1.CONDITIONS["Clean"]["fr3"], 2), 1.0, 1.0, drop="T")
        self.undecided("branch T missing")

    def test_S_branch_validated(self):
        rid = G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1)
        self.fill_all_zero()
        write(self.root, "fr1", rid, 0, 0, drop="S")
        self.undecided("branch S missing")
        self.fill_all_zero()
        p = self.root / "fr1" / rid / "eval_v3" / "val_metrics.json"
        doc = json.loads(p.read_text())
        doc["branches"]["S"][VIEWS[1]]["psnr"] = float("inf")
        p.write_text(json.dumps(doc))
        self.undecided("non-finite per-view PSNR in branch S")
        doc["branches"]["S"].pop(VIEWS[1])
        p.write_text(json.dumps(doc))
        self.undecided("branch S missing or its view set differs")

    def test_malformed_types_undecided(self):
        rid = G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1)
        p = self.root / "fr1" / rid / "eval_v3" / "val_metrics.json"
        s = p.parent / "val_summary.json"
        for f, patch in ((p, lambda d: d.update(views=None)), (p, lambda d: d.update(branches=[])),
                         (p, lambda d: d["branches"].update(U=[1, 2])),
                         (p, lambda d: d["branches"]["T"][VIEWS[0]].update(psnr="25")),
                         (p, lambda d: d["branches"]["T"].update({VIEWS[0]: 3.0})),
                         (s, lambda d: d.update(branches=[None, 1, 2, 3])), (s, lambda d: d.update(branches="UTRS")),
                         (s, lambda d: d.update(T=None)),
                         (p, lambda d: d["branches"]["T"][VIEWS[0]].update(psnr=10 ** 400)),   # int beyond float
                         (s, lambda d: d.update(T={"dpsnr_vs_U": 10 ** 400}))):
            self.fill_all_zero()
            doc = json.loads(f.read_text())
            patch(doc)
            f.write_text(json.dumps(doc))
            d = G1.evaluate(self.root)
            self.assertIsNone(d["G1"], (f.name, doc))
            self.assertFalse(d["decided"])
        self.fill_all_zero()
        p.write_text("[1, 2")                                                 # not JSON
        self.undecided("metrics file unreadable")
        self.fill_all_zero()
        s.write_text("[]")                                                    # JSON, wrong top-level type
        self.undecided("schema")

    def test_surviving_file_hashed(self):
        self.fill_all_zero()
        rid = G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1)
        write(self.root, "fr1", rid, 0, 0, summary=False)
        d = self.undecided("summary file missing")
        inp = d["models"][rid]["inputs"]
        self.assertNotIn("sha256", inp["summary"])
        self.assertEqual(len(inp["metrics"]["sha256"]), 64)

    def test_view_set_mismatch(self):
        self.fill_all_zero()
        p = self.root / "fr1" / G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1) / "eval_v3" / "val_metrics.json"
        doc = json.loads(p.read_text())
        doc["branches"]["R"].pop(VIEWS[0])
        p.write_text(json.dumps(doc))
        self.undecided("view set differs")

    def test_cli_exit_codes_and_rerun_identical(self):
        self.fill_all_zero()
        self.fill("Rotation L5", (0.31, 0, 0.31, 0), (0.31, 0, 0.31, 0))
        o1, o2 = self.root / "g1a.json", self.root / "g1b.json"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(G1.main(["--exp1-root", str(self.root), "--out", str(o1)]), 0)
            self.assertEqual(G1.main(["--exp1-root", str(self.root), "--out", str(o2)]), 0)
        self.assertEqual(o1.read_bytes(), o2.read_bytes())
        doc = json.loads(o1.read_text())
        self.assertIs(doc["G1"], True)
        self.assertEqual(len(doc["script_sha256"]), 64)
        self.assertEqual(len(doc["models"][G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1)]["inputs"]["summary"]["sha256"]), 64)
        write(self.root, "fr1", G1.run_id(G1.CONDITIONS["Clean"]["fr1"], 1), 0, 0, checks_pass=False)
        o3 = self.root / "g1c.json"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(G1.main(["--exp1-root", str(self.root), "--out", str(o3)]), 3)
        self.assertIsNone(json.loads(o3.read_text())["G1"])

    def test_other_conditions_not_read(self):
        self.fill_all_zero()
        for sc in ("fr1", "fr3"):
            for k in (1, 2):
                write(self.root, sc, G1.run_id(G1.NOT_IN_G1["Yaw L4"][sc], k), 5.0, 5.0, checks_pass=False)
        d = G1.evaluate(self.root)
        self.assertIs(d["G1"], False)                     # neither counted nor able to block the decision
        self.assertTrue(d["decided"])
        self.assertEqual(len(d["not_in_g1_run_ids"]), 12)
        self.assertEqual(len(d["models"]), 12)

    def test_gate_inputs_are_the_12_H_models(self):
        names = sorted(G1.run_id(b[sc], k) for b in G1.CONDITIONS.values() for sc in G1.SCENES for k in G1.SEEDS)
        self.assertEqual(len(set(names)), 12)
        self.assertTrue(all(n.endswith("_H") for n in names))
        self.assertEqual(G1.CONDITIONS["Rotation L5"], {"fr1": "fr1_pose_rot_7p34deg", "fr3": "fr3_pose_rot_4p44deg"})
        self.assertEqual(G1.CONDITIONS["Translation L5"], {"fr1": "fr1_pose_trans_7p46cm", "fr3": "fr3_pose_trans_12p6cm"})
        self.assertEqual(G1.THRESHOLD_DB, 0.3)


if __name__ == "__main__":
    unittest.main()
