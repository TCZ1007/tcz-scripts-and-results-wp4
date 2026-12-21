#!/usr/bin/env python3
"""CPU screen of FROZEN_RULES_v4_pose.md sections 14 / 14.1 (post-hoc variants, rules written before any variant ran):
component-aware per-camera priors in B3's correction branch B1, on the 12 k4/k5 jitter cells.

Runs outside the sandbox with bundle e's code (fastpg, backend) on each cell's input X and the gap edges B3 saved
(edges_v4p.npz).  Phase 1 (method side) reads only X, the saved edges and B3's jitter-test record (re-derived here and
checked equal); phase 2 (scoring side) reads the reference poses (score/heldout.npz of the scene's Clean cell) for the
metrics only.

Variants (section 14 / 14.1):
  V0   current B1: 6-D prior Log(X^-1 Y) / (20 cm, 10 deg), Huber on its 6-D norm (must reproduce B3's saved Y bitwise)
  V1   split L2 prior; a component with jitter ratio <= 4 gets 1 mm / 0.05 deg per axis, otherwise 20 cm / 10 deg
  V2   split L2 prior; per component sigma = (median gap-1 residual of X) / 2.175, clipped to [1 mm, 20 cm], [0.05, 10] deg
  V3   split L2 prior; clean components as V1; jittered components: sigma from {1, 1.5, 2, 3, 4, 6} x sigma_hat (capped
       at V0) chosen by SURE (joint 6 x 6 grid when both are jittered, objective = sum of SURE / (3 N sigma_hat^2))
  diagnostics (not judged): V0s = split L2 prior with V0's sigmas; V1h = V1's sigmas with the current 6-D Huber prior.
Split prior: centre term (C_Y - C_X) / sigma_c (world frame) and rotation term Log(R_X^T R_Y) / sigma_r, both L2; edges as
in B1 (5 cm / 3 deg, Huber delta 1 on the 6-D norm); LM schedule as fastpg.solve.

    python b3_prior_screen.py --out <dir> [--md <repo md path>]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import scipy.linalg

from robust3dgs.v4p import backend as BE
from robust3dgs.v4p import fastpg as F

PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])

CELLS = {"fr1": {"rot": "fr1_pose_rot_7p34deg_k{k}", "trans": "fr1_pose_trans_7p46cm_k{k}",
                 "mixed": "fr1_pose_rot_2deg__pose_trans_3cm_k{k}"},
         "fr3": {"rot": "fr3_pose_rot_4p44deg_k{k}", "trans": "fr3_pose_trans_12p6cm_k{k}",
                 "mixed": "fr3_pose_rot_2deg__pose_trans_3cm_k{k}"}}
CLEAN = {"fr1": "fr1_clean", "fr3": "fr3_clean"}
KS = (4, 5)
CONDS = ("rot", "trans", "mixed")

MED_TO_SIGMA = 2.175                       # median |N(0, 2 s^2 I_3)| = 2.175 s
TIGHT = (0.001, math.radians(0.05))        # V1 / V3 clean component, per axis
V0S = (0.20, math.radians(10.0))           # B1's prior sigma (= upper clip / cap)
LO = (0.001, math.radians(0.05))
GRID = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0)
TIE_REL = 0.01
GATE_GAIN = 0.3
GATE_LOSS = 0.1
VARIANTS = ("V0", "V1", "V2", "V3")
DIAG = ("V0s", "V1h")


# ------------------------------------------------------------------------------------------------ split-prior problem
class SplitProblem(F.Problem):
    """B1's problem with every camera's prior split into a centre term and a rotation term, both L2."""

    def __init__(self, X, edges, sc, sr):
        n = len(X)
        super().__init__(n, edges, priors=[(i, X[i], F.PRIOR_SIGMA) for i in range(n)], fixed=(), huber_on=True)
        self.CX = X[:, :3, 3].copy()
        self.RXT = np.swapaxes(X[:, :3, :3], 1, 2).copy()
        self.sc = np.full(n, float(sc))
        self.sr = np.full(n, float(sr))

    def e_prior(self, Yi, sel=slice(None)):
        idx = self.pi[sel]
        ec = (Yi[:, :3, 3] - self.CX[idx]) / self.sc[idx, None]
        er = F.so3_log(self.RXT[idx] @ Yi[:, :3, :3]) / self.sr[idx, None]
        return np.concatenate([ec, er], axis=1)

    def cost(self, Y):
        ee, ep = self.residuals(Y)
        return float(self._rho_w(np.linalg.norm(ee, axis=1))[0].sum() + 0.5 * float((ep * ep).sum()))

    def normal_equations(self, Y):
        """fastpg.Problem.normal_equations with weight 1 on the prior terms (L2)."""
        P = F._pert()
        m = 6 * len(self.unknown)
        rows, cols, vals = [], [], []
        ee, ep = self.residuals(Y)
        we = self._rho_w(np.linalg.norm(ee, axis=1))[1]
        ne = len(self.ei)
        Yi, Yj = Y[self.ei], Y[self.ej]
        Ji = np.zeros((ne, 6, 6))
        Jj = np.zeros((ne, 6, 6))
        for a in range(6):
            Ji[:, :, a] = (self.e_edge(Yi @ P[2 * a], Yj) - self.e_edge(Yi @ P[2 * a + 1], Yj)) / (2 * F.JAC_STEP)
            Jj[:, :, a] = (self.e_edge(Yi, Yj @ P[2 * a]) - self.e_edge(Yi, Yj @ P[2 * a + 1])) / (2 * F.JAC_STEP)
        sw = np.sqrt(we)
        r_idx = (6 * np.arange(ne)[:, None, None] + np.arange(6)[None, :, None]) + np.zeros((1, 1, 6), dtype=np.int64)
        for fr, J in ((self.ei, Ji), (self.ej, Jj)):
            c = self.col[fr]
            ok = c >= 0
            c_idx = (6 * c[:, None, None] + np.arange(6)[None, None, :]) + np.zeros((1, 6, 1), dtype=np.int64)
            rows.append(r_idx[ok].ravel()), cols.append(c_idx[ok].ravel()), vals.append((J * sw[:, None, None])[ok].ravel())
        res = [ee * sw[:, None]]
        npv = len(self.pi)
        Yp = Y[self.pi]
        Jp = np.zeros((npv, 6, 6))
        for a in range(6):
            Jp[:, :, a] = (self.e_prior(Yp @ P[2 * a]) - self.e_prior(Yp @ P[2 * a + 1])) / (2 * F.JAC_STEP)
        c = self.col[self.pi]
        ok = c >= 0
        rp = 6 * ne + (6 * np.arange(npv)[:, None, None] + np.arange(6)[None, :, None]) + np.zeros((1, 1, 6), dtype=np.int64)
        cp = (6 * c[:, None, None] + np.arange(6)[None, None, :]) + np.zeros((1, 6, 1), dtype=np.int64)
        rows.append(rp[ok].ravel()), cols.append(cp[ok].ravel()), vals.append(Jp[ok].ravel())
        res.append(ep)
        import scipy.sparse as sp
        J = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(6 * (ne + npv), m))
        r = np.concatenate([x.ravel() for x in res])
        H = (J.T @ J).toarray()
        g = J.T @ r
        return H, g, J


def lm(P, X_init, max_iters=F.MAX_ITERS):
    """fastpg.solve's LM loop (same damping schedule and stopping rules) on a given problem."""
    Y = X_init.copy()
    rec = {"n_unknown": int(len(P.unknown)), "iterations": 0, "end_state": None}
    cur = P.cost(Y)
    rec["initial_cost"] = cur
    lam, it, out = None, 0, None
    if len(P.unknown) == 0:
        rec["end_state"], out = "converged", Y
    while out is None and it < max_iters:
        it += 1
        H, g, _ = P.normal_equations(Y)
        if lam is None:
            lam = F.LM_LAMBDA0_REL * float(np.max(np.diag(H)))
        accepted = False
        for attempt in range(F.LM_MAX_RETRIES + 1):
            last = attempt == F.LM_MAX_RETRIES
            try:
                cf = scipy.linalg.cho_factor(H + lam * np.eye(len(g)), lower=True, check_finite=True)
                d = -scipy.linalg.cho_solve(cf, g)
            except (np.linalg.LinAlgError, ValueError):
                if last:
                    rec["end_state"], out = "solver_failed", X_init.copy()
                    break
                lam *= 10.0
                continue
            if attempt == 0 and float(np.abs(d).max()) < F.CONV_STEP:
                rec["end_state"], out = "converged", Y
                break
            Yn = P.apply(Y, d)
            c = P.cost(Yn)
            if c < cur:
                rel = (cur - c) / cur if cur > 0 else 0.0
                Y, cur = Yn, c
                lam /= 10.0
                accepted = True
                if float(np.abs(d).max()) < F.CONV_STEP or rel < F.CONV_REL_COST:
                    rec["end_state"], out = "converged", Y
                break
            lam *= 10.0
        rec["iterations"] = it
        if out is not None:
            break
        if not accepted:
            rec["end_state"], out = "stalled", Y
    if out is None:
        rec["end_state"], out = "max_iter", Y
    rec["final_cost"] = P.cost(out)
    return out, rec


