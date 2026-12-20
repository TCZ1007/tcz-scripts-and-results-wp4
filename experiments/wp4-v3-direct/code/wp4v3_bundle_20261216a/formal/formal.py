#!/usr/bin/env python
"""WP4 round 1 on tool: plan, prepare, run, status.  Python 3.8, standard library only.

    python formal.py plan                     write $OUT/plan.tsv (every run of every stage) and print the counts
    python formal.py preflight [--gpu 0]      read-only checks of the server, the WP2 workspace, the va archive and the env
    python formal.py prepare [--stages A,B0]  make $OUT/vamr/wp2v2 (links to WP2's conditions on tool or in the va archive;
                                              a condition found in neither is rebuilt by WP2's scripts)
    python formal.py run --stage C1 --gpu 0   run what is left of a stage on one GPU (--kind clean = only this kind)
    python formal.py status                   done / left per stage, failures
    python formal.py controls                 stage A vs WP2's own numbers (pass / fail)

Environment variables WP2 (WP2 workspace on tool, only read), WP2_ARCHIVE (archive of va's WP2 workspace on tool, only
read), OUT (WP4 output root), REPO (Towards_Robuster_3DGS), LOCAL (optional, a folder on the machine's own disk: a run
trains there and is moved to OUT when it is finished; off on tool).
so3hi = WP2's so3 with pose learning rate 1e-3 instead of Nerfstudio's 1e-4.  Nothing is ever written inside WP2 or the
archive, sealed/ is never opened, only the val split is evaluated.

Round 1 runs only the levels next to WP2's critical points (WIN, 实验计划.md §2); in every stage the critical level of a
kind comes first, then its neighbours (ORDER).  WP2's runs are found through WP2's manifest lock (host + attempt):
host tool -> $WP2/outputs/..., host va -> $WP2_ARCHIVE/outputs/...

Stages (实验计划.md §3-4)
  A   controls: fixed and so3 retrained with the WP4 code on the clean references (k0)                        4 trainings
  B0  WP2's own fixed / so3 runs re-scored: clean k0-k4, every window cell k0 (so3 on the pose kinds)         72 re-scores
  C1  the main method so3hi_exp_linear, k0: clean + every window cell                                        34 trainings
  C2  ablations, k0: clean so3hi / exp_linear / so3hi_exp_blur; so3hi on pose_rot, pose_trans; exp_linear on
      exposure; so3hi_exp_blur on blur                                                                       26 trainings
  B1  WP2's runs re-scored, k1 (no noise, stride; clean k1 is in B0)                                          48 re-scores
  D   second repeat k1 of C1 + C2 (no noise, stride)                                                         56 trainings
  E   optional third repeat k2 on chosen cells (E_CELLS, empty by default)
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import glob
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time

SCENES = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
KINDS = ["pose_rot", "pose_trans", "drift_scale", "drift_yaw", "blur", "exposure", "noise", "stride"]
POSE = KINDS[:4]
MAIN = "so3hi_exp_linear"                                               # the method under test (configs/wp2/methods.yaml)
BLUR = "so3hi_exp_blur"                                                 # the same plus the motion-blur model
UNIT = {"pose_rot": "deg", "pose_trans": "cm", "drift_scale": "pct", "drift_yaw": "degpm", "blur": "s",
        "exposure": "ev", "noise": "dn", "stride": ""}
PER_K = {"pose_rot", "pose_trans", "exposure", "noise", "stride", "joint"}   # condition folder depends on k
# round-1 window (level index 1-6), critical level first, then its neighbours (实验计划.md §2, §4)
ORDER = {"pose_rot": [4, 3, 5], "pose_trans": [4, 3, 5], "drift_scale": [4, 3], "drift_yaw": [4, 3],
         "exposure": [5, 4], "blur": [6, 5], "noise": [5], "stride": [2]}
WIN = {kd: sorted(v) for kd, v in ORDER.items()}
STAGES = ["A", "B0", "C1", "C2", "B1", "D", "E"]
C1 = {kd: [MAIN] for kd in ["clean"] + KINDS}
C2 = {"clean": ["so3hi", "exp_linear", BLUR], "pose_rot": ["so3hi"], "pose_trans": ["so3hi"], "exposure": ["exp_linear"],
      "blur": [BLUR]}
ONCE = ("noise", "stride")                                              # side-effect checks only: k0 only
E_CELLS = []                                                            # stage E: [(kind, level, method)], k2, both scenes
FIELDS = ["stage", "action", "scene", "kind", "level", "value", "cond", "k", "method"]
EXPECT = {"torch": "2.1.2", "nerfstudio": "1.1.5", "gsplat": "1.4.0"}
HERE = os.path.dirname(os.path.abspath(__file__))
NEEDED = os.path.join(HERE, "wp2_needed_runs.tsv")                      # WP2 runs this round re-scores (B0 + B1)


def env_path(name):
    v = os.environ.get(name)
    if not v:
        sys.exit("set %s (see env.sh)" % name)
    return os.path.realpath(os.path.expanduser(v))


def fatal(msg):
    """stop the whole queue: one FAIL line, exit code 3 (start.sh stops on it)"""
    print("FAIL: " + msg, flush=True)
    sys.exit(3)


class Ctx:
    def __init__(self):
        self.wp2, self.out, self.repo = env_path("WP2"), env_path("OUT"), env_path("REPO")
        self.arch = env_path("WP2_ARCHIVE")
        for root in (self.wp2, self.arch):
            if (self.out + "/").startswith(root + "/"):
                sys.exit("OUT must not be inside %s" % root)
        self.ws = os.path.join(self.out, "vamr", "wp2v2")             # same layout as WP2's: WP2 reads ../wp1
        self.plan_file = os.path.join(self.out, "plan.tsv")
        self._lock = None

    def lock(self):
        """WP2's manifest lock {run_id: entry} (identical on tool and in the archive: check_wp2_archive.py)"""
        if self._lock is None:
            p = os.path.join(self.wp2, "outputs", "manifest.lock.json")
            try:
                self._lock = {r["run_id"]: r for r in read_json(p)["runs"]}
            except (OSError, ValueError, KeyError, TypeError) as e:
                fatal("WP2's manifest lock %s cannot be read: %r" % (p, e))
        return self._lock


