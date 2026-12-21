#!/usr/bin/env python3
"""CPU screen of FROZEN_RULES_v4_pose.md section 22 (post-hoc; written before running).

Q2 = B3s on a jittered input (section 21.2), then the drift check C1g (section 18.5) on its output, applied only if a 5-fold
cross-validation over the loops confirms the drift (one-standard-error rule).  Without jitter Q2 = C1g, as the final method.
Baseline F = the final method (B3s on jitter, C1g without jitter).  Q1' = B3s then C1g without the check (recorded only).

Inputs as section 19 (scripts/combo_screen.py): X = X_drift . (G^-1 X_Mixed), drift in {Yaw L4, drift_trans}, fr1 / fr3 x
k4 / k5; the no-harm cells are the three pure jitter conditions of k4 / k5, where F is the saved B3s solve.  Edges and loops:
each scene's Clean k4 / k5 E1 solve.  G (reference) is read only to build the combined inputs and for the metrics; the method
side (B3s, C1g, the cross-validation) reads only X and the method's own edges and loops.

    python cv_drift_screen.py --out <json> [--md <md>]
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
                 "dtrans": "fr1_drift_trans_1p98cm_k{k}"},
         "fr3": {"rot": "fr3_pose_rot_4p44deg_k{k}", "trans": "fr3_pose_trans_12p6cm_k{k}",
                 "mixed": "fr3_pose_rot_2deg__pose_trans_3cm_k{k}", "yaw": "fr3_drift_yaw_0p0981degpm",
                 "dtrans": "fr3_drift_trans_3p25cm_k{k}"}}
KS = (4, 5)
GAIN, LOSS = 0.3, 0.1
NFOLD = 5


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
    return E, ED.as_list(L)


# ---------------------------------------------------------------- method side (no reference pose below this line)
def huber_cost(X, terms):
    """Sum of the Huber cost (threshold 1) of the normalised 6-D residuals, as in the drift fit (drift_t.fit_wv / irls)."""
    ii = np.array([t[0] for t in terms])
    jj = np.array([t[1] for t in terms])
    Zinv = F.inv(np.array([t[2] for t in terms]))
    r = np.linalg.norm(F.se3_log(Zinv @ F.inv(X[jj]) @ X[ii]) / F.EDGE_SIGMA, axis=1)
    return float(np.where(r <= 1.0, 0.5 * r * r, r - 0.5).sum())


def refit(Y1, terms, branch):
    """The candidate branch's drift model fitted to `terms`, applied to Y1."""
    if branch.startswith("joint"):
        s = BE.path_s(Y1)
        w, v = DT.fit_wv(Y1, terms, s)
        return DT.apply_wv(Y1, w, v, s)
    return BE.fit_rot_drift(Y1, terms)[1]


def cv_check(Y1, E, L, branch):
    order = sorted(range(len(L)), key=lambda q: (L[q][0], L[q][1]))
    folds = np.array_split(np.array(order), NFOLD)
    d = []
    for f in folds:
        held = set(int(q) for q in f)
        keep = [L[q] for q in order if q not in held]
        hold = [L[q] for q in order if q in held]
        Yf = refit(Y1, E + keep, branch)
        d.append(huber_cost(Y1, hold) - huber_cost(Yf, hold))
    d = np.array(d, dtype=np.float64)
    mean = float(d.mean())
    se = float(d.std(ddof=1) / math.sqrt(len(d)))
    return bool(mean > se), {"d": [float(x) for x in d], "mean": mean, "se": se, "fold_sizes": [int(len(f)) for f in folds]}


def after_jitter(Y1, E, L):
    """(Q2 output, record, Q1' output) for a jitter corrected trajectory Y1."""
    if len(L) < BE.MIN_LOOPS:
        return Y1.copy(), {"branch": "fewer than 10 loops", "accepted": False, "cv": None}, Y1.copy()
    Yc, rec = DT.c1g(Y1, E + L)
    if rec["branch"] == "input":
        return Y1.copy(), dict(rec, accepted=False, cv=None), Yc
    ok, cv = cv_check(Y1, E, L, rec["branch"])
    return (Yc if ok else Y1.copy()), dict(rec, accepted=ok, cv=cv), Yc


def no_jitter(X, E, L):
    if len(L) < BE.MIN_LOOPS:
        return X.copy(), {"branch": "fewer than 10 loops"}
    return DT.c1g(X, E + L)


