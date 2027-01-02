#!/usr/bin/env python3
"""Final experiment (FROZEN_RULES_v4_pose.md section 23): conditions, packages, caches, solves, per-cell checks, Y
packages and the serial GPU queue.  Nothing is scored here.  Run through code/final_v23.sh (bundle environment).

    python final_v23.py prep  --sub 1a [--seeds 4,5,6] [--jobs 8] [--steps conds,pkgs,caches,solves] [--modes robust,...]
                                CPU, seed by seed: conditions (generate + check),
                                N packages (+ verify), match / loop caches, solves of the sub-phase's modes, per-cell
                                checks (Y vs X / Y vs e1s), Y packages of the cells that need their own training
    python final_v23.py train --subs 1a[,1c,...] [--seeds 4,5,6]    GPU, serial, in plan order (seed, condition, config);
                                rows whose inputs are not ready yet are deferred; waits while the PAUSE file exists;
                                ends when every row is trained or reused, or when nothing is ready and no prep is running
    python final_v23.py plan  --subs 1a [--seeds ...]               print the plan with each row's state
    python final_v23.py status

Reuse (23.4): B (e1s) whose output equals its input is the Frozen run; e1qs equal to e1s is the B run; B3 equal to the
input is the Frozen run; e1s_plain equal to the input is the plain run.  From rule 23.25 on Method B is e1h (the decision
by left-out loops) and the analysis arm e1hqs: an output equal to the input is the Frozen run, an output within 1e-8 of a
trained e1s run's is that run, e1hqs equal to e1h is the B run; e1s stays only where it is trained (1a).
From rule 23.42 on Method B is b6 (the sixth version of 23.40): without drift its rows count the e1h runs (poses bitwise the
same), with drift an output equal to the input is the Frozen run, one within 1e-8 of a trained e1h run's is that run.  Existing runs (same package, seed, config) are
reused when their run_meta.json is ok.  A run folder left incomplete by an operational failure is moved to
~/wp4v4p/attempts/final_v23/ with the reason, then retrained (23.4: never because of a score).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(os.environ.get("V23_SPEC_DIR", HERE))))
import v23_spec as SP  # noqa: E402

PY = os.environ.get("PY", sys.executable)
PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
WP2 = Path(os.environ["WP2_DATA"])
BUNDLE = Path(os.environ["BUNDLE"])
WS = Path.home() / "wp2_local"
GEN = WS / "scripts_v4p"
PYW = Path.home() / "miniforge3" / "envs" / "wp2-replica-cpu" / "bin" / "python"
FINAL = OUT / "final_v23"
LOGS = FINAL / "logs"
CELLCHK = FINAL / "cellcheck"
CONDCHK = OUT / "cond_checks"
PAUSE = FINAL / "PAUSE"
PAUSE_DISK = FINAL / "PAUSE_DISK"     # the orchestrator's disk guard: F: (host of the WSL disk) is running low
PREP_RUNNING = FINAL / "prep_running"
ATTEMPTS = Path.home() / "wp4v4p" / "attempts" / "final_v23"
GEN_FILES = ("s03_60_make_condition.py", "s03_70_check_condition.py", "v2_cond.py", "v2_pert.py", "v2_common.py", "tum_lib.py")

# config -> (package source, solve mode or None, reuse-if-equal rule)
#   pkg 'N' = the condition's N package; 'Y' = the solve's Y package
CONFIG = {
    "frozen": ("N", None), "plain": ("N", None), "nf": ("N", None), "nf_depth": ("N", None), "frozen_depth": ("N", None),
    "e1s": ("Y", "e1s"), "e1s_plain": ("Y", "e1s"), "e1qs": ("Y", "e1qs"), "b3": ("Y", "b3"),
    "e1h": ("Y", "e1h"), "e1hqs": ("Y", "e1hqs"),            # 23.25: the earlier Method B and its analysis arm
    "b6": ("Y", "b6"),                                       # 23.42: Method B
    "robust": ("Y", "robust"), "robust_plain": ("Y", "robust"), "ext": ("Y", "ext"),
    "ext_depth": ("Y", "ext"),                                 # 23.47: the poses of ext, map with the depth loss
}
CONFIG.update({m: ("N", None) for m in SP.A_VARIANTS})       # 23.16
EPI_CACHE = OUT / "epi_cache_v23"
EPI_OK = FINAL / "epi_ok"
NOAMP_FILE = FINAL / "noamp_followup.json"     # 23.18: written from the phase-1 table by `final_v23.py noamp`
COMBO_CHK = FINAL / "combo_check_2x"           # 23.18: package check of each follow-up cell (gates its training)
# external pipeline (23.5): raw sequences, the harness-built input sequences, ORB-SLAM3 runs (one per scene and seed)
EXT_RAW = {"fr1": Path.home() / "ext" / "raw" / "rgbd_dataset_freiburg1_desk",
           "fr3": Path.home() / "ext" / "raw" / "rgbd_dataset_freiburg3_long_office_household"}
EXT_SEQ = Path.home() / "wp4v4p" / "data" / "ext_seq"
EXT_SEQ_O3D = Path.home() / "wp4v4p" / "data" / "ext_seq_o3d"
EXT_RUNS = OUT / "ext"
ORB = Path.home() / "ext" / "ORB_SLAM3"
PANGOLIN = Path.home() / "ext" / "pangolin_install"
EXT_MIN_TRACKED = 0.80          # 23.15: below this the prep stops and the user decides (was 0.95, the 23.13 fallback)
# 23.13: ORB-SLAM3's trajectory is the biggest map's at the end; Open3D if a run covers < 95 % of the training frames.
# 23.14: ORB-SLAM3 fr1 k4 covered 85.1 %, so every cell would use Open3D (0.19.0; 0.20.0's ScalableTSDFVolume extracts
# no surface).  23.15 (user): the external comparison is ORB-SLAM3 after all; missing training frames are interpolated
# (23.5), coverage is reported; the Open3D runs are kept for a decision after the main experiment
EXT_ENGINE = "orbslam3"
O3D_ENV = Path.home() / "miniforge3" / "envs" / "wp2-replica-cpu"
REUSE = {"e1s": ("X", "frozen"), "e1s_plain": ("X", "plain"), "b3": ("X", "frozen"), "e1qs": ("e1s", "e1s")}
SAME_OUTPUT = 1e-8              # 23.25: e1h output this close to a trained e1s run's (rotation entries, metres) = that run
JITTER_ONLY = ("e1qs", "e1hqs")     # analysis arms: only conditions with jitter
OLD_B = "e1h"                       # 23.42: without drift b6 gives its poses bit for bit; no b6 solve there
PLANNED_ONLY = ("b3", "robust", "ext", "e1s")   # solved only for the conditions whose configurations use them


def b_pair(cid: str):
    """23.42: Frozen and Method B; e1h only where b6 counts its run (no drift).  In 1a and 1c the trained e1h rows with drift stay
    as "the form of the drift is known" (appendix)"""
    return ("frozen", "b6") if SP.has_drift(cid) else ("frozen", "e1h", "b6")


def plan_rows(sub: str):
    """23.9 sub-phase -> [(condition id, config)] in queue order within one seed"""
    P = SP.PHASES
    if sub == "1a":
        return [(c, m) for c in P["1a"] for m in ("frozen", "e1s", "e1h", "b6")]      # e1s: fixed limits, trained before 23.25
    if sub == "1b":
        return ([(c, m) for c in SP.A_SET for m in ["nf", "nf_depth", "frozen_depth", "robust"] + SP.A_VARIANTS] +
                [(c, "ext") for c in SP.EXT_SET])
    if sub == "1c":
        return ([(c, m) for c in P["1c"] for m in ("frozen", "e1h", "b6")] +
                [(c, m) for c in SP.PLAIN_SET for m in ("plain", "e1s_plain", "robust_plain")] +
                [(c, "plain") for c in SP.PLAIN_FROZEN_EXTRA])
    if sub == "1d":
        return ([(c, "e1hqs") for c in P["1a"] + P["1c"] if SP.has_jitter(c) and not SP.has_drift(c)] + [("rot5", "b3")])
    if sub == "2":
        return ([(c, m) for c in P["2"] for m in b_pair(c)] + [(c, "e1hqs") for c in P["2"] if SP.has_jitter(c) and not SP.has_drift(c)] +
                [(c, "b3") for c in ("rot3", "rot4")] + [(c, "plain") for c in SP.PLAIN_EXPO_EXTRA])
    if sub == "2x":                             # 23.18: L3 / L4 follow-up of the combinations that failed 23.7 item 6
        return [(c, m) for c, _, _ in noamp_rows() for m in b_pair(c)]
    if sub == "2xchk":                          # 23.18: photometric-only blur cells for the package check; prep only
        return [(q, "frozen") for q in dict.fromkeys(q for _, _, q in noamp_rows() if q.startswith("blur"))]
    if sub == "3":
        return [("show4", m) for m in b_pair("show4")]
    if sub == "4":                              # 23.17: Method A's 2 x 2 on H at L3 / L4 jitter, at the very end
        return [(c, m) for c in SP.A_L34 for m in SP.A_L34_CONFIGS]
    if sub == "5":                              # 23.45: scale drift, Frozen and Method B
        return [(c, m) for c in SP.SCALE for m in ("frozen", "b6")]
    if sub == "6":                              # 23.46: Method A (L and H, both with Depth + E) under drift
        return [(c, m) for c in SP.A_DRIFT for m in SP.A_DRIFT_CONFIGS]
    if sub == "7":                              # 23.47: ORB-SLAM3 with the depth loss, on Clean only
        return [(c, "ext_depth") for c in SP.EXT_DEPTH]
    if sub == "traj":                           # 23.3: CPU-only part of the staggered 3 x 3; prep only, never queued
        return [(c, m) for c in SP.TRAJ_ONLY for m in ("e1h", "b6")]
    raise SystemExit("unknown sub-phase %r" % sub)


def sub_cids(sub: str):
    seen = []
    for c, _ in plan_rows(sub):
        if c not in seen:
            seen.append(c)
    return seen


def sub_modes(sub: str):
    """solve modes of a sub-phase; e1h after e1s and e1hqs after e1h (their cell checks compare in this order)"""
    ms = {CONFIG[m][1] for _, m in plan_rows(sub) if CONFIG[m][1]}
    return sorted(ms | ({"e1h"} if ms & {"e1hqs", "b6"} else set()), key=lambda m: (m == "b6", m.startswith("e1h"), m))


# ------------------------------------------------------------------------------------------------ helpers
def rj(p: Path):
    return json.load(open(p))


def noamp_rows():
    """23.18: [(follow-up condition, pose-only, photometric-only)] of the combinations judged amplified ([] before the
    phase-1 table has been read)"""
    if not NOAMP_FILE.exists():
        return []
    return [r for combo in rj(NOAMP_FILE)["amplified"] for r in SP.noamp_followup(combo)]


def sd(s: str) -> Path:
    return WP2 / SP.SCENE_DIR[s]


def cname(s: str, cid: str, k: int) -> str:
    return SP.cond_name(s, cid, k)


def cond_dir(s: str, cid: str, k: int) -> Path:
    n = cname(s, cid, k)
    for g in ("v4p", "conditions"):
        if (sd(s) / g / n).is_dir():
            return sd(s) / g / n
    return sd(s) / "v4p" / n


def log_row(*cols) -> None:
    FINAL.mkdir(parents=True, exist_ok=True)
    with open(FINAL / "final_v23_log.tsv", "a") as fh:
        fh.write("\t".join([time.strftime("%Y-%m-%dT%H:%M:%S")] + [str(c) for c in cols]) + "\n")


def sh(args, tag: str, cwd=None, check=True) -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(LOGS / ("%s.log" % tag), "a") as fh:
        fh.write("\n### %s  %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(str(a) for a in args)))
        fh.flush()
        rc = subprocess.run([str(a) for a in args], stdout=fh, stderr=subprocess.STDOUT, cwd=cwd).returncode
    log_row(tag, rc, round(time.time() - t0, 1))
    print("%-72s exit %d  (%.0f s)" % (tag, rc, time.time() - t0), flush=True)
    if rc != 0 and check:
        raise SystemExit("STOP: %s failed (exit %d); see %s" % (tag, rc, LOGS / ("%s.log" % tag)))
    return rc


def run_parallel(items, jobs: int) -> None:
    """items [(tag, args)], at most `jobs` at once, each on one core of its own (the sandbox drops thread limits: six
    solves with 24 threads each needed 5 min per solve); no new job after a failure."""
    LOGS.mkdir(parents=True, exist_ok=True)
    pending, running, failed = list(items), [], []
    free = list(range(max(0, os.cpu_count() - jobs), os.cpu_count()))      # the last cores; the training keeps the others
    while pending or running:
        while pending and not failed and free:
            tag, args = pending.pop(0)
            core = free.pop(0)
            fh = open(LOGS / ("%s.log" % tag), "a")
            fh.write("\n### %s  %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(str(a) for a in args)))
            fh.flush()
            running.append((tag, subprocess.Popen(["taskset", "-c", str(core)] + [str(a) for a in args], stdout=fh,
                                                  stderr=subprocess.STDOUT), fh, time.time(), core))
            print("%-72s started (%d running)" % (tag, len(running)), flush=True)
        time.sleep(3)
        for item in list(running):
            tag, p, fh, t0, core = item
            rc = p.poll()
            if rc is None:
                continue
            fh.close()
            running.remove(item)
            free.append(core)
            log_row(tag, rc, round(time.time() - t0, 1), "parallel x%d, one core each" % jobs)
            print("%-72s exit %d  (%.0f s)" % (tag, rc, time.time() - t0), flush=True)
            if rc != 0:
                failed.append("%s (exit %d)" % (tag, rc))
        if failed:
            pending.clear()
    if failed:
        raise SystemExit("STOP: %s; see %s" % ("; ".join(failed), LOGS))


def traj_dir(s: str, cid: str, k: int, mode: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "traj" / TV.run_id(TV.root_cell(PKG, s, cname(s, cid, k)), k, mode)


def run_dir(s: str, pkg: str, k: int, method: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "runs" / TV.run_id(TV.root_cell(PKG, s, pkg), k, method)


def solve_ok(d: Path) -> bool:
    return (d / "psolve_meta.json").exists() and rj(d / "psolve_meta.json").get("exit") == 0 and \
        rj(d / "psolve_meta.json").get("access_check_pass") is True


def trained(rd: Path) -> bool:
    return (rd / "run_meta.json").exists() and rj(rd / "run_meta.json").get("ok") is True


def load_Y(d: Path) -> np.ndarray:
    return np.asarray(np.load(str(d / "Y.npz"), allow_pickle=False)["Y"], dtype=np.float64)


def load_X(s: str, c: str) -> np.ndarray:
    return np.asarray(np.load(str(PKG / s / c / "train" / "X.npz"), allow_pickle=False)["X"], dtype=np.float64)


def pkg_ok(s: str, c: str) -> bool:
    return (PKG / s / c / "train" / "PKG_MANIFEST.json").exists() and (FINAL / "pkg_verify" / ("%s.ok" % c)).exists()


# ------------------------------------------------------------------------------------------------ CPU prep
def check_generator() -> None:
    import filecmp

    for f in GEN_FILES:
        if not filecmp.cmp(GEN / f, BUNDLE / "wp2gen" / f, shallow=False):
            raise SystemExit("STOP: %s differs from the bundle's wp2gen copy" % (GEN / f))


def prep_conds(s: str, cid: str, k: int) -> None:
    c = cname(s, cid, k)
    d = cond_dir(s, cid, k)
    if not d.exists():
        args = [PYW, GEN / "s03_60_make_condition.py", s, "--k", k, "--group", "v4p"]
        if cid == "clean":
            args.append("--clean")
        for kind, lv in SP.comps(s, cid):
            args += ["--comp", "%s=%r" % (kind, lv)]
        sh(args, "make_%s" % c, cwd=WS)
        if not d.exists():
            raise SystemExit("STOP: %s was not created under the expected name (naming rule mismatch)" % d)
    CONDCHK.mkdir(parents=True, exist_ok=True)
    chk = CONDCHK / ("%s.json" % c)
    if not (chk.exists() and rj(chk).get("ok")):
        sh([PYW, GEN / "s03_70_check_condition.py", d, "--out", chk], "check_%s" % c, cwd=WS)
        if not rj(chk).get("ok"):
            raise SystemExit("STOP: condition check failed for %s" % c)


def prep_pkg(s: str, cid: str, k: int) -> None:
    c = cname(s, cid, k)
    if not (PKG / s / c).exists():
        sh([PY, "-m", "robust3dgs.v3.package", "cell", "--scene", s, "--cond-dir", cond_dir(s, cid, k),
            "--wp2-scene-dir", sd(s), "--pkg-root", PKG], "pkg_%s" % c)
    ok = FINAL / "pkg_verify" / ("%s.ok" % c)
    if not ok.exists():
        ok.parent.mkdir(parents=True, exist_ok=True)
        sh([PY, "-m", "robust3dgs.v3.package", "verify", "--pkg", PKG / s / c, "--wp2-scene-dir", sd(s),
            "--out", FINAL / "pkg_verify" / ("%s.json" % c)], "verify_%s" % c)
        ok.write_text(time.strftime("%Y-%m-%dT%H:%M:%S\n"))


def prep_caches(s: str, cid: str, k: int) -> None:
    c = cname(s, cid, k)
    done = FINAL / "caches" / ("%s.ok" % c)
    if done.exists():
        return
    sh([PY, "-m", "robust3dgs.v3.psolve", "match", "--pkg-root", PKG, "--scene", s, "--pkg", c,
        "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s)], "match_%s" % c)
    sh([PY, "-m", "robust3dgs.v3.psolve", "loopmatch", "--pkg-root", PKG, "--scene", s, "--pkg", c,
        "--cache-root", OUT / "loop_cache_v4p", "--wp2-scene-dir", sd(s)], "loopmatch_%s" % c)
    done.parent.mkdir(parents=True, exist_ok=True)
    done.write_text(time.strftime("%Y-%m-%dT%H:%M:%S\n"))


def needs_epi(sub: str, cid: str) -> bool:
    return any(c == cid and m in SP.EPI_CONFIGS for c, m in plan_rows(sub))


def prep_epi(s: str, cid: str, k: int) -> None:
    """23.16: the epipolar match cache of the cell's condition (P-solve sandbox), then a marker the queue can read"""
    c = cname(s, cid, k)
    mk = EPI_OK / ("%s.json" % c)
    if mk.exists():
        return
    from robust3dgs.v4p import epi_cache as EC

    d = cond_dir(s, cid, k)
    pool = PKG / s / rj(PKG / s / c / "train" / "PKG_MANIFEST.json")["pool"]
    sh([PY, "-m", "robust3dgs.v4p.epi_cache", "build", "--cond", d, "--pool", pool, "--wp2-scene-dir", sd(s),
        "--cache-root", EPI_CACHE], "epicache_%s" % c)
    loc = EC.locate(EPI_CACHE, d)
    EPI_OK.mkdir(parents=True, exist_ok=True)
    json.dump(dict(loc, cell=c, written=time.strftime("%Y-%m-%dT%H:%M:%S")), open(mk, "w"), indent=1)


