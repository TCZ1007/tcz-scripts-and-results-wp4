#!/usr/bin/env python3
"""CPU screen of FROZEN_RULES_v4_pose.md 18.2 / 18.3 (post-hoc; rules written before any drift_trans data existed).

k3 only (development seed).  Cells per scene: Clean, Exposure L5, Blur, Scale L4, Yaw L4 (no translation drift) and the
new drift_trans.  Edges and loops come from the k3 E1 solves (edges_v4p.npz); pose-only conditions without their own E1
solve (Scale L4, drift_trans) use the Clean k3 solve's edges and loops (same images, same RANSAC streams).  Jitter inputs
never reach the drift branch of any candidate (the jitter test comes first), so they are not screened.
Method side reads only the package input X, the edges / loops and the jitter test; the reference poses are read
afterwards for the metrics.

Candidates (non-jitter branch; with fewer than 10 loops every candidate returns X):
  C0  E1-dz: rotation-only drift w (kappa = 0); Y = D_w(X) if |w| >= 0.5 deg else X
  C1  E1t-dz: w plus a constant translation drift rate v (m over the whole path); gate |w| >= 0.5 deg or |v| >= v0
  C2  E1s-dz: w plus a piecewise-linear translation drift (8 segments over s, knot T_0 = 0, prior T_m - T_m-1 ~ N(0, 5 cm));
      gate |w| >= 0.5 deg or RMS_m |T_m| >= v0'
  C3  loop pose graph (gap edges + loops + prior 20 cm / 10 deg to X), gated by the loop drift test: median loop residual
      of X / of the edges-plus-loops solution (frame 0 fixed) > 4 in translation or rotation
v0, v0' = 1.5 x the largest |v| / RMS_m |T_m| over the 10 cells without translation drift (both scenes).

    python drift_trans_screen.py --out <dir> [--md <repo md>]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from robust3dgs.v4p import backend as BE
from robust3dgs.v4p import fastpg as F

PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
DZ_W_DEG = 0.5
GATE_MULT = 1.5
V_PRIOR = 0.10          # m, C1 translation-rate prior
SEG = 8                 # C2 segments
SEG_PRIOR = 0.05        # m, C2 knot-difference prior
LOOP_THR = 4.0
CELLS = {
    "fr1": {"clean": ("fr1_clean", "fr1_clean_k3_e1"), "exposure": ("fr1_exposure_1p27ev_k3", "fr1_exposure_1p27ev_k3_e1"),
            "blur": ("fr1_blur_0p032s", "fr1_blur_0p032s_k3_e1"), "scale": ("fr1_drift_scale_1p62pct", "fr1_clean_k3_e1"),
            "yaw": ("fr1_drift_yaw_0p165degpm", "fr1_drift_yaw_0p165degpm_k3_e1"),
            "drift_trans": ("fr1_drift_trans_1p98cm_k3", "fr1_clean_k3_e1")},
    "fr3": {"clean": ("fr3_clean", "fr3_clean_k3_e1"), "exposure": ("fr3_exposure_1p19ev_k3", "fr3_exposure_1p19ev_k3_e1"),
            "blur": ("fr3_blur_0p0321s", "fr3_blur_0p0321s_k3_e1"), "scale": ("fr3_drift_scale_1p15pct", "fr3_clean_k3_e1"),
            "yaw": ("fr3_drift_yaw_0p0981degpm", "fr3_drift_yaw_0p0981degpm_k3_e1"),
            "drift_trans": ("fr3_drift_trans_3p25cm_k3", "fr3_clean_k3_e1")}}
NO_TRANS_DRIFT = ("clean", "exposure", "blur", "scale", "yaw")


# ------------------------------------------------------------------------------------------------ drift models
def apply_wv(X, w, v, s):
    """E1's rotation drift plus a constant translation drift rate: C'_{i+1} = C'_i + Exp(s_i w) dC_i + v (s_{i+1} - s_i)."""
    out = BE.apply_drift(X, np.concatenate([[0.0], w]), s)
    out[:, :3, 3] += np.outer(s - s[0], v)
    return out


def knot_offsets(T, s):
    """piecewise-linear translation drift at path positions s from knots T (SEG+1, 3), T_0 = 0."""
    g = np.linspace(0.0, 1.0, SEG + 1)
    return np.stack([np.interp(s, g, T[:, c]) for c in range(3)], 1)


