#!/usr/bin/env python3
"""drift_trans and E1t (C1g) on seeds k4 / k5 (FROZEN_RULES_v4_pose.md 18.5, post-hoc).  Nothing is scored here
(code/score_k45.sh scores).  Run through code/formal_dtrans_k45.sh (bundle h's environment).

    python formal_dtrans_k45.py conds              drift_trans k4 / k5 conditions (WP2 generator copy, group v4p) + checks
    python formal_dtrans_k45.py pkgs               N packages + package scans
    python formal_dtrans_k45.py caches             match and loop caches of the new cells (P-solve sandbox; same images as
                                                   Clean, so normally reused)
    python formal_dtrans_k45.py solves [--jobs N]  e1t on all 36 k4 / k5 cells, e1 on the 4 drift_trans cells (sandbox)
    python formal_dtrans_k45.py cpucheck           e1t equals the current pipeline bitwise on the 32 existing cells
                                                   (jitter: B3h = B3 on rotation-only jitter, else B3s; no jitter: E1-dz =
                                                   E1's Y if |omega| >= 0.5 deg, else X); drift_trans branches reported;
                                                   access PASS -> outputs/formal/cpu_check_dtrans_k45.json; stops on failure
    python formal_dtrans_k45.py ypkgs              Y packages: e1t and (where E1-dz corrects) e1 on drift_trans
    python formal_dtrans_k45.py train [--jobs N]   X (plain), e1t_plain, e1_plain on drift_trans (P-map sandbox, serial)
    python formal_dtrans_k45.py status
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
    with open(FORMAL / "formal_dtrans_log.tsv", "a") as fh:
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


# ------------------------------------------------------------------------------------------------ CPU
def cmd_conds() -> None:
    for f in ("s03_60_make_condition.py", "s03_70_check_condition.py", "v2_cond.py", "v2_pert.py", "v2_common.py",
              "tum_lib.py"):
        if not filecmp.cmp(GEN / f, BUNDLE / "wp2gen" / f, shallow=False):
            raise SystemExit("STOP: %s differs from the bundle's wp2gen copy" % (GEN / f))
    rep = OUT / "cond_checks"
    rep.mkdir(parents=True, exist_ok=True)
    for k in KS:
        for s in SCENES:
            c = cell(s, "dtrans", k)
            d = WP2 / SCENE_DIR[s] / "v4p" / c
            if not d.exists():
                sh([PYW, GEN / "s03_60_make_condition.py", s, "--comp", "drift_trans=%g" % DTRANS[s], "--k", k, "--group", "v4p"],
                   "make_%s" % c, cwd=WS)
            chk = rep / ("%s.json" % c)
            if not (chk.exists() and rj(chk).get("ok")):
                sh([PYW, GEN / "s03_70_check_condition.py", d, "--out", chk], "check_%s" % c, cwd=WS)
            st = rj(d / "pert_stats.json")["components"]["drift_trans"]
            print("%s: l_hat %.4f cm, end %.2f cm, max %.2f cm, d_bar %.3f px" % (c, st["l_hat"], st["end_err_cm"], st["max_cm"],
                                                                                st["d_bar_px_all_train"]))


def cmd_pkgs() -> None:
    for k in KS:
        for s in SCENES:
            c = cell(s, "dtrans", k)
            if not (PKG / s / c).exists():
                sh([PY, "-m", "robust3dgs.v3.package", "cell", "--scene", s, "--cond-dir", sd(s) / "v4p" / c,
                    "--wp2-scene-dir", sd(s), "--pkg-root", PKG], "pkg_%s" % c)
            sh([PY, "-m", "robust3dgs.v3.package", "verify", "--pkg", PKG / s / c, "--wp2-scene-dir", sd(s)], "verify_%s" % c)


def cmd_caches() -> None:
    for k in KS:
        for s in SCENES:
            c = cell(s, "dtrans", k)
            sh([PY, "-m", "robust3dgs.v3.psolve", "match", "--pkg-root", PKG, "--scene", s, "--pkg", c,
                "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s)], "match_%s" % c)
            sh([PY, "-m", "robust3dgs.v3.psolve", "loopmatch", "--pkg-root", PKG, "--scene", s, "--pkg", c,
                "--cache-root", OUT / "loop_cache_v4p", "--wp2-scene-dir", sd(s)], "loopmatch_%s" % c)


SOLVES = [(role, "e1t") for role in JITTER + OTHER + ("dtrans",)] + [("dtrans", "e1")]


def cmd_solves(jobs: int = 1) -> None:
    items = []
    for k in KS:
        for s in SCENES:
            for role, mode in SOLVES:
                d = traj_dir(s, role, k, mode)
                if solve_ok(d):
                    continue
                if d.exists():
                    raise SystemExit("STOP: %s exists but did not pass; inspect it before a rerun" % d)
                items.append(("solve_%s" % d.name,
                              [PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", s, "--pkg",
                               cell(s, role, k), "--cache-root", OUT / "match_cache_v3", "--wp2-scene-dir", sd(s), "--k", k,
                               "--mode", mode, "--out", OUT, "--loop-cache-root", OUT / "loop_cache_v4p"], None))
    print("solves to run: %d (%d at a time)" % (len(items), jobs), flush=True)
    run_parallel(items, jobs)


def omega_norm(rec) -> float:
    w = rec.get("omega_deg")
    return 0.0 if w is None else math.sqrt(sum(float(x) ** 2 for x in w))


def cmd_cpucheck() -> dict:
    doc = {"rule": "FROZEN_RULES_v4_pose.md 18.5 (e1t against the current pipeline; method outputs only)", "rows": {},
           "failures": [], "dtrans": {}}
    for k in KS:
        for s in SCENES:
            for role in JITTER + OTHER:
                d = traj_dir(s, role, k, "e1t")
                fails = [] if solve_ok(d) else ["P-solve exit / access check not PASS"]
                rec = rj(d / "solve_record.json")
                jt = rec["jitter_test"]
                Y = load_Y(d)
                if jt["jitter"]:
                    rot_only = jt["ratio_rot"] > 4.0 and not jt["ratio_trans"] > 4.0
                    ref = traj_dir(s, role, k, "b3" if rot_only else "b3s")
                    same = bool(np.array_equal(Y, load_Y(ref)))
                    expect = "B3h = %s" % ref.name
                else:
                    e1 = rj(traj_dir(s, role, k, "e1") / "solve_record.json")
                    use_e1 = omega_norm(e1) >= DZ_DEG
                    refY = load_Y(traj_dir(s, role, k, "e1")) if use_e1 else load_X(s, cell(s, role, k))
                    same = bool(np.array_equal(Y, refY))
                    expect = "E1-dz = %s" % ("E1's Y" if use_e1 else "X")
                    if (rec.get("drift_t") or {}).get("branch") == "joint (w, v)":
                        fails.append("translation gate fired on a cell without translation drift")
                if not same:
                    fails.append("e1t output differs from the current pipeline (%s)" % expect)
                doc["rows"][d.name] = {"role": role, "jitter": jt["jitter"], "branch": rec["branch"], "expect": expect,
                                       "equal": same, "failures": fails}
                doc["failures"] += ["%s: %s" % (d.name, f) for f in fails]
            for mode in ("e1t", "e1"):
                d = traj_dir(s, "dtrans", k, mode)
                if not solve_ok(d):
                    doc["failures"].append("%s: P-solve exit / access check not PASS" % d.name)
                rec = rj(d / "solve_record.json")
                r = {"jitter": rec["jitter_test"]["jitter"], "branch": rec["branch"], "Y_equals_X": rec["Y_equals_X"],
                     "omega_norm_deg": omega_norm(rec), "drift_t": rec.get("drift_t")}
                if mode == "e1":
                    r["e1_dz_corrects"] = bool(r["omega_norm_deg"] >= DZ_DEG and not rec["Y_equals_X"])
                if rec["jitter_test"]["jitter"]:
                    doc["failures"].append("%s: jitter found on drift_trans (report to the user)" % d.name)
                doc["dtrans"][d.name] = r
    FORMAL.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(FORMAL / "cpu_check_dtrans_k45.json", "w"), indent=1)
    for name, r in doc["rows"].items():
        print("%-48s %-6s equal %-5s %s | %s" % (name, "jit" if r["jitter"] else "-", r["equal"], r["expect"], r["branch"]))
    for name, r in doc["dtrans"].items():
        dt = r["drift_t"] or {}
        print("%-48s |w| %.2f deg  |v| %s cm  %s" % (name, r["omega_norm_deg"], ("%.2f" % dt["v_norm_cm"]) if dt else "-",
                                                     r["branch"]))
    if doc["failures"]:
        raise SystemExit("STOP: 18.5 checks failed: %s" % json.dumps(doc["failures"], indent=1))
    print("18.5 checks: all %d existing cells equal the current pipeline" % len(doc["rows"]))
    return doc


def checked() -> dict:
    p = FORMAL / "cpu_check_dtrans_k45.json"
    if not p.exists():
        raise SystemExit("STOP: run cpucheck first")
    doc = rj(p)
    if doc["failures"]:
        raise SystemExit("STOP: the 18.5 checks did not pass")
    return doc


def ypkg_list() -> list:
    """[(scene, k, mode)] of drift_trans solves that need a Y package (Y differs from X; e1 only where E1-dz corrects)."""
    doc = checked()
    out = []
    for k in KS:
        for s in SCENES:
            for mode in ("e1t", "e1"):
                d = traj_dir(s, "dtrans", k, mode)
                r = doc["dtrans"][d.name]
                if not r["Y_equals_X"] and (mode == "e1t" or r.get("e1_dz_corrects")):
                    out.append((s, k, mode))
    return out


def cmd_ypkgs() -> None:
    for s, k, mode in ypkg_list():
        d = traj_dir(s, "dtrans", k, mode)
        if (PKG / s / d.name).exists():
            continue
        sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", PKG, "--n-cell", cell(s, "dtrans", k),
            "--solve-dir", d, "--name", d.name], "ypkg_%s" % d.name)


# ------------------------------------------------------------------------------------------------ GPU (no scoring)
def plan() -> list:
    rows = [(s, cell(s, "dtrans", k), k, "plain") for k in KS for s in SCENES]
    rows += [(s, traj_dir(s, "dtrans", k, mode).name, k, "%s_plain" % mode) for s, k, mode in ypkg_list()]
    return rows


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
    n = sum(solve_ok(traj_dir(s, r, k, m)) for k in KS for s in SCENES for r, m in SOLVES
            if (PKG / s / cell(s, r, k)).exists())
    print("solves ok: %d / %d" % (n, len(KS) * len(SCENES) * len(SOLVES)))
    if (FORMAL / "cpu_check_dtrans_k45.json").exists():
        rows = plan()
        print("runs trained: %d / %d" % (sum(trained(run_dir(*r)) for r in rows), len(rows)))


def main(argv) -> int:
    cmds = {"conds": cmd_conds, "pkgs": cmd_pkgs, "caches": cmd_caches, "solves": cmd_solves, "cpucheck": cmd_cpucheck,
            "ypkgs": cmd_ypkgs, "train": cmd_train, "status": cmd_status}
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
