#!/usr/bin/env python3
"""E1 (B3 plus the rotation-only drift fit) on the k4/k5 conditions without injected jitter, trained WITHOUT scoring.

Post-hoc arm (事后): the GPU pilot rejected E1 as the main method (FROZEN_RULES_v4_pose.md 9.6 / section 10: Clean not
kept).  On 2026-12-21 the user asked to measure it anyway, as a trade-off reported beside the main method (its cost on
Clean against its gain on the drift conditions), and to use the idle GPU for it.  Section 11 is still a draft; nothing
is scored before it is frozen.  On jitter inputs E1 is B3 (same jitter test, same B1 branch), so only the five
conditions without injected jitter are run.  Run through code/formal_prep_e1_k45.sh (bundle e's environment).

    python formal_prep_e1_k45.py loopcaches  loop-match caches of the five conditions (P-solve sandbox, CPU; reused when
                                              a complete cache with the same key exists)
    python formal_prep_e1_k45.py solves [--jobs N]   E1 solves (P-solve sandbox, CPU; N at a time, default 1)
    python formal_prep_e1_k45.py cpucheck    jitter test, branch, accepted loops, omega per solve; E1's output on Exposure
                                              and Blur against its Clean output (method outputs only, as pilot 9.7)
                                              -> outputs/formal/cpu_check_e1_k45.json
    python formal_prep_e1_k45.py ypkgs       Y packages of the E1 solves whose Y differs from X
    python formal_prep_e1_k45.py train [--jobs N]    e1_plain on those Y packages (P-map sandbox, GPU, N at a time,
                                                      default 1); NO scoring
    python formal_prep_e1_k45.py status

Parallel runs (user, 2026-12-21: the GPU and CPU were mostly idle): each solve and each training is its own sandboxed
process with its own output directory, so N of them can run at once.  Wall times of runs made in parallel are not
comparable as cost measurements; the serial runs of the other arms give the cost.

Method conditions never read reference poses (P-solve / P-map sandboxes, as in the pilot).  Every step keeps an
existing, checked output and stops at the first failure.  An E1 solve that finds jitter here (none was injected) or
falls back to Y = X (fewer than 10 loops) is flagged and not trained.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SCENES = ("fr1", "fr3")
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
KS = (4, 5)
ROLES = ("clean", "yaw", "scale", "exposure", "blur")          # training order: cost on Clean and the drift gains first
LEVEL = {"fr1": {"ex": "1p27ev", "sc": "1p62pct"}, "fr3": {"ex": "1p19ev", "sc": "1p15pct"}}

PY = os.environ.get("PY", sys.executable)
PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
WP2 = Path(os.environ["WP2_DATA"])
FORMAL = OUT / "formal"
LOGS = FORMAL / "logs"


def cond(s: str, role: str, k: int) -> tuple:
    """(group, folder) of a condition, as in code/formal_train_baseline.sh and code/formal_prep_k45.py."""
    L = LEVEL[s]
    if role == "clean":
        return "v4p", "%s_clean" % s
    if role == "exposure":
        return "v4p", "%s_exposure_%s_k%d" % (s, L["ex"], k)
    if role == "scale":
        return "v4p", "%s_drift_scale_%s" % (s, L["sc"])
    if role == "yaw":
        return ("conditions", "fr1_drift_yaw_0p165degpm") if s == "fr1" else ("v4p", "fr3_drift_yaw_0p0981degpm")
    if role == "blur":
        return ("conditions", "fr1_blur_0p032s") if s == "fr1" else ("v4p", "fr3_blur_0p0321s")
    raise KeyError(role)


def sd(s: str) -> Path:
    return WP2 / SCENE_DIR[s]


def cell(s: str, role: str, k: int) -> str:
    return cond(s, role, k)[1]


def log_row(*cols) -> None:
    FORMAL.mkdir(parents=True, exist_ok=True)
    with open(FORMAL / "formal_prep_e1_log.tsv", "a") as fh:
        fh.write("\t".join([time.strftime("%Y-%m-%dT%H:%M:%S")] + [str(c) for c in cols]) + "\n")


def sh(args, tag: str) -> None:
    """run one command, its output into logs/<tag>.log; stop on failure."""
    LOGS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(LOGS / ("%s.log" % tag), "a") as fh:
        fh.write("\n### %s  %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(str(a) for a in args)))
        fh.flush()
        rc = subprocess.run([str(a) for a in args], stdout=fh, stderr=subprocess.STDOUT).returncode
    log_row(tag, rc, round(time.time() - t0, 1))
    print("%-64s exit %d  (%.0f s)" % (tag, rc, time.time() - t0), flush=True)
    if rc != 0:
        raise SystemExit("STOP: %s failed (exit %d); see %s" % (tag, rc, LOGS / ("%s.log" % tag)))


def rj(p: Path):
    return json.load(open(p))


def run_parallel(items, jobs: int) -> None:
    """items: [(tag, args, after)]; at most `jobs` at once, each into logs/<tag>.log; `after()` runs when a job exits 0
    and returns an error message or None.  After the first failure no new job starts; the running ones finish."""
    LOGS.mkdir(parents=True, exist_ok=True)
    pending, running, failed = list(items), [], []
    while pending or running:
        while pending and not failed and len(running) < jobs:
            tag, args, after = pending.pop(0)
            fh = open(LOGS / ("%s.log" % tag), "a")
            fh.write("\n### %s  %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(str(a) for a in args)))
            fh.flush()
            running.append((tag, subprocess.Popen([str(a) for a in args], stdout=fh, stderr=subprocess.STDOUT), fh,
                            time.time(), after))
            print("%-64s started (%d running)" % (tag, len(running)), flush=True)
        time.sleep(5)
        for item in list(running):
            tag, p, fh, t0, after = item
            rc = p.poll()
            if rc is None:
                continue
            fh.close()
            running.remove(item)
            log_row(tag, rc, round(time.time() - t0, 1), "parallel x%d" % jobs)
            print("%-64s exit %d  (%.0f s)" % (tag, rc, time.time() - t0), flush=True)
            if rc != 0:
                failed.append("%s (exit %d)" % (tag, rc))
            elif after is not None:
                msg = after()
                if msg:
                    failed.append("%s: %s" % (tag, msg))
        if failed:
            pending.clear()
    if failed:
        raise SystemExit("STOP: %s; see %s" % ("; ".join(failed), LOGS))


# ------------------------------------------------------------------------------------------------ CPU
def cmd_loopcaches() -> None:
    done = set()
    for k in KS:
        for s in SCENES:
            for role in ROLES:
                c = cell(s, role, k)
                if (s, c) in done:
                    continue
                done.add((s, c))
                if not (PKG / s / c).exists():
                    raise SystemExit("STOP: N package %s/%s missing (code/formal_train_baseline.sh builds them)" % (s, c))
                sh([PY, "-m", "robust3dgs.v3.psolve", "loopmatch", "--pkg-root", PKG, "--scene", s, "--pkg", c,
                    "--cache-root", OUT / "loop_cache_v4p", "--wp2-scene-dir", sd(s)], "loopmatch_%s" % c)


def traj_dir(s: str, role: str, k: int, mode: str = "e1") -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "traj" / TV.run_id(TV.root_cell(PKG, s, cell(s, role, k)), k, mode)


def solve_ok(d: Path) -> bool:
    return (d / "psolve_meta.json").exists() and rj(d / "psolve_meta.json").get("exit") == 0 and \
        rj(d / "psolve_meta.json").get("access_check_pass") is True


def cmd_solves(jobs: int = 1) -> None:
    items = []
    for k in KS:
        for s in SCENES:
            for role in ROLES:
                d = traj_dir(s, role, k)
                if solve_ok(d):
                    continue
                if d.exists():
                    raise SystemExit("STOP: %s exists but did not pass; inspect it before a rerun" % d)
                items.append(("solve_%s" % d.name,
                              [PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", s, "--pkg",
                               cell(s, role, k), "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s), "--k", k,
                               "--mode", "e1", "--out", OUT, "--loop-cache-root", OUT / "loop_cache_v4p"], None))
    print("solves to run: %d (%d at a time)" % (len(items), jobs), flush=True)
    run_parallel(items, jobs)


def centres(d: Path) -> np.ndarray:
    return np.asarray(np.load(str(d / "Y.npz"))["Y"], dtype=np.float64)[:, :3, 3]


def cmd_cpucheck() -> dict:
    """method outputs only (no reference pose)."""
    doc = {"rule": "post-hoc E1 arm (user 2026-12-21); flags as in FROZEN_RULES 9.7, method outputs only",
           "rows": {}, "flags": [], "e1_runs_needed": [], "e1_equals_x": [], "jitter_found": []}
    for k in KS:
        for s in SCENES:
            clean_c = centres(traj_dir(s, "clean", k))
            for role in ROLES:
                d = traj_dir(s, role, k)
                rec = rj(d / "solve_record.json")
                jt = rec["jitter_test"]
                r = {"role": role, "jitter": jt["jitter"], "ratio_trans": jt["ratio_trans"], "ratio_rot": jt["ratio_rot"],
                     "branch": rec["branch"], "n_loops_accepted": rec["n_loops_accepted"], "omega_deg": rec["omega_deg"],
                     "Y_equals_X": rec["Y_equals_X"]}
                if role in ("exposure", "blur"):
                    dd = np.linalg.norm(centres(d) - clean_c, axis=1)
                    r["centre_rms_diff_vs_e1_clean_cm"] = float(np.sqrt((dd ** 2).mean()) * 100.0)
                doc["rows"][d.name] = r
                if jt["jitter"]:
                    doc["jitter_found"].append(d.name)
                    doc["flags"].append("%s: jitter found where none was injected: E1 takes the B1 branch here; NOT "
                                        "trained, report to the user" % d.name)
                elif rec["Y_equals_X"]:
                    doc["e1_equals_x"].append(d.name)
                    doc["flags"].append("%s: fewer than %s loops, Y = X: E1's run is X's run" % (d.name, 10))
                else:
                    doc["e1_runs_needed"].append(d.name)
    FORMAL.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(FORMAL / "cpu_check_e1_k45.json", "w"), indent=1)
    for name, r in doc["rows"].items():
        om = "-" if r["omega_deg"] is None else "%.3f" % float(np.linalg.norm(r["omega_deg"]))
        ex = "" if "centre_rms_diff_vs_e1_clean_cm" not in r else "  vs E1 Clean %.3f cm" % r["centre_rms_diff_vs_e1_clean_cm"]
        print("%-44s jitter=%-5s loops=%-5d |omega|=%s deg  %s%s" % (name, r["jitter"], r["n_loops_accepted"], om,
                                                                     r["branch"], ex))
    print("flags:", json.dumps(doc["flags"], indent=1))
    return doc


def trainable(s: str, role: str, k: int) -> bool:
    rec = rj(traj_dir(s, role, k) / "solve_record.json")
    return (not rec["jitter_test"]["jitter"]) and (not rec["Y_equals_X"])


def cmd_ypkgs() -> None:
    for k in KS:
        for s in SCENES:
            for role in ROLES:
                d = traj_dir(s, role, k)
                if not trainable(s, role, k) or (PKG / s / d.name).exists():
                    continue
                sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", PKG,
                    "--n-cell", cell(s, role, k), "--solve-dir", d, "--name", d.name], "ypkg_%s" % d.name)


# ------------------------------------------------------------------------------------------------ GPU (no scoring)
def plan() -> list:
    rows = []
    for role in ROLES:
        for k in KS:
            for s in SCENES:
                if trainable(s, role, k):
                    rows.append((s, traj_dir(s, role, k).name, k, "e1_plain"))
    return rows


def run_dir(s: str, pkg: str, k: int, method: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "runs" / TV.run_id(TV.root_cell(PKG, s, pkg), k, method)


def trained(rd: Path) -> bool:
    return (rd / "run_meta.json").exists() and rj(rd / "run_meta.json").get("ok") is True


def _after_train(rd: Path):
    def check():
        subprocess.run(["sync"])
        if (rd / "eval_v3").exists():
            return "has scores; nothing may be scored before section 11 is frozen"
        return None if trained(rd) else "run_meta.json is not ok"
    return check


def cmd_train(jobs: int = 1) -> None:
    if not (FORMAL / "cpu_check_e1_k45.json").exists():
        raise SystemExit("STOP: run cpucheck first")
    rows = plan()
    items = []
    for s, pkg, k, m in rows:
        rd = run_dir(s, pkg, k, m)
        if trained(rd):
            continue
        if rd.exists():
            raise SystemExit("STOP: %s exists but is not a complete run; record the reason before a rerun" % rd)
        items.append(("train_%s" % rd.name,
                      [PY, "-m", "robust3dgs.v3.train_v3", "--pkg-root", PKG, "--scene", s, "--pkg", pkg, "--k", k,
                       "--method", m, "--out", OUT, "--wp2-scene-dir", sd(s)], _after_train(rd)))
    print("planned runs: %d, to train: %d (%d at a time)" % (len(rows), len(items), jobs), flush=True)
    run_parallel(items, jobs)


def cmd_status() -> None:
    n = sum(solve_ok(traj_dir(s, r, k)) for k in KS for s in SCENES for r in ROLES)
    print("e1 solves ok: %d / %d" % (n, len(KS) * len(SCENES) * len(ROLES)))
    if (FORMAL / "cpu_check_e1_k45.json").exists():
        rows = plan()
        done = [run_dir(s, p, k, m).name for s, p, k, m in rows if trained(run_dir(s, p, k, m))]
        print("e1 runs trained: %d / %d" % (len(done), len(rows)))
        scored = [run_dir(s, p, k, m).name for s, p, k, m in rows if (run_dir(s, p, k, m) / "eval_v3").exists()]
        print("e1 runs scored: %d (must be 0)" % len(scored))


def main(argv) -> int:
    cmds = {"loopcaches": cmd_loopcaches, "solves": cmd_solves, "cpucheck": cmd_cpucheck, "ypkgs": cmd_ypkgs,
            "train": cmd_train, "status": cmd_status}
    if not argv or argv[0] not in cmds:
        print(__doc__)
        return 2
    c, opts = argv[0], argv[1:]
    if c in ("solves", "train"):
        jobs = 1
        if opts:
            if len(opts) != 2 or opts[0] != "--jobs" or not opts[1].isdigit() or int(opts[1]) < 1:
                print(__doc__)
                return 2
            jobs = int(opts[1])
        cmds[c](jobs)
    elif opts:
        print(__doc__)
        return 2
    else:
        cmds[c]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