def apply_wT(X, w, T, s):
    out = BE.apply_drift(X, np.concatenate([[0.0], w]), s)
    out[:, :3, 3] += knot_offsets(T, s)
    return out


def irls(res_terms, prior, theta0, iters=BE.IRLS_ITERS):
    """minimise sum rho_H(|e_t|) + |prior(theta)|^2 / 2 by IRLS around least_squares (as backend._irls_fit)."""
    th = np.asarray(theta0, dtype=np.float64)
    for _ in range(iters):
        r = np.linalg.norm(res_terms(th), axis=1)
        w = np.where(r > 1.0, 1.0 / np.maximum(r, 1e-12), 1.0)
        sw = np.sqrt(w)[:, None]
        sol = least_squares(lambda t: np.concatenate([(res_terms(t) * sw).ravel(), prior(t)]), th, method="lm")
        done = np.abs(sol.x - th).max() < 1e-9
        th = sol.x
        if done:
            break
    return th


def edge_res_fn(X, terms, make):
    ii = np.array([t[0] for t in terms])
    jj = np.array([t[1] for t in terms])
    Zinv = F.inv(np.array([t[2] for t in terms]))

    def res(th):
        Xp = make(th)
        return F.se3_log(Zinv @ F.inv(Xp[jj]) @ Xp[ii]) / F.EDGE_SIGMA
    return res


def fit_C1(X, terms, s):
    shrink = np.array([math.radians(10.0)] * 3 + [V_PRIOR] * 3)
    res = edge_res_fn(X, terms, lambda th: apply_wv(X, th[:3], th[3:], s))
    th = irls(res, lambda t: t / shrink, np.zeros(6))
    return th[:3], th[3:]


def fit_C2(X, terms, s):
    shr_w = math.radians(10.0)

    def unpack(th):
        return th[:3], np.vstack([np.zeros((1, 3)), th[3:].reshape(SEG, 3)])

    def prior(th):
        w, T = unpack(th)
        return np.concatenate([w / shr_w, (np.diff(T, axis=0) / SEG_PRIOR).ravel()])
    res = edge_res_fn(X, terms, lambda th: apply_wT(X, *unpack(th), s))
    th = irls(res, prior, np.zeros(3 + 3 * SEG))
    return unpack(th)


def loop_medians(P, loops):
    ii = np.array([t[0] for t in loops])
    jj = np.array([t[1] for t in loops])
    D = F.inv(np.array([t[2] for t in loops])) @ F.inv(P[jj]) @ P[ii]
    return float(np.median(np.linalg.norm(D[:, :3, 3], axis=1))), float(np.median(F.rot_angle_deg(D[:, :3, :3])))


