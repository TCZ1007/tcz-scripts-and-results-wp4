#!/usr/bin/env python3
"""E1q, the two-step version (FROZEN_RULES_v4_pose.md section 20, post-hoc) on seeds k4 / k5: solves on all 36 cells,
the section 20 checks, Y packages and training of the jitter cells whose output differs from B3h.  Nothing is scored here
(code/score_k45.sh scores).  Run through code/formal_e1q_k45.sh (bundle i's environment).

    python formal_e1q_k45.py solves [--jobs N]   e1q on the 8 conditions + drift_trans x 2 scenes x k4 / k5 (P-solve sandbox)
    python formal_e1q_k45.py cpucheck            no jitter: e1q == e1t bitwise; jitter with C1g "input": e1q == B3h (b3 on
                                                  rotation-only jitter, else b3s) bitwise; access PASS
                                                  -> outputs/formal/cpu_check_e1q_k45.json; stops on failure
    python formal_e1q_k45.py ypkgs               Y packages of the jitter cells whose output differs from B3h
    python formal_e1q_k45.py train [--jobs N]    e1q_plain on those packages (P-map sandbox, serial)
    python formal_e1q_k45.py status
"""
from __future__ import annotations

import filecmp
import json
import math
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
DTRANS = {"fr1": 1.98, "fr3": 3.25}            # 18.1 calibration (outputs/drift_trans/calibration.json)
DZ_DEG = 0.5

PY = os.environ.get("PY", sys.executable)
PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
WP2 = Path(os.environ["WP2_DATA"])
BUNDLE = Path(os.environ["BUNDLE"])
WS = Path.home() / "wp2_local"
GEN = WS / "scripts_v4p"
PYW = Path.home() / "miniforge3" / "envs" / "wp2-replica-cpu" / "bin" / "python"
FORMAL = OUT / "formal"
LOGS = FORMAL / "logs"


def lv_token(x: float) -> str:
    return ("%g" % x).replace(".", "p")


def cell(s: str, role: str, k: int) -> str:
    L = LEVEL[s]
    return {"rot": "%s_pose_rot_%s_k%d" % (s, L["rot"], k), "trans": "%s_pose_trans_%s_k%d" % (s, L["trans"], k),
            "mixed": "%s_pose_rot_2deg__pose_trans_3cm_k%d" % (s, k), "clean": "%s_clean" % s,
            "exposure": "%s_exposure_%s_k%d" % (s, L["ex"], k), "scale": "%s_drift_scale_%s" % (s, L["sc"]),
            "yaw": "fr1_drift_yaw_0p165degpm" if s == "fr1" else "fr3_drift_yaw_0p0981degpm",
            "blur": "fr1_blur_0p032s" if s == "fr1" else "fr3_blur_0p0321s",
            "dtrans": "%s_drift_trans_%scm_k%d" % (s, lv_token(DTRANS[s]), k)}[role]


def cond_group(s: str, role: str) -> str:
    return "conditions" if (s == "fr1" and role in ("yaw", "blur")) else "v4p"


def sd(s: str) -> Path:
    return WP2 / SCENE_DIR[s]


def log_row(*cols) -> None:
    FORMAL.mkdir(parents=True, exist_ok=True)
    with open(FORMAL / "formal_e1q_log.tsv", "a") as fh:
        fh.write("\t".join([time.strftime("%Y-%m-%dT%H:%M:%S")] + [str(c) for c in cols]) + "\n")


