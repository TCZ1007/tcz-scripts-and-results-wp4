"""Selection rule (plan §3.4), confirmation verdict (§3.5), E1 negative controls, plan rows vs the tracker (§4, §7) and the
lr-log check on constructed data.  Pure Python + numpy, unittest."""
import copy
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from robust3dgs.v2 import confirm as C  # noqa: E402
from robust3dgs.v2 import e1_checks as E1  # noqa: E402
from robust3dgs.v2 import plan as PL  # noqa: E402
from robust3dgs.v2 import selection as SEL  # noqa: E402
from robust3dgs.v2 import checks as CK  # noqa: E402

TRACKER = os.path.join(os.path.dirname(HERE), "formal_v2", "EXPERIMENT_TRACKER.md")


def base_tab():
    """H and seven candidates; every candidate equal to H unless changed (passes rule 1, fails rule 2)."""
    h = {c: {"p11": 25.0, "ate": 3.0, "rot_mean": 1.0, "cov": 0.90, "train_s": 1000.0} for c in SEL.CORE}
    return {m: copy.deepcopy(h) for m in ["H"] + SEL.ORDER}


class Selection(unittest.TestCase):
    def test_keep_h(self):
        r = SEL.decide(base_tab(), 50.0)
        self.assertEqual(r["decision"], "keep H")
        self.assertIn("rule 2", r["reason"])
        t = base_tab()
        for m in SEL.ORDER:
            t[m]["clean"]["p11"] -= 0.11                          # clean limit 0.1 dB
        self.assertEqual(SEL.decide(t, 50.0)["reason"], "no method passes rule 1")

    def test_rule1_limits(self):
        t = base_tab()
        t["L"]["rot"]["p11"] -= 0.1999                            # just inside the limit: allowed
        t["S"]["rot"]["p11"] -= 0.2001
        t["D"]["trans"]["ate"] += 0.2001
        t["HE"]["yaw"]["cov"] -= 0.0101
        t["LE"]["clean"]["p11"] -= 0.0999
        r = SEL.decide(t, 0.0)
        self.assertTrue(r["rule1"]["L"]["pass"])
        self.assertFalse(r["rule1"]["S"]["pass"])
        self.assertFalse(r["rule1"]["D"]["pass"])
        self.assertFalse(r["rule1"]["HE"]["pass"])
        self.assertTrue(r["rule1"]["LE"]["pass"])

    def gain(self, t, m, ate_rot, ate_yaw=3.0, rot_mean=0.9):
        t[m]["rot"]["ate"] = ate_rot
        t[m]["yaw"]["ate"] = ate_yaw
        t[m]["rot"]["rot_mean"] = rot_mean

    def test_best_and_ties(self):
        t = base_tab()
        self.gain(t, "S", 2.5)                                    # M = 2.75
        self.gain(t, "SE", 2.4)                                   # M = 2.70 (best), within 0.2 of S
        self.gain(t, "LE", 2.0, 4.0)                              # M = 3.0: not in T
        self.gain(t, "D", 2.8, rot_mean=1.1)                      # ATE gain 0.2 but rotation error worse: fails rule 2
        r = SEL.decide(t, 300.0)
        self.assertFalse(r["rule2"]["D"]["pass"])
        self.assertEqual(sorted(r["set_T"]), ["S", "SE"])
        self.assertEqual(r["candidate"], "S")                     # cheaper (no cache build)
        self.assertFalse(r["pairing_runs_needed"])
        # equal cost (rounded to whole seconds) -> lower M wins
        r = SEL.decide(t, 0.4)
        self.assertEqual(r["candidate"], "SE")
        self.assertTrue(r["candidate_has_E"])
        self.assertEqual(r["candidate_noE"], "S")
        self.assertTrue(r["pairing_runs_needed"])
        # equal cost and equal M -> fixed order L, S, D, HE, LE, SE, DE
        t2 = base_tab()
        self.gain(t2, "SE", 2.5)
        self.gain(t2, "HE", 2.5)
        r = SEL.decide(t2, 0.0)
        self.assertEqual(r["candidate"], "HE")
        self.assertFalse(r["pairing_runs_needed"])                # HE's non-E version is H
        # ATE gain of exactly 0.2 cm passes
        t3 = base_tab()
        self.gain(t3, "L", 2.8)
        self.assertEqual(SEL.decide(t3, 0.0)["candidate"], "L")


