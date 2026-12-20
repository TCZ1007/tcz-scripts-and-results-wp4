#!/usr/bin/env python
"""wp2-replica s03 (EXPERIMENT_PLAN §9, frozen rule; S02-17): mechanical reuse classification of the v2 scripts that the
plan expects to reuse byte-identically.
  python scripts/s03_05_reuse_scan.py scan
      step 1: match the frozen pattern line by line (whole file, comments included) in every reuse candidate of this
      workspace's scripts/ -> logs/env/s03_reuse_scan.json (hits, sha256, sha256 of the v2 copy).
  python scripts/s03_05_reuse_scan.py trace --tag T -- <script.py> [args ...]
      step 2: run <script.py> (as __main__) with a sys.settrace line tracer that records which HIT lines of the candidates
      execute. Every Python subprocess started from it inherits the tracer through a generated sitecustomize.py on
      PYTHONPATH (env S03_TRACE_HITS / S03_TRACE_OUT); a hit line is appended to logs/env/s03_trace/<tag>_<pid>.txt the
      first time it executes in a process (written at once, so forked workers that end with os._exit are covered).
      The exit code of <script.py> is passed through. Trace files from tool's byte-identical scripts/ (O8: the R01-R04/
      R08/R09 runs happen there) may be copied into this folder; paths are matched relative to scripts/.
  python scripts/s03_05_reuse_scan.py conclude [--require-tags T1,T2,...]
      steps 3-4: allow-list A (frozen, plan §9) + outcome per file -> logs/env/s03_reuse_sha256.json.
      Outcome "reuse" iff (no hit, or no executed hit, or every executed hit is in A) AND sha256 = v2 copy; otherwise
      "move_to_changed" (with file:line; such files are reviewed as changed files, plan §9). Every required tag needs a
      run record logs/env/s03_trace/<tag>_<pid>.run.json whose latest run ended with exit 0 and whose scripts_digest
      equals this workspace's (so a tool trace counts only if made with byte-identical scripts/, O8 check 2; C6).
      Exit 0 when the classification is complete (any mix of outcomes); 2 on missing/failed/foreign trace runs or inputs.
Shell candidates: a hit line whose first non-blank character is '#' is "not executed", every other hit line is "executed".
Python: comments and docstrings produce no line events, so they never count as executed.
CPU only; standard library only (runs in any python3).
"""
import argparse
import hashlib
import json
import os
import re
import runpy
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
VAMR = os.path.dirname(WS)
V2_SCRIPTS = os.path.join(VAMR, "wp2v2", "scripts")          # read-only reviewed v2 copy (va: ~/vamr/wp2v2/scripts)
ENV_DIR = os.path.join(WS, "logs", "env")
SCAN_JSON = os.path.join(ENV_DIR, "s03_reuse_scan.json")
TRACE_DIR = os.path.join(ENV_DIR, "s03_trace")
OUT_JSON = os.path.join(ENV_DIR, "s03_reuse_sha256.json")

# plan §9 step 1 (frozen pattern, case-sensitive)
PATTERN = r"fr1|fr3|freiburg|rgbd_dataset|wp2v2|attempt1|/wp1|tool|forge|xhost|crosshost|densify|joint|interaction|" \
          r"runlist_s|PLANNED_STEPS|\bs0[5-9]\b|\bs10\b|640|480|5000|INTR"
# plan §9 table: files classified "原样复用" / "原样复用（预期）" (16), plus the two test fixture files that the table does
# not name (S03-2: scanned and concluded by the same rule)
CANDIDATES = ("v2_pert.py", "v2_score.py", "v2_evlib.py", "v2_runpy.py", "tum_lib.py",
              "s04_20_collect.py", "s04_50_calibrate.py", "s04_62_verify.py", "open_test.py", "s04_80_scan_sealed.py",
              "s04_11_ns_local.sh", "s04_79_drained_check.sh", "run_cpu.sh",
              "s03_70_check_condition.py", "s03_80_fixtures.py", "s04_30_evaluate.py",
              "tests/fixtures/pilot_E0_config.yml", "tests/fixtures/v2_campaign_s04.py")


