"""s05 regression test (bundle d): the P-map inner process must start ns-train without changing its working directory.

Bundle c ran ns-train with subprocess.run(..., cwd=<run dir>): inside the sandbox (bwrap --chdir <run dir>) that is a
no-op chdir, but the N1 checker (check_access.py) fails closed on every relative path after any successful chdir /
fchdir, so every P-map run failed its access check (s05 report).  Checked twice: statically (no cwd= keyword in any
subprocess call of pmap_inner.py, no os.chdir / os.fchdir) and by running main() with subprocess.run mocked (CPU only).
"""
from __future__ import annotations

import ast
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robust3dgs.v3 import pmap_inner as PI

SRC = Path(PI.__file__)


class TestNoCwdStatic(unittest.TestCase):
    def test_no_cwd_keyword_and_no_chdir(self):
        tree = ast.parse(SRC.read_text())
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        sub = [c for c in calls if isinstance(c.func, ast.Attribute) and isinstance(c.func.value, ast.Name)
               and c.func.value.id == "subprocess"]
        self.assertTrue(sub, "pmap_inner.py starts ns-train through subprocess")
        for c in sub:
            self.assertNotIn("cwd", [k.arg for k in c.keywords], "subprocess.%s with cwd= (line %d)" % (c.func.attr, c.lineno))
        chdir = [c for c in calls if isinstance(c.func, ast.Attribute) and c.func.attr in ("chdir", "fchdir")]
        self.assertEqual(chdir, [], "os.chdir / os.fchdir in pmap_inner.py")


class TestNoCwdMock(unittest.TestCase):
    def test_main_runs_command_without_cwd(self):
        with tempfile.TemporaryDirectory() as td:
            rdir = Path(td) / "run"
            rdir.mkdir()
            spec = {"run_id": "mock_run", "run_dir": str(rdir), "command": ["true"], "max_iters": 300,
                    "pkg": str(Path(td) / "pkg"), "pose_opt": False, "lock_first_frame": False, "method": "frozen",
                    "scene": "fr1", "k": 3}
            (rdir / "pmap_spec.json").write_text(json.dumps(spec))
            seen = []

            def fake_run(cmd, *args, **kwargs):
                seen.append((list(cmd), dict(kwargs)))
                return mock.Mock(returncode=1)                      # training "fails": no post-processing needed

            with mock.patch.object(PI.subprocess, "run", side_effect=fake_run):
                rc = PI.main(["--spec", str(rdir / "pmap_spec.json")])
            self.assertEqual(len(seen), 1)
            self.assertEqual(seen[0][0], ["true"])
            self.assertNotIn("cwd", seen[0][1])
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads((rdir / "pmap_result.json").read_text())["train_exit"], 1)


if __name__ == "__main__":
    unittest.main()