class K2Trace(unittest.TestCase):
    def test_full_trace_required(self):
        full = {s: [1e-3, 1e-3] for s in range(5)}
        self.assertTrue(CK.lr_trace_complete(full, dict(full), 5))
        part = {s: v for s, v in full.items() if s != 3}
        self.assertFalse(CK.lr_trace_complete(full, part, 5))          # the intersection would still look equal
        self.assertFalse(CK.lr_trace_complete(part, part, 5))
        self.assertFalse(CK.lr_trace_complete({}, {}, 0))
        self.assertFalse(CK.lr_trace_complete(full, {**full, 2: [1e-3]}, 5))
        tb = {"learning_rate/camera_opt_trans": {0: 1.0, 1: 1.0}, "learning_rate/camera_opt_rot": {0: 2.0}}
        self.assertEqual(CK.pose_lr_trace(tb), {0: [1.0, 2.0]})           # a step missing in one group is not traced
        self.assertFalse(CK.lr_trace_complete(CK.pose_lr_trace(tb), CK.pose_lr_trace(tb), 2))


class SelectionScript(unittest.TestCase):
    """selection.main on a constructed output tree (run folders, eval_v2 summaries, run_meta, cache index)."""

    def tree(self, d, tab, fail=None, keys=None):
        import json

        for m, conds in tab.items():
            for c, v in conds.items():
                base, _ = SEL.COND_FR1[c]
                rd = os.path.join(d, "fr1", "runs", "%s_k0_%s" % (base, m))
                os.makedirs(os.path.join(rd, "eval_v2"))
                summ = {"checks_pass": (m, c) != fail, "P11": {"psnr": v["p11"]},
                        "trajectory": {"ate_cm": v["ate"], "rot_err_mean_deg": v["rot_mean"]}, "coverage_P00": v["cov"]}
                with open(os.path.join(rd, "eval_v2", "val_summary.json"), "w") as fh:
                    json.dump(summ, fh)
                with open(os.path.join(rd, "run_meta.json"), "w") as fh:
                    json.dump({"train_wall_s": v["train_s"]}, fh)
        idx = {"conditions": {SEL.COND_FR1[c][1]: {"key": (keys or {}).get(c, "K1"), "first_build_time_s": 300.0}
                              for c in SEL.CORE}}
        with open(os.path.join(d, "index.json"), "w") as fh:
            json.dump(idx, fh)

    def test_main(self):
        import json

        t = base_tab()
        t["S"]["rot"].update(ate=2.5, rot_mean=0.9)
        t["SE"]["rot"].update(ate=2.4, rot_mean=0.9)
        with tempfile.TemporaryDirectory() as d:
            self.tree(d, t)
            out = os.path.join(d, "candidate.json")
            self.assertEqual(SEL.main(["--out-root", d, "--cache-index", os.path.join(d, "index.json"), "--out", out]), 0)
            doc = json.load(open(out))
            self.assertEqual(doc["result"]["candidate"], "S")          # SE costs 300 s more (first cache build)
            self.assertEqual(doc["fr1_cache_key"], "K1")
            self.assertEqual(doc["inputs"]["SE"]["rot"]["ate"], 2.4)
            self.assertEqual(len(doc["input_files_sha256"]), 8 * 5)
        with tempfile.TemporaryDirectory() as d:                         # a failed scorer check stops the script
            self.tree(d, t, fail=("L", "yaw"))
            with self.assertRaises(SystemExit):
                SEL.main(["--out-root", d, "--cache-index", os.path.join(d, "index.json"), "--out", os.path.join(d, "c.json")])
        with tempfile.TemporaryDirectory() as d:                         # core conditions must share one cache
            self.tree(d, t, keys={"yaw": "K2"})
            with self.assertRaises(SystemExit):
                SEL.main(["--out-root", d, "--cache-index", os.path.join(d, "index.json"), "--out", os.path.join(d, "c.json")])


def conf_tab(cand_ate_rot=2.5, cand_ate_trans=3.0, cand_p11_exp=25.0):
    tab = {}
    for sc in ("fr1", "fr3"):
        tab[sc] = {}
        for k in C.SEEDS:
            tab[sc][k] = {}
            for c in C.CONDS[sc]:
                v = {"p11": 25.0, "p01": 24.0, "ate": 3.0, "rot_mean": 1.0, "cov": 0.9, "train_s": 1000.0}
                cand = dict(v)
                if c == "rot":
                    cand["ate"] = cand_ate_rot
                if c == "trans":
                    cand["ate"] = cand_ate_trans
                if c == "exposure":
                    cand["p11"] = cand_p11_exp
                fixed = dict(v, ate=5.0, cov=0.8)
                tab[sc][k][c] = {"fixed": fixed, "H": dict(v), "CAND": cand}
    return tab


