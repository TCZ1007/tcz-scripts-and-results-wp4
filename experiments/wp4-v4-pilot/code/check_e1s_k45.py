#!/usr/bin/env python3
"""Checks of the final solve mode e1s (B3s for every jitter, C1g without jitter; FROZEN_RULES_v4_pose.md section 21.2) and
of the analysis arm e1qs (B3s, then C1g on its output) on the 36 existing k4 / k5 cells.  Solves in the P-solve sandbox,
then bitwise comparisons with the outputs already on disk.  Nothing is trained or scored.  Run through check_e1s_k45.sh.

    python check_e1s_k45.py solves [--jobs N]
    python check_e1s_k45.py check          -> outputs/formal/cpu_check_e1s_k45.json; stops on failure

Expected:
  no jitter:  e1s == e1t and e1qs == e1t (same C1g branch)
  jitter:     e1s == b3s (B1s for every jitter)
              e1qs == C1g(b3s output) recomputed here with the solve's own edges and loops (== b3s if fewer than 10 loops);
              on cells where B3h is B3s (not rotation-only jitter) also e1qs == e1q
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formal_e1q_k45 as Q                                    # noqa: E402  (cells, paths, sandboxed solve runner)
from robust3dgs.v4p import backend as BE                      # noqa: E402
from robust3dgs.v4p import drift_t as DT                      # noqa: E402
from robust3dgs.v4p import edges as ED                        # noqa: E402

MODES = ("e1s", "e1qs")


def log_row(*cols) -> None:
    Q.FORMAL.mkdir(parents=True, exist_ok=True)
    with open(Q.FORMAL / "check_e1s_log.tsv", "a") as fh:
        fh.write("\t".join([time.strftime("%Y-%m-%dT%H:%M:%S")] + [str(c) for c in cols]) + "\n")


Q.log_row = log_row                                           # keep the e1q log untouched


def cmd_solves(jobs: int) -> None:
    items = []
    for mode in MODES:
        for k in Q.KS:
            for s in Q.SCENES:
                for role in Q.ROLES:
                    d = Q.traj_dir(s, role, k, mode)
                    if Q.solve_ok(d):
                        continue
                    if d.exists():
                        raise SystemExit("STOP: %s exists but did not pass; inspect it before a rerun" % d)
                    items.append(("solve_%s" % d.name,
                                  [Q.PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", Q.PKG, "--scene", s, "--pkg",
                                   Q.cell(s, role, k), "--cache-root", Q.OUT / "match_cache_v3", "--wp2-scene-dir", Q.sd(s),
                                   "--k", k, "--mode", mode, "--out", Q.OUT, "--loop-cache-root", Q.OUT / "loop_cache_v4p"],
                                  None))
    print("solves to run: %d (%d at a time)" % (len(items), jobs), flush=True)
    Q.run_parallel(items, jobs)


def edges_loops(d):
    z = np.load(str(d / "edges_v4p.npz"), allow_pickle=False)
    E = ED.as_list({(int(i), int(j)): np.asarray(Z, dtype=np.float64) for (i, j), Z in zip(z["gap_pairs"], z["gap_Z"])})
    L = ED.as_list({(int(i), int(j)): np.asarray(Z, dtype=np.float64) for (i, j), Z in zip(z["loop_pairs"], z["loop_Z"])})
    return E, L


def cmd_check() -> None:
    doc = {"rule": "FROZEN_RULES_v4_pose.md section 21.2 (final mode e1s) and the analysis arm e1qs; method outputs only",
           "rows": {}, "failures": []}
    for k in Q.KS:
        for s in Q.SCENES:
            for role in Q.ROLES:
                ds, dq = Q.traj_dir(s, role, k, "e1s"), Q.traj_dir(s, role, k, "e1qs")
                fails = [m + ": P-solve exit / access check not PASS" for m, d in (("e1s", ds), ("e1qs", dq)) if not Q.solve_ok(d)]
                jt = Q.rj(ds / "solve_record.json")["jitter_test"]
                Ys, Yq = Q.load_Y(ds), Q.load_Y(dq)
                r = {"jitter": jt["jitter"], "branch_e1s": Q.rj(ds / "solve_record.json")["branch"],
                     "branch_e1qs": Q.rj(dq / "solve_record.json")["branch"]}
                if not jt["jitter"]:
                    Yt = Q.load_Y(Q.traj_dir(s, role, k, "e1t"))
                    r["e1s_eq_e1t"], r["e1qs_eq_e1t"] = bool(np.array_equal(Ys, Yt)), bool(np.array_equal(Yq, Yt))
                    fails += [n for n in ("e1s_eq_e1t", "e1qs_eq_e1t") if not r[n]]
                else:
                    Yb = Q.load_Y(Q.traj_dir(s, role, k, "b3s"))
                    r["e1s_eq_b3s"] = bool(np.array_equal(Ys, Yb))
                    E, L = edges_loops(dq)
                    exp = DT.c1g(Yb, E + L)[0] if len(L) >= BE.MIN_LOOPS else Yb
                    r["e1qs_eq_c1g_of_b3s"] = bool(np.array_equal(Yq, exp))
                    r["e1qs_max_abs_diff"] = float(np.abs(Yq - exp).max())
                    r["e1qs_eq_b3s"] = bool(np.array_equal(Yq, Yb))
                    fails += [n for n in ("e1s_eq_b3s",) if not r[n]]
                    if not r["e1qs_eq_c1g_of_b3s"] and r["e1qs_max_abs_diff"] > 1e-9:
                        fails.append("e1qs differs from C1g(b3s) by %.3g" % r["e1qs_max_abs_diff"])
                    rot_only = jt["ratio_rot"] > BE.JIT_THR and not jt["ratio_trans"] > BE.JIT_THR
                    if not rot_only:
                        r["e1qs_eq_e1q"] = bool(np.array_equal(Yq, Q.load_Y(Q.traj_dir(s, role, k, "e1q"))))
                        if not r["e1qs_eq_e1q"]:
                            fails.append("e1qs differs from e1q although B3h is B3s here")
                r["failures"] = fails
                doc["rows"][ds.name] = r
                doc["failures"] += ["%s: %s" % (ds.name, f) for f in fails]
                print("%-48s %-4s %s" % (ds.name, "jit" if jt["jitter"] else "-",
                                         " ".join("%s=%s" % (n, v) for n, v in r.items() if n.startswith("e1"))), flush=True)
    Q.FORMAL.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(Q.FORMAL / "cpu_check_e1s_k45.json", "w"), indent=1)
    if doc["failures"]:
        raise SystemExit("STOP: checks failed: %s" % json.dumps(doc["failures"], indent=1))
    print("e1s / e1qs checks: all %d cells pass" % len(doc["rows"]))


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "check"
    if step == "solves":
        cmd_solves(int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 1)
    elif step == "check":
        cmd_check()
    else:
        raise SystemExit("unknown step %s" % step)
