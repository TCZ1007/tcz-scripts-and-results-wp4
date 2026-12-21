#!/usr/bin/env python3
"""CPU screen of FROZEN_RULES_v4_pose.md section 19 (post-hoc; written before running): Q1 = jitter branch (B3h) first,
then the drift check C1g (section 18.5) on its output, against e1t (jitter branch only, no drift check after it).

Combined inputs (trajectory only, as scripts/s04_backends.py): X = X_drift . (G^-1 X_Mixed), drift in {Yaw L4, Scale L4,
drift_trans}, fr1 / fr3 x k4 / k5.  No-harm cells: the three pure jitter conditions of k4 / k5, where e1t's output is the
saved B3h solve (b3 on rotation-only jitter, else b3s).  Edges and loops: each scene's Clean k4 / k5 E1 solve (same images,
same RANSAC streams).  G (reference) is read only to build the combined inputs and for the metrics.

    python combo_screen.py --out <json> [--md <md>]
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import numpy as np

from robust3dgs.v4p import backend as BE
from robust3dgs.v4p import drift_t as DT
from robust3dgs.v4p import edges as ED
from robust3dgs.v4p import fastpg as F
from robust3dgs.v4p import splitprior as SP

PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
CELLS = {"fr1": {"rot": "fr1_pose_rot_7p34deg_k{k}", "trans": "fr1_pose_trans_7p46cm_k{k}",
                 "mixed": "fr1_pose_rot_2deg__pose_trans_3cm_k{k}", "yaw": "fr1_drift_yaw_0p165degpm",
                 "scale": "fr1_drift_scale_1p62pct", "dtrans": "fr1_drift_trans_1p98cm_k{k}"},
         "fr3": {"rot": "fr3_pose_rot_4p44deg_k{k}", "trans": "fr3_pose_trans_12p6cm_k{k}",
                 "mixed": "fr3_pose_rot_2deg__pose_trans_3cm_k{k}", "yaw": "fr3_drift_yaw_0p0981degpm",
                 "scale": "fr3_drift_scale_1p15pct", "dtrans": "fr3_drift_trans_3p25cm_k{k}"}}
KS = (4, 5)
GAIN, LOSS = 0.3, 0.1


def load_X(s, cell):
    z = np.load(str(PKG / s / cell / "train" / "X.npz"), allow_pickle=False)
    return np.asarray(z["X"], dtype=np.float64), [str(n) for n in z["names"]]


def reference(s, names):
    h = np.load(str(PKG / s / ("%s_clean" % s) / "score" / "heldout.npz"), allow_pickle=False)
    hn = [str(n) for n in h["names_train"]]
    return np.asarray(h["G_train"], dtype=np.float64)[[hn.index(n) for n in names]]


def edges_loops(s, k):
    z = np.load(str(OUT / s / "traj" / ("%s_clean_k%d_e1" % (s, k)) / "edges_v4p.npz"), allow_pickle=False)
    E = [(int(i), int(j), np.asarray(Z, dtype=np.float64)) for (i, j), Z in zip(z["gap_pairs"], z["gap_Z"])]
    L = {(int(i), int(j)): np.asarray(Z, dtype=np.float64) for (i, j), Z in zip(z["loop_pairs"], z["loop_Z"])}
    return E, ED.as_list(L)                                   # loops in the solver's order (edge_order)


def jitter_branch(X, E):
    """e1t's output on a jittered input: B3h (section 17); None if no jitter is found."""
    jt = BE.jitter_test(X, E)
    if not jt["jitter"]:
        return None, jt
    rot_only = jt["ratio_rot"] > BE.JIT_THR and not jt["ratio_trans"] > BE.JIT_THR
    Y = BE.b1(X, E)[0] if rot_only else SP.b1s(X, E, jt)[0]
    return Y, jt


