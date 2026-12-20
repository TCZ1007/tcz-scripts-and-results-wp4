"""WP4 v3 N1 access checker on synthetic strace logs (known answers): PASS on a clean log, FAIL on each deny pattern,
on a path outside the binds, a truncated path, a missing executable, an strace error, a planted symlink, an incomplete or
malformed log, unmatched unfinished / resumed calls, a cwd change, a second dirfd, and the masked access directory;
and the sandbox's refusals (no extra input bind without a probe, output folder confined and new)."""
from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from robust3dgs.v3 import check_access as CA

ENV = "/home/u/miniforge3/envs/e"
CODE = "/home/u/ws/wp4v3/code/b"
RUN = "/home/u/ws/vamr/wp4v2/outputs/fr1/runs/fr1_clean_k1_H"
OUT = "/home/u/ws/vamr/wp4v3/outputs/exp1/fr1/fr1_clean_k1_H"
EXE = ENV + "/bin/python"


def binds(extra_inputs=()):
    b = [{"path": "/usr", "kind": "ro-bind", "role": "system"}, {"path": "/bin", "kind": "symlink", "role": "system"},
         {"path": "/dev", "kind": "dev-bind", "role": "system"}, {"path": "/proc", "kind": "proc", "role": "system"},
         {"path": "/tmp", "kind": "tmpfs", "role": "system"}, {"path": "/home/u", "kind": "tmpfs", "role": "home"},
         {"path": ENV, "kind": "ro-bind", "role": "env"}, {"path": CODE, "kind": "ro-bind", "role": "code"},
         {"path": RUN + "/v2rec/cameras", "kind": "ro-bind", "role": "input"},
         {"path": RUN + "/ns/fr1_clean_k1_H/robust-splatfacto/run/config.yml", "kind": "ro-bind", "role": "input"},
         {"path": RUN + "/slim.ckpt", "kind": "ro-bind", "role": "input"},
         {"path": OUT, "kind": "bind", "role": "output"},
         {"path": OUT + "/access", "kind": "tmpfs-ro", "role": "masked"}]
    b += [{"path": p, "kind": "ro-bind", "role": "input"} for p in extra_inputs]
    return {"binds": b, "cwd": OUT, "expected_exe": EXE}


CLEAN = """\
100 execve("%(exe)s", ["%(exe)s", "-m", "robust3dgs.v3.exp1_estimate"], 0x7ffd /* 12 vars */) = 0
100 openat(AT_FDCWD, "/usr/lib/x86_64-linux-gnu/libc.so.6", O_RDONLY|O_CLOEXEC) = 3</usr/lib/x86_64-linux-gnu/libc.so.6>
100 newfstatat(AT_FDCWD, "/home/u", {st_mode=S_IFDIR|0755, st_size=60, ...}, 0) = 0
100 newfstatat(AT_FDCWD, "/home/u/ws/vamr/wp4v2/outputs", {st_mode=S_IFDIR|0755, st_size=60, ...}, 0) = 0
100 openat(AT_FDCWD, "%(env)s/lib/python3.8/os.py", O_RDONLY|O_CLOEXEC) = 3<%(env)s/lib/python3.8/os.py>
100 readlink("/proc/self/exe", "%(env)s/bin/python3.8", 4096) = 40
100 openat(AT_FDCWD, "%(run)s/v2rec/cameras/step-030000.npz", O_RDONLY|O_CLOEXEC) = 3<%(run)s/v2rec/cameras/step-030000.npz>
100 openat(3<%(code)s/Towards_Robuster_3DGS>, "robust3dgs/v3/exp1_math.py", O_RDONLY) = 4<%(code)s/Towards_Robuster_3DGS/robust3dgs/v3/exp1_math.py>
101 openat(AT_FDCWD, "A_U.json.tmp", O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0666 <unfinished ...>
101 <... openat resumed>) = 5<%(out)s/A_U.json.tmp>
100 stat("/tmp/x", 0x7ffe) = -1 ENOENT (No such file or directory)
""" % {"exe": EXE, "env": ENV, "run": RUN, "code": CODE, "out": OUT}
EXIT = "101 +++ exited with 0 +++\n102 +++ exited with 0 +++\n100 +++ exited with 0 +++\n"   # every pid exits, leader last


