#!/usr/bin/env python3
"""Post-hoc trajectory diagnostic (analysis only, decides nothing): what each correction does on each kind of input.

Inputs as sections 19 and 22 (k4 / k5, fr1 / fr3): pure jitter (rot L5, trans L5, Mixed), pure drift (Yaw L4, drift_trans L4)
and their combinations Mixed + drift.  Corrections:
  jitter only  = B3s (section 21.2) on the input, or the input when the jitter test finds no jitter
  drift only   = C1g (section 18.5) on the input, ignoring any jitter
  both         = B3s, then C1g on its output (Q1' of section 22)
Metrics: unaligned centre RMSE (cm) / rotation RMS (deg) against the reference, which is read only for the metrics and to
build the combined inputs.

    python drift_only_diag.py --out <json> --md <md>
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv_drift_screen as CS                                  # noqa: E402  (same inputs, edges and loops)
from robust3dgs.v4p import backend as BE                      # noqa: E402
from robust3dgs.v4p import drift_t as DT                      # noqa: E402
from robust3dgs.v4p import fastpg as F                        # noqa: E402
from robust3dgs.v4p import splitprior as SP                   # noqa: E402


def c1g(X, E, L):
    return DT.c1g(X, E + L)[0] if len(L) >= BE.MIN_LOOPS else X.copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", required=True)
    a = ap.parse_args()
    rows = []
    for k in CS.KS:
        for s in ("fr1", "fr3"):
            E, L = CS.edges_loops(s, k)
            Xm, names = CS.load_X(s, CS.CELLS[s]["mixed"].format(k=k))
            G = CS.reference(s, names)
            J = F.inv(G) @ Xm
            cases = []
            for role in ("rot", "trans", "mixed"):
                cases.append(("jitter", role, CS.load_X(s, CS.CELLS[s][role].format(k=k))[0]))
            for d in ("yaw", "dtrans"):
                Xd = CS.load_X(s, CS.CELLS[s][d].format(k=k))[0]
                cases.append(("drift", d, Xd))
                cases.append(("combo", "mixed+" + d, Xd @ J))
            for kind, cell, X in cases:
                jt = BE.jitter_test(X, E)
                Yj = SP.b1s(X, E, jt)[0] if jt["jitter"] else X.copy()
                Yd = c1g(X, E, L)
                Yb = c1g(Yj, E, L) if jt["jitter"] else Yd
                r = dict(kind=kind, scene=s, k=k, cell=cell, jitter_found=bool(jt["jitter"]),
                         X=F.metrics(X, G), jitter_only=F.metrics(Yj, G), drift_only=F.metrics(Yd, G), both=F.metrics(Yb, G))
                rows.append(r)
                print("%s k%d %-13s %-6s jitter %-5s  X %5.2f/%4.2f  jitter-only %5.2f/%4.2f  drift-only %5.2f/%4.2f  both %5.2f/%4.2f" % (
                    s, k, cell, kind, r["jitter_found"], *r["X"], *r["jitter_only"], *r["drift_only"], *r["both"]), flush=True)
    json.dump({"note": "post-hoc trajectory diagnostic, decides nothing", "rows": rows}, open(a.out, "w"), indent=1)
    M = ["# What each correction does on each kind of input (k4 / k5, trajectory only, post-hoc analysis)", "",
         "Centre RMSE (cm) / rotation RMS (deg), unaligned. jitter only = B3s (input if no jitter is found); drift only = "
         "C1g on the input; both = B3s then C1g.", "",
         "| scene | k | input | kind | jitter found | X | jitter only | drift only | both |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        M.append("| %s | %d | %s | %s | %s | %.2f / %.2f | %.2f / %.2f | %.2f / %.2f | %.2f / %.2f |" % (
            r["scene"], r["k"], r["cell"], r["kind"], r["jitter_found"], *r["X"], *r["jitter_only"], *r["drift_only"], *r["both"]))
    open(a.md, "w").write("\n".join(M) + "\n")


if __name__ == "__main__":
    main()
