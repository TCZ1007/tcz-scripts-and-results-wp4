#!/usr/bin/env python
"""WP4 v2 queue on tool (plan §4; tracker EXPERIMENT_TRACKER.md, copied into this folder).  Python 3.8, standard library
only; every GPU/ML step is a subprocess ``python -m robust3dgs.v2.<module>`` (round-1 smoke: the round-1 bundle).

    python wp4v2_queue.py plan                        write $OUT/plan.tsv from the tracker; counts must equal the tracker
    python wp4v2_queue.py dry-run [--until SEG] [-v]  counts per segment vs the tracker (+ the commands, -v); no GPU, no writes
    python wp4v2_queue.py preflight [--gpu 0]         read-only checks (env versions, bundles, WP2 inputs, GPU free, disk)
    python wp4v2_queue.py prepare                     workspace $WS (links to WP2's conditions on tool / in the va archive)
    python wp4v2_queue.py run --until SEG --gpu 0     run what is left of every segment up to SEG (s03 s04 s05 s06 test)
    python wp4v2_queue.py status                      done / left per segment
    python wp4v2_queue.py k23-inputs                  sha256 of the files K2/K3 read (for $OUT/gate_s03_k23_accepted.json)
    python wp4v2_queue.py gate-check [--segment s03]  the s03 gate (K2, K3 or their acceptance, R0) on finished rows; runs nothing

Segments: s03 pre-runs (match cache, 14 smokes + K1/K2/K3, lambda calibration, RS re-score, R0 + R0 check) -- s04 minimal 8
(needs the frozen $OUT/lambda.json; the user gate follows) -- s05 (only with $OUT/gate_s04_approved.json, written after the user gate) rest of screening + E1 re-scores, then e1_checks.json
and candidate.json -- s06 confirmation (only with a candidate: k2 folders, caches, fixed/H/CAND [+ pairing], verdict.json)
-- test (once, after candidate.json [and verdict.json]; hashes recorded first).
Loud failures: a "FAIL: ..." line and exit 3 stop the queue (start.sh stops on it); a failed run is retried once with an
identical configuration and logged in $OUT/formal_log.tsv.  Nothing is written inside WP2, the va archive or wp4.
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
SEGMENTS = ["s03", "s04", "s05", "s06", "test"]
EXPECT = {"torch": "2.1.2", "nerfstudio": "1.1.5", "gsplat": "1.4.0", "opencv-python": "5.1.0"}
K2_ROWS = {"a": "T003", "b": "T002", "rerun": "T004"}                 # v2 H, round-1 H, v2 H rerun (smokes)
K3_ROWS = {"a": "T005", "b": "T003", "rerun": "T004"}                 # v2 HE lambda*w = 0, v2 H, v2 H rerun
RS_ROW, R0_ROW = "T017", "T018"
E1_FIGURE_RUN = "fr1_pose_rot_7p34deg_k0_so3hi_exp_linear"            # E1-10: fr1 Rotation L5 k0 H (round 1)
VIEW_FIGURE_FILES = ["view.json", "depth_abs_err_m.npz"] + ["%s_%s" % (c, f) for c in ("P00", "P01", "P10", "P11")
                                                           for f in ("rgb.png", "depth_abs_err_0-0.5m.png")]
R0B = {"T019": "fr1_pose_rot_7p34deg_k0", "T023": "fr1_pose_trans_7p46cm_k0", "T027": "fr1_drift_scale_1p62pct_k0",
       "T028": "fr1_drift_yaw_0p165degpm_k0"}                         # v2 H vs round-1 H of the same cell (report only)
R1_RUNS = "/home/ryan/ws/vamr/wp4/outputs"                            # round-1 runs (read only)
WP4_ROOTS = ("/home/ryan/ws/vamr/wp4", "/data/vamr/wp4")              # round 1, all read only: never an OUT or WS parent
GATE_FILE = "gate_s04_approved.json"                                  # written by hand after the user gate (plan §4.2)
K23_ACCEPT_FILE = "gate_s03_k23_accepted.json"                       # plan §4.1 revision V1: hand-written K2/K3 acceptance


def fatal(msg):
    print("FAIL: " + msg, flush=True)
    sys.exit(3)


def env_path(name, default=None):
    v = os.environ.get(name, default)
    if not v:
        sys.exit("set %s (see env.sh)" % name)
    return os.path.realpath(os.path.expanduser(v))


def read_json(p):
    with open(p) as fh:
        return json.load(fh)


def sha256_of(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class Ctx:
    def __init__(self, need_out=True):
        self.repo = env_path("REPO")
        self.repo_r1 = env_path("REPO_R1")
        self.tracker = env_path("TRACKER", os.path.join(HERE, "EXPERIMENT_TRACKER.md"))
        self.inventory = env_path("INVENTORY")
        self.wp2, self.arch = env_path("WP2"), env_path("WP2_ARCHIVE")
        self.out, self.ws = env_path("OUT"), env_path("WS")
        for root in (self.wp2, self.arch) + WP4_ROOTS:
            r = os.path.realpath(root)
            for p in (self.out, self.ws):
                if p == r or (p + "/").startswith(r + "/"):
                    sys.exit("%s must not be inside %s (read-only)" % (p, root))
        self.plan_file = os.path.join(self.out, "plan.tsv")
        self.cache = os.path.join(self.out, "match_cache")
        self.lam = os.path.join(self.out, "lambda.json")
        self.cand = os.path.join(self.out, "candidate.json")
        self.verdict = os.path.join(self.out, "verdict.json")

    def plan_rows(self):
        sys.path.insert(0, self.repo)
        from robust3dgs.v2 import plan as PL
        return PL, PL.make_plan(self.tracker, self.inventory)


# ------------------------------------------------------------------------------------------------ commands per row
def py(c, mod, *args, r1=False):
    return {"cmd": [sys.executable, "-m", mod] + [str(x) for x in args], "repo": c.repo_r1 if r1 else c.repo}


def candidate(c):
    if not os.path.exists(c.cand):
        return None
    return read_json(c.cand)["result"]


def resolve_method(c, r):
    m = r["v2_method"]
    if m not in ("CAND", "CAND-noE"):
        return m
    res = candidate(c)
    if not res or res.get("decision") != "candidate":
        return None
    return res["candidate"] if m == "CAND" else res["candidate_noE"]


def run_dir(c, r, method=None):
    if r["action"] == "train" and r["v2_method"].startswith("CAND"):
        base = "%s/runs/%s_k%s_%s" % (r["scene"], r["cond_base"], r["k"], method)
        return os.path.join(c.out, base)
    return os.path.join(c.out, r["run_rel"])


def row_cmds(c, r, method=None):
    """[{cmd, repo}] of one plan row (train / smoke / lambda / rescore)."""
    a = r["action"]
    if a == "rescore":
        fig = ["--view-figure"] if os.path.basename(r["source"].rstrip("/")) == E1_FIGURE_RUN else []
        return [py(c, "robust3dgs.v2.score", "--wp2-root", c.ws, "--run-dir", r["source"], "--out-dir",
                   os.path.join(c.out, r["out_dir"]), *(["--ref-metrics", r["ref_metrics"]] if r["ref_metrics"] else []), *fig)]
    m = method or r["v2_method"]
    rd = run_dir(c, r, m)
    out_root = os.path.dirname(os.path.dirname(os.path.dirname(rd)))
    common = ["--wp2-root", c.ws, "--out", out_root, "--scene", r["scene"], "--cond", r["cond_base"], "--k", r["k"],
              "--method", m]
    if a == "smoke" and r["bundle"] == "r1":
        return [py(c, "robust3dgs.wp2.train", *common, "--max-iters", r["max_iters"], "--run-suffix", r["run_suffix"],
                   "--keep-full", r1=True),
                py(c, "robust3dgs.v2.score", "--wp2-root", c.ws, "--run-dir", rd)]
    tr = common + ["--cache-dir", c.cache]
    if a in ("smoke", "lambda"):
        tr += ["--max-iters", r["max_iters"], "--run-suffix", r["run_suffix"], "--keep-full"]
    if a == "smoke" and r["lam"] != "":
        tr += ["--lambda", r["lam"]]
    elif a == "train":
        tr += ["--lambda-file", c.lam]
    if r["curve"] == "1":
        tr += ["--curve"]
    out = [py(c, "robust3dgs.v2.train", *tr)]
    if a == "lambda":
        return out + [py(c, "robust3dgs.v2.calib_lambda", "calibrate", "--wp2-root", c.ws, "--run-dir", rd, "--cache-dir", c.cache,
                         "--out", os.path.join(c.out, "lambda", "lambda_calib.json"))]
    out.append(py(c, "robust3dgs.v2.score", "--wp2-root", c.ws, "--run-dir", rd, "--exports"))
    if a == "smoke":
        out.append(py(c, "robust3dgs.v2.checks", "k1", "--run-dir", rd, "--json", os.path.join(rd, "k1.json")))
    if r["curve"] == "1":
        sys.path.insert(0, c.repo)
        from robust3dgs.v2.schedule import snapshot_points
        for n in snapshot_points(int(r["max_iters"])):
            out.append(py(c, "robust3dgs.v2.score", "--wp2-root", c.ws, "--run-dir", rd, "--ckpt",
                          os.path.join(rd, "v2rec", "snapshots", "step-%06d.ckpt" % n), "--out-dir",
                          os.path.join(rd, "eval_v2_snap", "step-%06d" % n)))
    return out


def test_summary_ok(d):
    try:
        sm = read_json(os.path.join(d, "test_summary.json"))
        mt = read_json(os.path.join(d, "test_metrics.json"))
        views = set(mt["views"])
        return bool(sm.get("checks_pass")) and mt.get("split") == "test" and len(views) == len(mt["views"]) > 0 and all(
            set(mt["cells"][c]) == views for c in ("P00", "P01", "P10", "P11"))
    except Exception:
        return False


def summary_ok(d):
    try:
        return bool(read_json(os.path.join(d, "val_summary.json")).get("checks_pass"))
    except Exception:
        return False


def row_done(c, r):
    a = r["action"]
    if a == "rescore":
        d = os.path.join(c.out, r["out_dir"])
        if os.path.basename(r["source"].rstrip("/")) == E1_FIGURE_RUN:          # E1-10 artifacts are part of this row
            vf = os.path.join(d, "val_view_figure")
            if not all(os.path.exists(os.path.join(vf, f)) for f in VIEW_FIGURE_FILES):
                return False
        return summary_ok(d)
    if a == "lambda":
        return os.path.exists(os.path.join(c.out, "lambda", "lambda_calib.json"))
    if a in ("smoke", "train"):
        m = resolve_method(c, r) if a == "train" else r["v2_method"]
        if m is None:
            return False
        rd = run_dir(c, r, m)
        ok = summary_ok(os.path.join(rd, "eval_v2"))
        if ok and a == "smoke" and r["bundle"] == "v2":
            try:
                ok = read_json(os.path.join(rd, "k1.json"))["pass"]
            except Exception:
                ok = False
        if ok and r["curve"] == "1":
            ok = all(summary_ok(d) for d in snapshot_dirs(c, r, rd))
        return ok
    if a == "prep":
        return os.path.exists(prep_marker(c, r))
    return False


def snapshot_dirs(c, r, rd):
    sys.path.insert(0, c.repo)
    from robust3dgs.v2.schedule import snapshot_points
    return [os.path.join(rd, "eval_v2_snap", "step-%06d" % n) for n in snapshot_points(int(r["max_iters"]))]


def prep_marker(c, r):
    return os.path.join(c.out, "prep", "%s.done.json" % r["id"])


# ---------------------------------------------------------------------------------------------- workspace / inputs
def cond_name(r):
    return r["cond"]


def cond_sources(c, scene, name):
    return [os.path.join(root, "data", SCENES[scene], "conditions", name) for root in (c.wp2, c.arch)]


def condition_complete(d):
    try:
        t = read_json(os.path.join(d, "transforms.json"))
        return (os.path.exists(os.path.join(d, t["ply_file_path"])) and len(t["train_filenames"]) > 0 and
                all(os.path.exists(os.path.join(d, f)) for f in t["train_filenames"]))
    except Exception:
        return False


def make_ws(c):
    for sc, long in SCENES.items():
        src, dst = os.path.join(c.wp2, "data", long), os.path.join(c.ws, "data", long)
        os.makedirs(os.path.join(dst, "conditions"), exist_ok=True)
        for x in os.listdir(src):
            if x != "conditions" and not x.startswith("selftest") and x != "sealed" and not os.path.lexists(os.path.join(dst, x)):
                os.symlink(os.path.join(src, x), os.path.join(dst, x))
    if not os.path.lexists(os.path.join(c.ws, "scripts")):
        os.symlink(os.path.join(c.wp2, "scripts"), os.path.join(c.ws, "scripts"))
    wp1, link = os.path.join(os.path.dirname(c.wp2), "wp1"), os.path.join(os.path.dirname(c.ws), "wp1")
    if os.path.isdir(wp1) and not os.path.lexists(link):
        os.symlink(wp1, link)


def needed_conditions(rows):
    """(scene, folder) of every row with a real condition (k2 folders of s06 are built by make_k2.py)."""
    out = set()
    for r in rows:
        if r["action"] in ("train", "smoke", "lambda", "rescore") and not r["cond"].endswith("_k2"):
            out.add((r["scene"], r["cond"]))
    return sorted(out)


def prepare(c, rows):
    make_ws(c)
    linked = bad = 0
    for sc, name in needed_conditions(rows):
        dst = os.path.join(c.ws, "data", SCENES[sc], "conditions", name)
        if os.path.lexists(dst):
            if condition_complete(dst):
                continue
            if os.path.islink(dst):
                os.unlink(dst)
            else:
                fatal("incomplete condition %s: remove it and run prepare again" % dst)
        src = next((s for s in cond_sources(c, sc, name) if condition_complete(s)), None)
        if not src:
            print("FAIL  condition %s is complete neither on tool nor in the va archive" % name, flush=True)
            bad += 1
            continue
        os.symlink(src, dst)
        linked += 1
    print("conditions: %d needed, %d linked now, %d missing" % (len(needed_conditions(rows)), linked, bad), flush=True)
    if bad:
        fatal("%d conditions missing" % bad)
    return 0


# ------------------------------------------------------------------------------------------------------- running
def gpu_used_mb(gpu):
    try:
        o = subprocess.run(["nvidia-smi", "-i", str(gpu), "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           stdout=subprocess.PIPE, universal_newlines=True).stdout
        return int(o.split()[0])
    except Exception:
        return 10 ** 6


def call(x, log):
    env = dict(os.environ, PYTHONPATH=x["repo"], PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
    with open(log, "a") as fh:
        fh.write("\n$ PYTHONPATH=%s %s\n" % (x["repo"], " ".join(x["cmd"])))
        fh.flush()
        return subprocess.run(x["cmd"], stdout=fh, stderr=subprocess.STDOUT, env=env, cwd=HERE).returncode


def tail(log, n=15):
    try:
        return " | ".join(open(log).read().strip().splitlines()[-n:])[-1500:]
    except Exception:
        return ""


def log_row(c, r, status, minutes, rid, info):
    line = "%s\t%s\t%s\t%s\t%.1f min\t%s\t%s" % (time.strftime("%F %H:%M"), r["segment"], r["id"], status, minutes, rid, info)
    print(line, flush=True)
    with open(os.path.join(c.out, "formal_log.tsv"), "a") as fh:
        fh.write(line + "\n")


def run_row(c, r, dry):
    """One plan row with one retry (identical configuration).  True = done."""
    a = r["action"]
    if a == "prep":
        return run_prep(c, r, dry)
    method = resolve_method(c, r) if a == "train" else None
    if dry and a == "train" and method is None:
        method = r["v2_method"]                                # placeholder CAND / CAND-noE (decided in s05)
    if a == "train" and method is None:
        fatal("%s needs candidate.json with a candidate (%s)" % (r["id"], r["v2_method"]))
    if not dry and a == "train" and method.endswith("E") and not os.path.exists(c.lam):
        fatal("%s (%s) needs the frozen lambda %s (s03: calib_lambda freeze, value in DECISIONS.md)" % (r["id"], method, c.lam))
    cmds = row_cmds(c, r, method)
    if dry:
        for x in cmds:
            print("    PYTHONPATH=%s %s" % (x["repo"], " ".join(x["cmd"])))
        return True
    rid = os.path.basename(run_dir(c, r, method)) if a != "rescore" else os.path.basename(os.path.dirname(r["out_dir"]))
    os.makedirs(os.path.join(c.out, "logs"), exist_ok=True)
    log = os.path.join(c.out, "logs", "%s_%s_%s.log" % (r["segment"], r["id"], rid))
    t0 = time.time()
    good = False
    for attempt in (1, 2):
        if attempt == 2:
            rd = run_dir(c, r, method) if a != "rescore" else None
            if rd and os.path.isdir(rd):                       # identical configuration, fresh folder; the failed one is kept
                os.rename(rd, "%s.failed_%d" % (rd, int(time.time())))
            with open(log, "a") as fh:
                fh.write("\n### retry (attempt 2, identical configuration)\n")
        good = all(call(x, log) == 0 for x in cmds) and row_done(c, r)
        log_row(c, r, "ok" if good else "FAILED attempt %d" % attempt, (time.time() - t0) / 60, rid,
                "" if good else tail(log, 6))
        if good:
            break
    return good


def run_prep(c, r, dry):
    os.makedirs(os.path.join(c.out, "prep"), exist_ok=True)
    if r["id"] == "T001":
        conds = [os.path.join(c.ws, "data", "fr1_desk", "conditions", x) for x in
                 ("fr1_clean", "fr1_pose_rot_7p34deg_k0", "fr1_pose_trans_7p46cm_k0", "fr1_drift_scale_1p62pct", "fr1_drift_yaw_0p165degpm")]
        cmds = [py(c, "robust3dgs.v2.matches", "build", "--cache-dir", c.cache, *sum((["--cond", x] for x in conds), []))]
    elif r["id"] in ("T117", "T119"):
        sc = "fr1" if r["id"] == "T117" else "fr3"
        cmds = [{"cmd": [sys.executable, os.path.join(HERE, "make_k2.py"), "--scene", sc], "repo": c.repo}]
    else:                                                     # T118 / T120: caches of the confirmation conditions (E only)
        res = candidate(c)
        if not res or not res.get("candidate_has_E"):
            if not dry:
                with open(prep_marker(c, r), "w") as fh:
                    json.dump({"skipped": "candidate has no epipolar term"}, fh)
            print("  %s skipped: candidate has no epipolar term" % r["id"], flush=True)
            return True
        sc = r["scene"]
        conds = sorted({os.path.join(c.ws, "data", SCENES[sc], "conditions", x["cond"]) for x in load_rows(c)
                        if x["segment"] == "s06" and x["action"] == "train" and x["scene"] == sc})
        cmds = [py(c, "robust3dgs.v2.matches", "build", "--cache-dir", c.cache, *sum((["--cond", x] for x in conds), []))]
    if dry:
        for x in cmds:
            print("    PYTHONPATH=%s %s" % (x["repo"], " ".join(x["cmd"])))
        return True
    os.makedirs(os.path.join(c.out, "logs"), exist_ok=True)
    log = os.path.join(c.out, "logs", "%s_%s_prep.log" % (r["segment"], r["id"]))
    t0 = time.time()
    good = all(call(x, log) == 0 for x in cmds)
    if good and r["id"] == "T001":
        idx = read_json(os.path.join(c.cache, "index.json"))
        keys = {idx["conditions"][os.path.basename(x)]["key"] for x in conds}
        for k in sorted(keys):
            good = good and call(py(c, "robust3dgs.v2.matches", "inspect", "--cache-dir", c.cache, "--key", k), log) == 0
        with open(os.path.join(c.out, "prep", "T001_identity.json"), "w") as fh:
            json.dump({"conditions": {os.path.basename(x): idx["conditions"][os.path.basename(x)]["key"] for x in conds},
                       "one_shared_key": len(keys) == 1}, fh, indent=1)
        print("  fr1 core conditions share one cache key: %s (%d keys)" % (len(keys) == 1, len(keys)), flush=True)
    log_row(c, r, "ok" if good else "FAILED", (time.time() - t0) / 60, "prep", "" if good else tail(log, 6))
    if good:
        with open(prep_marker(c, r), "w") as fh:
            json.dump({"done": time.strftime("%F %T")}, fh)
    return good


def load_rows(c):
    if not os.path.exists(c.plan_file):
        fatal("no plan: run  python wp4v2_queue.py plan")
    with open(c.plan_file, newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def by_id(rows):
    return {r["id"]: r for r in rows}


def check(c, args, name):
    os.makedirs(os.path.join(c.out, "checks"), exist_ok=True)
    out = os.path.join(c.out, "checks", name + ".json")
    log = os.path.join(c.out, "logs", "checks.log")
    if os.path.exists(out):                                    # a result is only ever the one computed now (no stale file)
        os.remove(out)
    rc = call(py(c, "robust3dgs.v2.checks", *args, "--json", out), log)
    print("%s  %s (%s)" % ("PASS" if rc == 0 else "FAIL", name, out), flush=True)
    return rc == 0


def k23_inputs(c, rows):
    """{path relative to OUT: sha256} of every file the K2/K3 checks read (the four smoke runs of K2_ROWS/K3_ROWS)."""
    ids = by_id(rows)
    sys.path.insert(0, c.repo)
    from robust3dgs.v2.checks import k23_input_files
    out = {}
    for d in sorted({run_dir(c, ids[i]) for i in set(K2_ROWS.values()) | set(K3_ROWS.values())}):
        for f in k23_input_files(d):
            out[os.path.relpath(f, c.out)] = sha256_of(f)
    return out


def k23_check_values(res):
    """the K2/K3 numbers an acceptance names: d, tolerance and pass of one checks/K2.json or K3.json result."""
    return {"d": float(res["d_ab"]["d"]), "tolerance": float(res["tolerance"]), "pass": bool(res["pass"])}


def k23_acceptance(c, rows):
    """(accepted, reason).  Plan §4.1 revision V1: a failed K2/K3 passes only if $OUT/gate_s03_k23_accepted.json exists,
    records an affirmative decision (decision.accepted is true, the user's words, the date), names for K2 and K3 the
    accepted values (d, tolerance, pass) that equal the ones just computed in checks/K2.json and K3.json, and holds a sha256
    list equal to the current K2/K3 input files."""
    p = os.path.join(c.out, K23_ACCEPT_FILE)
    if not os.path.exists(p):
        return False, "no acceptance file %s" % p
    try:
        acc = read_json(p)
    except Exception as e:
        return False, "acceptance file unreadable: %s" % e
    miss = [k for k in ("decision", "k2", "k3", "inputs") if not acc.get(k)]
    if miss:
        return False, "acceptance file lacks %s" % ", ".join(miss)
    dec = acc["decision"]
    if not (isinstance(dec, dict) and dec.get("accepted") is True and dec.get("user_words") and dec.get("date")):
        return False, "decision is not an affirmative acceptance (needs accepted: true, user_words, date)"
    for name in ("k2", "k3"):
        try:
            want = acc[name]["accepted_values"]
            now = k23_check_values(read_json(os.path.join(c.out, "checks", name.upper() + ".json")))
        except Exception as e:
            return False, "%s: accepted values or current check result unreadable (%s)" % (name.upper(), e)
        num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
        if (not isinstance(want.get("pass"), bool) or want["pass"] != now["pass"] or
                any(not num(want.get(k)) or not math.isfinite(now[k]) or abs(want[k] - now[k]) > 1e-12 * max(1.0, abs(now[k]))
                    for k in ("d", "tolerance"))):
            return False, "%s: accepted values %s differ from the current result %s" % (name.upper(), want, now)
    try:
        have = k23_inputs(c, rows)
    except FileNotFoundError as e:
        return False, str(e)
    want = acc["inputs"]
    if set(have) != set(want):
        return False, "K2/K3 input files differ from the acceptance file: missing %s, new %s" % (
            sorted(set(want) - set(have))[:5], sorted(set(have) - set(want))[:5])
    bad = sorted(k for k in have if have[k] != want[k])
    if bad:
        return False, "sha256 of K2/K3 inputs changed since the acceptance: %s" % bad[:5]
    return True, "accepted by %s (decision %s; K2/K3 values equal; %d input files, sha256 equal)" % (
        K23_ACCEPT_FILE, dec.get("date"), len(have))


def segment_gates(c, seg, rows, dry):
    """Checks that close a segment; a failure stops the queue (FAIL line, exit 3) except the R0b reports."""
    ids = by_id(rows)
    if dry:
        print("  gates after %s: %s" % (seg, {"s03": "K2, K3, R0", "s04": "- (user gate follows)", "s05": "R0b reports (no stop), E1 checks, candidate.json",
                                              "s06": "verdict.json", "test": "-"}[seg]))
        return
    if seg == "s03":
        d = lambda i: run_dir(c, ids[i])
        k2 = check(c, ["k2", "--a", d(K2_ROWS["a"]), "--b", d(K2_ROWS["b"]), "--rerun", d(K2_ROWS["rerun"])], "K2")
        k3 = check(c, ["k3", "--a", d(K3_ROWS["a"]), "--b", d(K3_ROWS["b"]), "--rerun", d(K3_ROWS["rerun"])], "K3")
        if not (k2 and k3):                                    # plan §4.1 revision V1 (after data): acceptance file
            ok, why = k23_acceptance(c, rows)
            os.makedirs(os.path.join(c.out, "checks"), exist_ok=True)
            with open(os.path.join(c.out, "checks", "K23_acceptance.json"), "w") as fh:
                json.dump({"k2_pass": k2, "k3_pass": k3, "accepted": ok, "reason": why, "file": K23_ACCEPT_FILE,
                           "time": time.strftime("%F %T %z")}, fh, indent=1)
            print("%s  K2/K3 (K2 %s, K3 %s): %s" % ("ACCEPTED" if ok else "FAIL", "PASS" if k2 else "FAIL",
                                                     "PASS" if k3 else "FAIL", why), flush=True)
            if not ok:
                fatal("K2/K3 failed (K2 %s, K3 %s; see %s/checks/K2.json, K3.json) and not accepted: %s"
                      % ("PASS" if k2 else "FAIL", "PASS" if k3 else "FAIL", c.out, why))
        if not check(c, ["r0", "--new", os.path.join(c.out, ids[R0_ROW]["out_dir"]), "--ref", os.path.join(c.out, ids[RS_ROW]["out_dir"])], "R0"):
            fatal("R0 (v2 H fr1 clean k0 vs round-1 re-score) failed: find the cause (plan §4.1)")
    if seg == "s05":
        for i, cond in R0B.items():                            # reported, never blocking (plan §4.2)
            ref = os.path.join(c.out, "e1", "fr1", "%s_so3hi_exp_linear" % cond, "eval_v2")
            check(c, ["r0", "--new", os.path.join(c.out, ids[i]["out_dir"]), "--ref", ref], "R0b_" + i)
        log = os.path.join(c.out, "logs", "checks.log")
        if call(py(c, "robust3dgs.v2.e1_checks", "--plan", c.plan_file, "--out-root", c.out, "--out",
                   os.path.join(c.out, "e1_checks.json")), log) != 0:
            fatal("E1 checks failed (scorer or negative controls): see %s/e1_checks.json" % c.out)
        if call(py(c, "robust3dgs.v2.selection", "--out-root", c.out, "--cache-index", os.path.join(c.cache, "index.json"),
                   "--out", c.cand), log) != 0:
            fatal("selection script failed: see %s" % log)
        print("candidate.json: %s" % json.dumps({k: candidate(c).get(k) for k in ("decision", "candidate", "reason")}), flush=True)
    if seg == "s06":
        log = os.path.join(c.out, "logs", "checks.log")
        if call(py(c, "robust3dgs.v2.confirm", "--out-root", c.out, "--candidate", c.cand, "--cache-index",
                   os.path.join(c.cache, "index.json"), "--out", c.verdict), log) != 0:
            fatal("confirmation verdict failed: see %s" % log)


def segment_rows(c, rows, seg):
    out = []
    for r in rows:
        if r["segment"] != seg:
            continue
        if seg == "s06" and r["action"] == "train" and r["v2_method"] == "CAND-noE":
            res = candidate(c)
            if not (res and res.get("pairing_runs_needed")):
                continue
        out.append(r)
    return out


def run_test(c, rows, dry):
    """Final test scoring (plan §4.7): every non-smoke model, four cells, once."""
    res = candidate(c)
    if not dry:
        if res is None:
            fatal("test needs candidate.json (the last val decisions come first)")
        if res.get("decision") == "candidate" and not os.path.exists(c.verdict):
            fatal("test needs verdict.json (confirmation) first")
    models = []
    for r in rows:
        if r["action"] == "rescore":
            models.append((r, r["source"], os.path.join(c.out, os.path.dirname(r["out_dir"]), "sealed_v2")))
        elif r["action"] == "train" and r["segment"] != "test":
            m = resolve_method(c, r) if not dry else (r["v2_method"] if not r["v2_method"].startswith("CAND") else "CAND")
            if m is None or (r["v2_method"] == "CAND-noE" and not (res or {}).get("pairing_runs_needed")):
                continue
            rd = run_dir(c, r, m)
            if dry or os.path.exists(os.path.join(rd, "slim.ckpt")):
                models.append((r, rd, os.path.join(rd, "sealed_v2")))
    print("test: %d models (maximum %d)" % (len(models), 196), flush=True)
    if dry:
        return 0
    os.makedirs(os.path.join(c.out, "test"), exist_ok=True)
    hp = os.path.join(c.out, "test", "pre_test_hashes.json")
    now = {"candidate.json": sha256_of(c.cand), "verdict.json": sha256_of(c.verdict) if os.path.exists(c.verdict) else None,
           "models": [m[1] for m in models]}
    if not os.path.exists(hp):
        with open(hp, "w") as fh:
            json.dump(dict(now, time=time.strftime("%F %T")), fh, indent=1)
    else:                                                     # resume: the val decisions and the model list are frozen
        old = read_json(hp)
        diff = [k for k in now if old.get(k) != now[k]]
        if diff:
            fatal("test resume: %s changed since the test started (%s): the test is scored once" % (", ".join(diff), hp))
    bad = 0
    for r, rd, out in models:
        if os.path.exists(os.path.join(out, "test_summary.json")):
            if test_summary_ok(out):
                continue
            fatal("%s: an earlier test score exists but is not valid (checks / cells): not rescored automatically" % out)
        log = os.path.join(c.out, "logs", "test_%s.log" % os.path.basename(rd.rstrip("/")))
        good = False
        for attempt in (1, 2):
            good = call(py(c, "robust3dgs.v2.score", "--wp2-root", c.ws, "--run-dir", rd, "--out-dir", out, "--split", "test",
                           "--allow-test"), log) == 0
            if good:
                break
        log_row(c, r, "ok" if good else "FAILED", 0.0, os.path.basename(rd), "test")
        bad += not good
    return 1 if bad else 0


def run(c, until, gpu, dry, verbose=False, rows=None):
    rows = load_rows(c) if rows is None else rows
    if until not in SEGMENTS:
        fatal("unknown segment %s (segments: %s)" % (until, " ".join(SEGMENTS)))
    if not dry:
        if os.environ.get("CUDA_VISIBLE_DEVICES") != str(gpu):
            fatal("CUDA_VISIBLE_DEVICES must be %s (use run.sh / start.sh)" % gpu)
        slot = open(os.path.join(c.out, ".gpu%s.lock" % gpu), "a")
        try:
            fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fatal("another queue already uses GPU %s" % gpu)
        if gpu_used_mb(gpu) >= 1500:
            fatal("GPU %s is in use by someone else (%d MB)" % (gpu, gpu_used_mb(gpu)))
    for seg in SEGMENTS[:SEGMENTS.index(until) + 1]:
        if seg == "test":
            if run_test(c, rows, dry):
                fatal("test scoring: some models failed twice (listed in formal_log.tsv)")
            continue
        if seg == "s06" and not dry:
            res = candidate(c)
            if res is None:
                fatal("s06 needs candidate.json (run s05 first)")
            if res.get("decision") != "candidate":
                print("s06: no qualified candidate (%s): no confirmation" % res.get("reason"), flush=True)
                continue
        if seg == "s05" and not dry and not os.path.exists(os.path.join(c.out, GATE_FILE)):
            fatal("user gate after the minimal 8 (plan §4.2): s05 starts only after the user's decision is written to "
                  "%s/%s (by the orchestrator, by hand)" % (c.out, GATE_FILE))
        todo = segment_rows(c, rows, seg)
        print("=== segment %s: %d rows" % (seg, len(todo)), flush=True)
        fails = 0
        for r in todo:
            if not dry and row_done(c, r):
                continue
            if dry and verbose:
                print("  %s %s %s %s k%s %s" % (r["id"], r["action"], r["scene"], r["cond"], r["k"], r["method"]))
            if dry and not verbose:
                continue
            if not dry and shutil.disk_usage(c.out).free < 30e9:
                fatal("less than 30 GB free at OUT")
            if not run_row(c, r, dry):
                fails += 1
                if r["action"] in ("smoke", "lambda", "prep") or r["id"] in (RS_ROW, R0_ROW):
                    fatal("%s %s failed twice: s03 pre-runs block everything after them (plan §4.1)" % (r["id"], r["action"]))
        if fails:
            fatal("segment %s: %d rows failed twice (see formal_log.tsv)" % (seg, fails))
        segment_gates(c, seg, rows, dry)
    return 0


def dry_run(c, until, verbose):
    PL, rows = c.plan_rows()
    cnt = PL.counts(rows)
    print("tracker: %s (%d rows)" % (c.tracker, len(rows)))
    for seg in SEGMENTS[:SEGMENTS.index(until) + 1]:
        print("segment %-4s plan %s  tracker %s  %s" % (seg, cnt[seg], PL.EXPECTED[seg], "MATCH" if cnt[seg] == PL.EXPECTED[seg] else "MISMATCH"))
    s06u = sum(1 for r in rows if r["segment"] == "s06" and r["action"] == "train" and r["conditional"] == "0")
    print("s06 trainings: %d unconditional + %d pairing (only if needed) = max %d" % (
        s06u, cnt["s06"]["train"] - s06u, cnt["s06"]["train"]))
    print("test models (max): %d" % len(PL.test_models(rows)))
    print("curve runs (snapshots): %d" % sum(1 for r in rows if r["action"] == "train" and r["curve"] == "1"))
    bad = PL.check_counts(rows)
    print("COUNTS " + ("MATCH THE TRACKER" if not bad else "DIFFER: " + "; ".join(bad)))
    if verbose:
        run(c, until, 0, True, True, rows=rows)
    return 0 if not bad else 3


def preflight(c, gpu):
    ok = [True]

    def say(good, text, hard=True):
        print(("OK    " if good else ("FAIL  " if hard else "NOTE  ")) + text, flush=True)
        if not good and hard:
            ok[0] = False
    from importlib import metadata
    for mod, want in EXPECT.items():
        try:
            v = metadata.version(mod)
        except Exception:
            v = "missing"
        say(v.split("+")[0] == want, "%s %s (expected %s)" % (mod, v, want), hard=mod != "opencv-python")
    for root, name in ((os.path.dirname(c.repo), "v2 bundle"), (os.path.dirname(c.repo_r1), "round-1 bundle copy")):
        p = subprocess.run(["sha256sum", "-c", "--quiet", "MANIFEST.sha256"], cwd=root, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        say(p.returncode == 0, "%s %s: MANIFEST.sha256 %s" % (name, root, "OK" if p.returncode == 0 else p.stdout[-300:]))
    e = dict(os.environ, PYTHONPATH=c.repo, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-c", "import robust3dgs.v2.train, robust3dgs.v2.score, robust3dgs.v2.matches;"
                        "from robust3dgs.wp2 import protocol as P; P.register_method_env();"
                        "from nerfstudio.configs.method_configs import all_methods; assert 'robust-splatfacto' in all_methods"],
                       env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    say(p.returncode == 0, "v2 code imports, robust-splatfacto registered" + ("" if p.returncode == 0 else "\n" + p.stdout[-800:]))
    say(os.path.exists(c.inventory), "reuse inventory %s" % c.inventory)
    if gpu is not None:
        say(gpu_used_mb(gpu) < 1500, "GPU %s: %d MB in use" % (gpu, gpu_used_mb(gpu)))
    os.makedirs(c.out, exist_ok=True)
    free = shutil.disk_usage(c.out).free / 1e9
    say(free > 80, "%.0f GB free at OUT (this round: < 60 GB)" % free)
    PL, rows = c.plan_rows()
    bad = PL.check_counts(rows)
    say(not bad, "plan counts = tracker" + ("" if not bad else ": " + "; ".join(bad)))
    miss = [s for r in rows if r["action"] == "rescore" for s in (r["source"], r["ref_metrics"])
            if s and not os.path.exists(s)]
    say(not miss, "re-score sources and stored metrics present (%d missing)" % len(miss))
    print("PREFLIGHT " + ("PASSED" if ok[0] else "FAILED"), flush=True)
    return 0 if ok[0] else 1


def status(c):
    rows = load_rows(c)
    for seg in SEGMENTS[:-1]:
        sr = segment_rows(c, rows, seg)
        print("segment %-4s: %3d / %3d done" % (seg, sum(row_done(c, r) for r in sr), len(sr)))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("plan")
    d = sp.add_parser("dry-run")
    d.add_argument("--until", default="test")
    d.add_argument("-v", "--verbose", action="store_true")
    sp.add_parser("preflight").add_argument("--gpu")
    sp.add_parser("prepare")
    p = sp.add_parser("run")
    p.add_argument("--until", required=True)
    p.add_argument("--gpu", required=True)
    sp.add_parser("status")
    sp.add_parser("k23-inputs")                                # sha256 of the K2/K3 inputs (for the acceptance file)
    g = sp.add_parser("gate-check")                            # the s03 gate alone, on finished rows; runs nothing
    g.add_argument("--segment", default="s03", choices=["s03"])
    a = ap.parse_args()
    c = Ctx()
    if a.cmd == "plan":
        PL, rows = c.plan_rows()
        bad = PL.check_counts(rows)
        if bad:
            fatal("plan counts differ from the tracker: %s" % "; ".join(bad))
        os.makedirs(c.out, exist_ok=True)
        PL.write_plan(rows, c.plan_file)
        print("plan: %d rows -> %s; counts %s" % (len(rows), c.plan_file, PL.counts(rows)))
        return 0
    if a.cmd == "dry-run":
        return dry_run(c, a.until, a.verbose)
    if a.cmd == "preflight":
        return preflight(c, a.gpu)
    if a.cmd == "prepare":
        return prepare(c, load_rows(c))
    if a.cmd == "k23-inputs":
        print(json.dumps(k23_inputs(c, load_rows(c)), indent=1, sort_keys=True))
        return 0
    if a.cmd == "gate-check":
        rows = load_rows(c)
        todo = [r["id"] for r in segment_rows(c, rows, a.segment) if not row_done(c, r)]
        if todo:
            fatal("gate-check: %s rows not done: %s" % (a.segment, todo))
        segment_gates(c, a.segment, rows, False)
        print("GATE %s PASSED (no row run)" % a.segment, flush=True)
        return 0
    if a.cmd == "run":
        return run(c, a.until, a.gpu, False)
    return status(c)


if __name__ == "__main__":
    sys.exit(main())