class Confirmation(unittest.TestCase):
    def test_pass_and_fail(self):
        r = C.verdict(conf_tab(), {})
        self.assertTrue(r["confirmed"])
        self.assertEqual(len(r["pairs"]), 4)
        self.assertFalse(r["high_cost_control"])
        r = C.verdict(conf_tab(cand_ate_rot=2.81), {})
        self.assertFalse(r["confirmed"])
        self.assertEqual(len(r["failing_pairs"]), 4)
        r = C.verdict(conf_tab(cand_ate_trans=3.21), {})
        self.assertFalse(r["confirmed"])
        r = C.verdict(conf_tab(cand_p11_exp=24.79), {})
        self.assertFalse(r["confirmed"])
        t = conf_tab()
        t["fr3"][2]["rot"]["CAND"]["ate"] = 2.9                   # one pair fails -> not confirmed
        r = C.verdict(t, {})
        self.assertEqual(r["failing_pairs"], ["fr3_k2"])

    def test_cost_and_claims(self):
        r = C.verdict(conf_tab(), {"fr1": 2500.0, "fr3": 0.0}, lambda sc, k, c: {"mae_a": 0.10, "mae_b": 0.12})
        self.assertTrue(r["cost"]["fr1"]["high"])                 # (2500 + 1000) / 1000 - 1 = 2.5 > 0.2
        self.assertFalse(r["cost"]["fr3"]["high"])
        self.assertTrue(r["high_cost_control"])
        cl = r["pairs"]["fr1_k1"]["claims_rule4"]["trans"]
        self.assertTrue(cl["improves_trajectory_and_map"])
        r = C.verdict(conf_tab(), {}, lambda sc, k, c: {"mae_a": float("nan"), "mae_b": 0.1})
        self.assertFalse(r["pairs"]["fr1_k1"]["claims_rule4"]["trans"]["improves_trajectory_and_map"])


class NegativeControls(unittest.TestCase):
    def test_controls(self):
        def summary(d):
            return {"checks_pass": True, "psnr_differences": d}, {"checks": {"recompute": {"pass": True}, "depth_identity": {"worst_m": 0.0}}}

        zero = {p: 0.0 for p in E1.NEG_PAIRS["fixed"]}
        rows = [{"id": "T1", "scene": "fr1", "cond": "fr1_clean", "k": "0", "method": "fixed(WP2)"},
                {"id": "T2", "scene": "fr1", "cond": "fr1_clean", "k": "0", "method": "exp_linear(round 1)"},
                {"id": "T3", "scene": "fr1", "cond": "fr1_pose_rot_7p34deg_k0", "k": "0", "method": "so3hi"}]
        diffs = {"T1": dict(zero), "T2": dict(zero, **{"P10-P00": 0.019, "P11-P01": -0.02}), "T3": dict(zero, **{"P01-P00": 3.0})}
        cset = {("fr1", "0", "fixed"), ("fr1", "0", "exp_linear")}
        ev = lambda: E1.evaluate(rows, lambda r: summary(diffs[r["id"]]), n_models=3, control_set=cset)
        doc = ev()
        self.assertTrue(doc["pass"], doc["completeness"])
        self.assertEqual(doc["n_controls"], 2)                    # T3 is not on clean: not a control
        diffs["T2"]["P10-P00"] = 0.021
        self.assertFalse(ev()["pass"])
        diffs["T2"]["P10-P00"] = 0.0
        # completeness: a missing score, a missing control kind, the default 56 / 12 rule
        def read_missing(r):
            if r["id"] == "T3":
                raise OSError("no val_summary.json")
            return summary(diffs[r["id"]])
        doc = E1.evaluate(rows, read_missing, n_models=3, control_set=cset)
        self.assertFalse(doc["pass"])
        self.assertEqual(len(doc["completeness"]["missing_scores"]), 1)
        doc = E1.evaluate(rows, lambda r: summary(diffs[r["id"]]), n_models=3, control_set=cset | {("fr3", "1", "so3hi")})
        self.assertFalse(doc["pass"])
        self.assertEqual(doc["completeness"]["controls_missing"], [("fr3", "1", "so3hi")])
        self.assertFalse(E1.evaluate(rows, lambda r: summary(diffs[r["id"]]))["pass"])     # 3 rows != 56, 2 controls != 12
        self.assertEqual(len(E1.CONTROL_SET), 12)