def sh(args, tag: str, cwd=None) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(LOGS / ("%s.log" % tag), "a") as fh:
        fh.write("\n### %s  %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(str(a) for a in args)))
        fh.flush()
        rc = subprocess.run([str(a) for a in args], stdout=fh, stderr=subprocess.STDOUT, cwd=cwd).returncode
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


def traj_dir(s: str, role: str, k: int, mode: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "traj" / TV.run_id(TV.root_cell(PKG, s, cell(s, role, k)), k, mode)


def solve_ok(d: Path) -> bool:
    return (d / "psolve_meta.json").exists() and rj(d / "psolve_meta.json").get("exit") == 0 and \
        rj(d / "psolve_meta.json").get("access_check_pass") is True


def load_Y(d: Path) -> np.ndarray:
    return np.asarray(np.load(str(d / "Y.npz"), allow_pickle=False)["Y"], dtype=np.float64)


def load_X(s: str, c: str) -> np.ndarray:
    return np.asarray(np.load(str(PKG / s / c / "train" / "X.npz"), allow_pickle=False)["X"], dtype=np.float64)


def run_dir(s: str, pkg: str, k: int, method: str) -> Path:
    from robust3dgs.v3 import train_v3 as TV

    return OUT / s / "runs" / TV.run_id(TV.root_cell(PKG, s, pkg), k, method)


def trained(rd: Path) -> bool:
    return (rd / "run_meta.json").exists() and rj(rd / "run_meta.json").get("ok") is True


# ------------------------------------------------------------------------------------------------ CPU
ROLES = JITTER + OTHER + ("dtrans",)


def cmd_solves(jobs: int = 1) -> None:
    items = []
    for k in KS:
        for s in SCENES:
            for role in ROLES:
                d = traj_dir(s, role, k, "e1q")
                if solve_ok(d):
                    continue
                if d.exists():
                    raise SystemExit("STOP: %s exists but did not pass; inspect it before a rerun" % d)
                items.append(("solve_%s" % d.name,
                              [PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", s, "--pkg",
                               cell(s, role, k), "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s), "--k", k,
                               "--mode", "e1q", "--out", OUT, "--loop-cache-root", OUT / "loop_cache_v4p"], None))
    print("solves to run: %d (%d at a time)" % (len(items), jobs), flush=True)
    run_parallel(items, jobs)


def b3h_ref(s: str, role: str, k: int, jt: dict) -> Path:
    rot_only = jt["ratio_rot"] > 4.0 and not jt["ratio_trans"] > 4.0
    return traj_dir(s, role, k, "b3" if rot_only else "b3s")


def cmd_cpucheck() -> dict:
    doc = {"rule": "FROZEN_RULES_v4_pose.md section 20 (checks before training; method outputs only)", "rows": {},
           "failures": [], "to_train": []}
    for k in KS:
        for s in SCENES:
            for role in ROLES:
                d = traj_dir(s, role, k, "e1q")
                fails = [] if solve_ok(d) else ["P-solve exit / access check not PASS"]
                rec = rj(d / "solve_record.json")
                jt = rec["jitter_test"]
                Y = load_Y(d)
                dt = rec.get("drift_t") or {}
                r = {"role": role, "jitter": jt["jitter"], "branch": rec["branch"], "drift_branch": dt.get("branch"),
                     "w_deg": dt.get("w_e1_norm_deg"), "v_cm": dt.get("v_norm_cm")}
                if not jt["jitter"]:
                    r["equal_e1t"] = bool(np.array_equal(Y, load_Y(traj_dir(s, role, k, "e1t"))))
                    if not r["equal_e1t"]:
                        fails.append("no jitter but output differs from e1t")
                else:
                    ref = b3h_ref(s, role, k, jt)
                    r["b3h_ref"] = ref.name
                    r["equal_b3h"] = bool(np.array_equal(Y, load_Y(ref)))
                    if dt.get("branch") in (None, "input") and not r["equal_b3h"]:
                        fails.append("drift check returned the input but output differs from B3h")
                    if not r["equal_b3h"]:
                        doc["to_train"].append(d.name)
                r["failures"] = fails
                doc["rows"][d.name] = r
                doc["failures"] += ["%s: %s" % (d.name, f) for f in fails]
    FORMAL.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(FORMAL / "cpu_check_e1q_k45.json", "w"), indent=1)
    for name, r in doc["rows"].items():
        eq = r.get("equal_e1t", r.get("equal_b3h"))
        print("%-48s %-4s equal %-5s drift %-24s |w| %s |v| %s" % (
            name, "jit" if r["jitter"] else "-", eq, r["drift_branch"],
            "-" if r["w_deg"] is None else "%.2f" % r["w_deg"], "-" if r["v_cm"] is None else "%.2f" % r["v_cm"]))
    if doc["failures"]:
        raise SystemExit("STOP: section 20 checks failed: %s" % json.dumps(doc["failures"], indent=1))
    print("section 20 checks: all %d cells pass; %d runs to train: %s" % (len(doc["rows"]), len(doc["to_train"]),
                                                                        ", ".join(doc["to_train"])))
    return doc


def checked() -> dict:
    p = FORMAL / "cpu_check_e1q_k45.json"
    if not p.exists():
        raise SystemExit("STOP: run cpucheck first")
    doc = rj(p)
    if doc["failures"]:
        raise SystemExit("STOP: the section 20 checks did not pass")
    return doc


def todo() -> list:
    names = set(checked()["to_train"])
    return [(s, role, k) for k in KS for s in SCENES for role in JITTER if traj_dir(s, role, k, "e1q").name in names]


def cmd_ypkgs() -> None:
    for s, role, k in todo():
        d = traj_dir(s, role, k, "e1q")
        if (PKG / s / d.name).exists():
            continue
        sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", PKG, "--n-cell", cell(s, role, k),
            "--solve-dir", d, "--name", d.name], "ypkg_%s" % d.name)


# ------------------------------------------------------------------------------------------------ GPU (no scoring)
def plan() -> list:
    return [(s, traj_dir(s, role, k, "e1q").name, k, "e1q_plain") for s, role, k in todo()]


def _after_train(rd: Path):
    def check():
        subprocess.run(["sync"])
        return None if trained(rd) else "run_meta.json is not ok"
    return check


def cmd_train(jobs: int = 1) -> None:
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
    n = sum(solve_ok(traj_dir(s, r, k, "e1q")) for k in KS for s in SCENES for r in ROLES)
    print("e1q solves ok: %d / %d" % (n, len(KS) * len(SCENES) * len(ROLES)))
    if (FORMAL / "cpu_check_e1q_k45.json").exists():
        rows = plan()
        print("e1q runs trained: %d / %d" % (sum(trained(run_dir(*r)) for r in rows), len(rows)))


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