def prep_ext(s: str, k: int) -> None:
    """23.5 / 23.13: the input sequence of the scene and the external run of (scene, seed)"""
    seq = EXT_SEQ / s
    if not seq.exists():
        sh([PY, "-m", "robust3dgs.v4p.ext_slam", "seq", "--scene", s, "--raw", EXT_RAW[s], "--wp2-scene-dir", sd(s),
            "--out", EXT_SEQ], "extseq_%s" % s)
    if EXT_ENGINE == "open3d":
        so = EXT_SEQ_O3D / s
        if not so.exists():
            sh([PY, "-m", "robust3dgs.v4p.ext_o3d", "seq", "--scene", s, "--seq", seq, "--wp2-scene-dir", sd(s),
                "--out", EXT_SEQ_O3D], "exto3dseq_%s" % s)
        res = EXT_RUNS / s / ("ext_open3d_k%d" % k) / "result"
        if not (res / "ext_record.json").exists():
            sh([PY, "-m", "robust3dgs.v4p.ext_o3d", "run", "--scene", s, "--k", k, "--seq", so, "--wp2-scene-dir", sd(s),
                "--out", EXT_RUNS, "--o3d-env", O3D_ENV], "exto3d_%s_k%d" % (s, k))
        if not rj(res / "ext_record.json").get("all_frames_have_a_pose"):
            raise SystemExit("STOP: the Open3D run of %s k%d did not give every frame a pose" % (s, k))
        return
    res = EXT_RUNS / s / ("ext_orbslam3_k%d" % k) / "result"
    if not (res / "ext_record.json").exists():
        sh([PY, "-m", "robust3dgs.v4p.ext_slam", "run", "--scene", s, "--k", k, "--seq", seq, "--orb", ORB,
            "--pangolin", PANGOLIN, "--wp2-scene-dir", sd(s), "--out", EXT_RUNS], "extrun_%s_k%d" % (s, k))
    note = res.parent / "maps_23_13.json"
    if not note.exists():
        from robust3dgs.v4p import ext_slam as ES

        rec = rj(res / "ext_record.json")
        st = ES.map_stats((res.parent / "orbslam3_stdout.txt").read_text(errors="replace"))
        if rec.get("biggest_map_saved"):
            use, why = True, "CameraTrajectory.txt = SaveTrajectoryEuRoC (biggest map at the end)"
        else:   # the 03:31 run of fr1 k4 (binary before 23.13): its TUM save is the biggest map iff every map was merged
            use = st["n_maps_created"] - st["n_merges"] == 1 and st["n_resets"] == 0
            why = ("binary before 23.13; maps created %d, merges %d, resets %d: one map at the end, so the TUM save "
                   "(current map) is the biggest map" if use else "binary before 23.13 and more than one map at the end") % (
                       st["n_maps_created"], st["n_merges"], st["n_resets"])
        json.dump({"rule": "FROZEN_RULES_v4_pose.md 23.13", "scene": s, "k": k, "map_stats": st, "use": use, "why": why,
                   "written": time.strftime("%Y-%m-%dT%H:%M:%S")}, open(note, "w"), indent=1)
        log_row("ext_maps", s, k, use, why)
        print("  ORB-SLAM3 %s k%d: %s" % (s, k, why), flush=True)
    if not rj(note)["use"]:
        raise SystemExit("STOP (23.13): no biggest-map trajectory for %s k%d" % (s, k))