# ------------------------------------------------------------------------------------------------ method side
def method_side(s_name, pkg, solve):
    X = np.asarray(np.load(str(PKG / s_name / pkg / "train" / "X.npz"))["X"], dtype=np.float64)
    names = [str(x) for x in np.load(str(PKG / s_name / pkg / "train" / "X.npz"))["names"]]
    z = np.load(str(OUT / s_name / "traj" / solve / "edges_v4p.npz"), allow_pickle=False)
    E = [(int(i), int(j), np.asarray(Z, dtype=np.float64)) for (i, j), Z in zip(z["gap_pairs"], z["gap_Z"])]
    L = [(int(i), int(j), np.asarray(Z, dtype=np.float64)) for (i, j), Z in zip(z["loop_pairs"], z["loop_Z"])]
    rec = json.load(open(OUT / s_name / "traj" / solve / "solve_record.json"))
    jt = BE.jitter_test(X, E)
    r = {"package": pkg, "edges_from": solve, "n_edges": len(E), "n_loops": len(L), "jitter": jt["jitter"],
         "ratio_trans": jt["ratio_trans"], "ratio_rot": jt["ratio_rot"]}
    s = BE.path_s(X)
    Ys = {"X": X}
    if len(L) < BE.MIN_LOOPS or jt["jitter"]:
        r["note"] = "jitter or < 10 loops: every candidate returns X (or the jitter branch)"
        for c in ("C0", "C1", "C2", "C3"):
            Ys[c] = X.copy()
        return r, Ys, names
    terms = E + L
    t0 = time.time()
    w0, _ = BE.fit_rot_drift(X, terms)
    r["C0_w_deg"] = float(np.degrees(np.linalg.norm(w0)))
    if solve.endswith("_e1") and solve.startswith(pkg if pkg.endswith("_k3") else pkg + "_k3"):
        r["C0_matches_saved_e1_omega"] = bool(np.allclose(np.degrees(w0), rec.get("omega_deg") or [np.nan] * 3, atol=1e-9))
    Ys["C0_raw"] = BE.apply_drift(X, np.concatenate([[0.0], w0]), s)
    w1, v1 = fit_C1(X, terms, s)
    r["C1_w_deg"], r["C1_v_cm"] = float(np.degrees(np.linalg.norm(w1))), float(100 * np.linalg.norm(v1))
    Ys["C1_raw"] = apply_wv(X, w1, v1, s)
    w2, T2 = fit_C2(X, terms, s)
    r["C2_w_deg"] = float(np.degrees(np.linalg.norm(w2)))
    r["C2_knot_rms_cm"] = float(100 * math.sqrt(float((T2[1:] ** 2).sum(1).mean())))
    Ys["C2_raw"] = apply_wT(X, w2, T2, s)
    Ye2, _ = F.solve(X, terms, priors=(), fixed=(0,), max_iters=100)
    mx, me = loop_medians(X, L), loop_medians(Ye2, L)
    r["C3_loop_ratio_trans"], r["C3_loop_ratio_rot"] = mx[0] / me[0], mx[1] / me[1]
    Ys["C3_raw"], _ = F.solve(X, terms, priors=BE.priors_to(X))
    r["fit_wall_s"] = round(time.time() - t0, 1)
    return r, Ys, names


def gate(results, Ys_all):
    """apply the dead zones / drift test (v0 thresholds from the cells without translation drift)."""
    v_ref = [r["C1_v_cm"] for (s, c), r in results.items() if c in NO_TRANS_DRIFT and "C1_v_cm" in r]
    k_ref = [r["C2_knot_rms_cm"] for (s, c), r in results.items() if c in NO_TRANS_DRIFT and "C2_knot_rms_cm" in r]
    v0, k0 = GATE_MULT * max(v_ref), GATE_MULT * max(k_ref)
    for key, r in results.items():
        Ys = Ys_all[key]
        if "C0_raw" not in Ys:
            continue
        X = Ys["X"]
        on0 = r["C0_w_deg"] >= DZ_W_DEG
        on1 = r["C1_w_deg"] >= DZ_W_DEG or r["C1_v_cm"] >= v0
        on2 = r["C2_w_deg"] >= DZ_W_DEG or r["C2_knot_rms_cm"] >= k0
        on3 = r["C3_loop_ratio_trans"] > LOOP_THR or r["C3_loop_ratio_rot"] > LOOP_THR
        for c, on in (("C0", on0), ("C1", on1), ("C2", on2), ("C3", on3)):
            Ys[c] = Ys[c + "_raw"] if on else X.copy()
            r[c + "_applied"] = bool(on)
    return v0, k0