class TestChecker(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v3chk_"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_log(self, text, b=None, deny=("1305031453.359684.png",), expected_exit=0):
        p = self.tmp / "strace.log"
        p.write_text(text)
        return CA.check(p, b or binds(), set(deny), expected_exit=expected_exit)

    def test_clean_pass(self):
        r = self.run_log(CLEAN + EXIT)
        self.assertTrue(r["pass"], r["violations"])
        self.assertTrue(r["expected_exe_seen"])

    def assertFail(self, line, reason_part):
        r = self.run_log(CLEAN + line + EXIT)                     # inserted before the final exit line
        self.assertFalse(r["pass"])
        self.assertTrue(any(reason_part in v.get("reason", "") for v in r["violations"]), r["violations"])

    def assertPass(self, line):
        r = self.run_log(CLEAN + line + EXIT)
        self.assertTrue(r["pass"], r["violations"])

    def test_deny_patterns_even_if_failed(self):
        root = "/home/u/ws/vamr/wp4v2/outputs/vamr/wp2v2/data/fr1_desk"
        cases = {root + "/norm.json": "norm.json", root + "/split.json": "split.json",
                 root + "/conditions/fr1_pose_rot_7p34deg_k1/pert.npz": "pert.npz",
                 root + "/conditions/c/pert_stats.json": "pert_stats.json",
                 root + "/conditions/c/CONDITION_MANIFEST.json": "CONDITION_MANIFEST.json",
                 "/data/tum/groundtruth.txt": "groundtruth", "/home/u/ws/vamr/wp4v3/data/pkg/fr1/c/score/G.npz": "/score/",
                 RUN + "/sealed_v2/test_record.json": "sealed", "/home/u/ws/vamr/wp2v2/x": "wp2v2",
                 "/home/u/ws/vamr/wp4v2/outputs/fr1/runs/fr1_clean_k1_H/eval_v2/val_metrics.json": "wp4v2/outputs"}
        for path, pat in cases.items():
            self.assertFail('100 openat(AT_FDCWD, "%s", O_RDONLY) = -1 ENOENT (No such file or directory)\n' % path, pat)

    def test_val_test_frame_name(self):
        self.assertFail('100 openat(AT_FDCWD, "/tmp/1305031453.359684.png", O_RDONLY) = -1 ENOENT (x)\n', "frame name")

    def test_outside_binds(self):
        self.assertFail('100 openat(AT_FDCWD, "/home/u/.cache/neutral.bin", O_RDONLY) = -1 ENOENT (x)\n', "outside")
        self.assertFail('100 newfstatat(AT_FDCWD, "/data/vamr", 0x1, 0) = -1 ENOENT (x)\n', "outside")
        self.assertFail('100 openat(AT_FDCWD, "%s/../../eval_v2/x.json", O_RDONLY) = -1 ENOENT (x)\n' % (RUN + "/v2rec"), "outside")

    def test_relative_resolution(self):
        # relative to the cwd (the output folder) -> allowed; relative to a dirfd outside -> violation
        self.assertPass('100 openat(AT_FDCWD, "A_T.json", O_RDONLY) = 3<%s/A_T.json>\n' % OUT)
        self.assertFail('100 openat(3</etc>, "../home/u/.ssh/id", O_RDONLY) = -1 ENOENT (x)\n', "outside")
        self.assertFail('100 chdir("/home/u/.cache") = 0\n', "outside")         # the chdir target itself is checked

    def test_cwd_change_makes_relative_paths_fail(self):
        # after any successful chdir / fchdir the per-pid cwd is unknown: a relative path without dirfd annotation fails
        self.assertFail('100 chdir("%s") = 0\n102 stat("A_T.json", 0x1) = 0\n' % OUT, "cwd unknown")
        self.assertFail('100 fchdir(3<%s>) = 0\n101 openat(AT_FDCWD, "x", O_RDONLY) = -1 ENOENT (x)\n' % OUT, "cwd unknown")
        # with the annotation strace prints (AT_FDCWD</cwd>) the path is still resolved exactly
        self.assertPass('100 chdir("%s") = 0\n101 openat(AT_FDCWD<%s>, "A_T.json", O_RDONLY) = -1 ENOENT (x)\n' % (OUT, OUT))
        self.assertPass('100 chdir("%s") = -1 ENOENT (x)\n100 stat("A_T.json", 0x1) = 0\n' % OUT)   # failed chdir

    def test_second_dirfd(self):
        self.assertFail('100 renameat(3<%s>, "a", 4</home/u/.cache>, "b") = 0\n' % OUT, "outside")
        self.assertFail('100 renameat2(AT_FDCWD<%s>, "a", 4<%s>, "../../../../wp2v2/x", 0) = 0\n' % (OUT, OUT), "wp2v2")
        self.assertPass('100 renameat(3<%s>, "a.tmp", 3<%s>, "a") = 0\n' % (OUT, OUT))

    def test_completeness(self):
        r = self.run_log(CLEAN)                                        # no exit line of the first pid
        self.assertFalse(r["pass"])
        self.assertTrue(any("incomplete" in v["reason"] for v in r["violations"]), r["violations"])
        r = self.run_log(CLEAN + EXIT + '100 stat("/tmp/y", 0x1) = 0\n')   # exit not the last line
        self.assertFalse(r["pass"])
        r = self.run_log(CLEAN + EXIT, expected_exit=3)                # exit code differs from the command's
        self.assertFalse(r["pass"])
        self.assertTrue(any("exit" in v["reason"] for v in r["violations"]))
        r = self.run_log('100 stat("/tmp/y", 0x1) = 0\n' + CLEAN + EXIT)   # does not start with the execve
        self.assertFalse(r["pass"])
        self.assertTrue(any("start" in v["reason"] for v in r["violations"]))
        r = self.run_log(CLEAN + "100 +++ killed by SIGKILL +++\n", expected_exit=-9)
        self.assertFalse(r["pass"])

    def test_every_pid_exits_and_line_one(self):
        r = self.run_log(CLEAN + '106 stat("/usr/x", 0x1) = 0\n' + EXIT)            # pid 106 never exits
        self.assertFalse(r["pass"])
        self.assertTrue(any("106 has no exit" in v["reason"] for v in r["violations"]), r["violations"])
        self.assertPass('106 stat("/usr/x", 0x1) = 0\n106 +++ exited with 0 +++\n')
        r = self.run_log("100 --- SIGCHLD {si_signo=SIGCHLD} ---\n" + CLEAN + EXIT)   # signal line before the execve
        self.assertFalse(r["pass"])
        self.assertTrue(any("line 1" in v["reason"] for v in r["violations"]), r["violations"])

    def test_forbidden_calls(self):
        for line in ('100 io_uring_setup(4, {flags=0, sq_entries=4}) = 5<anon_inode:[io_uring]>\n',
                     '100 io_uring_setup(4, 0x7ffd) = -1 EPERM (Operation not permitted)\n',
                     '100 io_uring_enter(5<anon_inode:[io_uring]>, 1, 0, 0, NULL, 8) = 1\n',
                     '100 open_by_handle_at(3</usr>, {handle_bytes=8}, O_RDONLY) = -1 EPERM (x)\n',
                     '100 recvmsg(3<socket:[1]>, {msg_name=NULL}, 0) = 1\n'):
            self.assertFail(line, "forbidden call")

    def test_malformed_lines(self):
        self.assertFail("hello world\n", "unparsed")
        self.assertFail("100 openat(AT_FDCWD, \"/usr/x\", O_RDONLY\n", "unparsed")      # cut line
        self.assertFail("100 stat(\"/usr/a\x00b\", 0x1) = 0\n", "NUL")
        self.assertFail("102 <... openat resumed>) = 3</usr/x>\n", "without its start")
        self.assertFail('107 openat(AT_FDCWD, "/usr/x", O_RDONLY <unfinished ...>\n', "never resumed")
        # an unfinished call ended by its thread's exit is normal (exit_group of another thread)
        self.assertPass('104 openat(AT_FDCWD, "/usr/x", O_RDONLY <unfinished ...>\n104 +++ exited with 0 +++\n')
        # ... but its printed arguments are still checked
        self.assertFail('105 openat(AT_FDCWD, "/data/x/norm.json", O_RDONLY <unfinished ...>\n105 +++ exited with 0 +++\n', "norm.json")
        self.assertPass('100 --- SIGCHLD {si_signo=SIGCHLD, si_code=CLD_EXITED, si_pid=8} ---\n')

    def test_eval_records_and_masked_dir(self):
        self.assertFail('100 openat(AT_FDCWD, "%s/eval_v3/val_record.json", O_RDONLY) = -1 ENOENT (x)\n' % OUT, "eval_v3")
        self.assertFail('100 openat(AT_FDCWD, "/tmp/eval_v2/val_metrics.json", O_RDONLY) = -1 ENOENT (x)\n', "eval_v2")
        self.assertFail('100 openat(AT_FDCWD, "%s/access/strace.log", O_WRONLY) = -1 EROFS (x)\n' % OUT, "masked")

    def test_at_fdcwd_annotation(self):
        """strace -y prints AT_FDCWD</cwd>: relative paths resolve against it and the cwd itself is checked"""
        self.assertPass('100 openat(AT_FDCWD<%s>, "A_R.npy", O_RDONLY) = 3<%s/A_R.npy>\n' % (OUT, OUT))
        self.assertFail('100 openat(AT_FDCWD</home/u/.cache>, "x.bin", O_RDONLY) = -1 ENOENT (x)\n', "outside")
        self.assertFail('100 openat(AT_FDCWD</data/tum>, "groundtruth.txt", O_RDONLY) = -1 ENOENT (x)\n', "groundtruth")

    def test_descriptor_path_checked(self):
        self.assertFail('100 openat(AT_FDCWD, "%s/link", O_RDONLY) = 3</home/u/ws/x/split.json>\n' % OUT, "split.json")

    def test_truncated(self):
        self.assertFail('100 openat(AT_FDCWD, "/usr/lib/abc"..., O_RDONLY) = 3\n', "truncated")

    def test_missing_exe_and_empty(self):
        r = self.run_log(CLEAN.replace("execve", "execvX") + EXIT)
        self.assertFalse(r["pass"])
        p = self.tmp / "empty.log"
        p.write_text("")
        self.assertFalse(CA.check(p, binds(), set())["pass"])
        self.assertFalse(CA.check(self.tmp / "nope.log", binds(), set())["pass"])

    def test_strace_error_line(self):
        self.assertFail("strace: Process 7 attached\n", "strace error")

    def test_symlink_in_input(self):
        d = self.tmp / "inp"
        d.mkdir()
        (d / "real.bin").write_bytes(b"x")
        r = self.run_log(CLEAN + EXIT, binds([str(d)]))
        self.assertTrue(r["pass"], r["violations"])
        os.symlink("/etc/hostname", str(d / "link.bin"))
        r = self.run_log(CLEAN + EXIT, binds([str(d)]))
        self.assertFalse(r["pass"])
        self.assertTrue(any("symlink" in v["reason"] for v in r["violations"]))

    def test_split_names(self):
        p = self.tmp / "split.json"
        p.write_text('{"frames": [{"split": "train", "rgb": "rgb/1.png", "depth": "depth/1.png"}, '
                     '{"split": "val", "rgb": "rgb/2.png", "depth": "depth/2b.png"}, '
                     '{"split": "test", "rgb": "rgb/3.png", "depth": "depth/3b.png"}]}')
        self.assertEqual(CA.split_frame_names(str(p)), {"2.png", "2b.png", "3.png", "3b.png"})


class TestSandboxRefusals(unittest.TestCase):
    """sandbox.pest refuses before creating any state: extra input binds without a probe, an output folder outside the
    allowed roots, an existing non-empty output folder."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="v3sbx_"))           # under TMPDIR = wp4v3 outputs on tool

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def pest(self, out, *extra):
        from robust3dgs.v3 import sandbox as SB

        return SB.main(["pest", "--run-dir", "/nonexistent/run", "--out-dir", str(out), "--method", "H",
                        "--deny-split-json", "/nonexistent/split.json", "--expect-names-sha256", "0" * 64,
                        "--expect-ckpt-sha256", "0" * 64] + list(extra))

    def test_refusals(self):
        out = self.tmp / "o1"
        self.assertEqual(self.pest(out, "--extra-ro", str(self.tmp)), 2)
        self.assertFalse(out.exists())
        self.assertEqual(self.pest(Path("/tmp/wp4v3_not_allowed/o")), 2)
        self.assertFalse(Path("/tmp/wp4v3_not_allowed").exists())
        full = self.tmp / "o2"
        full.mkdir()
        (full / "planted.bin").write_bytes(b"x")
        self.assertEqual(self.pest(full), 2)
        self.assertEqual(sorted(p.name for p in full.iterdir()), ["planted.bin"])


if __name__ == "__main__":
    unittest.main()
