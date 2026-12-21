#!/usr/bin/env python3
"""FROZEN_RULES_v4_pose.md 18.5 step 1: trajectory-level no-harm check of C1g against C0 (E1-dz) on the k4 / k5 cells
without translation drift (Clean, Exposure L5, Blur, Scale L4, Yaw L4; both scenes), with each cell's own k4 / k5 E1
solve's edges and loops.  Method side reads only X, edges, loops; the reference is read afterwards for the metrics.
Stops nothing by itself: prints PASS / FAIL per the rule (|delta| <= 0.1 cm and 0.1 deg against C0 in every cell).

    python drift_trans_noharm_k45.py --out <json>
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drift_trans_screen as S  # noqa: E402
from robust3dgs.v4p import backend as BE  # noqa: E402
from robust3dgs.v4p import fastpg as F  # noqa: E402

V0_CM = 1.40                                     # 18.5: fixed on k3
LEVEL = {"fr1": {"ex": "1p27ev", "sc": "1p62pct", "yaw": "0p165degpm", "blur": "0p032s"},
         "fr3": {"ex": "1p19ev", "sc": "1p15pct", "yaw": "0p0981degpm", "blur": "0p0321s"}}


def cells(s, k):
    L = LEVEL[s]
    return {"clean": ("%s_clean" % s, "%s_clean_k%d_e1" % (s, k)),
            "exposure": ("%s_exposure_%s_k%d" % (s, L["ex"], k), "%s_exposure_%s_k%d_e1" % (s, L["ex"], k)),
            "blur": ("%s_blur_%s" % (s, L["blur"]), "%s_blur_%s_k%d_e1" % (s, L["blur"], k)),
            "scale": ("%s_drift_scale_%s" % (s, L["sc"]), "%s_drift_scale_%s_k%d_e1" % (s, L["sc"], k)),
            "yaw": ("%s_drift_yaw_%s" % (s, L["yaw"]), "%s_drift_yaw_%s_k%d_e1" % (s, L["yaw"], k))}


def c1g(X, E, L):
    """-> (Y_C0, Y_C1g, record); jitter / < 10 loops -> both X (C1g's jitter branch is B3h's, not screened here)."""
    jt = BE.jitter_test(X, E)
    rec = {"jitter": jt["jitter"], "n_loops": len(L)}
    if jt["jitter"] or len(L) < BE.MIN_LOOPS:
        return X.copy(), X.copy(), rec
    s = BE.path_s(X)
    terms = E + L
    w0, Y0raw = BE.fit_rot_drift(X, terms)
    w1, v1 = S.fit_C1(X, terms, s)
    rec.update(w0_deg=float(np.degrees(np.linalg.norm(w0))), w1_deg=float(np.degrees(np.linalg.norm(w1))),
               v1_cm=float(100 * np.linalg.norm(v1)))
    Y0 = Y0raw if rec["w0_deg"] >= S.DZ_W_DEG else X.copy()
    if rec["v1_cm"] >= V0_CM:
        Yg, rec["branch"] = S.apply_wv(X, w1, v1, s), "joint (w, v)"
    elif rec["w0_deg"] >= S.DZ_W_DEG:
        Yg, rec["branch"] = Y0raw, "rotation only (= C0)"
    else:
        Yg, rec["branch"] = X.copy(), "input"
    return Y0, Yg, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows, fails = [], []
    for k in (4, 5):
        for s in ("fr1", "fr3"):
            for c, (pkg, solve) in cells(s, k).items():
                nx = np.load(str(S.PKG / s / pkg / "train" / "X.npz"))
                X, names = np.asarray(nx["X"], dtype=np.float64), [str(x) for x in nx["names"]]
                z = np.load(str(S.OUT / s / "traj" / solve / "edges_v4p.npz"), allow_pickle=False)
                E = [(int(i), int(j), np.asarray(Z, dtype=np.float64)) for (i, j), Z in zip(z["gap_pairs"], z["gap_Z"])]
                L = [(int(i), int(j), np.asarray(Z, dtype=np.float64)) for (i, j), Z in zip(z["loop_pairs"], z["loop_Z"])]
                Y0, Yg, rec = c1g(X, E, L)
                saved = json.load(open(S.OUT / s / "traj" / solve / "solve_record.json")).get("omega_deg")
                if saved is not None and "w0_deg" in rec:
                    rec["w0_matches_saved_e1"] = bool(abs(rec["w0_deg"] - float(np.linalg.norm(saved))) < 1e-9)
                G = S.reference(s, names)                                  # scoring side from here
                m0, mg = F.metrics(Y0, G), F.metrics(Yg, G)
                dc, dr = mg[0] - m0[0], mg[1] - m0[1]
                ok = dc <= 0.1 and dr <= 0.1
                rows.append(dict(rec, scene=s, k=k, cell=c, C0=m0, C1g=mg, d_cm=dc, d_deg=dr, ok=ok,
                                 identical=bool(np.array_equal(Y0, Yg))))
                if not ok:
                    fails.append("%s k%d %s: %+.2f cm / %+.2f deg" % (s, k, c, dc, dr))
                print("%s k%d %-9s branch %-22s |w0| %5.2f |v1| %5.2f cm  C0 %.2f cm / %.2f deg  C1g %.2f / %.2f  identical %s" % (
                    s, k, c, rec.get("branch", "-"), rec.get("w0_deg", float("nan")), rec.get("v1_cm", float("nan")),
                    m0[0], m0[1], mg[0], mg[1], rows[-1]["identical"]), flush=True)
    doc = {"rule": "FROZEN_RULES_v4_pose.md 18.5 step 1", "v0_cm": V0_CM, "rows": rows, "fails": fails, "pass": not fails}
    json.dump(doc, open(a.out, "w"), indent=1)
    print("18.5 step 1:", "PASS" if not fails else "FAIL %s" % fails)


if __name__ == "__main__":
    main()
