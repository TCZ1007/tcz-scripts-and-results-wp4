"""N1 access checker: verify a sandboxed process's strace log (``strace -f -y -s 4096 --seccomp-bpf -e trace=%file``).

    python -m robust3dgs.v3.check_access --log <access/strace.log> --binds <access/binds.json>
        [--deny-split-json <scene split.json>] [--expected-exit N] [--out <check.json>]

Threat model: the sandbox (empty root, binds of binds.json) is the guarantee that unlisted data cannot be read; the log is
the record that shows what was accessed.  The log is written by strace through an inherited descriptor to a host file the
sandboxed process cannot reach (sandbox.py), and it is parsed fail-closed:
  * every line must be a complete call ``<pid> name(args) = ret``, an ``<unfinished ...>`` call later ``<... name
    resumed>`` by the same pid (or followed by that pid's exit), an exit line ``+++ exited with N +++`` / ``+++ killed by
    ... +++`` or a signal line ``--- SIG... ---``; any other line, a NUL byte, an ``strace:`` line, a resumed call without
    its start, or an unfinished call of a pid that neither resumes nor exits is a violation;
  * completeness: the first physical line is a successful execve (the launcher), every pid seen in the log has an exit
    (or killed) line, the last line is the exit of the first pid with the command's exit code (``--expected-exit``), and
    the expected executable (binds.json ``expected_exe``) was execve'd successfully;
  * forbidden calls (binds.json ``forbidden_calls``; default io_uring_setup / _enter / _register, open_by_handle_at,
    recvmsg, recvmmsg: file access without a pathname call) are violations whether they succeed or not;
  * every path argument and every resolved descriptor path (``N</path>``, ``AT_FDCWD</cwd>``) of every call --
    successful or failed -- must (1) lie in a bound prefix (system trees, /dev, /proc, /tmp, the read-only and read-write
    binds of binds.json) or be an ancestor directory of one ("/" included), (2) not lie in the masked access directory, and
    (3) match no deny pattern: split.json, norm.json, pert.npz, pert_stats.json, CONDITION_MANIFEST.json, groundtruth,
    /score/, sealed, eval_v2, eval_v3, wp2v2, wp4v2/outputs (the last only allowed inside / as an ancestor of an input
    bind), and the file name of any val/test frame (rgb, depth) of the scene;
  * relative paths resolve against the directory descriptor printed just before the string (``N</dir>, "rel"``,
    ``AT_FDCWD</cwd>, "rel"``), each string separately (renameat, linkat); a relative path without such an annotation
    resolves against the sandbox's initial cwd (binds.json ``cwd``) only while no process has changed its working
    directory (no successful chdir / fchdir in the log so far); afterwards it is a violation (cwd not known per pid);
  * a truncated string (``"..."...``) and any symlink inside an input bind are violations.
Exit 0 if PASS, 1 if FAIL.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import sys
from pathlib import Path

DENY_PATTERNS = ("split.json", "norm.json", "pert.npz", "pert_stats.json", "CONDITION_MANIFEST.json", "groundtruth",
                 "/score/", "sealed", "eval_v2", "eval_v3", "wp2v2", "wp4v2/outputs")
INPUT_EXEMPT_PATTERNS = ("wp4v2/outputs",)          # allowed inside (or as an ancestor of) an input bind only
SYSTEM_PREFIXES = ("/usr", "/etc", "/sys", "/bin", "/sbin", "/lib", "/lib64", "/dev", "/proc", "/tmp")
NON_PATH_FD = ("socket:", "pipe:", "anon_inode:", "/memfd:")
FIRST_STRING_ONLY = {"execve", "execveat", "readlink", "readlinkat", "getxattr", "lgetxattr", "setxattr", "lsetxattr",
                     "listxattr", "llistxattr", "removexattr", "lremovexattr"}
LAST_STRING_ONLY = {"symlink", "symlinkat"}           # (target, linkpath): only the link path is opened
CWD_CHANGERS = {"chdir", "fchdir"}
FORBIDDEN_CALLS_DEFAULT = ("io_uring_setup", "io_uring_enter", "io_uring_register", "open_by_handle_at", "recvmsg",
                           "recvmmsg")
# Round-4 pilot (local env r3dgs-sfw): build-time paths compiled into third-party binaries (open3d's library search path
# /opt/open3d-cuda/lib, conda-forge gcc's /home/conda/feedstock_root/...) are probed on every run, in and outside the
# sandbox.  A probe of such a path is waived only if the call FAILED with ENOENT, the path lies under one of these
# prefixes (colon-separated, empty on tool) and the path does not exist on this host; the deny-pattern and val/test-name
# checks still apply, and every waived call is listed in the result.  The sandbox itself is unchanged.
PROBE_ONLY_PREFIXES = tuple(p for p in os.environ.get("WP4V4P_PROBE_ONLY_PREFIXES", "").split(":") if p)

LINE_RE = re.compile(r"^(?:\[pid\s+)?(\d+)\]?\s+(.*)$")
COMPLETE_RE = re.compile(r"^([a-z_0-9]+)\((.*)\)\s+=\s+(.*)$", re.S)
UNFINISHED_RE = re.compile(r"^([a-z_0-9]+)\((.*)\s<unfinished \.\.\.>$", re.S)
RESUMED_RE = re.compile(r"^<\.\.\.\s+([a-z_0-9]+)\s+resumed>(.*)$", re.S)
EXIT_RE = re.compile(r"^\+\+\+ (?:exited with (\d+)|killed by [A-Z0-9]+(?: \(core dumped\))?) \+\+\+$")
SIGNAL_RE = re.compile(r"^--- SIG[A-Z0-9]+ .*---$")
UNDECODABLE_RE = re.compile(r"^\?\?\?\(\s*<unfinished \.\.\.>$")       # round-4 pilot (see parse)
STR_RE = re.compile(r'(?:(\d+|AT_FDCWD)<([^<>]*)>,\s*)?"((?:[^"\\]|\\.)*)"(\.\.\.)?')
FD_RE = re.compile(r"(?<![\w])(\d+|AT_FDCWD)<([^<>]*)>")


def split_frame_names(split_json, splits=("val", "test")):
    """file names (basenames) of the rgb and depth files of the given splits."""
    if not split_json:
        return set()
    doc = json.loads(Path(split_json).read_text())
    out = set()
    for f in doc["frames"]:
        if f["split"] in splits:
            for k in ("rgb", "depth"):
                if f.get(k):
                    out.add(posixpath.basename(f[k]))
    return out


def _unescape(s: str) -> str:
    return re.sub(r"\\x([0-9a-fA-F]{2})|\\([0-7]{1,3})|\\(.)",
                  lambda m: chr(int(m.group(1), 16)) if m.group(1) else chr(int(m.group(2), 8)) if m.group(2)
                  else {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(m.group(3), m.group(3)), s)


def _norm(p: str) -> str:
    p = posixpath.normpath(p)
    return "/" + p.lstrip("/") if p.startswith("//") else p


def _under(p: str, pref: str) -> bool:
    return p == pref or p.startswith(pref.rstrip("/") + "/")


def _ancestors(p: str):
    out, cur = set(), p
    while cur not in ("/", ""):
        cur = posixpath.dirname(cur)
        out.add(cur)
    return out


def _paths(call: str, text: str, cwd: str, cwd_known: bool):
    """[(path, kind)] of one call text (args, and the return value for descriptor annotations)."""
    paths = []
    strs = list(STR_RE.finditer(text))
    if call in FIRST_STRING_ONLY:
        strs = strs[:1]
    elif call in LAST_STRING_ONLY:
        strs = strs[-1:]
    for mm in strs:
        base, s, trunc = mm.group(2), _unescape(mm.group(3)), mm.group(4) is not None
        if trunc:
            paths.append((s, "truncated"))
            continue
        if s == "":
            continue
        if s.startswith("/"):
            paths.append((_norm(s), "arg"))
        elif base is not None and base.startswith("/"):
            paths.append((_norm(posixpath.join(base, s)), "arg"))
        elif cwd_known:
            paths.append((_norm(posixpath.join(cwd, s)), "arg"))
        else:
            paths.append((s, "relative_unknown_cwd"))
    for fm in FD_RE.finditer(text):
        fp = fm.group(2)
        if fp and not fp.startswith(NON_PATH_FD) and fp.startswith("/"):
            paths.append((_norm(fp), "fd"))
    return paths


def parse(log_text: str, cwd0: str):
    """events [(line_no, pid, call, [(path, kind)], ret_text)] and structural problems [(line_no, reason)]."""
    events, problems, pending, exits, pids = [], [], {}, {}, set()
    undecodable, n_undecodable = set(), 0
    cwd_known = True
    lines = log_text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    first_pid = None
    for no, raw in enumerate(lines, 1):
        if "\x00" in raw:
            problems.append((no, "NUL byte in log line"))
            continue
        if raw.startswith("strace:"):
            problems.append((no, "strace error line"))
            continue
        m = LINE_RE.match(raw)
        if not m:
            problems.append((no, "unparsed line"))
            continue
        pid, body = m.group(1), m.group(2)
        pids.add(pid)
        if first_pid is None:
            first_pid = pid
        em = EXIT_RE.match(body)
        if em:
            exits[pid] = (no, em.group(1))
            pending.pop(pid, None)                                   # an unfinished call ended by the exit
            if pid in undecodable:                                   # round-4 pilot, see UNDECODABLE_RE
                undecodable.discard(pid)
                n_undecodable += 1
            continue
        if pid in undecodable:
            problems.append((no, "event of pid %s after its undecodable unfinished call" % pid))
            continue
        if UNDECODABLE_RE.match(body):
            # round-4 pilot (strace 6.19): a thread caught inside a syscall while the process exits is printed as
            # "???( <unfinished ...>" (no name, no arguments).  Accepted only if that pid's next line is its exit.
            undecodable.add(pid)
            continue
        if SIGNAL_RE.match(body):
            continue
        um = UNFINISHED_RE.match(body)
        rm = RESUMED_RE.match(body)
        if um:
            if pid in pending:
                problems.append((no, "second unfinished call of pid %s" % pid))
            # the arguments printed so far are checked now (the call may never resume); its return value is filled in
            # when the call resumes (final experiment, 2026-12-22: a build-time path probe split across threads was
            # otherwise never waivable, because the waiver needs the call's ENOENT; a call that never resumes keeps "")
            pending[pid] = (no, um.group(1), um.group(2), len(events))
            events.append((no, pid, um.group(1), _paths(um.group(1), um.group(2), cwd0, cwd_known), ""))
            continue
        if rm:
            st = pending.pop(pid, None)
            if st is None or st[1] != rm.group(1):
                problems.append((no, "resumed call without its start"))
                continue
            text = st[2] + rm.group(2)
            cm = COMPLETE_RE.match(rm.group(1) + "(" + text)
            if not cm:
                problems.append((no, "unparsed resumed call"))
                continue
            call, args, ret = cm.group(1), cm.group(2), cm.group(3)
            e0 = events[st[3]]
            events[st[3]] = (e0[0], e0[1], e0[2], e0[3], ret)
            events.append((no, pid, call, _paths(call, rm.group(2), cwd0, cwd_known), ret))
        else:
            cm = COMPLETE_RE.match(body)
            if not cm:
                problems.append((no, "unparsed line"))
                continue
            call, args, ret = cm.group(1), cm.group(2), cm.group(3)
            events.append((no, pid, call, _paths(call, args + ") = " + ret, cwd0, cwd_known), ret))
        if call in CWD_CHANGERS and ret.strip().startswith("0"):
            cwd_known = False                                        # per-pid cwd unknown from here on
    for pid, (no, call, _, _) in pending.items():
        problems.append((no, "unfinished %s of pid %s never resumed and the pid did not exit" % (call, pid)))
    for pid in sorted(undecodable):
        problems.append((None, "undecodable unfinished call of pid %s not followed by its exit" % pid))
    for pid in sorted(pids - set(exits)):
        problems.append((None, "pid %s has no exit line (log incomplete)" % pid))
    return events, problems, {"first_pid": first_pid, "exits": exits, "n_lines": len(lines),
                              "first_line": lines[0] if lines else "", "last_line": lines[-1] if lines else "",
                              "n_undecodable_at_exit": n_undecodable}


def check(log_path: Path, binds_doc: dict, deny_names=(), expected_exit=None) -> dict:
    res = {"log": str(log_path), "pass": False, "violations": [], "n_violations": 0}
    if not log_path.exists() or log_path.stat().st_size == 0:
        res["violations"].append({"reason": "empty or missing log"})
        res["n_violations"] = 1
        return res
    raw = log_path.read_bytes()
    res["log_sha256"] = hashlib.sha256(raw).hexdigest()
    text = raw.decode("utf-8", "replace")
    binds = binds_doc["binds"]
    allowed = set(SYSTEM_PREFIXES)
    inputs, masked = [], []
    for b in binds:
        if b.get("role") == "masked":
            masked.append(_norm(b["path"]))
            continue
        if b["kind"] in ("ro-bind", "bind", "dev-bind", "tmpfs", "proc", "symlink") and b.get("role") != "home":
            allowed.add(_norm(b["path"]))
        if b.get("role") == "input":
            inputs.append(_norm(b["path"]))
    ancestors = set(["/"])
    for p in allowed:
        ancestors |= _ancestors(p)
    input_anc = set()
    for p in inputs:
        input_anc |= _ancestors(p) | {p}
    events, problems, meta = parse(text, binds_doc.get("cwd", "/"))
    viol = [{"line": no, "reason": r} for no, r in problems]
    waived = []
    n_paths, exe_ok = 0, False
    exe = binds_doc.get("expected_exe")
    # completeness: first event = successful execve of the launcher; last line = exit of the first pid
    if (not events or events[0][0] != 1 or events[0][2] != "execve" or not events[0][4].strip().startswith("0")
            or events[0][1] != meta["first_pid"]):
        viol.append({"reason": "log does not start with a successful execve (line 1)"})
    forbidden = set(binds_doc.get("forbidden_calls", FORBIDDEN_CALLS_DEFAULT))
    for no, pid, call, paths, ret in events:
        if call in forbidden:
            viol.append({"line": no, "call": call, "reason": "forbidden call %s" % call})
    fp = meta["first_pid"]
    ex = meta["exits"].get(fp)
    if ex is None or ex[0] != meta["n_lines"]:
        viol.append({"reason": "last line is not the exit of the first process (log incomplete)"})
    elif expected_exit is not None and (ex[1] is None or int(ex[1]) != int(expected_exit)):
        viol.append({"reason": "first process exit %r != command exit %r" % (ex[1], expected_exit)})
    for no, pid, call, paths, ret in events:
        if call == "execve" and paths and ret.strip().startswith("0") and (exe is None or paths[0][0] == _norm(exe)):
            exe_ok = True
        for p, kind in paths:
            n_paths += 1
            if kind == "truncated":
                viol.append({"line": no, "call": call, "path": p, "reason": "truncated path string"})
                continue
            if kind == "relative_unknown_cwd":
                viol.append({"line": no, "call": call, "path": p, "reason": "relative path after a cwd change (cwd unknown)"})
                continue
            in_input = any(_under(p, q) for q in inputs) or p in input_anc
            for pat in DENY_PATTERNS:
                if pat in p and not (pat in INPUT_EXEMPT_PATTERNS and in_input):
                    viol.append({"line": no, "call": call, "path": p, "kind": kind, "reason": "deny pattern %r" % pat})
            base = posixpath.basename(p)
            if base in deny_names:
                viol.append({"line": no, "call": call, "path": p, "kind": kind, "reason": "val/test frame name"})
            if any(_under(p, q) for q in masked):
                viol.append({"line": no, "call": call, "path": p, "kind": kind, "reason": "access to the masked access directory"})
            if not (any(_under(p, q) for q in allowed) or p in ancestors):
                if (ret.strip().startswith("-1 ENOENT") and any(_under(p, q) for q in PROBE_ONLY_PREFIXES)
                        and not os.path.lexists(p)):
                    waived.append({"line": no, "call": call, "path": p, "kind": kind,
                                   "reason": "failed probe of a build-time path (ENOENT, not on this host)"})
                else:
                    viol.append({"line": no, "call": call, "path": p, "kind": kind, "reason": "outside the bound prefixes"})
    if not exe_ok:
        viol.append({"reason": "no successful execve of the expected executable %r" % exe})
    links = []
    for q in inputs:
        if os.path.islink(q):
            links.append(q)
        elif os.path.isdir(q):
            for dp, dns, fns in os.walk(q, followlinks=False):
                for n in dns + fns:
                    if os.path.islink(os.path.join(dp, n)):
                        links.append(os.path.join(dp, n))
    for l in links:
        viol.append({"path": l, "reason": "symlink inside an input bind"})
    res.update({"pass": not viol, "violations": viol[:500], "n_violations": len(viol), "n_lines": meta["n_lines"],
                "n_events": len(events), "n_paths": n_paths, "deny_patterns": list(DENY_PATTERNS),
                "n_deny_names": len(deny_names), "allowed_prefixes": sorted(allowed), "input_binds": inputs,
                "masked": masked, "symlinks_in_inputs": links, "expected_exe_seen": exe_ok,
                "first_pid_exit": ex[1] if ex else None, "expected_exit": expected_exit,
                "probe_only_prefixes": list(PROBE_ONLY_PREFIXES), "n_waived": len(waived), "waived": waived[:200],
                "n_undecodable_at_exit": meta.get("n_undecodable_at_exit", 0)})
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--log", required=True, type=Path)
    ap.add_argument("--binds", required=True, type=Path)
    ap.add_argument("--deny-split-json", default=None)
    ap.add_argument("--expected-exit", type=int, default=None)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    res = check(a.log, json.loads(a.binds.read_text()), split_frame_names(a.deny_split_json), a.expected_exit)
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(res, fh, indent=1)
    print("access check %s: %s (%d violations)" % (a.log, "PASS" if res["pass"] else "FAIL", res["n_violations"]))
    for v in res["violations"][:10]:
        print("  ", v)
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