def read_json(p):
    with open(p) as fh:
        return json.load(fh)


def token(x):
    s = ("%.10f" % float(x)).rstrip("0").rstrip(".")
    return s.replace(".", "p")


# ------------------------------------------------------------------------------------------------- plan
def levels(c, scene):
    """{kind: [6 values]} of a scene, names checked against WP2's own condition names."""
    L = read_json(os.path.join(c.wp2, "data", SCENES[scene], "levels.json"))["kinds"]
    out = {}
    for kind in KINDS:
        vals = L[kind]["levels"]
        if len(vals) != 6:
            sys.exit("%s %s: expected 6 levels, got %s" % (scene, kind, vals))
        dirs = L[kind].get("k0_condition_dirs") or []
        if len(dirs) != 6:
            sys.exit("%s %s: expected 6 k0_condition_dirs, got %d" % (scene, kind, len(dirs)))
        for v, d in zip(vals, dirs):
            if os.path.basename(d) != cond_dir_name(cond_base(scene, kind, v), kind, 0):
                sys.exit("condition name mismatch: %s vs %s" % (cond_base(scene, kind, v), d))
        out[kind] = vals
    return out


def cond_base(scene, kind, value):
    if kind == "clean":
        return scene + "_clean"
    return "%s_%s_%s%s" % (scene, kind, token(value), UNIT[kind])


def cond_dir_name(base, kind, k):
    return "%s_k%d" % (base, int(k)) if kind in PER_K else base


def run_id(r):
    return "%s_k%s_%s" % (r["cond"], r["k"], r["method"])