def prep_ext_o3d_all(seeds, jobs: int) -> None:
    """23.14: the Open3D runs of all (scene, seed) are independent and slow (one process each): run them side by side
    before the per-seed loop, which then finds them done"""
    items = []
    for s in SP.SCENES:
        seq, so = EXT_SEQ / s, EXT_SEQ_O3D / s
        if not seq.exists():
            sh([PY, "-m", "robust3dgs.v4p.ext_slam", "seq", "--scene", s, "--raw", EXT_RAW[s], "--wp2-scene-dir", sd(s),
                "--out", EXT_SEQ], "extseq_%s" % s)
        if not so.exists():
            sh([PY, "-m", "robust3dgs.v4p.ext_o3d", "seq", "--scene", s, "--seq", seq, "--wp2-scene-dir", sd(s),
                "--out", EXT_SEQ_O3D], "exto3dseq_%s" % s)
        for k in seeds:
            if not (EXT_RUNS / s / ("ext_open3d_k%d" % k) / "result" / "ext_record.json").exists():
                items.append(("exto3d_%s_k%d" % (s, k), [PY, "-m", "robust3dgs.v4p.ext_o3d", "run", "--scene", s, "--k", k,
                                                         "--seq", so, "--wp2-scene-dir", sd(s), "--out", EXT_RUNS,
                                                         "--o3d-env", O3D_ENV]))
    print("Open3D runs: %d to run (%d at a time)" % (len(items), jobs), flush=True)
    run_parallel(items, jobs)