class PlanVsTracker(unittest.TestCase):
    def inventory(self):
        """INVENTORY (the real reuse_inventory.tsv on tool) or one built from the tracker's sources."""
        inv = os.environ.get("INVENTORY")
        if inv:
            return inv
        rows = PL.parse_tracker(TRACKER)
        fd, path = tempfile.mkstemp(suffix=".tsv")
        with os.fdopen(fd, "w") as fh:
            fh.write("run_dir\teval_val_metrics\n")
            for t in rows:
                if "reuse:" in t["source"]:
                    fh.write("%s\t%s\n" % (t["source"].split("reuse:", 1)[1].strip(), "x"))
        return path

    def test_counts(self):
        rows = PL.make_plan(TRACKER, self.inventory())
        self.assertEqual(PL.check_counts(rows), [])
        self.assertEqual(PL.counts(rows), PL.EXPECTED)
        outs = [r["out_dir"] for r in rows if r["out_dir"] and r["action"] != "lambda"]
        self.assertEqual(len(outs), len(set(outs)), "two rows write the same output folder")
        self.assertEqual(sum(1 for r in rows if r["action"] == "train" and r["curve"] == "1"), 12)
        smokes = [r for r in rows if r["action"] == "smoke"]
        self.assertEqual(len({r["run_rel"] for r in smokes}), 14)
        self.assertEqual([r["bundle"] for r in smokes].count("r1"), 1)
        self.assertTrue(all(r["max_iters"] == "200" for r in smokes))
        s04 = [r for r in rows if r["segment"] == "s04"]
        self.assertEqual([(r["cond"], r["method"]) for r in s04][:4],
                         [("fr1_pose_rot_7p34deg_k0", m) for m in ("H", "HE", "S", "SE")])
        self.assertTrue(all(r["max_iters"] == "30000" for r in rows if r["action"] == "train"))
        # E1: 24 H + 24 fixed + 8 controls, each re-scored once
        e1 = [r for r in rows if r["action"] == "rescore"]
        self.assertEqual(len(e1), 56)
        self.assertEqual(len({r["source"] for r in e1}), 56)


class LrLogCheck(unittest.TestCase):
    """checks.lrlog on constructed logs: an exact log passes, a 1e-5 relative error or a wrong D multiplier fails."""

    def write(self, d, strat, dof, damp, scale=1.0, mult=None):
        import json

        from robust3dgs.v2 import schedule as S

        os.makedirs(os.path.join(d, "v2rec"), exist_ok=True)
        r0, t0, _ = S.STRATEGIES[strat]
        flags = {"pose_split": True, "pose_dof": dof, "pose_rot_lr": None if dof == "trans" else r0,
                 "pose_trans_lr": None if dof == "rot" else t0, "pose_damp": damp}
        with open(os.path.join(d, "run_meta.json"), "w") as fh:
            json.dump({"resolved_flags": flags, "max_iters": 30000, "lr_log_every": 100}, fh)
        steps = S.lr_log_steps(30000, 100)
        groups = sorted(S.expected_lrs(0, strat, dof))
        with open(os.path.join(d, "v2rec", "lr_log.tsv"), "w") as fh:
            fh.write("step\t" + "\t".join(groups) + "\n")
            for n in steps:
                e = S.expected_lrs(n, strat, dof)
                if mult is not None:
                    e = {g: (v / S.damp_multiplier(n / 30000.0) * mult(n) if g.startswith("camera") else v) for g, v in e.items()}
                fh.write("%d\t%s\n" % (n, "\t".join(repr(e[g] * (scale if g.startswith("camera") else 1.0)) for g in groups)))

    def test_lrlog(self):
        from robust3dgs.v2 import checks as CK

        with tempfile.TemporaryDirectory() as d:
            for strat, dof, damp in (("H", "both", False), ("L", "both", False), ("S", "both", False), ("D", "both", True),
                                     ("H", "rot", False), ("H", "trans", False)):
                self.write(d, strat, dof, damp)
                r = CK.lrlog(d)
                self.assertTrue(r["pass"], (strat, dof, r["problems"][:3]))
                self.assertEqual(r["strategy"], strat)
            self.write(d, "S", "both", False, scale=1 + 1e-5)
            self.assertFalse(CK.lrlog(d)["pass"])
            self.write(d, "D", "both", True, mult=lambda n: 1.0)           # D without the multiplier
            self.assertFalse(CK.lrlog(d)["pass"])


if __name__ == "__main__":
    unittest.main()
