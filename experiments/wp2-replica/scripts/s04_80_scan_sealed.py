#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; moved to "changed" by the plan §9 rule: the offline tests t26/N6 failed on the new
Replica scripts). Changed vs v2 only: TRAVERSAL_OK entries for the new wp2-replica scripts (each traverses data/raw,
data/<scene>/{frames,raw_tum} or logs/ only) and the scanner's own file name "s04_80_scan_sealed.py" in a line is not a
sealed path (s03_05_reuse_scan.py lists it as a reuse candidate). Original docstring:
WP2 v2 static scan for reads of sealed/ (EXPERIMENT_PLAN §6.8, §10 s04 row; s04, 2026-12-02). CPU only.
  python scripts/s04_80_scan_sealed.py [--scripts DIR] [--out FILE]
Every .py/.sh under the scripts directory (recursive) is scanned; comment text and Python docstrings are ignored, every
other line that mentions 'sealed' (case-insensitive; the record key 'sealed_sha256' is not a path) is classified:
  - v2_runs.py            defines the sealed path, the existence check and the ONLY reader (read_sealed_bytes, which
                          refuses before manifest.lock.json + test_opened.json)            -> allowed
  - open_test.py          the s11 opener (uses read_sealed_bytes)                          -> allowed
  - s04_80_scan_sealed.py this scanner                                                    -> allowed
  - s04_30_evaluate.py,   write-only users: a line may mention sealed only without any read pattern (open(... 'r'),
    s04_20_collect.py     read/load/imread/Image.open/cat/cp/rsync/scp/tar ...)          -> allowed if no read pattern
  - s04_72_push_results.sh  copies run records to va: a line may mention sealed only with -prune / grep -v / --exclude
  - tests/*               offline tests / negative-control fixtures (synthetic temp dirs)  -> allowed, listed
  - anything else                                                                         -> DETECTED (exit 1)
Additionally any call of read_sealed_bytes outside open_test.py / v2_runs.py / tests is DETECTED, and every generic
directory traversal (os.walk, os.listdir, os.scandir, glob, rglob, shell find/du) is DETECTED unless the line uses
v2_runs.walk_unsealed or the file is on TRAVERSAL_OK with a reason (traversals of data/, scripts/, logs/, a nerfstudio
output dir, or of run-name lists only). Limits (recorded in DECISIONS S04): a line-based scan cannot follow aliased paths or
strings split over lines; it is a supporting check next to the structural rules (sealed/ only written by the evaluator,
only read through read_sealed_bytes, excluded from every copy/sync), not a proof.
"""
import argparse
import ast
import io
import json
import os
import re
import sys
import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOW_ANY = {"v2_runs.py", "open_test.py", "s04_80_scan_sealed.py"}
WRITE_ONLY = {"s04_30_evaluate.py", "s04_20_collect.py"}
EXCLUDE_ONLY = {"s04_72_push_results.sh"}          # copies records to va: a line may mention sealed only to exclude it
EXCLUDE_PAT = re.compile(r"-prune|grep -v|--exclude")
TOKEN = re.compile(r"(?<!un)sealed(?!_sha256)", re.I)     # 'walk_unsealed' / 'unsealed' are not sealed paths
TRAVERSAL = re.compile(r"os\.walk\(|os\.listdir\(|os\.scandir\(|glob\.glob\(|\.rglob\(|\.iterdir\(|(^|[\s;(|&])find\s|"
                       r"(^|[\s;(|&])du\s")
TRAVERSAL_OK = {
    "v2_common.py": "part A: tree permissions of condition dirs, scripts listing",
    "v2_cond.py": "part A: condition directory being built",
    "tum_lib.py": "part A (WP1 helper): tree digest of raw TUM data",
    "s03_70_check_condition.py": "part A: one condition directory",
    "s03_90_negctl.py": "part A: data/<scene>/selftest_* directories",
    "s03_91_selftest_checks.py": "part A: data/<scene>/selftest_* directories",
    "s03_95_final_pipeline.sh": "part A: data/ directories",
    "s00_move_attempt1.sh": "s00: old attempt folder inventory",
    "s04_05_guard.sh": "data/ only (hash snapshot of part-A products)",
    "s04_20_collect.py": "env lock files in logs/env, checkpoints and TB files inside the nerfstudio output dir ns/",
    "s04_30_evaluate.py": "torchmetrics package directory (LPIPS weights)",
    "s04_72_push_results.sh": "prunes sealed/ and ns/ (-prune), queue/log/test_opened copies only",
    "s04_74_determinism.py": "data/<scene>/selftest_xhost only",
    "s04_76_timing.py": "data/ condition samples (glob); run dirs only through walk_unsealed",
    "s04_80_scan_sealed.py": "scripts/ directory",
    "s04_78_copy_code_to_va.sh": "scripts/ directory only",
    "v2_results.py": "names of run directories (outputs/<scene>/runs listing, no file contents)",
    "lock_manifest.py": "outputs/<scene>/report_val (report tables written by this script)",
    "v2_campaign.py": "scripts/ directory only (S05-6 code fingerprint)",
    "s04_71_campaign.py": "outputs/queue/push_pending job files only (S05-8 async push queue)",
    # wp2-replica (s03): new scripts
    "s01_data_facts.py": "--raw tree + v2's data/<scene>/split.json (s01 facts, read-only). The s01 script is frozen "
                         "byte-identical (R03 compares its script_sha256, so it is not edited); in s03+ it is only run by "
                         "s03_30_check_replica.py with --raw = the workspace's data/raw (realpath checked there, C8)",
    "s01_extract.sh": "data/raw/ extraction tree only (s01)",
    "s03_05_reuse_scan.py": "logs/env/s03_trace/ trace files and scripts/ (digest) only (plan §9 reuse rule)",
    "s03_12_prepare_determinism.sh": "data/<scene>/{frames,raw_tum} of the workspace and of the throw-away .det_ws (tool)",
    "s03_13_verify_sources.py": "data/raw/ only (relayed sources, O9)",
    "s03_14_prepared_manifest.py": "data/<scene>/{frames,raw_tum} only",
    "s03_30_check_replica.py": "data/raw/Replica/<scene>/results listing only",
}
OWN_NAME = "s04_80_scan_sealed.py"                 # wp2-replica: the scanner's file name is not a sealed path
READ_PAT = re.compile(r"(\bopen\s*\((?![^)]*['\"][wa]b?['\"]))|\.read\(|\bread_|np\.load|json\.load|imread|Image\.open|"
                      r"\bcat\b|\bcp\b|\brsync\b|\bscp\b|\btar\b|\bhead\b|\bless\b|\bgrep\b|torch\.load|read_json|"
                      r"read_text|read_bytes|load_npz")


def py_code_lines(src):
    """{line_no: text without comments}, docstring lines removed"""
    doc = set()
    try:
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
                b = node.body[0]
                if isinstance(b, ast.Expr) and isinstance(getattr(b, "value", None), ast.Constant) and \
                        isinstance(b.value.value, str):
                    doc.update(range(b.lineno, (getattr(b, "end_lineno", None) or b.lineno) + 1))
    except SyntaxError:
        pass
    lines = src.splitlines()
    comments = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.COMMENT:
                comments[tok.start[0]] = tok.start[1]
    except (tokenize.TokenError, IndentationError):
        pass
    out = {}
    for i, t in enumerate(lines, 1):
        if i in doc:
            continue
        if i in comments:
            t = t[:comments[i]]
        out[i] = t
    return out


def sh_code_lines(src):
    out = {}
    for i, t in enumerate(src.splitlines(), 1):
        s = t.lstrip()
        if s.startswith("#"):
            continue
        out[i] = re.sub(r"\s#.*$", "", t)
    return out


def scan(root):
    findings, allowed = [], []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in ("__pycache__",)]
        for fn in sorted(fns):
            if not fn.endswith((".py", ".sh")):
                continue
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, root)
            src = open(p, errors="replace").read()
            lines = py_code_lines(src) if fn.endswith(".py") else sh_code_lines(src)
            is_test = rel.split(os.sep)[0] == "tests"
            for i, t in lines.items():
                if TRAVERSAL.search(t) and not is_test and fn not in ALLOW_ANY and "walk_unsealed" not in t:
                    if fn in TRAVERSAL_OK:
                        allowed.append({"file": rel, "line": i, "text": t.strip()[:200], "why": "traversal: " + TRAVERSAL_OK[fn]})
                    else:
                        findings.append({"file": rel, "line": i, "text": t.strip()[:200],
                                         "why": "generic directory traversal outside the allow list (could enter sealed/)"})
                        continue
                if "read_sealed_bytes" in t and fn not in ALLOW_ANY and not is_test:
                    findings.append({"file": rel, "line": i, "text": t.strip()[:200], "why": "read_sealed_bytes call"})
                    continue
                if not TOKEN.search(t.replace(OWN_NAME, "")):
                    continue
                rec = {"file": rel, "line": i, "text": t.strip()[:200]}
                if fn in ALLOW_ANY and not is_test:
                    allowed.append(dict(rec, why="allowed file"))
                elif is_test:
                    allowed.append(dict(rec, why="offline test / negative-control fixture"))
                elif fn in WRITE_ONLY and not READ_PAT.search(t):
                    allowed.append(dict(rec, why="write-only user, no read pattern"))
                elif fn in EXCLUDE_ONLY and EXCLUDE_PAT.search(t):
                    allowed.append(dict(rec, why="exclusion of sealed/ from a copy"))
                else:
                    findings.append(dict(rec, why="mentions sealed outside the allowed write/open paths"))
    return findings, allowed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scripts", default=HERE)
    ap.add_argument("--out")
    a = ap.parse_args()
    findings, allowed = scan(a.scripts)
    res = {"scripts_dir": os.path.abspath(a.scripts), "findings": findings, "allowed": allowed, "ok": not findings}
    if a.out:
        with open(a.out, "w") as f:
            json.dump(res, f, indent=1)
    for x in findings:
        print("DETECTED %s:%d: %s (%s)" % (x["file"], x["line"], x["text"], x["why"]))
    print("sealed scan: %d finding(s), %d allowed mention(s)" % (len(findings), len(allowed)))
    sys.exit(1 if findings else 0)


if __name__ == "__main__":
    main()
