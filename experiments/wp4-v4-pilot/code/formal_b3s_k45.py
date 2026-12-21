#!/usr/bin/env python3
"""B3s (B3 with the component-aware prior, FROZEN_RULES_v4_pose.md section 16; post-hoc) on seeds k4 / k5: solves on all
32 cells, the pre-training checks of section 16, Y packages and training of the 12 jitter cells.  Nothing is scored here
(code/score_k45.sh scores).  Run through code/formal_b3s_k45.sh (bundle f's environment).

    python formal_b3s_k45.py solves [--jobs N]   b3s on the 8 conditions x 2 scenes x k4/k5 (P-solve sandbox, CPU)
    python formal_b3s_k45.py cpucheck            section 16 checks -> outputs/formal/cpu_check_b3s_k45.json; stops on any
                                                  failure: (a) no injected jitter -> no jitter found and Y == X bitwise;
                                                  (b) jitter cells -> Y == the CPU screen's V3 output bitwise, jitter test
                                                  equal to B3's; (c) access check PASS
    python formal_b3s_k45.py ypkgs               Y packages of the 12 jitter cells
    python formal_b3s_k45.py train [--jobs N]    b3s_plain on those packages (P-map sandbox, GPU; serial unless N > 1)
    python formal_b3s_k45.py status

Method conditions never read reference poses (P-solve / P-map sandboxes).  The check reads method outputs only (B3s's
and B3's solve outputs, the input X, the screen's method-side V3 trajectories).  Every step keeps an existing, checked
output and stops at the first failure.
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
JITTER = ("rot", "trans", "mixed")
OTHER = ("clean", "exposure", "scale", "yaw", "blur")
LEVEL = {"fr1": {"rot": "7p34deg", "trans": "7p46cm", "ex": "1p27ev", "sc": "1p62pct"},
         "fr3": {"rot": "4p44deg", "trans": "12p6cm", "ex": "1p19ev", "sc": "1p15pct"}}
MODE = "b3s"
METHOD = "b3s_plain"

PY = os.environ.get("PY", sys.executable)
PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
WP2 = Path(os.environ["WP2_DATA"])
FORMAL = OUT / "formal"
LOGS = FORMAL / "logs"
SCREEN = FORMAL / "b3_prior_screen"


def cell(s: str, role: str, k: int) -> str:
    """as code/formal_prep_k45.py."""
    L = LEVEL[s]
    return {"rot": "%s_pose_rot_%s_k%d" % (s, L["rot"], k), "trans": "%s_pose_trans_%s_k%d" % (s, L["trans"], k),
            "mixed": "%s_pose_rot_2deg__pose_trans_3cm_k%d" % (s, k), "clean": "%s_clean" % s,
            "exposure": "%s_exposure_%s_k%d" % (s, L["ex"], k), "scale": "%s_drift_scale_%s" % (s, L["sc"]),
            "yaw": "fr1_drift_yaw_0p165degpm" if s == "fr1" else "fr3_drift_yaw_0p0981degpm",
            "blur": "fr1_blur_0p032s" if s == "fr1" else "fr3_blur_0p0321s"}[role]


def sd(s: str) -> Path:
    return WP2 / SCENE_DIR[s]


def log_row(*cols) -> None:
    FORMAL.mkdir(parents=True, exist_ok=True)
    with open(FORMAL / "formal_b3s_log.tsv", "a") as fh:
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
    """as code/formal_prep_e1_k45.py: items [(tag, args, after)], at most `jobs` at once; no new job after a failure."""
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


def traj_dir(s: str, role: str, k: int, mode: str = MODE) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "traj" / TV.run_id(TV.root_cell(PKG, s, cell(s, role, k)), k, mode)


def solve_ok(d: Path) -> bool:
    return (d / "psolve_meta.json").exists() and rj(d / "psolve_meta.json").get("exit") == 0 and \
        rj(d / "psolve_meta.json").get("access_check_pass") is True


# ------------------------------------------------------------------------------------------------ CPU
def cmd_solves(jobs: int = 1) -> None:
    items = []
    for k in KS:
        for s in SCENES:
            for role in JITTER + OTHER:
                d = traj_dir(s, role, k)
                if solve_ok(d):
                    continue
                if d.exists():
                    raise SystemExit("STOP: %s exists but did not pass; inspect it before a rerun" % d)
                items.append(("solve_%s" % d.name,
                              [PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", s, "--pkg",
                               cell(s, role, k), "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s), "--k", k,
                               "--mode", MODE, "--out", OUT], None))
    print("solves to run: %d (%d at a time)" % (len(items), jobs), flush=True)
    run_parallel(items, jobs)


def load_Y(d: Path) -> np.ndarray:
    return np.asarray(np.load(str(d / "Y.npz"), allow_pickle=False)["Y"], dtype=np.float64)


def cmd_cpucheck() -> dict:
    """section 16 checks (method outputs only)."""
    doc = {"rule": "FROZEN_RULES_v4_pose.md section 16 (checks before training)", "rows": {}, "failures": [],
           "b3s_runs_needed": []}
    for k in KS:
        for s in SCENES:
            for role in JITTER + OTHER:
                d = traj_dir(s, role, k)
                db3 = traj_dir(s, role, k, "b3")
                c = cell(s, role, k)
                fails = []
                if not solve_ok(d):
                    fails.append("P-solve exit / access check not PASS")
                rec = rj(d / "solve_record.json")
                jt, jt3 = rec["jitter_test"], rj(db3 / "solve_record.json")["jitter_test"]
                X = np.asarray(np.load(str(PKG / s / c / "train" / "X.npz"), allow_pickle=False)["X"], dtype=np.float64)
                Y = load_Y(d)
                if any(jt[key] != jt3[key] for key in ("jitter", "ratio_trans", "ratio_rot", "median_gap1_X", "median_gap1_Ye")):
                    fails.append("jitter test differs from B3's")
                r = {"role": role, "jitter": jt["jitter"], "ratio_trans": jt["ratio_trans"], "ratio_rot": jt["ratio_rot"],
                     "branch": rec["branch"], "Y_equals_X": bool(np.array_equal(Y, X)), "end_state": rec["end_state"]}
                if role in OTHER:
                    if jt["jitter"]:
                        fails.append("jitter found where none was injected")
                    if not r["Y_equals_X"]:
                        fails.append("Y differs from X")
                else:
                    if not jt["jitter"]:
                        fails.append("no jitter found on a jitter cell")
                    scr = np.load(str(SCREEN / ("%s_variants.npz" % c)), allow_pickle=False)
                    r["Y_equals_screen_V3"] = bool(np.array_equal(Y, np.asarray(scr["V3"], dtype=np.float64)))
                    if not r["Y_equals_screen_V3"]:
                        fails.append("Y differs from the screen's V3 output")
                    pg = rec.get("pose_graph", {})
                    r.update(sigma_c_m=pg.get("sigma_c_m"), sigma_r_deg=pg.get("sigma_r_deg"), grid_choice=pg.get("grid_choice"))
                    doc["b3s_runs_needed"].append(d.name)
                r["failures"] = fails
                doc["rows"][d.name] = r
                doc["failures"] += ["%s: %s" % (d.name, f) for f in fails]
    FORMAL.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(FORMAL / "cpu_check_b3s_k45.json", "w"), indent=1)
    for name, r in doc["rows"].items():
        extra = "" if "Y_equals_screen_V3" not in r else "  ==screen V3 %s  sigma %.2f cm %.3f deg" % (
            r["Y_equals_screen_V3"], 100 * r["sigma_c_m"], r["sigma_r_deg"])
        print("%-44s jitter=%-5s ratios=%6.2f/%6.2f  Y==X %-5s%s" % (name, r["jitter"], r["ratio_trans"], r["ratio_rot"],
                                                                    r["Y_equals_X"], extra))
    if doc["failures"]:
        raise SystemExit("STOP: section 16 checks failed: %s" % json.dumps(doc["failures"], indent=1))
    print("section 16 checks: all %d cells pass; %d runs to train" % (len(doc["rows"]), len(doc["b3s_runs_needed"])))
    return doc


def checked() -> dict:
    p = FORMAL / "cpu_check_b3s_k45.json"
    if not p.exists():
        raise SystemExit("STOP: run cpucheck first")
    doc = rj(p)
    if doc["failures"]:
        raise SystemExit("STOP: the section 16 checks did not pass")
    return doc


def cmd_ypkgs() -> None:
    checked()
    for k in KS:
        for s in SCENES:
            for role in JITTER:
                d = traj_dir(s, role, k)
                if (PKG / s / d.name).exists():
                    continue
                sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", PKG,
                    "--n-cell", cell(s, role, k), "--solve-dir", d, "--name", d.name], "ypkg_%s" % d.name)


# ------------------------------------------------------------------------------------------------ GPU (no scoring)
def plan() -> list:
    return [(s, traj_dir(s, role, k).name, k, METHOD) for role in JITTER for k in KS for s in SCENES]


def run_dir(s: str, pkg: str, k: int, method: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "runs" / TV.run_id(TV.root_cell(PKG, s, pkg), k, method)


def trained(rd: Path) -> bool:
    return (rd / "run_meta.json").exists() and rj(rd / "run_meta.json").get("ok") is True


def _after_train(rd: Path):
    def check():
        subprocess.run(["sync"])
        return None if trained(rd) else "run_meta.json is not ok"
    return check


def cmd_train(jobs: int = 1) -> None:
    checked()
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
    n = sum(solve_ok(traj_dir(s, r, k)) for k in KS for s in SCENES for r in JITTER + OTHER)
    print("b3s solves ok: %d / %d" % (n, len(KS) * len(SCENES) * len(JITTER + OTHER)))
    if (FORMAL / "cpu_check_b3s_k45.json").exists():
        rows = plan()
        done = [run_dir(s, p, k, m).name for s, p, k, m in rows if trained(run_dir(s, p, k, m))]
        print("b3s runs trained: %d / %d" % (len(done), len(rows)))


def main(argv) -> int:
    cmds = {"solves": cmd_solves, "cpucheck": cmd_cpucheck, "ypkgs": cmd_ypkgs, "train": cmd_train, "status": cmd_status}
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