def q1_after(Y1, E, L):
    if len(L) < BE.MIN_LOOPS:
        return Y1.copy(), {"branch": "fewer than 10 loops"}
    return DT.c1g(Y1, E + L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default=None)
    a = ap.parse_args()
    rows = []
    for k in KS:
        for s in ("fr1", "fr3"):
            E, L = edges_loops(s, k)
            Xm, names = load_X(s, CELLS[s]["mixed"].format(k=k))
            G = reference(s, names)
            J = F.inv(G) @ Xm                                 # per-frame Mixed perturbation (camera frame)
            # ---- no-harm: pure jitter cells, e1t = saved B3h output
            for role in ("rot", "trans", "mixed"):
                cell = CELLS[s][role].format(k=k)
                X, nm = load_X(s, cell)
                assert nm == names
                jt = BE.jitter_test(X, E)
                rot_only = jt["ratio_rot"] > BE.JIT_THR and not jt["ratio_trans"] > BE.JIT_THR
                Y1 = np.asarray(np.load(str(OUT / s / "traj" / ("%s_%s" % (cell, "b3" if rot_only else "b3s")) / "Y.npz"))["Y"],
                                dtype=np.float64)
                Yq, rec = q1_after(Y1, E, L)
                rows.append(dict(kind="no-harm", scene=s, k=k, cell=role, branch=rec.get("branch"),
                                 w_deg=rec.get("w_e1_norm_deg"), v_cm=rec.get("v_norm_cm"),
                                 e1t=F.metrics(Y1, G), q1=F.metrics(Yq, G), identical=bool(np.array_equal(Yq, Y1))))
            # ---- combined inputs
            for d in ("yaw", "dtrans", "scale"):
                Xd, nm = load_X(s, CELLS[s][d].format(k=k))
                assert nm == names
                X = Xd @ J
                Y1, jt = jitter_branch(X, E)
                if Y1 is None:
                    Ye, rec_e = q1_after(X, E, L)
                    Yq, rec = Ye, rec_e
                    note = "no jitter found: e1t = Q1 = C1g(X)"
                else:
                    Ye, note = Y1, "jitter found"
                    Yq, rec = q1_after(Y1, E, L)
                rows.append(dict(kind="combo", scene=s, k=k, cell="mixed+" + d, note=note, ratio_trans=jt["ratio_trans"],
                                 ratio_rot=jt["ratio_rot"], branch=rec.get("branch"), w_deg=rec.get("w_e1_norm_deg"),
                                 v_cm=rec.get("v_norm_cm"), X=F.metrics(X, G), e1t=F.metrics(Ye, G), q1=F.metrics(Yq, G)))
            for r in rows[-6:]:
                print("%s k%d %-14s %-8s branch %-24s |w| %s |v| %s  e1t %.2f cm / %.2f deg  Q1 %.2f / %.2f%s" % (
                    r["scene"], r["k"], r["cell"], r["kind"], r.get("branch"),
                    "-" if r.get("w_deg") is None else "%.2f" % r["w_deg"], "-" if r.get("v_cm") is None else "%.2f" % r["v_cm"],
                    r["e1t"][0], r["e1t"][1], r["q1"][0], r["q1"][1],
                    "" if r["kind"] == "no-harm" else "  (X %.2f / %.2f)" % tuple(r["X"])), flush=True)
    harm = ["%s k%d %s: %+.2f cm / %+.2f deg" % (r["scene"], r["k"], r["cell"], r["q1"][0] - r["e1t"][0], r["q1"][1] - r["e1t"][1])
            for r in rows if r["kind"] == "no-harm" and (r["q1"][0] - r["e1t"][0] > LOSS or r["q1"][1] - r["e1t"][1] > LOSS)]
    eff = {}
    for d in ("mixed+yaw", "mixed+dtrans"):
        ds = [r["e1t"][0] - r["q1"][0] for r in rows if r["kind"] == "combo" and r["cell"] == d]
        eff[d] = {"centre_gain_cm": ds, "all_ge_0p3": bool(len(ds) == 4 and all(x >= GAIN for x in ds))}
    ok = (not harm) and any(v["all_ge_0p3"] for v in eff.values())
    doc = {"rule": "FROZEN_RULES_v4_pose.md section 19", "rows": rows, "harm": harm, "effective": eff, "pass": ok}
    json.dump(doc, open(a.out, "w"), indent=1)
    print("no-harm:", "PASS" if not harm else "FAIL %s" % harm)
    for d, v in eff.items():
        print("%s: centre gain e1t - Q1 = %s cm -> %s" % (d, ", ".join("%+.2f" % x for x in v["centre_gain_cm"]),
                                                        "all >= 0.3" if v["all_ge_0p3"] else "not all >= 0.3"))
    print("section 19:", "PASS -> Q1 replaces e1t" if ok else "no -> keep e1t")
    if a.md:
        L = ["# Section 19 screen: jitter branch, then the drift check (k4 / k5, trajectory only, post-hoc)", "",
             "Centre RMSE (cm) / rotation RMS (deg), unaligned, against the reference.", "",
             "| scene | k | cell | kind | branch after the jitter branch | X | e1t | Q1 |", "|---|---|---|---|---|---|---|---|"]
        for r in rows:
            L.append("| %s | %d | %s | %s | %s | %s | %.2f / %.2f | %.2f / %.2f |" % (
                r["scene"], r["k"], r["cell"], r["kind"], r.get("branch"),
                "-" if "X" not in r else "%.2f / %.2f" % tuple(r["X"]), r["e1t"][0], r["e1t"][1], r["q1"][0], r["q1"][1]))
        L += ["", "No-harm: %s" % ("PASS" if not harm else "FAIL " + "; ".join(harm))]
        for d, v in eff.items():
            L.append("%s: e1t - Q1 centre = %s cm" % (d, ", ".join("%+.2f" % x for x in v["centre_gain_cm"])))
        L.append("")
        L.append("**Section 19: %s**" % ("PASS, Q1 replaces e1t" if ok else "not passed, e1t kept"))
        open(a.md, "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