def solve_split(X, E, sc, sr):
    P = SplitProblem(X, E, sc, sr)
    t0 = time.time()
    Y, rec = lm(P, X)
    rec["wall_s"] = round(time.time() - t0, 3)
    return Y, rec, P


def sure(P, Y, X, sh_c, sh_r):
    """SURE of the centre and rotation components (m^2, rad^2) under X = reference + N(0, sh^2) per axis and frame."""
    n = len(X)
    H, _, _ = P.normal_equations(Y)
    d = np.diagonal(scipy.linalg.inv(H)).reshape(-1, 6)
    u = P.unknown
    nf = n - len(u)                                     # frames without edges stay at X: divergence 3 each
    tr_c = float((d[:, :3].sum(1) / P.sc[u] ** 2).sum()) + 3.0 * nf
    tr_r = float((d[:, 3:].sum(1) / P.sr[u] ** 2).sum()) + 3.0 * nf
    rc = float(((Y[:, :3, 3] - X[:, :3, 3]) ** 2).sum())
    rr = float((F.so3_log(np.swapaxes(X[:, :3, :3], 1, 2) @ Y[:, :3, :3]) ** 2).sum())
    return {"sure_c": rc - 3 * n * sh_c ** 2 + 2 * sh_c ** 2 * tr_c, "sure_r": rr - 3 * n * sh_r ** 2 + 2 * sh_r ** 2 * tr_r,
            "dev_c": rc, "dev_r": rr, "tr_c": tr_c, "tr_r": tr_r}


