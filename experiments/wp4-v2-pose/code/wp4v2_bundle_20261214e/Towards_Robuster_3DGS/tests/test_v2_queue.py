"""formal_v2/wp4v2_queue.py pieces that need no GPU: read-only path guard, E1-10 flag on the planned re-score, s06 pairing rows,
test-summary validation.  unittest, CPU; the queue module is loaded from its file (own file name, see test_no_stdlib_shadowing)."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
QUEUE = os.path.join(os.path.dirname(HERE), "formal_v2", "wp4v2_queue.py")


def load_queue():
    spec = importlib.util.spec_from_file_location("wp4v2_queue", QUEUE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Queue(unittest.TestCase):
    def setUp(self):
        self.Q = load_queue()
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        for x in ("wp2", "arch", "repo", "repo_r1"):
            os.makedirs(os.path.join(t, x))
        inv = os.path.join(t, "inv.tsv")
        from robust3dgs.v2 import plan as PL
        with open(inv, "w") as fh:
            fh.write("run_dir\teval_val_metrics\n")
            for r in PL.parse_tracker(os.path.join(os.path.dirname(HERE), "formal_v2", "EXPERIMENT_TRACKER.md")):
                if "reuse:" in r["source"]:
                    fh.write("%s\tm.json\n" % r["source"].split("reuse:", 1)[1].strip())
        self.env = {"REPO": HERE, "REPO_R1": os.path.join(t, "repo_r1"), "INVENTORY": inv, "WP2": os.path.join(t, "wp2"),
                    "WP2_ARCHIVE": os.path.join(t, "arch"), "OUT": os.path.join(t, "out"), "WS": os.path.join(t, "out", "ws")}
        self.old = {k: os.environ.get(k) for k in self.env}
        os.environ.update(self.env)

    def tearDown(self):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def test_path_guard(self):
        for bad in ("/home/ryan/ws/vamr/wp4/outputs/x", "/home/ryan/ws/vamr/wp4", "/data/vamr/wp4/y",
                    os.path.join(self.env["WP2"], "out")):
            os.environ["OUT"] = bad
            with self.assertRaises(SystemExit, msg=bad):
                self.Q.Ctx()
        os.environ["OUT"] = self.env["OUT"]
        self.Q.Ctx()

    def test_rows_commands(self):
        c = self.Q.Ctx()
        PL, rows = c.plan_rows()
        fig = [r for r in rows if r["action"] == "rescore" and r["source"].endswith(self.Q.E1_FIGURE_RUN)]
        self.assertEqual(len(fig), 1)
        self.assertIn("--view-figure", self.Q.row_cmds(c, fig[0])[0]["cmd"])
        d = os.path.join(c.out, fig[0]["out_dir"])                    # E1-10 files are part of that row's completion
        os.makedirs(os.path.join(d, "val_view_figure"))
        json.dump({"checks_pass": True}, open(os.path.join(d, "val_summary.json"), "w"))
        self.assertFalse(self.Q.row_done(c, fig[0]))
        for f in self.Q.VIEW_FIGURE_FILES:
            open(os.path.join(d, "val_view_figure", f), "w").close()
        self.assertTrue(self.Q.row_done(c, fig[0]))
        other = [r for r in rows if r["action"] == "rescore" and r is not fig[0]][0]
        self.assertNotIn("--view-figure", self.Q.row_cmds(c, other)[0]["cmd"])
        self.assertIn("--ref-metrics", self.Q.row_cmds(c, other)[0]["cmd"])
        e = [r for r in rows if r["segment"] == "s04" and r["method"] == "HE"][0]
        cmd = self.Q.row_cmds(c, e)[0]["cmd"]
        self.assertIn("--lambda-file", cmd)
        self.assertNotIn("--lambda", cmd)
        smoke = [r for r in rows if r["action"] == "smoke" and r["method"] == "HE_lambda0"][0]
        cmd = self.Q.row_cmds(c, smoke)[0]["cmd"]
        self.assertEqual(cmd[cmd.index("--lambda") + 1], "0")
        r1 = [r for r in rows if r["action"] == "smoke" and r["bundle"] == "r1"][0]
        self.assertEqual(self.Q.row_cmds(c, r1)[0]["repo"], self.env["REPO_R1"])
        # s06 pairing rows only when candidate.json asks for them
        n_all = len([r for r in rows if r["segment"] == "s06"])
        self.assertEqual(len(self.Q.segment_rows(c, rows, "s06")), n_all - 24)
        os.makedirs(c.out, exist_ok=True)
        with open(c.cand, "w") as fh:
            json.dump({"result": {"decision": "candidate", "candidate": "SE", "candidate_noE": "S", "candidate_has_E": True,
                                  "pairing_runs_needed": True}}, fh)
        self.assertEqual(len(self.Q.segment_rows(c, rows, "s06")), n_all)

    def test_test_summary_ok(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(self.Q.test_summary_ok(d))
            cells = {c: {"v1": {}, "v2": {}} for c in ("P00", "P01", "P10", "P11")}
            json.dump({"checks_pass": True}, open(os.path.join(d, "test_summary.json"), "w"))
            json.dump({"split": "test", "views": ["v1", "v2"], "cells": cells}, open(os.path.join(d, "test_metrics.json"), "w"))
            self.assertTrue(self.Q.test_summary_ok(d))
            cells["P10"] = {"v1": {}, "v3": {}}                             # same count, wrong view
            json.dump({"split": "test", "views": ["v1", "v2"], "cells": cells}, open(os.path.join(d, "test_metrics.json"), "w"))
            self.assertFalse(self.Q.test_summary_ok(d))
            cells["P10"] = {"v1": {}}
            json.dump({"split": "test", "views": ["v1", "v2"], "cells": cells}, open(os.path.join(d, "test_metrics.json"), "w"))
            self.assertFalse(self.Q.test_summary_ok(d))


class K23Acceptance(unittest.TestCase):
    """plan §4.1 revision V1: a failed K2/K3 passes the s03 gate only with $OUT/gate_s03_k23_accepted.json whose sha256
    list equals the current K2/K3 inputs; R0 is still required."""
    setUp = Queue.setUp
    tearDown = Queue.tearDown

    def make_runs(self, c, rows):
        ids = self.Q.by_id(rows)
        self.dirs = sorted({self.Q.run_dir(c, ids[i]) for i in set(self.Q.K2_ROWS.values()) | set(self.Q.K3_ROWS.values())})
        self.assertEqual(len(self.dirs), 4)
        for k, d in enumerate(self.dirs):
            run = os.path.join(d, "ns", "m", "t", "run")
            os.makedirs(os.path.join(run, "nerfstudio_models"))
            json.dump({"max_iters": 200, "k": k}, open(os.path.join(d, "run_meta.json"), "w"))
            open(os.path.join(run, "nerfstudio_models", "step-000199.ckpt"), "wb").write(b"ckpt%d" % k)
            open(os.path.join(run, "events.out.tfevents.1.host"), "wb").write(b"tb%d" % k)

    RES = {"K2": {"d_ab": {"d": 1.296e-3}, "tolerance": 3.943e-4, "pass": False},
           "K3": {"d_ab": {"d": 2.465e-3}, "tolerance": 7.0e-3, "pass": True}}

    def write_results(self, c):                                       # what check() writes for K2/K3
        os.makedirs(os.path.join(c.out, "checks"), exist_ok=True)
        for n, r in self.RES.items():
            json.dump(r, open(os.path.join(c.out, "checks", n + ".json"), "w"))

    def write_accept(self, c, inputs, accepted=True, k2_d=None):
        os.makedirs(os.path.join(c.out, "checks"), exist_ok=True)
        val = {n.lower(): {"accepted_values": {"d": r["d_ab"]["d"], "tolerance": r["tolerance"], "pass": r["pass"]}}
               for n, r in self.RES.items()}
        if k2_d is not None:
            val["k2"]["accepted_values"]["d"] = k2_d
        json.dump({"decision": {"accepted": accepted, "user_words": "A", "date": "2026-12-15"}, **val, "inputs": inputs},
                  open(os.path.join(c.out, self.Q.K23_ACCEPT_FILE), "w"))

    def test_acceptance(self):
        c = self.Q.Ctx()
        PL, rows = c.plan_rows()
        self.make_runs(c, rows)
        self.write_results(c)
        ok, why = self.Q.k23_acceptance(c, rows)
        self.assertFalse(ok, why)                                      # absent
        inputs = self.Q.k23_inputs(c, rows)
        self.assertEqual(len(inputs), 12)                              # 4 runs x (run_meta, ckpt, event file)
        self.write_accept(c, inputs)
        ok, why = self.Q.k23_acceptance(c, rows)
        self.assertTrue(ok, why)
        ck = os.path.join(self.dirs[0], "ns", "m", "t", "run", "nerfstudio_models", "step-000199.ckpt")
        open(ck, "wb").write(b"changed")                               # changed input
        ok, why = self.Q.k23_acceptance(c, rows)
        self.assertFalse(ok)
        self.assertIn("sha256", why)
        self.write_accept(c, self.Q.k23_inputs(c, rows))
        self.assertTrue(self.Q.k23_acceptance(c, rows)[0])
        extra = os.path.join(self.dirs[1], "ns", "m", "t", "run", "events.out.tfevents.2.host")
        open(extra, "wb").write(b"x")                                  # new input file
        self.assertFalse(self.Q.k23_acceptance(c, rows)[0])
        os.remove(extra)
        self.assertTrue(self.Q.k23_acceptance(c, rows)[0])
        os.remove(os.path.join(self.dirs[2], "ns", "m", "t", "run", "events.out.tfevents.1.host"))   # missing kind
        ok, why = self.Q.k23_acceptance(c, rows)
        self.assertFalse(ok)
        self.assertIn("incomplete", why)
        json.dump({"decision": "A", "inputs": inputs}, open(os.path.join(c.out, self.Q.K23_ACCEPT_FILE), "w"))
        self.assertIn("lacks", self.Q.k23_acceptance(c, rows)[1])     # numbers missing
        open(os.path.join(self.dirs[2], "ns", "m", "t", "run", "events.out.tfevents.1.host"), "wb").write(b"tb2")
        inputs = self.Q.k23_inputs(c, rows)
        self.write_accept(c, inputs)
        self.assertTrue(self.Q.k23_acceptance(c, rows)[0])
        self.write_accept(c, inputs, accepted=False)                   # a recorded rejection does not pass
        self.assertIn("affirmative", self.Q.k23_acceptance(c, rows)[1])
        json.dump({"decision": "accept", "k2": {"x": 1}, "k3": {"x": 1}, "inputs": inputs},
                  open(os.path.join(c.out, self.Q.K23_ACCEPT_FILE), "w"))
        self.assertFalse(self.Q.k23_acceptance(c, rows)[0])            # free-form decision, no values
        self.write_accept(c, inputs, k2_d=1.0e-3)                      # stale K2 number
        self.assertIn("differ from the current result", self.Q.k23_acceptance(c, rows)[1])
        self.write_accept(c, inputs, k2_d=float("nan"))                # NaN never equals
        self.assertFalse(self.Q.k23_acceptance(c, rows)[0])
        self.write_accept(c, inputs)
        a = json.load(open(os.path.join(c.out, self.Q.K23_ACCEPT_FILE)))
        a["k2"]["accepted_values"]["pass"] = 0                         # pass must be a JSON boolean
        json.dump(a, open(os.path.join(c.out, self.Q.K23_ACCEPT_FILE), "w"))
        self.assertFalse(self.Q.k23_acceptance(c, rows)[0])
        self.write_accept(c, inputs)
        os.remove(os.path.join(c.out, "checks", "K3.json"))            # current result missing
        self.assertFalse(self.Q.k23_acceptance(c, rows)[0])

    def test_check_removes_stale_result(self):
        c = self.Q.Ctx()
        os.makedirs(os.path.join(c.out, "checks"))
        os.makedirs(os.path.join(c.out, "logs"))
        stale = os.path.join(c.out, "checks", "K2.json")
        json.dump({"pass": True}, open(stale, "w"))
        orig = self.Q.call
        self.Q.call = lambda x, log: 1                                 # the check crashes before writing
        try:
            self.assertFalse(self.Q.check(c, ["k2"], "K2"))
        finally:
            self.Q.call = orig
        self.assertFalse(os.path.exists(stale))

    def test_gate(self):
        c = self.Q.Ctx()
        PL, rows = c.plan_rows()
        self.make_runs(c, rows)
        self.write_results(c)
        os.makedirs(os.path.join(c.out, "logs"), exist_ok=True)
        verdict = {}
        orig = self.Q.check
        self.Q.check = lambda c_, args, name: verdict[name]
        try:
            verdict.update(K2=False, K3=True, R0=True)
            with self.assertRaises(SystemExit) as e:                   # failed K2, no acceptance: stop
                self.Q.segment_gates(c, "s03", rows, False)
            self.assertEqual(e.exception.code, 3)
            self.write_accept(c, self.Q.k23_inputs(c, rows))
            self.Q.segment_gates(c, "s03", rows, False)                # accepted
            rec = json.load(open(os.path.join(c.out, "checks", "K23_acceptance.json")))
            self.assertTrue(rec["accepted"])
            self.assertFalse(rec["k2_pass"])
            verdict.update(R0=False)
            with self.assertRaises(SystemExit):                        # R0 is still required
                self.Q.segment_gates(c, "s03", rows, False)
            verdict.update(K2=True, K3=True, R0=True)
            os.remove(os.path.join(c.out, self.Q.K23_ACCEPT_FILE))
            self.Q.segment_gates(c, "s03", rows, False)                # passing K2/K3 need no acceptance
        finally:
            self.Q.check = orig


class MakeK2(unittest.TestCase):
    def test_rule(self):
        spec = importlib.util.spec_from_file_location("wp4v2_make_k2", os.path.join(os.path.dirname(QUEUE), "make_k2.py"))
        K = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(K)
        self.assertTrue(K.k2_ok("h", "h", []))
        self.assertTrue(K.k2_ok("h", "g", ["sparse_pc.ply"]))         # ply-only difference: accepted (hash covers the ply)
        self.assertFalse(K.k2_ok("h", "h", ["pert.npz"]))              # equal hash but other files differ: stop
        self.assertFalse(K.k2_ok("h", "g", []))
        self.assertFalse(K.k2_ok("h", "g", ["sparse_pc.ply", "transforms.json"]))

    def _k2(self):
        spec = importlib.util.spec_from_file_location("wp4v2_make_k2", os.path.join(os.path.dirname(QUEUE), "make_k2.py"))
        K = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(K)
        return K

    def _pair(self, man_a, man_b, extra_a=None, extra_b=None):
        """two condition folders with the same data files, the given manifests (dicts written as WP2 does: indent 1)
        and optional extra/changed files."""
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root)
        dirs = []
        for name, man, extra in (("a", man_a, extra_a), ("b", man_b, extra_b)):
            d = os.path.join(root, name)
            os.makedirs(os.path.join(d, "rgb"))
            files = {"pert.npz": b"P", "pert_stats.json": b"{}", "sparse_pc.ply": b"ply", "transforms.json": b"{\"t\": 1}",
                     "rgb/0001.png": b"png"}
            files.update(extra or {})
            for f, data in files.items():
                with open(os.path.join(d, f), "wb") as fh:
                    fh.write(data)
            if man is not None:
                with open(os.path.join(d, "CONDITION_MANIFEST.json"), "w", newline="") as fh:
                    if isinstance(man, str):
                        fh.write(man)
                    else:
                        json.dump(man, fh, indent=1)
                        fh.write("\n")
            dirs.append(d)
        return dirs

    def test_manifest_build_keys(self):
        """s06 fix (bundle 20261214e): two builds differing only in the manifest's top-level `created`/`wall_s` pass;
        any other manifest key or any other file difference fails."""
        K = self._k2()
        base = {"name": "fr1_pose_rot_7p34deg_k2", "k": 2, "files_sha256": {"pert.npz": "aa"}, "host": "forge",
                "created": "2026-12-15T08:57:19+0100", "wall_s": 10.85}
        later = dict(base, created="2026-12-15T08:57:30+0100", wall_s=10.68)
        a, b = self._pair(base, later)
        diff, ignored = K.different_files(a, b)
        self.assertEqual(diff, [])
        self.assertEqual(sorted(ignored), ["created", "wall_s"])
        self.assertTrue(K.k2_ok("h", "h", diff))
        a, b = self._pair(base, dict(base))                                   # identical builds
        self.assertEqual(K.different_files(a, b), ([], {}))
        for key, value in (("k", 3), ("host", "other"), ("files_sha256", {"pert.npz": "bb"}), ("name", "x")):
            a, b = self._pair(base, dict(later, **{key: value}))             # another manifest key differs: fail
            diff, _ = K.different_files(a, b)
            self.assertEqual(diff, ["CONDITION_MANIFEST.json"], key)
            self.assertFalse(K.k2_ok("h", "h", diff), key)
        a, b = self._pair(base, dict(later, extra_key=1))                     # key only in one manifest: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        nested = dict(base, files_sha256={"pert.npz": "aa", "wall_s": 1})
        a, b = self._pair(nested, dict(later, files_sha256={"pert.npz": "aa", "wall_s": 2}))   # only top-level keys ignored
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": 2, "created": "x"}', '{"k": 2.0, "created": "y"}')         # number literal differs: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": 2, "created": "x"}', '{"k": "2", "created": "y"}')         # string vs number: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": 1, "created": "x"}', '{"k": {"\\u0000literal": "1"}, "created": "y"}')   # no collisions
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": 2, "n": 1, "created": "x"}', '{"n": 1, "k": 2, "created": "y"}')   # key order: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": 1, "k": 2, "created": "x"}', '{"k": 3, "k": 2, "created": "y"}')   # duplicate keys kept
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": NaN, "created": "x"}', '{"k": NaN, "created": "y"}')       # non-JSON constant: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": [1, 2.50], "created": "x"}', '{"k": [1,2.50], "created": "y"}')     # whitespace: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": 1,\n "created": "x"}', '{"k": 1,\r\n "created": "y"}')          # CRLF vs LF: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": "a", "created": "x"}', '{"k": "\\u0061", "created": "y"}')     # escape spelling: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": "a", "created": "x"}', '{"\\u006b": "a", "created": "y"}')     # key spelling: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('{"k": {"x": 1}, "created": "x", "wall_s": [1, {"a": 2}]}',
                          '{"k": {"x": 1}, "created": "a longer value", "wall_s": 12.75}')   # any value of the two keys
        self.assertEqual(K.different_files(a, b), ([], {"created": ["x", "a longer value"], "wall_s": [[1, {"a": 2}], 12.75]}))
        a, b = self._pair('{"k": 1, "created": "x"} trailing', '{"k": 1, "created": "y"} trailing')  # not JSON: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair('[1]', '[1]')                                                      # not an object: fail
        self.assertIsNone(K.manifest_without_build_keys(os.path.join(a, "CONDITION_MANIFEST.json")))
        a, b = self._pair("not json", "not json either")
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        a, b = self._pair(base, None)                                         # manifest missing in one build: fail
        self.assertEqual(K.different_files(a, b)[0], ["CONDITION_MANIFEST.json"])
        for f in ("pert.npz", "transforms.json", "rgb/0001.png"):             # another file differs: fail
            a, b = self._pair(base, later, extra_b={f: b"changed"})
            diff, _ = K.different_files(a, b)
            self.assertEqual(diff, [f])
            self.assertFalse(K.k2_ok("h", "h", diff), f)
        a, b = self._pair(base, later, extra_b={"new_file.txt": b"x"})        # extra file in one build: fail
        self.assertEqual(K.different_files(a, b)[0], ["new_file.txt"])
        a, b = self._pair(base, later, extra_b={"sparse_pc.ply": b"ply2"})    # ply-only exception unchanged
        diff, _ = K.different_files(a, b)
        self.assertEqual(diff, ["sparse_pc.ply"])
        self.assertTrue(K.k2_ok("h", "g", diff))
        a, b = self._pair(base, dict(later, k=3), extra_b={"sparse_pc.ply": b"ply2"})       # ply + manifest key: fail
        diff, _ = K.different_files(a, b)
        self.assertEqual(diff, ["CONDITION_MANIFEST.json", "sparse_pc.ply"])
        self.assertFalse(K.k2_ok("h", "g", diff))


class NoStdlibShadowing(unittest.TestCase):
    """s03 fix (bundle 20261214b): every job runs with cwd = formal_v2 (`python -m ...` puts the cwd first on sys.path)
    and the repo on PYTHONPATH, so no module name there may equal a stdlib module (formal_v2/queue.py broke `import torch`)."""

    def stdlib_names(self):
        import sysconfig
        import pkgutil
        dirs = {sysconfig.get_paths()["stdlib"], sysconfig.get_paths()["platstdlib"]}
        dirs |= {os.path.join(d, "lib-dynload") for d in list(dirs)}
        return {m.name for m in pkgutil.iter_modules([d for d in dirs if os.path.isdir(d)])} | set(sys.builtin_module_names)

    def local_names(self, d):
        out = set()
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if f.endswith(".py"):
                out.add(f[:-3])
            elif os.path.isdir(p) and os.path.exists(os.path.join(p, "__init__.py")):
                out.add(f)
        return out

    def test_no_clash(self):
        std = self.stdlib_names()
        self.assertIn("queue", std)                                    # the check itself sees the stdlib
        for d in (os.path.dirname(QUEUE), HERE):
            clash = sorted(self.local_names(d) & std)
            self.assertEqual(clash, [], "%s shadows stdlib modules: %s" % (d, clash))

    def test_import_queue_from_formal_v2(self):
        import subprocess
        import sysconfig
        p = subprocess.run([sys.executable, "-c", "import queue; print(queue.__file__)"], cwd=os.path.dirname(QUEUE),
                           env=dict(os.environ, PYTHONPATH=HERE), stdout=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(p.returncode, 0)
        self.assertTrue(os.path.realpath(p.stdout.strip()).startswith(os.path.realpath(sysconfig.get_paths()["stdlib"])),
                        p.stdout)


if __name__ == "__main__":
    unittest.main()