# ---------------------------------------------------------------- screen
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
            J = F.inv(G) @ Xm
            for role in ("rot", "trans", "mixed"):
                cell = CELLS[s][role].format(k=k)
                X, nm = load_X(s, cell)
                assert nm == names
                jt = BE.jitter_test(X, E)
                assert jt["jitter"], cell
                Y1 = np.asarray(np.load(str(OUT / s / "traj" / ("%s_b3s" % cell) / "Y.npz"))["Y"], dtype=np.float64)
                same = bool(np.array_equal(SP.b1s(X, E, jt)[0], Y1))
                Yq, rec, Yp = after_jitter(Y1, E, L)
                rows.append(dict(kind="no-harm", scene=s, k=k, cell=role, n_loops=len(L), b3s_reproduced=same,
                                 branch=rec.get("branch"), accepted=rec.get("accepted"), cv=rec.get("cv"),
                                 w_deg=rec.get("w_e1_norm_deg"), v_cm=rec.get("v_norm_cm"),
                                 F=F.metrics(Y1, G), q1p=F.metrics(Yp, G), q2=F.metrics(Yq, G),
                                 q2_identical=bool(np.array_equal(Yq, Y1))))
            for d in ("yaw", "dtrans"):
                Xd, nm = load_X(s, CELLS[s][d].format(k=k))
                assert nm == names
                X = Xd @ J
                jt = BE.jitter_test(X, E)
                if not jt["jitter"]:
                    Yf, rec = no_jitter(X, E, L)
                    Yq, Yp = Yf, Yf
                    rec = dict(rec, accepted=None, cv=None)
                    note = "no jitter found: F = Q2 = C1g(X)"
                else:
                    Yf = SP.b1s(X, E, jt)[0]
                    Yq, rec, Yp = after_jitter(Yf, E, L)
                    note = "jitter found"
                rows.append(dict(kind="combo", scene=s, k=k, cell="mixed+" + d, note=note, n_loops=len(L),
                                 ratio_trans=jt["ratio_trans"], ratio_rot=jt["ratio_rot"], branch=rec.get("branch"),
                                 accepted=rec.get("accepted"), cv=rec.get("cv"), w_deg=rec.get("w_e1_norm_deg"),
                                 v_cm=rec.get("v_norm_cm"), X=F.metrics(X, G), F=F.metrics(Yf, G),
                                 q1p=F.metrics(Yp, G), q2=F.metrics(Yq, G)))
            for r in rows[-5:]:
                cv = r.get("cv")
                print("%s k%d %-13s %-7s loops %3d  C1g %-22s cv %s -> %s  F %.2f/%.2f  Q1' %.2f/%.2f  Q2 %.2f/%.2f%s" % (
                    r["scene"], r["k"], r["cell"], r["kind"], r["n_loops"], r.get("branch"),
                    "-" if not cv else "mean %+.3f se %.3f" % (cv["mean"], cv["se"]),
                    {True: "accept", False: "reject", None: "-"}[r.get("accepted")],
                    r["F"][0], r["F"][1], r["q1p"][0], r["q1p"][1], r["q2"][0], r["q2"][1],
                    "" if r["kind"] == "no-harm" else "  (X %.2f/%.2f)" % tuple(r["X"])), flush=True)
    harm = ["%s k%d %s: %+.2f cm / %+.2f deg" % (r["scene"], r["k"], r["cell"], r["q2"][0] - r["F"][0], r["q2"][1] - r["F"][1])
            for r in rows if r["kind"] == "no-harm" and (r["q2"][0] - r["F"][0] > LOSS or r["q2"][1] - r["F"][1] > LOSS)]
    eff = {}
    for d in ("mixed+yaw", "mixed+dtrans"):
        ds = [r["F"][0] - r["q2"][0] for r in rows if r["kind"] == "combo" and r["cell"] == d]
        eff[d] = {"centre_gain_cm": ds, "all_ge_0p3": bool(len(ds) == 4 and all(x >= GAIN for x in ds))}
    ok = (not harm) and any(v["all_ge_0p3"] for v in eff.values())
    doc = {"rule": "FROZEN_RULES_v4_pose.md section 22", "nfold": NFOLD, "rows": rows, "harm": harm, "effective": eff,
           "pass": ok}
    json.dump(doc, open(a.out, "w"), indent=1)
    print("no-harm:", "PASS" if not harm else "FAIL %s" % harm)
    for d, v in eff.items():
        print("%s: centre gain F - Q2 = %s cm -> %s" % (d, ", ".join("%+.2f" % x for x in v["centre_gain_cm"]),
                                                        "all >= 0.3" if v["all_ge_0p3"] else "not all >= 0.3"))
    print("section 22:", "PASS -> Q2 enters plan A" if ok else "no -> stop; jitter with drift is a limitation")
    if a.md:
        M = ["# Section 22 screen: B3s, then the drift check confirmed by loop cross-validation (k4 / k5, post-hoc)", "",
             "Centre RMSE (cm) / rotation RMS (deg), unaligned, against the reference. F = final method (B3s on jitter, "
             "C1g without jitter); Q1' = B3s then C1g without the check; Q2 = with the check.", "",
             "| scene | k | cell | kind | loops | C1g branch | cv mean / se | check | X | F | Q1' | Q2 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            cv = r.get("cv")
            M.append("| %s | %d | %s | %s | %d | %s | %s | %s | %s | %.2f / %.2f | %.2f / %.2f | %.2f / %.2f |" % (
                r["scene"], r["k"], r["cell"], r["kind"], r["n_loops"], r.get("branch"),
                "-" if not cv else "%+.3f / %.3f" % (cv["mean"], cv["se"]),
                {True: "accept", False: "reject", None: "-"}[r.get("accepted")],
                "-" if "X" not in r else "%.2f / %.2f" % tuple(r["X"]),
                r["F"][0], r["F"][1], r["q1p"][0], r["q1p"][1], r["q2"][0], r["q2"][1]))
        M += ["", "No-harm: %s" % ("PASS" if not harm else "FAIL " + "; ".join(harm))]
        for d, v in eff.items():
            M.append("%s: F - Q2 centre = %s cm" % (d, ", ".join("%+.2f" % x for x in v["centre_gain_cm"])))
        M += ["", "**Section 22: %s**" % ("PASS, Q2 enters plan A" if ok else "not passed, stop (limitation)")]
        open(a.md, "w").write("\n".join(M) + "\n")


if __name__ == "__main__":
    main()
