#!/usr/bin/env python3
"""Before Method B becomes b6 (FROZEN_RULES_v4_pose.md 23.42): its solves in the P-solve sandbox, their check and the packages.  Bundle environment, V23_SPEC_DIR = folder of the driver
(final_v23.py, v23_spec.py).  Nothing is trained or scored; no reference pose is read.  Does not use `final_v23.py prep`, because a running queue would wait for that.

    python check_b6_v23.py list                                        the cells and how many still have to be solved
    python check_b6_v23.py solves   [--jobs 4] [--subs 1a,1c]          every cell with drift; and the cells without drift of CONTROL (a sample) into a folder of their own
    python check_b6_v23.py check    --ref <folder> [...] --out <json>  1. poses = those of the tests of 23.40 (W in <ref>/<cell>.npz) within 1e-6
                                                                       2. without drift: bitwise those of e1h
                                                                       3. exit code, access check, sha256 of the code files against the bundle
    python check_b6_v23.py packages                                    only after a check that passed: decides which run counts (cellcheck) and builds the Y packages"""
import argparse, json, os, shutil, sys, time
from pathlib import Path

import numpy as np

sys.path.insert(0, os.environ["V23_SPEC_DIR"])
import final_v23 as FV  # noqa: E402
import v23_spec as SP  # noqa: E402

TOL, SUBS = 1e-6, ["1a", "1c", "2", "2x", "3"]
CONTROL = [("fr1", "clean", 4), ("fr3", "clean", 4), ("fr1", "mix5", 4), ("fr3", "mix5", 4), ("fr1", "rot5", 5), ("fr3", "trans5", 5), ("fr1", "mix5+exp5", 6), ("fr3", "mix4", 6)]
CTRL_OUT = Path.home() / "wp4v4p" / "probes" / "b6_control"
DONE = FV.FINAL / "check_b6_passed.json"


def cells(subs):
    """[(scene, condition, seed)] with drift, in plan order"""
    return list(dict.fromkeys((s, cid, k) for sub in subs for k in SP.SEEDS for s in SP.SCENES for cid, m in FV.plan_rows(sub) if m == "b6" and SP.has_drift(cid)))


def control_dir(s, cid, k):
    return CTRL_OUT / s / "traj" / FV.traj_dir(s, cid, k, "b6").name


def solves(subs, jobs):
    todo = []
    for s, cid, k, out in [(*c, FV.OUT) for c in cells(subs)] + [(*c, CTRL_OUT) for c in CONTROL]:
        d = FV.traj_dir(s, cid, k, "b6") if out == FV.OUT else control_dir(s, cid, k)
        if FV.solve_ok(d):
            continue
        if d.exists():
            dest = FV.ATTEMPTS / ("%s__%s" % (d.name, time.strftime("%Y%m%dT%H%M%S")))
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(d), str(dest))
            (dest / "MOVED_REASON.txt").write_text("incomplete solve found by check_b6_v23 (operational)\n")
        todo.append(("solve_%s" % d.name, [FV.PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", FV.PKG, "--scene", s, "--pkg", FV.cname(s, cid, k), "--cache-root", FV.OUT / "match_cache_v3",
                                           "--wp2-scene-dir", FV.sd(s), "--k", k, "--mode", "b6", "--out", out, "--loop-cache-root", FV.OUT / "loop_cache_v4p"]))
    print("%d solves to run, %d at a time" % (len(todo), jobs), flush=True)
    FV.run_parallel(todo, jobs)


