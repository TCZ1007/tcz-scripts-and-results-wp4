#!/usr/bin/env python3
"""Preparation for the formal experiment, seeds k4 and k5 only.  FROZEN_RULES_v4_pose.md section 11 is still a DRAFT
(not frozen), so this trains only the arms every option of the draft needs (B3 = main method, Robust, Frozen) on the
k4/k5 conditions whose baseline X is already trained (code/formal_train_baseline.sh).  NOTHING IS SCORED HERE: no
image-quality number exists until section 11 is frozen.  Run through code/formal_prep_k45.sh (bundle e's environment).

    python formal_prep_k45.py caches     gap match caches of the 8 conditions x 2 scenes x k4/k5 (P-solve sandbox, CPU)
    python formal_prep_k45.py solves     B3 on every condition and seed (CPU confirmation, draft 11.1), Robust on the
                                          3 jitter conditions (P-solve sandbox, CPU)
    python formal_prep_k45.py cpucheck   B3's jitter test per condition and seed -> outputs/formal/cpu_check_k45.json
    python formal_prep_k45.py ypkgs      Y packages: B3 where Y differs from X on the jitter conditions, Robust
    python formal_prep_k45.py train      b3_plain / robust_plain on those Y packages, then frozen on Clean, Exposure L5
    python formal_prep_k45.py status

Method conditions never read reference poses (P-solve / P-map sandboxes, as in the pilot).  The solve records hold
method outputs only (jitter test, branch, Y == X); no trajectory error is computed here.  Every step keeps an existing,
checked output and stops at the first failure.  A B3 solve that finds jitter on a condition without injected jitter is
only flagged (its run is not trained here): the draft (11.3.1) assumes B3's run is X's run there.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

SCENES = ("fr1", "fr3")
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
KS = (4, 5)
JITTER = ("rot", "trans", "mixed")
OTHER = ("clean", "exposure", "scale", "yaw", "blur")
LEVEL = {"fr1": {"rot": "7p34deg", "trans": "7p46cm", "ex": "1p27ev", "sc": "1p62pct"},
         "fr3": {"rot": "4p44deg", "trans": "12p6cm", "ex": "1p19ev", "sc": "1p15pct"}}

PY = os.environ.get("PY", sys.executable)
PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
WP2 = Path(os.environ["WP2_DATA"])
FORMAL = OUT / "formal"
LOGS = FORMAL / "logs"


def cond(s: str, role: str, k: int) -> tuple:
    """(group, folder) of a condition, as in code/formal_train_baseline.sh."""
    L = LEVEL[s]
    if role == "rot":
        return "v4p", "%s_pose_rot_%s_k%d" % (s, L["rot"], k)
    if role == "trans":
        return "v4p", "%s_pose_trans_%s_k%d" % (s, L["trans"], k)
    if role == "mixed":
        return "v4p", "%s_pose_rot_2deg__pose_trans_3cm_k%d" % (s, k)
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
    with open(FORMAL / "formal_prep_log.tsv", "a") as fh:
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


# ------------------------------------------------------------------------------------------------ CPU
def cmd_caches() -> None:
    done = set()
    for k in KS:
        for s in SCENES:
            for role in JITTER + OTHER:
                c = cell(s, role, k)
                if (s, c) in done:
                    continue
                done.add((s, c))
                if not (PKG / s / c).exists():
                    raise SystemExit("STOP: N package %s/%s missing (code/formal_train_baseline.sh builds them)" % (s, c))
                sh([PY, "-m", "robust3dgs.v3.psolve", "match", "--pkg-root", PKG, "--scene", s, "--pkg", c,
                    "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s)], "match_%s" % c)


def traj_dir(s: str, role: str, k: int, mode: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "traj" / TV.run_id(TV.root_cell(PKG, s, cell(s, role, k)), k, mode)


def solve_ok(d: Path) -> bool:
    return (d / "psolve_meta.json").exists() and rj(d / "psolve_meta.json").get("exit") == 0 and \
        rj(d / "psolve_meta.json").get("access_check_pass") is True


SOLVES = [(role, "b3") for role in JITTER + OTHER] + [(role, "robust") for role in JITTER]


def cmd_solves() -> None:
    for k in KS:
        for s in SCENES:
            for role, mode in SOLVES:
                d = traj_dir(s, role, k, mode)
                if solve_ok(d):
                    continue
                if d.exists():
                    raise SystemExit("STOP: %s exists but did not pass; inspect it before a rerun" % d)
                sh([PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", s, "--pkg", cell(s, role, k),
                    "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s), "--k", k, "--mode", mode,
                    "--out", OUT], "solve_%s" % d.name)


def cmd_cpucheck() -> dict:
    """draft 11.1: B3 confirmed per condition and seed on CPU (method outputs only, no reference pose)."""
    doc = {"rule": "FROZEN_RULES_v4_pose.md 11.1 (draft): B3's run is X's run where the jitter test finds no jitter",
           "rows": {}, "flags": [], "b3_runs_needed": [], "b3_equals_x": []}
    for k in KS:
        for s in SCENES:
            for role in JITTER + OTHER:
                d = traj_dir(s, role, k, "b3")
                rec = rj(d / "solve_record.json")
                jt = rec["jitter_test"]
                doc["rows"][d.name] = {"role": role, "jitter": jt["jitter"], "ratio_trans": jt["ratio_trans"],
                                       "ratio_rot": jt["ratio_rot"], "branch": rec["branch"],
                                       "Y_equals_X": rec["Y_equals_X"]}
                (doc["b3_equals_x"] if rec["Y_equals_X"] else doc["b3_runs_needed"]).append(d.name)
                if role in JITTER and rec["Y_equals_X"]:
                    doc["flags"].append("%s: jitter injected but B3 found none (Y = X): B3's run is X's run" % d.name)
                if role in OTHER and not rec["Y_equals_X"]:
                    doc["flags"].append("%s: B3 found jitter where none was injected: its run differs from X's and is "
                                        "NOT trained here; the draft (11.3.1) assumes Y = X -> report to the user" % d.name)
    FORMAL.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(FORMAL / "cpu_check_k45.json", "w"), indent=1)
    for name, r in doc["rows"].items():
        print("%-48s jitter=%-5s ratios=%.2f/%.2f  %s" % (name, r["jitter"], r["ratio_trans"], r["ratio_rot"], r["branch"]))
    print("flags:", json.dumps(doc["flags"], indent=1))
    return doc


def y_differs(s: str, role: str, k: int, mode: str) -> bool:
    if mode == "robust":
        return True
    return not rj(traj_dir(s, role, k, mode) / "solve_record.json").get("Y_equals_X", False)


def cmd_ypkgs() -> None:
    for k in KS:
        for s in SCENES:
            for role in JITTER:
                for mode in ("b3", "robust"):
                    d = traj_dir(s, role, k, mode)
                    if not y_differs(s, role, k, mode) or (PKG / s / d.name).exists():
                        continue
                    sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", PKG,
                        "--n-cell", cell(s, role, k), "--solve-dir", d, "--name", d.name], "ypkg_%s" % d.name)


# ------------------------------------------------------------------------------------------------ GPU (no scoring)
def plan() -> list:
    """[(scene, package, k, method)]: B3 first (main method), then Robust, then Frozen."""
    rows = []
    for mode, method in (("b3", "b3_plain"), ("robust", "robust_plain")):
        for k in KS:
            for s in SCENES:
                for role in JITTER:
                    if y_differs(s, role, k, mode):
                        rows.append((s, traj_dir(s, role, k, mode).name, k, method))
    for k in KS:
        for s in SCENES:
            for role in ("clean", "exposure"):
                rows.append((s, cell(s, role, k), k, "frozen"))
    return rows


def run_dir(s: str, pkg: str, k: int, method: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "runs" / TV.run_id(TV.root_cell(PKG, s, pkg), k, method)


def trained(rd: Path) -> bool:
    return (rd / "run_meta.json").exists() and rj(rd / "run_meta.json").get("ok") is True


def cmd_train() -> None:
    if not (FORMAL / "cpu_check_k45.json").exists():
        raise SystemExit("STOP: run cpucheck first")
    rows = plan()
    print("planned runs: %d" % len(rows), flush=True)
    for s, pkg, k, m in rows:
        rd = run_dir(s, pkg, k, m)
        if trained(rd):
            continue
        if rd.exists():
            raise SystemExit("STOP: %s exists but is not a complete run; record the reason before a rerun" % rd)
        sh([PY, "-m", "robust3dgs.v3.train_v3", "--pkg-root", PKG, "--scene", s, "--pkg", pkg, "--k", k, "--method", m,
            "--out", OUT, "--wp2-scene-dir", sd(s)], "train_%s" % rd.name)
        subprocess.run(["sync"])
        if (rd / "eval_v3").exists():
            raise SystemExit("STOP: %s has scores; nothing may be scored before section 11 is frozen" % rd)


def cmd_status() -> None:
    n_solve = sum(solve_ok(traj_dir(s, r, k, m)) for k in KS for s in SCENES for r, m in SOLVES)
    print("solves ok: %d / %d" % (n_solve, len(KS) * len(SCENES) * len(SOLVES)))
    if (FORMAL / "cpu_check_k45.json").exists():
        rows = plan()
        done = [run_dir(s, p, k, m).name for s, p, k, m in rows if trained(run_dir(s, p, k, m))]
        print("runs trained: %d / %d" % (len(done), len(rows)))
        scored = [run_dir(s, p, k, m).name for s, p, k, m in rows if (run_dir(s, p, k, m) / "eval_v3").exists()]
        print("runs scored: %d (must be 0)" % len(scored))


def main(argv) -> int:
    cmds = {"caches": cmd_caches, "solves": cmd_solves, "cpucheck": cmd_cpucheck, "ypkgs": cmd_ypkgs,
            "train": cmd_train, "status": cmd_status}
    if len(argv) != 1 or argv[0] not in cmds:
        print(__doc__)
        return 2
    cmds[argv[0]]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