def old_b_trained(s: str, cid: str, k: int) -> bool:
    """is there a trained run that counts for e1h in this cell?"""
    st, _, _ = row_state(s, cid, k, OLD_B)
    return st == "done" or (st.startswith("reuse:") and row_state(s, cid, k, st.split(":")[1])[0] == "done")


def cellcheck(s: str, cid: str, k: int, mode: str) -> dict:
    """per-cell record: does this solve need its own training?"""
    d = traj_dir(s, cid, k, mode)
    p = CELLCHK / ("%s.json" % d.name)
    if p.exists():
        return rj(p)
    if mode == "b6" and not SP.has_drift(cid):                  # 23.42: the poses are those of e1h, no solve of its own
        r = dict(cellcheck(s, cid, k, OLD_B), mode=mode, traj=d.name, reuse=OLD_B, own_training=False, ypkg=None,
                 basis="no drift: poses bitwise those of e1h (outputs/diagnostics/sixth_version_no_drift.json)")
        json.dump(r, open(p, "w"), indent=1)
        return r
    if not solve_ok(d):
        raise SystemExit("STOP: solve %s did not pass (exit / access check)" % d)
    c = cname(s, cid, k)
    Y, X = load_Y(d), load_X(s, c)
    rec = rj(d / "solve_record.json")
    jt = rec.get("jitter_test") or {}
    dt = rec.get("drift_t") or {}
    r = {"cell": c, "cid": cid, "k": k, "mode": mode, "traj": d.name, "Y_equals_X": bool(np.array_equal(Y, X)),
         "jitter": jt.get("jitter"), "ratio_rot": jt.get("ratio_rot"), "ratio_trans": jt.get("ratio_trans"),
         "branch": rec.get("branch"), "drift_branch": dt.get("branch"), "w_deg": dt.get("w_e1_norm_deg"),
         "v_cm": dt.get("v_norm_cm"), "n_loops": rec.get("n_loops", dt.get("n_loops"))}
    if mode == "e1qs":
        r["Y_equals_e1s"] = bool(np.array_equal(Y, load_Y(traj_dir(s, cid, k, "e1s"))))
    if mode in ("e1h", "e1hqs", "b6"):                          # 23.25: the decision, and which run counts
        h = rec["heldout"]
        r.update(jitter=h["decision"] == "corrects jitter", decision=h["decision"], part=h.get("part"),
                 gains={g: h.get(g) for g in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint")}, n_loops=h["loops"])
        r["reuse"] = "frozen" if r["Y_equals_X"] else None
    if mode == "b6":                                            # 23.42: an e1h run counts if it exists and has the same poses
        six, do = rec["sixth"], traj_dir(s, cid, k, OLD_B)
        r.update(drift_branch="again" if six["used"] and six["again"] else "law" if six["used"] else "input", scope=six["scope"], measured_again=six["again"])
        if solve_ok(do):
            r["max_diff_e1h"] = float(np.abs(Y - load_Y(do)).max())
            if not r["Y_equals_X"] and r["max_diff_e1h"] <= SAME_OUTPUT and old_b_trained(s, cid, k):
                r["reuse"] = OLD_B
    if mode == "e1h" and not r["Y_equals_X"]:
        ds = traj_dir(s, cid, k, "e1s")
        if solve_ok(ds):
            r["max_diff_e1s"] = float(np.abs(Y - load_Y(ds)).max())
            if r["max_diff_e1s"] <= SAME_OUTPUT and (PKG / s / ds.name).exists() and trained(run_dir(s, ds.name, k, "e1s")):
                r["reuse"] = "e1s"
    if mode == "e1hqs" and np.array_equal(Y, load_Y(traj_dir(s, cid, k, "e1h"))):
        r["reuse"] = "e1h"
    if mode == "ext":
        r["placement"] = rec["placement"]
        if rec["placement"]["tracked_fraction"] < EXT_MIN_TRACKED:
            raise SystemExit("STOP (23.15): the external run tracked %.1f %% of the training frames of %s k%d (< %.0f %%); "
                             "ask the user" % (100 * rec["placement"]["tracked_fraction"], s, k, 100 * EXT_MIN_TRACKED))
    if "reuse" in r:
        r["own_training"] = r["reuse"] is None
    elif mode in REUSE:
        ref, _ = REUSE[mode]
        r["own_training"] = not (r["Y_equals_X"] if ref == "X" else r["Y_equals_e1s"])
    else:
        r["own_training"] = True
    r["ypkg"] = d.name if r["own_training"] else None
    CELLCHK.mkdir(parents=True, exist_ok=True)
    json.dump(r, open(p, "w"), indent=1)
    return r


def cmd_prep(sub: str, seeds, jobs: int, steps=("conds", "pkgs", "caches", "solves"), only_modes=None) -> None:
    check_generator()
    cids, modes = sub_cids(sub), sub_modes(sub)
    if only_modes:
        modes = [m for m in modes if m in only_modes]
    FINAL.mkdir(parents=True, exist_ok=True)
    PREP_RUNNING.write_text("%s %s pid %d\n" % (sub, time.strftime("%Y-%m-%dT%H:%M:%S"), os.getpid()))
    try:
        if "ext" in modes and "solves" in steps and EXT_ENGINE == "open3d":
            prep_ext_o3d_all(seeds, jobs)
        for k in seeds:
            print("=== prep %s k%d: %d conditions, modes %s" % (sub, k, len(cids), modes), flush=True)
            for s in SP.SCENES:
                for cid in cids:
                    if "conds" in steps:
                        prep_conds(s, cid, k)
            for s in SP.SCENES:
                for cid in cids:
                    if "pkgs" in steps:
                        prep_pkg(s, cid, k)
                    if "caches" in steps:
                        prep_caches(s, cid, k)
                        if needs_epi(sub, cid):
                            prep_epi(s, cid, k)
            if sub == "2x" and "pkgs" in steps:
                check_followup_pkgs(k)
            for mode in (modes if "solves" in steps else []):
                items = []
                for s in SP.SCENES:
                    for cid in cids:
                        if mode in JITTER_ONLY and not SP.has_jitter(cid):
                            continue
                        if mode in PLANNED_ONLY and cid not in {c for c, m in plan_rows(sub) if CONFIG[m][1] == mode}:
                            continue
                        if mode == "ext":
                            prep_ext(s, k)
                        if mode == "b6" and not SP.has_drift(cid):      # 23.42: no solve of its own
                            continue
                        d = traj_dir(s, cid, k, mode)
                        if solve_ok(d):
                            continue
                        if d.exists():
                            dest = ATTEMPTS / ("%s__%s" % (d.name, time.strftime("%Y%m%dT%H%M%S")))
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            shutil.move(str(d), str(dest))
                            (dest / "MOVED_REASON.txt").write_text("incomplete solve found by prep (operational)\n")
                            log_row("moved", d.name, dest)
                        items.append(("solve_%s" % d.name,
                                      [PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", s, "--pkg",
                                       cname(s, cid, k), "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s),
                                       "--k", k, "--mode", mode, "--out", OUT, "--loop-cache-root", OUT / "loop_cache_v4p"] +
                                      (["--ext-root", EXT_RUNS, "--ext-engine", EXT_ENGINE] if mode == "ext" else [])))
                print("solves %s k%d: %d to run (%d at a time)" % (mode, k, len(items), jobs), flush=True)
                run_parallel(items, jobs)
                for s in SP.SCENES:
                    for cid in cids:
                        if mode in JITTER_ONLY and not SP.has_jitter(cid):
                            continue
                        if mode in PLANNED_ONLY and cid not in {c for c, m in plan_rows(sub) if CONFIG[m][1] == mode}:
                            continue
                        d = traj_dir(s, cid, k, mode)
                        if not d.exists() and not (mode == "b6" and not SP.has_drift(cid)):
                            continue
                        r = cellcheck(s, cid, k, mode)
                        if r["own_training"] and not (PKG / s / r["ypkg"]).exists():
                            sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", PKG, "--n-cell",
                                r["cell"], "--solve-dir", d, "--name", r["ypkg"]], "ypkg_%s" % r["ypkg"])
                        print("  %-60s %-5s jitter %-5s branch %-10s drift %-12s own %s" % (
                            r["traj"], mode, r["jitter"], r["branch"], r["drift_branch"],
                            r["own_training"] if not r.get("reuse") else "no, = %s" % r["reuse"]), flush=True)
    finally:
        if PREP_RUNNING.exists():
            PREP_RUNNING.unlink()
    print("=== prep %s done" % sub, flush=True)


