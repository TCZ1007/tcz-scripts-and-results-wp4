#!/usr/bin/env python3
"""Robust (round-3 method, plain mapping) on Clean, seeds k4 / k5: FROZEN_RULES_v4_pose.md section 12 (post-hoc,
written after the interim k4/k5 scores).  Training only, NO scoring here (code/score_k45.py scores it).  Serial.
Run through code/formal_robust_clean_k45.sh (bundle e's environment).

    python formal_robust_clean_k45.py solves     Robust solves on <scene>_clean, k4 / k5 (P-solve sandbox, CPU)
    python formal_robust_clean_k45.py ypkgs      Y packages of those solves
    python formal_robust_clean_k45.py train      robust_plain on the Y packages (P-map sandbox, GPU, one at a time)
    python formal_robust_clean_k45.py status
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
PY = os.environ.get("PY", sys.executable)
PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
WP2 = Path(os.environ["WP2_DATA"])
FORMAL = OUT / "formal"
LOGS = FORMAL / "logs"


def sd(s: str) -> Path:
    return WP2 / SCENE_DIR[s]


def rj(p: Path):
    return json.load(open(p))


def sh(args, tag: str) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(LOGS / ("%s.log" % tag), "a") as fh:
        fh.write("\n### %s  %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(str(a) for a in args)))
        fh.flush()
        rc = subprocess.run([str(a) for a in args], stdout=fh, stderr=subprocess.STDOUT).returncode
    with open(FORMAL / "formal_robust_clean_log.tsv", "a") as fh:
        fh.write("%s\t%s\t%d\t%.1f\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), tag, rc, time.time() - t0))
    print("%-56s exit %d  (%.0f s)" % (tag, rc, time.time() - t0), flush=True)
    if rc != 0:
        raise SystemExit("STOP: %s failed (exit %d); see %s" % (tag, rc, LOGS / ("%s.log" % tag)))


def traj_dir(s: str, k: int) -> Path:
    from robust3dgs.v3 import train_v3 as TV
    return OUT / s / "traj" / TV.run_id(TV.root_cell(PKG, s, "%s_clean" % s), k, "robust")


def run_dir(s: str, pkg: str, k: int) -> Path:
    from robust3dgs.v3 import train_v3 as TV
    return OUT / s / "runs" / TV.run_id(TV.root_cell(PKG, s, pkg), k, "robust_plain")


def solve_ok(d: Path) -> bool:
    return (d / "psolve_meta.json").exists() and rj(d / "psolve_meta.json").get("exit") == 0 and \
        rj(d / "psolve_meta.json").get("access_check_pass") is True


def trained(rd: Path) -> bool:
    return (rd / "run_meta.json").exists() and rj(rd / "run_meta.json").get("ok") is True


def cmd_solves() -> None:
    for k in KS:
        for s in SCENES:
            d = traj_dir(s, k)
            if solve_ok(d):
                continue
            if d.exists():
                raise SystemExit("STOP: %s exists but did not pass; inspect it before a rerun" % d)
            sh([PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", s, "--pkg", "%s_clean" % s,
                "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s), "--k", k, "--mode", "robust",
                "--out", OUT], "solve_%s" % d.name)


def cmd_ypkgs() -> None:
    for k in KS:
        for s in SCENES:
            d = traj_dir(s, k)
            if (PKG / s / d.name).exists():
                continue
            sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", PKG, "--n-cell", "%s_clean" % s,
                "--solve-dir", d, "--name", d.name], "ypkg_%s" % d.name)


def cmd_train() -> None:
    for k in KS:
        for s in SCENES:
            pkg = traj_dir(s, k).name
            rd = run_dir(s, pkg, k)
            if trained(rd):
                continue
            if rd.exists():
                raise SystemExit("STOP: %s exists but is not a complete run; record the reason before a rerun" % rd)
            sh([PY, "-m", "robust3dgs.v3.train_v3", "--pkg-root", PKG, "--scene", s, "--pkg", pkg, "--k", k,
                "--method", "robust_plain", "--out", OUT, "--wp2-scene-dir", sd(s)], "train_%s" % rd.name)
            subprocess.run(["sync"])
            if (rd / "eval_v3").exists():
                raise SystemExit("STOP: %s has scores; scoring belongs to code/score_k45.py" % rd)


def cmd_status() -> None:
    for k in KS:
        for s in SCENES:
            d = traj_dir(s, k)
            rd = run_dir(s, d.name, k)
            print("%-28s solve %-5s trained %s" % (d.name, solve_ok(d), trained(rd)))


def main(argv) -> int:
    cmds = {"solves": cmd_solves, "ypkgs": cmd_ypkgs, "train": cmd_train, "status": cmd_status}
    if len(argv) != 1 or argv[0] not in cmds:
        print(__doc__)
        return 2
    cmds[argv[0]]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
