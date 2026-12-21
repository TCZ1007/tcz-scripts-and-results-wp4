"""Component-aware prior of the round-4 back end B3s (FROZEN_RULES_v4_pose.md sections 14.1 and 16).  Port of the V3
variant of experiments/wp4-v4-pilot/scripts/b3_prior_screen.py (same operations in the same order).

B1's per-camera prior is split into a centre term (C_Y - C_X) / sigma_c (world frame) and a rotation term
Log(R_X^T R_Y) / sigma_r, both L2; the edges are B1's (5 cm / 3 deg, Huber delta 1 on the 6-D norm); LM as fastpg.solve.
Sigmas (per axis): a component the jitter test calls clean (ratio <= 4) gets 1 mm / 0.05 deg; a jittered component's
sigma is chosen by SURE from {1, 1.5, 2, 3, 4, 6} x sigma_hat, capped at 20 cm / 10 deg, where sigma_hat = (median gap-1
residual of X) / 2.175.  SURE = |Y - X|^2 - 3 N sigma_hat^2 + 2 sigma_hat^2 tr(S), tr(S) = sum_i tr([H^-1]_ii) / sigma^2
(H = Gauss-Newton matrix at the solution).  Both components jittered: 6 x 6 grid, objective = sum over the components of
SURE / (3 N sigma_hat^2); candidates within 1 % of the minimum -> the loosest (largest grid-index sum, then the larger
centre index).  Reads only the input poses X, the method's own edges and the jitter-test record; never a reference pose.
"""
from __future__ import annotations

import math
import time
from typing import Dict, List, Tuple

import numpy as np
import scipy.linalg
import scipy.sparse as sp

from robust3dgs.v4p import fastpg as F

JIT_THR = 4.0                              # = backend.JIT_THR
MED_TO_SIGMA = 2.175                       # median |N(0, 2 s^2 I_3)| = 2.175 s
TIGHT = (0.001, math.radians(0.05))        # clean component, per axis
CAP = (0.20, math.radians(10.0))           # B1's prior sigma (upper limit)
GRID = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0)
TIE_REL = 0.01


def params() -> Dict:
    return {"prior": "split L2 (centre, rotation)", "jitter_threshold": JIT_THR, "median_to_sigma": MED_TO_SIGMA,
            "tight_m_deg": [TIGHT[0], math.degrees(TIGHT[1])], "cap_m_deg": [CAP[0], math.degrees(CAP[1])],
            "grid": list(GRID), "tie_rel": TIE_REL, "selection": "SURE (joint: sum of SURE / (3 N sigma_hat^2))"}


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


def sure(P, Y, X, sh_c, sh_r) -> Dict:
    """SURE of the centre and rotation components (m^2, rad^2) under X = truth + N(0, sh^2) per axis and frame."""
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


def b1s(X: np.ndarray, E: List, jt: Dict) -> Tuple[np.ndarray, Dict]:
    """(Y, record): B1 with the component-aware prior; jt = backend.jitter_test(X, E) (jitter found)."""
    jit_c, jit_r = jt["ratio_trans"] > JIT_THR, jt["ratio_rot"] > JIT_THR
    sh_c = jt["median_gap1_X"][0] / MED_TO_SIGMA
    sh_r = math.radians(jt["median_gap1_X"][1]) / MED_TO_SIGMA
    gc = [(i, min(f * sh_c, CAP[0])) for i, f in enumerate(GRID)] if jit_c else [(None, TIGHT[0])]
    gr = [(i, min(f * sh_r, CAP[1])) for i, f in enumerate(GRID)] if jit_r else [(None, TIGHT[1])]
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
    Y, rec, _ = solved[best["_key"]]
    for c in cands:
        del c["_key"]
    rec = dict(rec, prior="split L2", jit_c=bool(jit_c), jit_r=bool(jit_r), sigma_hat_c_m=sh_c,
               sigma_hat_r_deg=math.degrees(sh_r), sigma_c_m=best["sigma_c_m"], sigma_r_deg=best["sigma_r_deg"],
               grid_choice=[best["ic"], best["ir"]], objective=best["objective"], n_grid_solves=len(solved), grid=cands)
    return Y, rec