def reference(s_name, names):
    h = np.load(str(PKG / s_name / ("%s_clean" % s_name) / "score" / "heldout.npz"), allow_pickle=False)
    hn = [str(x) for x in h["names_train"]]
    return np.asarray(h["G_train"], dtype=np.float64)[[hn.index(n) for n in names]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default=None)
    a = ap.parse_args()
    od = Path(a.out)
    od.mkdir(parents=True, exist_ok=True)
    t_all = time.time()
    results, Ys_all, names_all = {}, {}, {}
    for s_name, cells in CELLS.items():
        for c, (pkg, solve) in cells.items():
            r, Ys, names = method_side(s_name, pkg, solve)
            results[(s_name, c)], Ys_all[(s_name, c)], names_all[(s_name, c)] = r, Ys, names
            print("method side %s %-12s %s" % (s_name, c, json.dumps({k: (round(v, 3) if isinstance(v, float) else v)
                                                                        for k, v in r.items() if k not in ("package", "edges_from")})), flush=True)
    v0, k0 = gate(results, Ys_all)
    # ---- scoring side
    for key, r in results.items():
        G = reference(key[0], names_all[key])
        for c in ("X", "C0", "C1", "C2", "C3"):
            r[c + "_centre_cm"], r[c + "_rot_deg"] = F.metrics(Ys_all[key][c], G)
        np.savez(str(od / ("%s_%s.npz" % key)), **{k: v for k, v in Ys_all[key].items()})
    # ---- selection (18.3)
    cand = ("C1", "C2", "C3")
    harm = {c: ["%s %s: %+.2f cm / %+.2f deg" % (s, cc, r[c + "_centre_cm"] - r["C0_centre_cm"], r[c + "_rot_deg"] - r["C0_rot_deg"])
                for (s, cc), r in results.items() if cc in NO_TRANS_DRIFT and
                (r[c + "_centre_cm"] - r["C0_centre_cm"] > 0.1 or r[c + "_rot_deg"] - r["C0_rot_deg"] > 0.1)] for c in cand}
    dt = {c: float(np.mean([results[(s, "drift_trans")][c + "_centre_cm"] for s in CELLS])) for c in ("X",) + ("C0",) + cand}
    ok = [c for c in cand if not harm[c]]
    best = None
    if ok:
        m = min(dt[c] for c in ok)
        best = [c for c in ok if dt[c] <= m + 0.1][0]          # simplest within 0.1 cm (order C1 < C2 < C3)
    go = best is not None and dt["C0"] - dt[best] >= 0.3
    summary = {"rule": "FROZEN_RULES_v4_pose.md 18.2 / 18.3 (post-hoc)", "v0_cm": v0, "v0_knots_cm": k0,
               "drift_trans_mean_centre_cm": dt, "harm": harm, "selected": best, "to_gpu": bool(go),
               "wall_s": round(time.time() - t_all, 1),
               "cells": {"%s|%s" % k: r for k, r in results.items()}}
    json.dump(summary, open(od / "drift_trans_screen.json", "w"), indent=1)
    L = ["# drift_trans CPU screen (section 18, k3, post-hoc)", "",
         "Centre RMSE (cm) / rotation RMS (deg) against the reference, unaligned. Gates: |w| >= %.1f deg; v0 = %.2f cm (C1), "
         "v0' = %.2f cm (C2); loop test > %.0f (C3)." % (DZ_W_DEG, v0, k0, LOOP_THR), "",
         "| scene | cell | X | C0 (E1-dz) | C1 (E1t-dz) | C2 (E1s-dz) | C3 (loop PG) | C0 |w| | C1 |w| / |v| | C2 |w| / knots | C3 loop ratios | applied C0-C3 |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for (s, c), r in results.items():
        f = lambda k: "%.2f / %.2f" % (r[k + "_centre_cm"], r[k + "_rot_deg"])
        if "C0_w_deg" in r:
            L.append("| %s | %s | %s | %s | %s | %s | %s | %.2f | %.2f / %.2f | %.2f / %.2f | %.2f / %.2f | %s |" % (
                s, c, f("X"), f("C0"), f("C1"), f("C2"), f("C3"), r["C0_w_deg"], r["C1_w_deg"], r["C1_v_cm"], r["C2_w_deg"],
                r["C2_knot_rms_cm"], r["C3_loop_ratio_trans"], r["C3_loop_ratio_rot"],
                "".join("1" if r.get(k + "_applied") else "0" for k in ("C0", "C1", "C2", "C3"))))
        else:
            L.append("| %s | %s | %s | %s | %s | %s | %s | - | - | - | - | %s |" % (s, c, f("X"), f("C0"), f("C1"), f("C2"), f("C3"), r.get("note")))
    L += ["", "drift_trans, mean centre RMSE over the two scenes: " + ", ".join("%s %.2f cm" % kv for kv in dt.items()),
          "", "Harm (> 0.1 cm / 0.1 deg worse than C0 on a cell without translation drift): " + json.dumps(harm),
          "", "**Selected: %s; to GPU (>= 0.3 cm better than C0): %s**" % (best, go)]
    md = "\n".join(L) + "\n"
    open(od / "drift_trans_screen.md", "w").write(md)
    if a.md:
        Path(a.md).parent.mkdir(parents=True, exist_ok=True)
        open(a.md, "w").write(md)
        json.dump(summary, open(Path(a.md).with_suffix(".json"), "w"), indent=1)
    print(md)


if __name__ == "__main__":
    main()