def check(refs, out):
    code, rows = FV.BUNDLE / "Towards_Robuster_3DGS/robust3dgs/v4p", []
    from robust3dgs.v3 import proto as PR
    for s, cid, k, control in [(*c, False) for c in cells(SUBS)] + [(*c, True) for c in CONTROL]:
        d = control_dir(s, cid, k) if control else FV.traj_dir(s, cid, k, "b6")
        name, fails = d.name[:-3], []
        if not FV.solve_ok(d):
            rows.append({"cell": name, "ok": False, "fails": ["no solve that passed"]})
            continue
        rec, Y, X = FV.rj(d / "solve_record.json"), FV.load_Y(d), FV.load_X(s, FV.cname(s, cid, k))
        r = {"cell": name, "cid": cid, "scene": s, "k": k, "decision": rec["heldout"]["decision"], "drift_step": rec["sixth"]["used"], "measured_again": rec["sixth"]["again"],
             "input_returned": bool(np.array_equal(X, Y)), "solve_s": FV.rj(d / "cost.json")["solve_total_wall_s"]}
        if control:
            E = FV.load_Y(FV.traj_dir(s, cid, k, "e1h"))
            r["bitwise_e1h"] = bool(np.array_equal(E, Y))
            if not r["bitwise_e1h"]:
                fails.append("not the poses of e1h, off by %.3g" % np.abs(E - Y).max())
        else:
            f = [q / (name + ".npz") for q in refs if (q / (name + ".npz")).exists()]
            z = np.load(f[0], allow_pickle=False) if f else None
            if z is None or not np.array_equal(z["X"], X):
                fails.append("no stored result of the tests" if z is None else "the stored result has another input")
            else:
                r["off"] = float(np.abs(z["W"] - Y).max())
                if r["off"] > TOL or np.array_equal(z["W"], X) != r["input_returned"]:
                    fails.append("differs from the tests by %.3g" % r["off"])
        if FV.rj(d / "access" / "check.json").get("pass") is not True:
            fails.append("access check")
        if any(PR.sha256_file(code / f) != h for f, h in rec["code_sha256"].items()):
            fails.append("solved with other code files than this bundle's")
        rows.append(dict(r, ok=not fails, fails=fails))
    bad = [r for r in rows if not r["ok"]]
    for r in bad:
        print("FAIL", r["cell"], "; ".join(r["fails"]))
    d, c = [r for r in rows if "off" in r], [r for r in rows if "bitwise_e1h" in r]
    print("%d solves, %d failed; with drift %d, largest difference to the tests %.2g, input returned %d; without drift %d, bitwise e1h %d; longest solve %.0f s" % (
        len(rows), len(bad), len(d), max([r["off"] for r in d], default=np.nan), sum(r["input_returned"] for r in d), len(c), sum(r["bitwise_e1h"] for r in c), max([r.get("solve_s", 0) for r in rows])))
    doc = {"rule": "FROZEN_RULES_v4_pose.md 23.42, checks before the trainings", "bundle": FV.BUNDLE.name, "tolerance": TOL, "written": time.strftime("%Y-%m-%dT%H:%M:%S"), "solves": len(rows),
           "failed": len(bad), "rows": rows}
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(out, "w"), indent=1)
    if not bad:
        json.dump({q: doc[q] for q in ("bundle", "written", "solves", "failed")}, open(DONE, "w"))
    elif DONE.exists():
        DONE.unlink()
    return 1 if bad else 0


def packages():
    if not DONE.exists() or FV.rj(DONE)["bundle"] != FV.BUNDLE.name:
        raise SystemExit("STOP: the check has not passed with this bundle")
    n = {}
    for sub in SUBS + ["traj"]:
        for k in SP.SEEDS:
            for s in SP.SCENES:
                for cid in dict.fromkeys(c for c, m in FV.plan_rows(sub) if m == "b6"):
                    r = FV.cellcheck(s, cid, k, "b6")
                    if r["own_training"] and not (FV.PKG / s / r["ypkg"]).exists():
                        FV.sh([FV.PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", s, "--pkg-root", FV.PKG, "--n-cell", r["cell"], "--solve-dir", FV.traj_dir(s, cid, k, "b6"), "--name", r["ypkg"]],
                              "ypkg_%s" % r["ypkg"])
                    if SP.has_drift(cid):
                        q = (sub, cid, s, "own training" if r["own_training"] else "= " + r["reuse"])
                        n[q] = n.get(q, 0) + 1
    for q, v in n.items():
        print("%-4s %-12s %s %-14s %d" % (*q, v))
    print("own trainings:", sum(v for q, v in n.items() if q[3] == "own training"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "solves", "check", "packages"])
    ap.add_argument("--subs", default=",".join(SUBS))
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--ref", type=Path, nargs="+", default=[])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.cmd == "list":
        C = cells(a.subs.split(","))
        print(len(C), "cells with drift,", sum(not FV.solve_ok(FV.traj_dir(*c, "b6")) for c in C), "to solve;", len(CONTROL), "without drift as a control")
    elif a.cmd == "solves":
        solves(a.subs.split(","), a.jobs)
    elif a.cmd == "check":
        sys.exit(check(a.ref, a.out))
    else:
        packages()