def make_plan(c):
    cells = {}                                             # scene -> [(kind, level index, value)] of the window
    for sc in SCENES:
        lv = levels(c, sc)
        cells[sc] = [("clean", 0, "")] + [(kd, i, lv[kd][i - 1]) for kd in KINDS for i in WIN[kd]]
    rank = lambda kd, i: -1 if kd == "clean" else ORDER[kd].index(i)
    rows = []

    def add(stage, action, spec, k, only=None):
        """spec {kind: [methods]}; rows ordered: clean, then every kind's critical level, then the neighbours"""
        for rk in range(-1, max(len(v) for v in ORDER.values())):
            for sc in SCENES:
                for kd, i, v in cells[sc]:
                    if kd in spec and rank(kd, i) == rk and (only is None or (kd, i) in only):
                        for m in spec[kd]:
                            rows.append(dict(stage=stage, action=action, scene=sc, kind=kd, level=i, value=v,
                                             cond=cond_base(sc, kd, v), k=k, method=m))
    wp2 = {kd: ["fixed", "so3"] if kd in POSE else ["fixed"] for kd in KINDS}
    add("A", "train", {"clean": ["fixed", "so3"]}, 0)
    for k in range(5):                                     # WP2's five clean references: seed-to-seed spread
        add("B0", "rescore", {"clean": ["fixed", "so3"]}, k)
    add("B0", "rescore", wp2, 0)
    add("C1", "train", C1, 0)
    add("C2", "train", C2, 0)
    add("B1", "rescore", {kd: m for kd, m in wp2.items() if kd not in ONCE}, 1)
    add("D", "train", {kd: C1.get(kd, []) + C2.get(kd, []) for kd in ["clean"] + KINDS if kd not in ONCE}, 1)
    for kd, i, m in E_CELLS:
        add("E", "train", {kd: [m]}, 2, only={(kd, i)})
    return rows