def allow_A(rel, line_no, text):
    """plan §9 step 3, allow-list A (frozen). Returns the entry id or None."""
    if rel == "tum_lib.py" and 19 <= line_no <= 42 and re.match(r"^[A-Z_][A-Z0-9_]*\s*=", text):
        return "A1"                                 # module-level constant assignments (values: call-site test)
    if rel == "s03_80_fixtures.py" and line_no == 80 and text.strip() == "H, W = 480, 640":
        return "A2"                                 # synthetic 640x480 fixture with its own K
    if rel == "run_cpu.sh" and line_no == 27 and "miniforge3" in text:
        return "A3"                                 # conda path, matches 'forge'
    if rel == "s04_79_drained_check.sh" and line_no == 13 and text.lstrip().startswith("for lk in"):
        return "A4"                                 # lock-file loop; the next line skips missing files
    return None


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp_%d" % os.getpid()
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)


def scripts_digest():
    """sha256 over the sorted (path, sha256) of every file under scripts/ (no __pycache__) -> hex"""
    rows = []
    for dp, dns, fns in os.walk(HERE):
        dns[:] = sorted(d for d in dns if d != "__pycache__")
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            if not os.path.islink(p):
                rows.append("%s\t%s" % (os.path.relpath(p, HERE).replace(os.sep, "/"), sha256_file(p)))
    return hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest()


def kind_of(rel):
    return "python" if rel.endswith(".py") else ("shell" if rel.endswith(".sh") else "data")