def check_followup_pkgs(k: int) -> None:
    """23.18 / 23.3 check 3 at the package level (as code/checks/check_combo_pkgs_v23.py): each follow-up cell's X.npz
    equals the pose-only cell's, its pool's RGB the photometric-only cell's (sha256 per file), its depth the same; one
    marker per cell, which the queue needs before it trains the cell.  Reads packages only (no reference pose)."""
    COMBO_CHK.mkdir(parents=True, exist_ok=True)
    bad = []
    for s in SP.SCENES:
        for cid, pose, photo in noamp_rows():
            c, cp, cq = cname(s, cid, k), cname(s, pose, k), cname(s, photo, k)
            pc, pp, pq = (PKG / s / n / "train" for n in (c, cp, cq))
            for d in (pc, pp, pq):
                if not (d / "PKG_MANIFEST.json").exists():
                    raise SystemExit("STOP (23.18): %s is not packaged; the check of %s cannot run" % (d.parent.name, c))
            xc, xp = (np.load(str(d / "X.npz"), allow_pickle=False) for d in (pc, pp))
            x_ok = all(np.array_equal(xc[f], xp[f]) for f in ("X", "names", "timestamps"))
            mc, mq = rj(pc / "PKG_MANIFEST.json"), rj(pq / "PKG_MANIFEST.json")
            poolc, poolq = rj(PKG / s / mc["pool"] / "POOL_MANIFEST.json"), rj(PKG / s / mq["pool"] / "POOL_MANIFEST.json")
            rgb_ok = [r["rgb_sha256"] for r in poolc["frames"]] == [r["rgb_sha256"] for r in poolq["frames"]]
            dep_ok = [r["depth_sha256"] for r in poolc["frames"]] == [r["depth_sha256"] for r in poolq["frames"]]
            cond_ok = bool(rj(CONDCHK / ("%s.json" % c)).get("ok"))
            ok = bool(x_ok and rgb_ok and dep_ok and cond_ok and mc["pool"] != "frames_train")
            json.dump({"cell": c, "pose_cell": cp, "photo_cell": cq, "X_equal": bool(x_ok), "rgb_equal": rgb_ok,
                       "depth_equal": dep_ok, "condition_check_ok": cond_ok, "own_pool": mc["pool"], "ok": ok,
                       "rule": "FROZEN_RULES_v4_pose.md 23.18 item 4", "written": time.strftime("%Y-%m-%dT%H:%M:%S")},
                      open(COMBO_CHK / ("%s.json" % c), "w"), indent=1)
            print("  check %-62s X %-5s rgb %-5s depth %-5s %s" % (c, x_ok, rgb_ok, dep_ok, "OK" if ok else "FAIL"),
                  flush=True)
            if not ok:
                bad.append(c)
    if bad:
        raise SystemExit("STOP (23.18): package check failed for %s; these cells are not trained" % bad)


