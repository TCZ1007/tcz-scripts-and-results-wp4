"""N1 input isolation: run a method process (here P-est) in an empty-root bwrap sandbox under strace, then check the
access log (check_access.py).

    python -m robust3dgs.v3.sandbox pest --run-dir <historical run> --out-dir <A-file folder> --method fixed|H|HE
        --deny-split-json <scene split.json> --expect-names-sha256 H --expect-ckpt-sha256 H
        [--probe <path>] [--extra-ro <path> ...]

Sandbox (DECISIONS N1): ``bwrap --unshare-all --die-with-parent --new-session`` with an empty root; read-only binds of the
system trees /usr, /etc, /sys (and /bin, /sbin, /lib, /lib64 as on the host: symlinks into usr/ on tool), ``--dev-bind
/dev /dev``, ``--proc /proc``, fresh ``--tmpfs /tmp`` and ``--tmpfs $HOME``; then read-only: the conda env directory
(sys.prefix of the launching interpreter), the v3 code bundle, and P-est's inputs only: <run>/v2rec/cameras/, the run's
config.yml and slim.ckpt; read-write: the output folder only (XDG_CACHE_HOME, TORCH_HOME, MPLCONFIGDIR inside it).
Inside, the command runs under ``strace -f -y -s 4096 --seccomp-bpf -e trace=%file,<FORBIDDEN_CALLS>`` (file access
without a pathname call -- io_uring, open_by_handle_at, descriptor passing by recvmsg -- is traced and forbidden for
P-est: the checker FAILs on any of these calls, attempted or not), which writes the log
``<out>/access/strace.log`` through an inherited descriptor (``-o /proc/self/fd/N``; the host opens the file before the
sandbox starts): inside, ``<out>/access`` is masked by an empty read-only tmpfs, and the traced command is started as
``/usr/bin/sh -c 'exec N>&- && exec <command>'`` so that the traced processes hold no descriptor of the log (stdin is
/dev/null; only stdout / stderr pipes and N are passed).  -s 4096 so that no path is truncated (a truncated path fails).
The environment is cleared and set explicitly (PATH, HOME, PYTHONPATH = bundle, PYTHONNOUSERSITE,
PYTHONDONTWRITEBYTECODE, CUDA_VISIBLE_DEVICES='' for P-est).
The output folder must lie under an allowed output root (WP4V3_OUT_ROOTS, default the wp4v3 outputs) and be new or empty;
``--extra-ro`` (an extra read-only input bind) is accepted only with ``--probe`` (negative control g).
Records <out>/access/binds.json (binds with roles, env, command lines), stdout/stderr and check.json (checker verdict, with
the command's exit code as the expected exit of the traced launcher).
Exit: the command's exit code if non-zero, else 0 if the checker passes, 7 if it fails.  ``--probe <path>`` runs
robust3dgs.v3.probe_open on <path> instead of the estimator (negative controls); ``--probe-fds`` runs
robust3dgs.v3.probe_fds (no inherited descriptor, empty stdin).
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

from robust3dgs.v3 import check_access as CA

SYSTEM_RO = ("/usr", "/etc", "/sys")
SYSTEM_MAYBE_LINK = ("/bin", "/sbin", "/lib", "/lib64")
BWRAP = "/usr/bin/bwrap"
STRACE = "/usr/bin/strace"
FORBIDDEN_CALLS = ("io_uring_setup", "io_uring_enter", "io_uring_register", "open_by_handle_at", "recvmsg", "recvmmsg")
STRACE_ARGS = ["-f", "-y", "-s", "4096", "--seccomp-bpf", "-e", "trace=%file," + ",".join(FORBIDDEN_CALLS)]
LAUNCHER = "/usr/bin/sh"
OUT_ROOTS_DEFAULT = "/home/ryan/ws/vamr/wp4v3/outputs:/data/vamr/wp4v3/outputs"


def bundle_root() -> Path:
    """<bundle>/ (parent of Towards_Robuster_3DGS)."""
    return Path(__file__).resolve().parents[3]


def system_binds():
    args, rec = [], []
    for p in SYSTEM_RO:
        args += ["--ro-bind", p, p]
        rec.append({"path": p, "kind": "ro-bind", "role": "system"})
    for p in SYSTEM_MAYBE_LINK:
        if os.path.islink(p):
            tgt = os.readlink(p)
            args += ["--symlink", tgt, p]
            rec.append({"path": p, "kind": "symlink", "target": tgt, "role": "system"})
        elif os.path.isdir(p):
            args += ["--ro-bind", p, p]
            rec.append({"path": p, "kind": "ro-bind", "role": "system"})
    return args, rec


def build(ro, rw, cwd, env, cmd, access_dir, home, log_fd):
    """bwrap + strace argv and the binds record.  ro: [(path, role)], rw: [path]; access_dir is masked inside; the
    strace log goes to the inherited descriptor log_fd, which the launcher closes before the command starts."""
    sargs, srec = system_binds()
    args = [BWRAP, "--unshare-all", "--die-with-parent", "--new-session"] + sargs
    args += ["--dev-bind", "/dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", home]
    rec = list(srec) + [{"path": "/dev", "kind": "dev-bind", "role": "system"}, {"path": "/proc", "kind": "proc", "role": "system"},
                        {"path": "/tmp", "kind": "tmpfs", "role": "system"}, {"path": home, "kind": "tmpfs", "role": "home"}]
    for p, role in ro:
        args += ["--ro-bind", str(p), str(p)]
        rec.append({"path": str(p), "kind": "ro-bind", "role": role})
    for p in rw:
        args += ["--bind", str(p), str(p)]
        rec.append({"path": str(p), "kind": "bind", "role": "output"})
    args += ["--tmpfs", str(access_dir), "--remount-ro", str(access_dir)]
    rec.append({"path": str(access_dir), "kind": "tmpfs-ro", "role": "masked"})
    args += ["--chdir", str(cwd), "--clearenv"]
    for k, v in env.items():
        args += ["--setenv", k, v]
    log = str(Path(access_dir) / "strace.log")
    launcher = [LAUNCHER, "-c", "exec %d>&- && exec %s" % (log_fd, shlex.join(list(cmd)))]
    full = args + [STRACE] + STRACE_ARGS + ["-o", "/proc/self/fd/%d" % log_fd, "--"] + launcher
    return full, rec, log


def pest(a) -> int:
    run = Path(a.run_dir)                     # kept as given (not resolved): the in-sandbox path equals it
    out = Path(a.out_dir)
    probing = bool(a.probe or a.probe_fds or a.probe_uring)
    if not probing and not (a.expect_names_sha256 and a.expect_ckpt_sha256):     # before any output state is created
        print("refused: P-est needs --expect-names-sha256 and --expect-ckpt-sha256 (inventory)", file=sys.stderr)
        return 2
    if a.extra_ro and not probing:
        print("refused: --extra-ro is for negative-control probes only", file=sys.stderr)
        return 2
    roots = [Path(r).resolve() for r in os.environ.get("WP4V3_OUT_ROOTS", OUT_ROOTS_DEFAULT).split(":") if r]
    if not any(str(out.resolve()).startswith(str(r) + os.sep) for r in roots):
        print("refused: --out-dir %s is not under an allowed output root %s" % (out, roots), file=sys.stderr)
        return 2
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        print("refused: --out-dir %s exists and is not empty (one sandbox run per new folder)" % out, file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    acc = out / "access"
    acc.mkdir()
    cfgs = sorted(run.glob("ns/*/*/run/config.yml"))
    if len(cfgs) != 1:
        raise SystemExit("expected one config.yml under %s/ns" % run)
    env_dir = Path(sys.prefix)
    home = os.path.expanduser("~")
    bundle = bundle_root()
    pkg = bundle / "Towards_Robuster_3DGS"
    ro = [(env_dir, "env"), (bundle, "code"), (run / "v2rec" / "cameras", "input"), (cfgs[0], "input"),
          (run / "slim.ckpt", "input")] + [(Path(p), "input") for p in (a.extra_ro or [])]
    cache = out / ".cache"
    env = {"PATH": "%s/bin:/usr/bin:/bin" % env_dir, "HOME": home, "PYTHONPATH": str(pkg), "PYTHONNOUSERSITE": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "XDG_CACHE_HOME": str(cache), "TORCH_HOME": str(cache / "torch"),
           "MPLCONFIGDIR": str(cache / "mpl"), "CUDA_VISIBLE_DEVICES": "", "LANG": "C.UTF-8"}
    py = str(env_dir / "bin" / "python")
    if a.probe_fds:
        cmd = [py, "-m", "robust3dgs.v3.probe_fds"]
    elif a.probe_uring:
        cmd = [py, "-m", "robust3dgs.v3.probe_uring"]
    elif a.probe:
        cmd = [py, "-m", "robust3dgs.v3.probe_open", a.probe]
    else:
        cmd = [py, "-m", "robust3dgs.v3.exp1_estimate", "--run-dir", str(run), "--out-dir", str(out), "--method", a.method,
               "--expect-names-sha256", a.expect_names_sha256, "--expect-ckpt-sha256", a.expect_ckpt_sha256]
    log_fd = os.open(str(acc / "strace.log"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        argv, binds, log = build(ro, [out], out, env, cmd, acc, home, log_fd)
        doc = {"role": "P-est", "binds": binds, "cwd": str(out), "env": env, "command": cmd, "argv": argv,
               "strace_log": log, "strace_log_fd": log_fd, "launcher": LAUNCHER, "expected_exe": py,
               "forbidden_calls": list(FORBIDDEN_CALLS)}
        with open(acc / "binds.json", "w") as fh:
            json.dump(doc, fh, indent=1)
        p = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           pass_fds=(log_fd,), close_fds=True)
    finally:
        os.close(log_fd)
    with open(acc / "stdout.txt", "w") as fh:
        fh.write(p.stdout)
    with open(acc / "stderr.txt", "w") as fh:
        fh.write(p.stderr)
    deny_names = CA.split_frame_names(a.deny_split_json, ("val", "test"))
    res = CA.check(Path(log), doc, deny_names, expected_exit=p.returncode)
    res["command_exit"] = p.returncode
    with open(acc / "check.json", "w") as fh:
        json.dump(res, fh, indent=1)
    sys.stdout.write(p.stdout)
    sys.stderr.write(p.stderr)
    print("sandbox P-est %s: exit %d, access check %s (%d violations)" % (
        run.name, p.returncode, "PASS" if res["pass"] else "FAIL", res["n_violations"]))
    if p.returncode != 0:
        return p.returncode
    return 0 if res["pass"] else 7


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pe = sub.add_parser("pest")
    pe.add_argument("--run-dir", required=True)
    pe.add_argument("--out-dir", required=True)
    pe.add_argument("--method", required=True, choices=["fixed", "H", "HE"])
    pe.add_argument("--deny-split-json", required=True)
    pe.add_argument("--expect-names-sha256", default=None, help="required unless --probe")
    pe.add_argument("--expect-ckpt-sha256", default=None, help="required unless --probe")
    pe.add_argument("--probe", default=None)
    pe.add_argument("--probe-fds", action="store_true", help="negative control: descriptor table inside")
    pe.add_argument("--probe-uring", action="store_true", help="negative control: io_uring_setup inside")
    pe.add_argument("--extra-ro", action="append", default=None)
    a = ap.parse_args(argv)
    return pest(a)


if __name__ == "__main__":
    sys.exit(main())