# ------------------------------------------------------------------------------------------------ phase 1: method side
def load_cell(s, cell):
    nx = np.load(str(PKG / s / cell / "train" / "X.npz"), allow_pickle=False)
    X = np.asarray(nx["X"], dtype=np.float64)
    names = [str(x) for x in nx["names"]]
    td = OUT / s / "traj" / (cell + "_b3")
    ze = np.load(str(td / "edges_v4p.npz"), allow_pickle=False)
    E = [(int(i), int(j), np.asarray(Z, dtype=np.float64)) for (i, j), Z in zip(ze["gap_pairs"], ze["gap_Z"])]
    rec = json.load(open(td / "solve_record.json"))
    Yb3 = np.asarray(np.load(str(td / "Y.npz"), allow_pickle=False)["Y"], dtype=np.float64)
    return X, names, E, rec, Yb3


def method_side(s, cell):
    X, names, E, srec, Yb3 = load_cell(s, cell)
    jt_saved = srec["jitter_test"]
    jt = BE.jitter_test(X, E)
    same_jt = all(jt[k] == jt_saved[k] for k in ("jitter", "ratio_trans", "ratio_rot", "median_gap1_X", "median_gap1_Ye"))
    if not jt["jitter"]:
        raise RuntimeError("%s: no jitter, B1 is not used" % cell)
    jit_c, jit_r = jt["ratio_trans"] > BE.JIT_THR, jt["ratio_rot"] > BE.JIT_THR
    sh_c = jt["median_gap1_X"][0] / MED_TO_SIGMA
    sh_r = math.radians(jt["median_gap1_X"][1]) / MED_TO_SIGMA
    out = {"cell": cell, "scene": s, "n": len(X), "n_edges": len(E), "jitter_test_reproduced": bool(same_jt),
           "ratio_trans": jt["ratio_trans"], "ratio_rot": jt["ratio_rot"], "jit_c": bool(jit_c), "jit_r": bool(jit_r),
           "sigma_hat_c_m": sh_c, "sigma_hat_r_deg": math.degrees(sh_r), "variants": {}, "grid": []}
    Ys = {}
    # V0: B1 exactly
    t0 = time.time()
    Y0, r0 = BE.b1(X, E)
    r0 = {k: v for k, v in r0.items() if k != "edge_residuals"}
    r0["wall_s"] = round(time.time() - t0, 3)
    out["V0_reproduces_B3"] = bool(np.array_equal(Y0, Yb3))
    Ys["V0"] = Y0
    out["variants"]["V0"] = dict(r0, sigma_c_m=V0S[0], sigma_r_deg=math.degrees(V0S[1]), prior="6-D Huber")
    # V1
    s1 = (V0S[0] if jit_c else TIGHT[0], V0S[1] if jit_r else TIGHT[1])
    Y1, r1, _ = solve_split(X, E, *s1)
    Ys["V1"] = Y1
    out["variants"]["V1"] = dict(r1, sigma_c_m=s1[0], sigma_r_deg=math.degrees(s1[1]), prior="split L2")
    # V2
    s2 = (float(np.clip(sh_c, LO[0], V0S[0])), float(np.clip(sh_r, LO[1], V0S[1])))
    Y2, r2, _ = solve_split(X, E, *s2)
    Ys["V2"] = Y2
    out["variants"]["V2"] = dict(r2, sigma_c_m=s2[0], sigma_r_deg=math.degrees(s2[1]), prior="split L2")
    # V3: SURE grid over the jittered components
    gc = [(i, min(f * sh_c, V0S[0])) for i, f in enumerate(GRID)] if jit_c else [(None, TIGHT[0])]
    gr = [(i, min(f * sh_r, V0S[1])) for i, f in enumerate(GRID)] if jit_r else [(None, TIGHT[1])]
    solved = {}
    cands = []
    for ic, vc in gc:
        for ir, vr in gr:
            key = (round(vc, 12), round(vr, 12))
            if key not in solved:
                Yg, rg, Pg = solve_split(X, E, vc, vr)
                solved[key] = (Yg, rg, sure(Pg, Yg, X, sh_c, sh_r))
            Yg, rg, su = solved[key]
            obj = 0.0
            if jit_c:
                obj += su["sure_c"] / (3 * len(X) * sh_c ** 2)
            if jit_r:
                obj += su["sure_r"] / (3 * len(X) * sh_r ** 2)
            cands.append({"ic": ic, "ir": ir, "sigma_c_m": vc, "sigma_r_deg": math.degrees(vr), "objective": obj,
                          "end_state": rg["end_state"], "iterations": rg["iterations"], **su, "_key": key})
    m = min(c["objective"] for c in cands)
    near = [c for c in cands if c["objective"] <= m + TIE_REL * abs(m)]
    best = max(near, key=lambda c: ((c["ic"] or 0) + (c["ir"] or 0), c["ic"] or 0))
    Y3, r3, _ = solved[best["_key"]]
    Ys["V3"] = Y3
    out["variants"]["V3"] = dict(r3, sigma_c_m=best["sigma_c_m"], sigma_r_deg=best["sigma_r_deg"], prior="split L2",
                                 grid_choice=[best["ic"], best["ir"]], objective=best["objective"])
    for c in cands:
        Ys["grid_%s_%s" % (c["ic"], c["ir"])] = solved[c["_key"]][0]
        c["name"] = "grid_%s_%s" % (c["ic"], c["ir"])
        del c["_key"]
    out["grid"] = cands
    # diagnostics
    Ya, ra, _ = solve_split(X, E, *V0S)
    Ys["V0s"] = Ya
    out["variants"]["V0s"] = dict(ra, sigma_c_m=V0S[0], sigma_r_deg=math.degrees(V0S[1]), prior="split L2 (diagnostic)")
    sig6 = np.array([s1[0]] * 3 + [s1[1]] * 3)
    t0 = time.time()
    Yh, rh = F.solve(X, E, priors=[(i, X[i], sig6) for i in range(len(X))])
    rh = {k: v for k, v in rh.items() if k != "edge_residuals"}
    rh["wall_s"] = round(time.time() - t0, 3)
    Ys["V1h"] = Yh
    out["variants"]["V1h"] = dict(rh, sigma_c_m=s1[0], sigma_r_deg=math.degrees(s1[1]), prior="6-D Huber (diagnostic)")
    return out, Ys, names


