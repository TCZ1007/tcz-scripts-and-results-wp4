#!/usr/bin/env python3
"""Checks before Method B is switched to the decision by left-out loops (FROZEN_RULES_v4_pose.md 23.25, item "checks").
Method outputs only: no reference pose is read, nothing is trained or scored.  Bundle environment, V23_SPEC_DIR = code folder.

    python check_e1h_v23.py solves [--jobs 14] [--subs 1a,1c,1d,traj]
        the e1h / e1hqs solves of these sub-phases in the P-solve sandbox, the same command as final_v23.py prep
    python check_e1h_v23.py check --stored <folder> --out <json>
        1. decision = the one computed before the switch from the stored e1s solves (stored/*.jsonl)
        2. where the fixed limits decided the same: e1h = e1s within 1e-8, e1hqs = e1qs within 1e-8
        3. exit code and access check of every solve; the decision file is the tested one (sha256)
        exits 1 if anything fails"""
import argparse
import glob
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, os.environ["V23_SPEC_DIR"])
import final_v23 as FV  # noqa: E402
import v23_spec as SP  # noqa: E402

SHA = "21d6c4fd7ff69883"
TOL = 1e-8


def cells(subs):
    """{(scene, condition, seed, mode)} of the sub-phases, e1h / e1hqs only, in plan order"""
    out = {}
    for sub in subs:
        for mode in (m for m in FV.sub_modes(sub) if m.startswith("e1h")):
            for k in SP.SEEDS:
                for s in SP.SCENES:
                    for cid in FV.sub_cids(sub):
                        if mode not in FV.JITTER_ONLY or SP.has_jitter(cid):
                            out[(s, cid, k, mode)] = 1
    return list(out)


def solves(subs, jobs: int) -> None:
    todo = []
    for s, cid, k, mode in cells(subs):
        d = FV.traj_dir(s, cid, k, mode)
        if FV.solve_ok(d):
            continue
        if d.exists():
            dest = FV.ATTEMPTS / ("%s__%s" % (d.name, time.strftime("%Y%m%dT%H%M%S")))
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(d), str(dest))
            (dest / "MOVED_REASON.txt").write_text("incomplete solve found by check_e1h_v23 (operational)\n")
        todo.append(("solve_%s" % d.name, [FV.PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", FV.PKG, "--scene", s, "--pkg", FV.cname(s, cid, k),
                              "--cache-root", FV.OUT / "match_cache_v3", "--wp2-scene-dir", FV.sd(s), "--k", k, "--mode", mode,
                              "--out", FV.OUT, "--loop-cache-root", FV.OUT / "loop_cache_v4p"]))
    print("%d solves to run, %d at a time" % (len(todo), jobs), flush=True)
    FV.run_parallel(todo, jobs)


def check(subs, stored: Path, out: Path) -> int:
    pre = {}
    for f in glob.glob(str(stored / "*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            pre[r["name"]] = r
    rows, bad = [], []
    for s, cid, k, mode in cells(subs):
        d = FV.traj_dir(s, cid, k, mode)
        name = d.name[:-len(mode) - 1]
        rec, meta, h = FV.rj(d / "solve_record.json"), FV.rj(d / "psolve_meta.json"), pre[name]
        held = rec["heldout"]
        dec = held["decision"] + (" " + held["part"] if held["decision"] == "corrects jitter" else "")
        old = FV.traj_dir(s, cid, k, {"e1h": "e1s", "e1hqs": "e1qs"}[mode])
        Y, X = FV.load_Y(d), FV.load_X(s, FV.cname(s, cid, k))
        diff = float(np.abs(Y - FV.load_Y(old)).max()) if FV.solve_ok(old) else None
        r = {"name": name, "cid": cid, "scene": s, "k": k, "mode": mode, "decision": dec, "before_the_switch": h["heldout"],
             "fixed_limits": h["final"], "gains_differ_by": max(abs(held[g] - h[g]) for g in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint")),
             "largest_difference_to_%s" % old.name[len(name) + 1:]: diff, "returns_the_input_bitwise": bool(np.array_equal(Y, X)),
             "exit": meta["exit"], "access_check_pass": meta["access_check_pass"],
             "access_record_pass": FV.rj(d / "access" / "check.json").get("pass"),
             "decision_file_is_the_tested_one": rec["code_sha256"]["heldout_decide.py"].startswith(SHA)}
        fails = []
        if dec != h["heldout"]:
            fails.append("decision changed: %s, before %s" % (dec, h["heldout"]))
        if h["same decision"] and (diff is None or diff > TOL):
            fails.append("same decision as the fixed limits but the output differs by %s" % diff)
        if dec == "returns the input" and not r["returns_the_input_bitwise"]:
            fails.append("the input was to be returned but the output differs from it")
        if meta["exit"] != 0 or meta["access_check_pass"] is not True or r["access_record_pass"] is not True:
            fails.append("exit / access check")
        if not r["decision_file_is_the_tested_one"]:
            fails.append("heldout_decide.py is not the tested file")
        r["ok"], r["fails"] = not fails, fails
        rows.append(r)
        bad += ["%s %s: %s" % (name, mode, "; ".join(fails))] if fails else []
    for mode in ("e1h", "e1hqs"):
        q = [r for r in rows if r["mode"] == mode]
        key = "largest_difference_to_%s" % {"e1h": "e1s", "e1hqs": "e1qs"}[mode]
        same = [r for r in q if r["decision"] == r["fixed_limits"]]
        print("%-5s %d solves, %d pass; decision as before the switch %d; same decision as the fixed limits %d, largest difference there %.2g; input returned bitwise %d; access %d" % (
            mode, len(q), sum(r["ok"] for r in q), sum(r["decision"] == r["before_the_switch"] for r in q), len(same),
            max((r[key] for r in same if r[key] is not None), default=float("nan")), sum(r["returns_the_input_bitwise"] for r in q),
            sum(r["access_check_pass"] is True and r["access_record_pass"] is True for r in q)))
        for r in q:
            if r["decision"] != r["fixed_limits"]:
                print("      other decision than the fixed limits: %-62s %-20s fixed limits %-20s output differs by %.3g" % (
                    r["name"], r["decision"], r["fixed_limits"], r[key]))
    print("largest change of a gain against the value before the switch: %.2g" % max(r["gains_differ_by"] for r in rows))
    for b in bad:
        print("FAIL", b)
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump({"rule": "FROZEN_RULES_v4_pose.md 23.25, checks before the switch", "bundle": FV.BUNDLE.name, "tolerance": TOL,
               "written": time.strftime("%Y-%m-%dT%H:%M:%S"), "solves": len(rows), "failed": len(bad), "rows": rows}, open(out, "w"), indent=1)
    print("%d solves, %d failed -> %s" % (len(rows), len(bad), out.name))
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["solves", "check"])
    ap.add_argument("--subs", default="1a,1c,1d,traj")
    ap.add_argument("--jobs", type=int, default=14)
    ap.add_argument("--stored", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.cmd == "solves":
        solves(a.subs.split(","), a.jobs)
    else:
        sys.exit(check(a.subs.split(","), a.stored, a.out))