def scan():
    rx = re.compile(PATTERN)
    files = {}
    for rel in CANDIDATES:
        p = os.path.join(HERE, rel)
        v2 = os.path.join(V2_SCRIPTS, rel)
        rec = {"kind": kind_of(rel), "exists": os.path.exists(p)}
        if rec["exists"]:
            rec["sha256"] = sha256_file(p)
            rec["v2_sha256"] = sha256_file(v2) if os.path.exists(v2) else None
            rec["equal_v2"] = rec["sha256"] == rec["v2_sha256"]
            hits = []
            with open(p, encoding="utf-8", errors="replace") as f:
                for n, line in enumerate(f, 1):
                    m = rx.findall(line)
                    if m:
                        hits.append({"line": n, "text": line.rstrip("\n"), "tokens": sorted(set(m))})
            rec["hits"] = hits
        files[rel] = rec
    out = {"pattern": PATTERN, "candidates": list(CANDIDATES), "v2_scripts": V2_SCRIPTS, "files": files,
           "n_hits": sum(len(r.get("hits", [])) for r in files.values()), "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    write_json(SCAN_JSON, out)
    for rel, r in files.items():
        print("%-40s exists=%s equal_v2=%s hits=%d" % (rel, r["exists"], r.get("equal_v2"), len(r.get("hits", []))))
    print("total hits %d -> %s" % (out["n_hits"], SCAN_JSON))
    return 0 if all(r["exists"] for r in files.values()) else 2


SITECUSTOMIZE = r'''
# generated by s03_05_reuse_scan.py trace: records executed HIT lines of the reuse candidates (plan §9 step 2)
import json as _j, os as _o, sys as _s, threading as _t
def _s03_install():
    hp = _o.environ.get("S03_TRACE_HITS"); od = _o.environ.get("S03_TRACE_OUT"); tag = _o.environ.get("S03_TRACE_TAG", "t")
    if not hp or not od:
        return
    with open(hp) as f:
        hits = {k: set(v) for k, v in _j.load(f).items()}      # absolute path -> hit line numbers
    seen = set()
    _norm = {}
    def _key(fn):                                   # C8: co_filename may be relative or a symlink path -> realpath
        k = _norm.get(fn)
        if k is None:
            k = fn if fn in hits else _o.path.realpath(_o.path.abspath(fn))
            _norm[fn] = k
        return k
    def _rec(fn, ln):
        key = (fn, ln)
        if key in seen:
            return
        seen.add(key)
        with open(_o.path.join(od, "%s_%d.txt" % (tag, _o.getpid())), "a") as f:
            f.write("%s\t%d\n" % (fn, ln))
    def _local(frame, event, arg):
        if event == "line":
            fn = _key(frame.f_code.co_filename)
            if frame.f_lineno in hits.get(fn, ()):
                _rec(fn, frame.f_lineno)
        return _local
    def _global(frame, event, arg):
        fn = _key(frame.f_code.co_filename)
        if fn in hits:
            if frame.f_lineno in hits[fn]:          # the 'call' line itself (e.g. a def/class line) counts too
                _rec(fn, frame.f_lineno)
            return _local
        return None
    _s.settrace(_global)
    _t.settrace(_global)
_s03_install()
'''


def trace(tag, argv):
    if not os.path.exists(SCAN_JSON):
        print("run 'scan' first", file=sys.stderr)
        return 2
    S = json.load(open(SCAN_JSON))
    hits = {}
    for rel, r in S["files"].items():
        if r["kind"] == "python" and r.get("hits"):
            hits[os.path.realpath(os.path.join(HERE, rel))] = [h["line"] for h in r["hits"]]
            hits[os.path.join(HERE, rel)] = [h["line"] for h in r["hits"]]
    os.makedirs(TRACE_DIR, exist_ok=True)
    site = os.path.join(TRACE_DIR, "site")
    os.makedirs(site, exist_ok=True)
    with open(os.path.join(site, "sitecustomize.py"), "w") as f:
        f.write(SITECUSTOMIZE)
    hp = os.path.join(TRACE_DIR, "hits.json")
    write_json(hp, hits)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", tag):
        print("bad tag", file=sys.stderr)
        return 2
    os.environ["S03_TRACE_HITS"] = hp
    os.environ["S03_TRACE_OUT"] = TRACE_DIR
    os.environ["S03_TRACE_TAG"] = tag
    os.environ["PYTHONPATH"] = site + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
    t_start = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(os.path.join(TRACE_DIR, "runs.jsonl"), "a") as f:
        f.write(json.dumps({"tag": tag, "argv": argv, "pid": os.getpid(), "start": t_start}) + "\n")
    exec(compile(SITECUSTOMIZE, "s03_sitecustomize", "exec"), {})         # tracer in this process
    script = argv[0]
    sys.argv = list(argv)
    sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
    rc = 0
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException:
        rc = 1
        sys.settrace(None)
        _run_record(tag, argv, rc, t_start)
        raise
    sys.settrace(None)
    with open(os.path.join(TRACE_DIR, "runs.jsonl"), "a") as f:
        f.write(json.dumps({"tag": tag, "pid": os.getpid(), "exit": rc, "end": time.strftime("%Y-%m-%dT%H:%M:%S%z")}) + "\n")
    _run_record(tag, argv, rc, t_start)
    return rc


def tag_trace_files(tag):
    """trace files of a tag (main process and every child: <tag>_<pid>.txt) -> {name: {sha256, n_lines}}"""
    out = {}
    rx = re.compile(re.escape(tag) + r"_\d+\.txt")
    for fn in sorted(os.listdir(TRACE_DIR)):
        if rx.fullmatch(fn):
            p = os.path.join(TRACE_DIR, fn)
            out[fn] = {"sha256": sha256_file(p), "n_lines": sum(1 for _ in open(p))}
    return out


def _run_record(tag, argv, rc, t_start):
    """per-run record next to the trace files (C6): copied together with them from tool; binds the run to every trace
    file of its tag present at its end (an empty dict = explicit zero hits)"""
    import socket
    write_json(os.path.join(TRACE_DIR, "%s_%d.run.json" % (tag, os.getpid())),
               {"tag": tag, "argv": argv, "pid": os.getpid(), "host": socket.gethostname(), "start": t_start,
                "end": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "end_ns": time.time_ns(), "exit": rc,
                "scripts_digest": scripts_digest(), "trace_files": tag_trace_files(tag)}) 


def script_rel(p):
    """trace path -> path relative to the scripts folder (traces from tool's identical scripts/ count too, O8 / S03-2)"""
    p = p.replace(os.sep, "/")
    return p.split("/scripts/", 1)[1] if "/scripts/" in p else p


def conclude(require_tags):
    if not os.path.exists(SCAN_JSON):
        print("run 'scan' first", file=sys.stderr)
        return 2
    S = json.load(open(SCAN_JSON))
    executed = set()
    tags_seen = set()
    for fn in sorted(os.listdir(TRACE_DIR)) if os.path.isdir(TRACE_DIR) else []:
        if fn.endswith(".txt"):
            tags_seen.add(fn.rsplit("_", 1)[0])
            for line in open(os.path.join(TRACE_DIR, fn)):
                p, n = line.rstrip("\n").split("\t")
                executed.add((script_rel(p), int(n)))
    runs = [json.load(open(os.path.join(TRACE_DIR, fn))) for fn in sorted(os.listdir(TRACE_DIR))
            if fn.endswith(".run.json")] if os.path.isdir(TRACE_DIR) else []
    dig = scripts_digest()
    latest = {}
    for r in runs:
        if r["tag"] not in latest or r["end_ns"] > latest[r["tag"]]["end_ns"]:
            latest[r["tag"]] = r
    bad = {t: ("missing" if t not in latest else "exit %s" % latest[t]["exit"] if latest[t]["exit"] != 0
               else "scripts_digest differs (host %s)" % latest[t]["host"] if latest[t]["scripts_digest"] != dig else None)
           for t in require_tags}
    for t in require_tags:                                 # C6: the trace files named by the run record are present
        if t in latest and not bad.get(t):                 # and unchanged; files of the tag not named there are refused
            tf = latest[t].get("trace_files")
            if not isinstance(tf, dict):
                bad[t] = "run record has no trace_files"
                continue
            now = tag_trace_files(t)
            if set(now) != set(tf) or any(now[f]["sha256"] != tf[f]["sha256"] for f in tf):
                bad[t] = "trace files differ from the run record: %s vs %s" % (sorted(now), sorted(tf))
    bad = {t: v for t, v in bad.items() if v}
    if bad:
        print("required trace runs not usable: %s" % bad, file=sys.stderr)
        return 2
    files = {}
    n_move = 0
    for rel, r in S["files"].items():
        rows = []
        for h in r.get("hits", []):
            if r["kind"] == "python":
                ex = (rel, h["line"]) in executed
            elif r["kind"] == "shell":
                ex = not h["text"].lstrip().startswith("#")
            else:
                ex = False                                  # data file: never executed
            a = allow_A(rel, h["line"], h["text"]) if ex else None
            rows.append(dict(h, executed=ex, allow=a))
        bad = [x for x in rows if x["executed"] and not x["allow"]]
        sha_now = sha256_file(os.path.join(HERE, rel))
        reasons = []
        if bad:
            reasons.append("executed hits not in allow-list A: %s" % ", ".join("%s:%d" % (rel, x["line"]) for x in bad))
        v2p = os.path.join(V2_SCRIPTS, rel)               # C8: the v2 copy is re-hashed now, not only at scan time
        v2_now = sha256_file(v2p) if os.path.isfile(v2p) else None
        if v2_now != r.get("v2_sha256"):
            reasons.append("v2 copy changed since the scan (or missing)")
        if sha_now != v2_now or sha_now != r.get("v2_sha256"):
            reasons.append("sha256 differs from the v2 copy")
        if sha_now != r.get("sha256"):
            reasons.append("file changed since the scan")
        outcome = "reuse" if not reasons else "move_to_changed"
        n_move += outcome != "reuse"
        files[rel] = {"kind": r["kind"], "sha256": sha_now, "v2_sha256": r.get("v2_sha256"), "hits": rows,
                      "n_hits": len(rows), "n_executed": sum(x["executed"] for x in rows),
                      "n_executed_allowed": sum(bool(x["allow"]) for x in rows), "outcome": outcome, "reasons": reasons}
    out = {"rule": "EXPERIMENT_PLAN §9 (frozen): scan + trace + allow-list A1-A4 + outcome; S02-17",
           "pattern": S["pattern"], "scan_json_sha256": sha256_file(SCAN_JSON), "trace_runs": runs,
           "trace_tags_with_hits": sorted(tags_seen), "required_tags": list(require_tags), "files": files,
           "n_reuse": sum(f["outcome"] == "reuse" for f in files.values()), "n_move_to_changed": n_move,
           "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    out["scripts_digest"] = dig
    write_json(OUT_JSON, out)
    for rel, f in files.items():
        print("%-40s %-16s hits=%d executed=%d allowed=%d %s" % (rel, f["outcome"], f["n_hits"], f["n_executed"],
                                                                f["n_executed_allowed"], "; ".join(f["reasons"])))
    print("reuse %d, move_to_changed %d -> %s" % (out["n_reuse"], n_move, OUT_JSON))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan")
    t = sub.add_parser("trace")
    t.add_argument("--tag", required=True)
    t.add_argument("rest", nargs=argparse.REMAINDER)
    c = sub.add_parser("conclude")
    c.add_argument("--require-tags", default="")
    a = ap.parse_args()
    if a.cmd == "scan":
        return scan()
    if a.cmd == "trace":
        rest = a.rest[1:] if a.rest[:1] == ["--"] else a.rest
        if not rest:
            ap.error("trace needs -- <script.py> [args]")
        return trace(a.tag, rest)
    return conclude([t for t in a.require_tags.split(",") if t])


if __name__ == "__main__":
    sys.exit(main())