def cmd_noamp(table: Path) -> None:
    """23.18: the follow-up list from the table's no-amplification verdicts (all four combinations must have one)"""
    doc = rj(table)
    v = {a["combo"]: a["verdict"] for a in doc["no_amplification"] if a["combo"] in {r[0] for r in SP.NOAMP}}
    if set(v) != {r[0] for r in SP.NOAMP}:
        raise SystemExit("STOP (23.18): the table does not have the four combinations of 23.7 item 6: %s" % sorted(v))
    pend = [c for c, _, _ in SP.NOAMP if v[c] not in ("amplified", "not amplified")]
    if pend:
        raise SystemExit("STOP (23.18): no verdict yet (missing runs) for %s; nothing written" % pend)
    amp = [c for c, _, _ in SP.NOAMP if v[c] == "amplified"]
    rec = {"rule": "FROZEN_RULES_v4_pose.md 23.7 item 6, 23.18", "table": str(table), "table_written": doc["written"],
           "verdicts": v, "amplified": amp, "followup": [list(r) for c in amp for r in SP.noamp_followup(c)],
           "written": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if NOAMP_FILE.exists():
        old = rj(NOAMP_FILE)
        if old["amplified"] != amp:
            raise SystemExit("STOP (23.18): %s lists %s, the table now says %s" % (NOAMP_FILE, old["amplified"], amp))
        print("unchanged: amplified %s" % amp)
        return
    json.dump(rec, open(NOAMP_FILE, "w"), indent=1)
    print(json.dumps(rec, indent=1))


# ------------------------------------------------------------------------------------------------ GPU queue
def row_state(s: str, cid: str, k: int, m: str):
    """-> (state, package, run dir); state: done | reuse:<config> | ready | wait"""
    c = cname(s, cid, k)
    src, mode = CONFIG[m]
    if "+" in cid and cid in {r[0] for r in noamp_rows()}:      # 23.18: trained only after its package check passed
        mk = COMBO_CHK / ("%s.json" % c)
        if not (mk.exists() and rj(mk).get("ok") is True):
            return "wait", None, None
    if src == "N":
        if not (PKG / s / c).exists() or not pkg_ok(s, c):
            return "wait", None, None
        if m in SP.EPI_CONFIGS and not (EPI_OK / ("%s.json" % c)).exists():
            return "wait", None, None
        rd = run_dir(s, c, k, m)
        return ("done" if trained(rd) else "ready"), c, rd
    d = traj_dir(s, cid, k, mode) if (PKG / s / c).exists() else None
    if d is None or not (CELLCHK / ("%s.json" % d.name)).exists():
        return "wait", None, None
    r = rj(CELLCHK / ("%s.json" % d.name))
    if not r["own_training"]:
        return "reuse:%s" % (r.get("reuse") or REUSE[m][1]), None, None
    if m == "e1s_plain":
        # 23.4 / 23.12: an existing b3s_plain run counts as e1s_plain when e1s's output equals b3s's bitwise
        db = traj_dir(s, cid, k, "b3s")
        rb = run_dir(s, db.name, k, "b3s_plain") if (PKG / s / db.name).exists() else None
        if rb is not None and trained(rb) and solve_ok(db) and np.array_equal(load_Y(d), load_Y(db)):
            return "done", db.name, rb
    if not (PKG / s / r["ypkg"]).exists():
        return "wait", None, None
    rd = run_dir(s, r["ypkg"], k, m)
    return ("done" if trained(rd) else "ready"), r["ypkg"], rd


def all_rows(subs, seeds):
    out = []
    for sub in subs:
        rows = [(sub, k, s, cid, m) for k in seeds for s in SP.SCENES for cid, m in plan_rows(sub)]
        pr = SP.CONFIG_MAJOR.get(sub)
        if pr:                                    # stable sort: within a configuration the seed / scene / condition order
            rows.sort(key=lambda r: pr.index(r[4]) if r[4] in pr else len(pr))
        out += rows
    return out


def stage_rows(stages, seeds):
    """23.27: the rows of the stages in queue order, configuration by configuration within a sub-phase"""
    out = []
    for name in stages:
        for sub, cfgs, *only in SP.STAGES[name]:
            for c in cfgs:
                out += [(sub, k, s, cid, m) for k in seeds for s in SP.SCENES for cid, m in plan_rows(sub)
                        if m == c and (not only or cid in only[0])]
    return out


def cmd_plan(rows) -> None:
    n = {}
    for sub, k, s, cid, m in rows:
        st, pkg, rd = row_state(s, cid, k, m)
        n[st.split(":")[0]] = n.get(st.split(":")[0], 0) + 1
        print("%-3s k%d %s %-12s %-13s %-14s %s" % (sub, k, s, cid, m, st, rd.name if rd else ""))
    print(n)


def cmd_train(rows) -> None:
    fails_in_row = 0
    while True:
        if PAUSE.exists() or PAUSE_DISK.exists():
            print("paused (%s exists) %s" % (PAUSE if PAUSE.exists() else PAUSE_DISK, time.strftime("%H:%M:%S")), flush=True)
            while PAUSE.exists() or PAUSE_DISK.exists():
                time.sleep(30)
        ready = None
        n_wait = n_done = 0
        for sub, k, s, cid, m in rows:
            st, pkg, rd = row_state(s, cid, k, m)
            if st == "ready" and ready is None:
                ready = (sub, k, s, cid, m, pkg, rd)
            elif st == "wait":
                n_wait += 1
            elif st != "ready":
                n_done += 1
        if ready is None:
            if n_wait == 0:
                print("=== queue: all %d rows done or reused" % len(rows), flush=True)
                return
            if not PREP_RUNNING.exists():
                print("=== queue: %d rows wait for inputs and no prep is running; ending" % n_wait, flush=True)
                return
            time.sleep(60)
            continue
        sub, k, s, cid, m, pkg, rd = ready
        if rd.exists():
            dest = ATTEMPTS / ("%s__%s" % (rd.name, time.strftime("%Y%m%dT%H%M%S")))
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.system("chmod -R u+w '%s'" % rd)
            shutil.move(str(rd), str(dest))
            (dest / "MOVED_REASON.txt").write_text("incomplete run (no ok run_meta.json) found by the queue; operational\n")
            log_row("moved", rd.name, dest)
        print("--- %s  %s k%d %s %s %s" % (time.strftime("%H:%M:%S"), sub, k, s, cid, m), flush=True)
        rc = sh([PY, "-m", "robust3dgs.v3.train_v3", "--pkg-root", PKG, "--scene", s, "--pkg", pkg, "--k", k,
                 "--method", m, "--out", OUT, "--wp2-scene-dir", sd(s)] +
                (["--epi-cache-root", EPI_CACHE] if m in SP.EPI_CONFIGS else []), "train_%s" % rd.name, check=False)
        subprocess.run(["sync"])
        if rc == 0 and trained(rd):
            fails_in_row = 0
        else:
            fails_in_row += 1
            log_row("train_failed", rd.name, rc)
            if fails_in_row >= 3:
                raise SystemExit("STOP: three trainings in a row failed (last %s)" % rd.name)
            # move the failed run aside so the queue does not retry it in a loop; retried once at the end of the plan
            dest = ATTEMPTS / ("%s__failed_%s" % (rd.name, time.strftime("%Y%m%dT%H%M%S")))
            if rd.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.system("chmod -R u+w '%s'" % rd)
                shutil.move(str(rd), str(dest))
                (dest / "MOVED_REASON.txt").write_text("training failed (exit %d); operational, see logs\n" % rc)
            rows = [r for r in rows if r[1:] != (k, s, cid, m)] + [(sub, k, s, cid, m)]


def cmd_status() -> None:
    subs = ["1a", "1b", "1c", "1d", "2", "2x", "3", "4", "5", "6", "7"]
    for sub in subs:
        n = {}
        for _, k, s, cid, m in all_rows([sub], SP.SEEDS):
            try:
                st = row_state(s, cid, k, m)[0].split(":")[0]
            except Exception:                                  # noqa: BLE001  (package not built yet)
                st = "wait"
            n[st] = n.get(st, 0) + 1
        print(sub, n)


def main(argv) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prep", "train", "plan", "status", "noamp"])
    ap.add_argument("--table", default=str(FINAL / "tables" / "final_v23.json"), help="noamp only")
    ap.add_argument("--sub", default=None)
    ap.add_argument("--subs", default=None)
    ap.add_argument("--stages", default=None, help="train and plan: the stages of 23.27 instead of --subs")
    ap.add_argument("--seeds", default=",".join(str(k) for k in SP.SEEDS))
    ap.add_argument("--jobs", type=int, default=12, help="solves at the same time, one core each")
    ap.add_argument("--steps", default="conds,pkgs,caches,solves", help="prep only: subset of conds,pkgs,caches,solves")
    ap.add_argument("--modes", default="", help="prep only: run only these solve modes of the sub-phase (default all)")
    a = ap.parse_args(argv)
    seeds = [int(x) for x in a.seeds.split(",")]
    if a.cmd == "prep":
        cmd_prep(a.sub, seeds, a.jobs, tuple(a.steps.split(",")), [m for m in a.modes.split(",") if m])
    elif a.cmd == "train":
        cmd_train(stage_rows(a.stages.split(","), seeds) if a.stages else all_rows(a.subs.split(","), seeds))
    elif a.cmd == "plan":
        cmd_plan(stage_rows(a.stages.split(","), seeds) if a.stages else all_rows(a.subs.split(","), seeds))
    elif a.cmd == "noamp":
        cmd_noamp(Path(a.table))
    else:
        cmd_status()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