def write_plan(c):
    rows = make_plan(c)
    os.makedirs(c.out, exist_ok=True)
    with open(c.plan_file, "w", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS, delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    return rows


def load_plan(c, stages=None):
    if not os.path.exists(c.plan_file):
        sys.exit("no plan: run  python formal.py plan")
    with open(c.plan_file, newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    return [r for r in rows if not stages or r["stage"] in stages]


def needed_runs():
    """run ids of data/wp2_needed_runs.tsv (made from 实验计划.md §2 by scripts/wp2_window_table.py)"""
    with open(NEEDED, newline="") as fh:
        return [r["run_id"] for r in csv.DictReader(fh, delimiter="\t")]


# ------------------------------------------------------------------------------------------- where things are
def wp2_run_folder(c, rid, scene):
    """attempt folder of WP2's accepted run, from WP2's manifest lock: host tool -> $WP2, host va -> $WP2_ARCHIVE"""
    m = c.lock().get(rid)
    if not m or m.get("status") != "ok":
        return None
    root = {"tool": c.wp2, "va": c.arch}.get(m.get("host"))
    try:
        att = int(m["attempt"])
    except (KeyError, TypeError, ValueError):
        return None
    return os.path.join(root, "outputs", scene, "runs", rid, "a%d" % att) if root else None


def wp2_attempt(c, r):
    """WP2's accepted attempt folder of this run if its checkpoint and config are there, or None"""
    a = wp2_run_folder(c, run_id(r), r["scene"])
    if a and os.path.exists(os.path.join(a, "slim.ckpt")) and len(glob.glob(os.path.join(a, "ns/*/*/run/config.yml"))) == 1:
        return a
    return None


def wp2_run_meta(c, r):
    a = wp2_run_folder(c, "%s_k%s_fixed" % (r["cond"], r["k"]), r["scene"])
    f = os.path.join(a, "run_meta.json") if a else None
    return read_json(f) if f and os.path.exists(f) else None


def train_dir(c, r):
    return os.path.join(c.out, r["scene"], "runs", run_id(r))


def eval_dir(c, r):
    if r["action"] == "rescore":                            # never retrained: a missing WP2 checkpoint is an error
        return os.path.join(c.out, "wp2_rescore", r["scene"], run_id(r), "eval")
    return os.path.join(train_dir(c, r), "eval")


def metrics_ok(d):
    try:
        m = read_json(os.path.join(d, "val_metrics.json"))
        read_json(os.path.join(d, "val_record.json"))
        return m["split"] == "val" and "aligned" in m["score_types"] and "tto" in m["score_types"]
    except Exception:
        return False


# ------------------------------------------------------------------------------------------ workspace, conditions
def condition_complete(d):
    """transforms.json, point cloud and every training image are there"""
    try:
        t = read_json(os.path.join(d, "transforms.json"))
        return (os.path.exists(os.path.join(d, t["ply_file_path"])) and len(t["train_filenames"]) > 0 and
                all(os.path.exists(os.path.join(d, f)) for f in t["train_filenames"]))
    except Exception:
        return False


def cond_name(r):
    return cond_dir_name(r["cond"], r["kind"], r["k"])


def cond_sources(c, r):
    """where WP2 keeps this condition: tool's workspace first, then the va archive"""
    return [os.path.join(root, "data", SCENES[r["scene"]], "conditions", cond_name(r)) for root in (c.wp2, c.arch)]


def changed_files(d, meta):
    """files of a rebuilt condition that are not the ones WP2 recorded for its run"""
    out = []
    for p, want in ((meta or {}).get("input_hash_record") or {}).get("files") or []:
        f = os.path.join(d, p)
        if not os.path.exists(f):
            out.append(p)
            continue
        with open(f, "rb") as fh:
            if hashlib.sha256(fh.read()).hexdigest() != want:
                out.append(p)
    return out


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
    if os.path.isdir(wp1) and not os.path.lexists(link):      # raw TUM sequence of fr3
        os.symlink(wp1, link)


def prepare(c, rows):
    make_ws(c)
    todo = {}
    for r in rows:
        todo.setdefault((r["scene"], cond_name(r)), r)
    linked = {c.wp2: 0, c.arch: 0}
    built = bad = 0
    for (sc, name), r in todo.items():
        dst = os.path.join(c.ws, "data", SCENES[sc], "conditions", name)
        if os.path.lexists(dst):
            if condition_complete(dst):
                continue
            if os.path.islink(dst):
                os.unlink(dst)
            else:
                sys.exit("incomplete condition %s: remove it and run prepare again" % dst)
        src = next((s for s in cond_sources(c, r) if condition_complete(s)), None)
        if src:
            os.symlink(src, dst)
            linked[c.wp2 if src.startswith(c.wp2 + "/") else c.arch] += 1
            continue
        print("NOTE  %s is complete neither on tool nor in the archive: rebuilt with WP2's script" % name, flush=True)
        cmd = [sys.executable, "scripts/s03_60_make_condition.py", sc]
        cmd += ["--clean"] if r["kind"] == "clean" else ["--comp", "%s=%s" % (r["kind"], r["value"])]
        cmd += ["--k", str(r["k"])]
        p = subprocess.run(cmd, cwd=c.ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        m = re.search(r"input_hash\(fixed, seeds \d+,\d+\) = ([0-9a-f]{64})", p.stdout)
        if p.returncode != 0 or not m or not condition_complete(dst):
            print("FAILED to build %s: %s" % (name, (p.stdout.strip().splitlines() or ["no output"])[-1]), flush=True)
            bad += 1
            continue
        meta = wp2_run_meta(c, r)
        want = (meta or {}).get("input_hash")
        want = want.get("sha256") if isinstance(want, dict) else want
        state = "no WP2 hash to compare" if not want else ("input hash = WP2" if want == m.group(1) else "INPUT HASH DIFFERS FROM WP2")
        built += 1
        print("built %s: %s" % (name, state), flush=True)
        if state.startswith("INPUT"):
            diff = changed_files(dst, meta)
            print("  different files: %s" % (", ".join(diff[:6]) + (" ..." if len(diff) > 6 else "") or "none listed"), flush=True)
            if diff == ["sparse_pc.ply"]:                   # initial points differ by float rounding on another CPU
                print("  only the initial point cloud: rounding, kept", flush=True)
            else:                                           # not WP2's input: set aside, so that its runs are skipped
                os.rename(dst, "%s.differs_%d" % (dst, time.time()))
                bad += 1
    print("conditions: %d needed, %d linked to tool's WP2, %d linked to the va archive, %d built, %d problems" % (
        len(todo), linked[c.wp2], linked[c.arch], built, bad))
    if bad:
        print("FAIL: %d conditions could not be prepared" % bad, flush=True)
    return 1 if bad else 0


# --------------------------------------------------------------------------------------------------- preflight
def sha256_of(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def archive_check(c):
    """run check_wp2_archive.py (read-only, ~1 min): (good, one-line summary)"""
    e = dict(os.environ, TSV=NEEDED, WP2=c.wp2, WP2_ARCHIVE=c.arch)
    p = subprocess.run([sys.executable, os.path.join(HERE, "check_wp2_archive.py")], env=e,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    probs = [x for x in p.stdout.splitlines() if x.startswith("PROBLEM")]
    try:
        s = json.JSONDecoder().raw_decode(p.stdout[re.search(r"^\{", p.stdout, re.M).start():])[0]
    except (AttributeError, ValueError):
        return False, "archive check printed no summary (exit %d): %s" % (p.returncode, p.stdout.strip()[-400:])
    good = (p.returncode == 0 and not probs and s.get("runs") == s.get("ok") == 120 and s.get("cond_missing") == []
            and s.get("lock_same_on_both") is True)
    text = "WP2 runs complete (tool + va archive, sha256 = WP2 manifest lock): %s of %s, hosts %s, conditions missing %s, " \
           "lock the same on both %s" % (s.get("ok"), s.get("runs"), s.get("by_host"), s.get("cond_missing"), s.get("lock_same_on_both"))
    return good, text + "".join("\n      " + x for x in probs[:10])


def preflight(c, gpu):
    ok = [True]

    def say(good, text, fatal=True):
        print(("OK    " if good else ("FAIL  " if fatal else "NOTE  ")) + text, flush=True)
        if not good and fatal:
            ok[0] = False
    say(sys.version_info >= (3, 8), "python %s" % sys.version.split()[0])
    from importlib import metadata
    for mod, want in EXPECT.items():
        try:
            v = metadata.version(mod)
        except Exception:
            v = "missing"
        say(v.split("+")[0] == want, "%s %s (WP2 used %s)" % (mod, v, want))
    for sc, long in SCENES.items():
        d = os.path.join(c.wp2, "data", long)
        for f in ("norm.json", "split.json", "levels.json", "frames"):
            say(os.path.exists(os.path.join(d, f)), os.path.join(d, f))
        for f in ("norm.json", "split.json", "levels.json", "views.json"):    # the archive's runs were made with these
            a = os.path.join(c.arch, "data", long, f)
            same = os.path.exists(a) and os.path.exists(os.path.join(d, f)) and sha256_of(a) == sha256_of(os.path.join(d, f))
            say(same, "%s/%s identical on tool and in the va archive" % (long, f))
    e = dict(os.environ, PYTHONPATH=c.repo)
    p = subprocess.run([sys.executable, "-c", "import robust3dgs.wp2.train, robust3dgs.wp2.evaluate, robust3dgs.methods.cli;"
                        "from robust3dgs.wp2 import protocol as P; P.register_method_env();"
                        "from nerfstudio.configs.method_configs import all_methods; assert 'robust-splatfacto' in all_methods"],
                       env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    say(p.returncode == 0, "WP4 code imports and robust-splatfacto is registered" + ("" if p.returncode == 0 else "\n" + p.stdout[-800:]))
    t = subprocess.run([sys.executable, "-c", "import torch;print(torch.cuda.is_available(), torch.cuda.device_count())"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout.strip()
    say(t.startswith("True"), "CUDA visible: %s (CUDA_VISIBLE_DEVICES=%s)" % (t, os.environ.get("CUDA_VISIBLE_DEVICES")))
    if gpu is not None:
        say(gpu_used_mb(gpu) < 1500, "GPU %s: %d MB in use" % (gpu, gpu_used_mb(gpu)))
    os.makedirs(c.out, exist_ok=True)
    free = shutil.disk_usage(c.out).free / 1e9
    say(free > 60, "%.0f GB free at OUT (this round needs about 40 GB: 0.3 GB per run)" % free)
    rows = write_plan(c)
    n = {st: sum(r["stage"] == st for r in rows) for st in STAGES}
    say(all(n[st] == want for st, want in PLAN_COUNTS.items()), "plan rows %s (实验计划.md §4: %s)" % (n, PLAN_COUNTS))
    rs = sorted(run_id(r) for r in rows if r["action"] == "rescore")
    say(rs == sorted(needed_runs()), "re-score rows of the plan = wp2_needed_runs.tsv (%d)" % len(rs))
    good, text = archive_check(c)
    say(good, text)
    ck = [r for r in rows if r["action"] == "rescore" and wp2_attempt(c, r)]
    say(len(ck) == len(rs), "WP2 checkpoints found through the manifest lock: %d of %d" % (len(ck), len(rs)))
    conds = {(r["scene"], cond_name(r)): r for r in rows}
    have = sum(any(condition_complete(s) for s in cond_sources(c, r)) for r in conds.values())
    say(have == len(conds), "conditions complete on tool or in the archive: %d of %d (the rest are rebuilt by prepare)" % (
        have, len(conds)), fatal=False)
    print("PREFLIGHT " + ("PASSED" if ok[0] else "FAILED"), flush=True)
    return 0 if ok[0] else 1


PLAN_COUNTS = {"A": 4, "B0": 72, "C1": 34, "C2": 26, "B1": 48, "D": 56, "E": len(E_CELLS) * 2}


# --------------------------------------------------------------------------------------------------------- run
def gpu_used_mb(gpu):
    try:
        o = subprocess.run(["nvidia-smi", "-i", str(gpu), "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           stdout=subprocess.PIPE, universal_newlines=True).stdout
        return int(o.split()[0])
    except Exception:
        return 10 ** 6


def claim(c, rid, gpu):
    """one run is worked on by one process; a claim left by a dead process on this machine is taken over"""
    d = os.path.join(c.out, "claims")
    os.makedirs(d, exist_ok=True)
    fh = open(os.path.join(d, rid + ".lock"), "a+")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    fh.seek(0)
    fh.truncate()
    fh.write("%s pid %d gpu %s %s\n" % (socket.gethostname(), os.getpid(), gpu, time.strftime("%F %T")))
    fh.flush()
    return fh


def call(cmd, log, env):
    with open(log, "a") as fh:
        fh.write("\n$ %s\n" % " ".join(cmd))
        fh.flush()
        return subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env).returncode


def local_root():
    """folder on the machine's own disk to train in (va's network disk slows training down), or None"""
    p = os.environ.get("LOCAL")
    if not p:
        return None
    try:
        os.makedirs(p, exist_ok=True)
        return p if shutil.disk_usage(p).free > 10e9 else None
    except OSError:
        return None


def move_home(src, dst):
    """finished run folder: machine's own disk -> OUT"""
    tmp = dst + ".part"
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(src, tmp, symlinks=True)
    if os.path.isdir(dst):                                  # leftover of a failed attempt (never a finished run)
        shutil.rmtree(dst)
    os.rename(tmp, dst)
    shutil.rmtree(src, ignore_errors=True)


def one_run(c, r, env, dry):
    rid = run_id(r)
    logdir = os.path.join(c.out, "logs")
    if not dry:
        os.makedirs(logdir, exist_ok=True)
    log = os.path.join(logdir, "%s_%s.log" % (r["stage"], rid))
    att = wp2_attempt(c, r) if r["action"] == "rescore" else None
    py = [sys.executable, "-m"]
    if r["action"] == "rescore":
        if not att:
            print("FAIL  %s: WP2's checkpoint was not found (manifest lock host/attempt %s); re-scores are never retrained"
                  % (rid, wp2_run_folder(c, rid, r["scene"])), flush=True)
            return False
        cmds = [py + ["robust3dgs.wp2.evaluate", "--wp2-root", c.ws, "--run-dir", att, "--out-dir", eval_dir(c, r)]]
    else:
        home = train_dir(c, r)
        base = c.out if dry else (local_root() or c.out)
        cmds = [py + ["robust3dgs.wp2.evaluate", "--wp2-root", c.ws, "--run-dir", home]]
        if not os.path.exists(os.path.join(home, "slim.ckpt")):
            cmds.insert(0, py + ["robust3dgs.wp2.train", "--wp2-root", c.ws, "--out", base, "--scene", r["scene"], "--cond", r["cond"],
                                 "--k", str(r["k"]), "--method", r["method"], "--skip-existing"]
                        + (["--max-iters", os.environ["TEST_ITERS"]] if os.environ.get("TEST_ITERS") else []))
    if dry:
        print("\n".join(" ".join(x) for x in cmds))
        return True
    for x in cmds:
        if call(x, log, env) != 0:
            return False
        if "robust3dgs.wp2.train" in x and base != c.out:
            move_home(os.path.join(base, r["scene"], "runs", rid), home)
    return metrics_ok(eval_dir(c, r))


def summary_line(c, r):
    try:
        s = read_json(os.path.join(eval_dir(c, r), "val_metrics.json"))["summary"]
        return "  ".join("%s %.2f/%.3f" % (st, s[st]["psnr_mean"], s[st]["lpips_mean"]) for st in ("aligned", "local", "localw", "tto") if st in s)
    except Exception:
        return "-"


def run_stage(c, stages, gpu, dry, limit, force, kinds=None):
    """exit 0 = every run of the stages is finished, 1 = some runs failed (FAILED / SKIP lines), 3 = stopped (FAIL: line)"""
    bad_stage = [s for s in stages if s not in STAGES]
    if bad_stage:
        fatal("unknown stage %s (stages: %s)" % (",".join(bad_stage), " ".join(STAGES)))
    rows = [r for r in load_plan(c, stages) if not kinds or r["kind"] in kinds]
    if os.environ.get("TEST_ITERS"):                        # only to test these scripts, see start.sh
        print("TEST MODE: %s steps, 1 run per call -- NOT results" % os.environ["TEST_ITERS"], flush=True)
        limit = 1
    if not dry:
        if os.environ.get("CUDA_VISIBLE_DEVICES") != str(gpu):
            fatal("CUDA_VISIBLE_DEVICES must be %s (use run.sh)" % gpu)
        os.makedirs(c.out, exist_ok=True)
        slot = open(os.path.join(c.out, ".gpu%s.lock" % gpu), "a")
        try:
            fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fatal("another formal run already uses GPU %s" % gpu)
        if gpu_used_mb(gpu) >= 1500 and not force:
            fatal("GPU %s is in use by someone else (%d MB)" % (gpu, gpu_used_mb(gpu)))
    env = dict(os.environ, PYTHONPATH=c.repo, PYTHONUNBUFFERED="1")
    n = fails = streak = 0
    for r in rows:
        if metrics_ok(eval_dir(c, r)):
            continue
        rid = run_id(r)
        if dry:
            print("# %s %s" % (r["stage"], rid))
            one_run(c, r, env, True)
            continue
        if limit and n >= limit:
            break
        if shutil.disk_usage(c.out).free < 30e9:
            fatal("less than 30 GB free at OUT, stopping")
        lock = claim(c, rid, gpu)
        if lock is None or metrics_ok(eval_dir(c, r)):
            continue
        if not condition_complete(os.path.join(c.ws, "data", SCENES[r["scene"]], "conditions", cond_name(r))):
            print("FAIL  SKIP %s: its condition is missing or differs from WP2's, see prepare" % rid, flush=True)
            fails += 1
            continue
        t0, good = time.time(), False
        for attempt in (1, 2):                              # one retry, as WP2
            good = one_run(c, r, env, False)
            if good:
                break
        n += 1
        line = "%s\t%s\t%s\tgpu%s\t%.1f min\t%s\t%s" % (time.strftime("%F %H:%M"), r["stage"], "ok" if good else "FAILED", gpu,
                                                     (time.time() - t0) / 60, rid, summary_line(c, r) if good else "see logs/")
        print(line, flush=True)
        with open(os.path.join(c.out, "formal_log.tsv"), "a") as fh:
            fh.write(line + "\n")
        lock.close()
        fails += not good
        streak = 0 if good else streak + 1
        if streak >= 3:
            fatal("3 runs failed in a row, stopping (see %s/logs/)" % c.out)
    left = sum(not metrics_ok(eval_dir(c, r)) for r in rows) if not (dry or limit) else 0
    bad = bool(fails or left) and not dry
    print("%sstage %s on GPU %s: %d runs done now, %d failed, %d not finished" % (
        "FAIL: " if bad else "", ",".join(stages), gpu, n, fails, left), flush=True)
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ status, controls
def status(c):
    rows = load_plan(c)
    for st in STAGES:
        sr = [r for r in rows if r["stage"] == st]
        done = sum(metrics_ok(eval_dir(c, r)) for r in sr)
        tr = sum(r["action"] == "train" for r in sr)
        print("stage %-2s: %3d / %3d done   (%d trainings, %d re-scores)" % (st, done, len(sr), tr, len(sr) - tr))
    return 0


def controls(c):
    """stage A (WP4 code) vs WP2: aligned PSNR of the same condition and seed, against WP2's seed-to-seed spread.
    Also: our re-score of WP2's checkpoint must reproduce WP2's stored per-view aligned PSNR."""
    bad = 0
    for r in load_plan(c, ["A"]):
        b = dict(r, action="rescore")
        seeds = []
        for k in range(5):
            d = eval_dir(c, dict(b, k=k))
            if wp2_attempt(c, dict(b, k=k)) and metrics_ok(d):
                seeds.append(read_json(os.path.join(d, "val_metrics.json"))["summary"]["aligned"]["psnr_mean"])
        if not metrics_ok(eval_dir(c, r)) or len(seeds) < 2:
            print("NOT READY  %s (needs stage A and B0 clean runs)" % run_id(r))
            bad += 1
            continue
        ours = read_json(os.path.join(eval_dir(c, r), "val_metrics.json"))["summary"]["aligned"]["psnr_mean"]
        m = sum(seeds) / len(seeds)
        sd = (sum((x - m) ** 2 for x in seeds) / (len(seeds) - 1)) ** 0.5
        tol = max(0.1, 3 * sd)
        good = abs(ours - m) <= tol
        bad += not good
        print("%s  %s: WP4 code %.3f dB, WP2 %.3f +- %.3f dB over %d seeds (tolerance %.2f)" % (
            "PASS" if good else "FAIL", run_id(r), ours, m, sd, len(seeds), tol))
        att = wp2_attempt(c, b)
        if not att:
            print("FAIL  %s: WP2's checkpoint folder is gone" % run_id(b))
            bad += 1
            continue
        stored = os.path.join(att, "eval", "val_metrics.json")
        a, w = read_json(os.path.join(eval_dir(c, b), "val_metrics.json"))["score_types"]["aligned"], read_json(stored)["score_types"]["aligned"]
        dmax = max(abs(a[v]["psnr"] - w[v]["psnr"]) for v in w)
        bad += dmax > 1e-3
        print("%s  %s: re-score reproduces WP2's stored per-view PSNR to %.1e dB" % ("PASS" if dmax <= 1e-3 else "FAIL", run_id(r), dmax))
    print("CONTROLS " + ("PASSED" if not bad else "FAILED (%d)" % bad))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("plan")
    sp.add_parser("preflight").add_argument("--gpu")
    sp.add_parser("prepare").add_argument("--stages", default="A,B0,C1,C2,B1,D")
    p = sp.add_parser("run")
    p.add_argument("--stage", required=True, help="comma list out of " + ",".join(STAGES))
    p.add_argument("--gpu", required=True)
    p.add_argument("--kind", default="", help="comma list of degradation kinds (default: all)")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--limit", type=int, default=0, help="stop after this many runs")
    p.add_argument("--force", action="store_true", help="start although the GPU has memory in use")
    sp.add_parser("status")
    sp.add_parser("controls")
    a = ap.parse_args()
    c = Ctx()
    if a.cmd == "plan":
        write_plan(c)
        return status(c)
    if a.cmd == "preflight":
        return preflight(c, a.gpu)
    if a.cmd == "prepare":
        return prepare(c, load_plan(c, a.stages.split(",")))
    if a.cmd == "run":
        return run_stage(c, a.stage.split(","), a.gpu, a.dry_run, a.limit, a.force, [x for x in a.kind.split(",") if x])
    if a.cmd == "status":
        return status(c)
    return controls(c)


if __name__ == "__main__":
    sys.exit(main())