# ------------------------------------------------------------------------------------------------ phase 2: scoring side
def reference(s, names):
    h = np.load(str(PKG / s / CLEAN[s] / "score" / "heldout.npz"), allow_pickle=False)
    hn = [str(x) for x in h["names_train"]]
    return np.asarray(h["G_train"], dtype=np.float64)[[hn.index(nm) for nm in names]]


def fmt(x, nd=2):
    return "%.*f" % (nd, x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default=None)
    a = ap.parse_args()
    od = Path(a.out)
    od.mkdir(parents=True, exist_ok=True)
    t_all = time.time()
    results, traj = [], {}
    for s in CELLS:
        for k in KS:
            for cnd in CONDS:
                cell = CELLS[s][cnd].format(k=k)
                r, Ys, names = method_side(s, cell)
                r.update(cond=cnd, k=k)
                results.append(r)
                traj[cell] = (Ys, names)
                np.savez(str(od / ("%s_variants.npz" % cell)), names=np.array(names), **Ys)
                print("method side %-44s V0==B3 %s jt reproduced %s | jit c/r %s/%s | V3 sigma %.2f cm %.3f deg" % (
                    cell, r["V0_reproduces_B3"], r["jitter_test_reproduced"], r["jit_c"], r["jit_r"],
                    100 * r["variants"]["V3"]["sigma_c_m"], r["variants"]["V3"]["sigma_r_deg"]), flush=True)
    # ---- scoring side (reference read from here on)
    for r in results:
        Ys, names = traj[r["cell"]]
        G = reference(r["scene"], names)
        for v in list(VARIANTS) + list(DIAG):
            c, d = F.metrics(Ys[v], G)
            r["variants"][v].update(centre_rmse_cm=c, rot_rms_deg=d)
        X = np.asarray(np.load(str(PKG / r["scene"] / r["cell"] / "train" / "X.npz"))["X"], dtype=np.float64)
        r["X_centre_rmse_cm"], r["X_rot_rms_deg"] = F.metrics(X, G)
        n = r["n"]
        for g in r["grid"]:
            Yg = Ys[g["name"]]
            g["actual_c"] = float(((Yg[:, :3, 3] - G[:, :3, 3]) ** 2).sum())
            g["actual_r"] = float((F.so3_log(np.swapaxes(G[:, :3, :3], 1, 2) @ Yg[:, :3, :3]) ** 2).sum())
            g["centre_rmse_cm"], g["rot_rms_deg"] = F.metrics(Yg, G)
            g["sure_centre_rmse_cm"] = 100 * math.sqrt(max(g["sure_c"], 0.0) / n)
            g["sure_rot_rms_deg"] = math.degrees(math.sqrt(max(g["sure_r"], 0.0) / n))
    # ---- gate (section 14)
    gate = {}
    for v in ("V1", "V2", "V3"):
        delta = {c: [(r["variants"][v]["centre_rmse_cm"] - r["variants"]["V0"]["centre_rmse_cm"],
                      r["variants"][v]["rot_rms_deg"] - r["variants"]["V0"]["rot_rms_deg"]) for r in results if r["cond"] == c]
                 for c in CONDS}
        improved = [c for c in CONDS if all(dc <= -GATE_GAIN for dc, _ in delta[c]) or all(dr <= -GATE_GAIN for _, dr in delta[c])]
        passing = [c for c in improved if all(dc <= GATE_LOSS and dr <= GATE_LOSS for o in CONDS if o != c for dc, dr in delta[o])]
        flags = ["%s %s %s: %s %+.2f" % (r["cell"], v, "centre" if i == 0 else "rotation", "cm" if i == 0 else "deg", dd)
                 for r in results for i, dd in enumerate((r["variants"][v]["centre_rmse_cm"] - r["variants"]["V0"]["centre_rmse_cm"],
                                                          r["variants"][v]["rot_rms_deg"] - r["variants"]["V0"]["rot_rms_deg"]))
                 if dd > GATE_LOSS]
        gate[v] = {"improved_conditions": improved, "passing_conditions": passing, "pass": bool(passing),
                   "worse_than_V0_by_more_than_0.1": flags}
    summary = {"rules": "FROZEN_RULES_v4_pose.md sections 14 and 14.1 (post-hoc; written before this run)",
               "bundle_code": "robust3dgs.v4p.fastpg / backend of bundle e", "wall_s": round(time.time() - t_all, 1),
               "all_V0_reproduce_B3": all(r["V0_reproduces_B3"] for r in results),
               "all_jitter_tests_reproduced": all(r["jitter_test_reproduced"] for r in results),
               "gate": gate, "cells": results}
    json.dump(summary, open(od / "b3_prior_screen.json", "w"), indent=1)
    # ---- markdown
    L = ["# B3 prior screen (sections 14 / 14.1, post-hoc, CPU only)", "",
         "Centre RMSE (cm) / rotation RMS (deg) against the reference, unaligned. V0 = current B3 (bitwise reproduced: %s; "
         "jitter tests reproduced: %s). Run time %.0f s." % (summary["all_V0_reproduce_B3"], summary["all_jitter_tests_reproduced"],
                                                            summary["wall_s"]), "",
         "| cell | X | V0 | V1 | V2 | V3 | V3 sigma (cm / deg) | V0s (diag) | V1h (diag) |", "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        vv = r["variants"]
        cellname = "%s %s k%d" % (r["scene"], r["cond"], r["k"])
        L.append("| %s | %s / %s | %s | %s | %s | %s | %s / %s | %s | %s |" % (
            cellname, fmt(r["X_centre_rmse_cm"]), fmt(r["X_rot_rms_deg"]),
            *["%s / %s" % (fmt(vv[v]["centre_rmse_cm"]), fmt(vv[v]["rot_rms_deg"])) for v in VARIANTS],
            fmt(100 * vv["V3"]["sigma_c_m"]), fmt(vv["V3"]["sigma_r_deg"], 3),
            *["%s / %s" % (fmt(vv[v]["centre_rmse_cm"]), fmt(vv[v]["rot_rms_deg"])) for v in DIAG]))
    L += ["", "End states: " + ", ".join(sorted({"%s:%s" % (v, r["variants"][v]["end_state"]) for r in results
                                                for v in list(VARIANTS) + list(DIAG)})), "", "## Gate (section 14)", ""]
    for v, g in gate.items():
        L.append("- %s: improved on %s; passing (others not worse by > 0.1): %s -> **%s**" % (
            v, g["improved_conditions"] or "none", g["passing_conditions"] or "none", "PASS" if g["pass"] else "no"))
        for f in g["worse_than_V0_by_more_than_0.1"]:
            L.append("  - worse: %s" % f)
    L += ["", "## V3 grid: SURE estimate vs actual (scoring side, diagnostic)", "",
          "| cell | grid (c, r) | sigma cm / deg | objective | SURE centre cm / rot deg | actual centre cm / rot deg | end |",
          "|---|---|---|---|---|---|---|"]
    for r in results:
        ch = r["variants"]["V3"]["grid_choice"]
        for g in r["grid"]:
            mark = " **(chosen)**" if [g["ic"], g["ir"]] == ch else ""
            L.append("| %s %s k%d | %s, %s%s | %s / %s | %.3f | %s / %s | %s / %s | %s |" % (
                r["scene"], r["cond"], r["k"], g["ic"], g["ir"], mark, fmt(100 * g["sigma_c_m"]), fmt(g["sigma_r_deg"], 3),
                g["objective"], fmt(g["sure_centre_rmse_cm"]), fmt(g["sure_rot_rms_deg"]), fmt(g["centre_rmse_cm"]),
                fmt(g["rot_rms_deg"]), g["end_state"]))
    md = "\n".join(L) + "\n"
    open(od / "b3_prior_screen.md", "w").write(md)
    if a.md:
        Path(a.md).parent.mkdir(parents=True, exist_ok=True)
        open(a.md, "w").write(md)
        json.dump(summary, open(Path(a.md).with_suffix(".json"), "w"), indent=1)
    print(md)


if __name__ == "__main__":
    main()
