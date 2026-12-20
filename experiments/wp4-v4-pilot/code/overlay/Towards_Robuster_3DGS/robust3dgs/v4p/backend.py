"""Back-end decisions of B3 and E1 (FROZEN_RULES_v4_pose.md sections 3, 8 and 9).  Port of scripts/s04_backends.py and
scripts/s06_explore_rotonly.py.  Reads only the input poses X and the method's own edges; never a reference pose.

* jitter test: edges-only graph with frame 0 fixed (<= 100 iterations) -> Ye; median gap-1 edge residual of X and of Ye,
  translation and rotation apart; jitter if either ratio X / Ye > 4.
* B1: gap edges (`reproj_all`) + a prior pulling every camera to its input (20 cm / 10 deg), Huber, LM (fastpg).
* rotation-only drift (E1): R'_i = Exp(s_i w) R_i, C'_0 = C_0, C'_{i+1} = C'_i + Exp(s_i w)(C_{i+1} - C_i) (kappa = 0
  exactly), s = normalised path length of X; w fitted to gap edges + loops by IRLS Huber (threshold 1 on the normalised
  6-D residual norm, sigma 5 cm / 3 deg) with the shrinkage prior w_c ~ N(0, (10 deg)^2).
"""
from __future__ import annotations

import math
from typing import Dict, List, Tuple

import numpy as np

from robust3dgs.v4p import fastpg as F

JIT_THR = 4.0
MIN_LOOPS = 10
SHRINK_OMEGA = np.array([math.radians(10.0)] * 3)
IRLS_ITERS = 6


def gap1_resid(P: np.ndarray, E: List) -> Tuple[float, float]:
    Es = [(i, j, Z) for i, j, Z in E if j - i == 1]
    ii = np.array([e[0] for e in Es])
    jj = np.array([e[1] for e in Es])
    Z = np.array([e[2] for e in Es])
    D = F.inv(Z) @ F.inv(P[jj]) @ P[ii]
    return float(np.median(np.linalg.norm(D[:, :3, 3], axis=1))), float(np.median(F.rot_angle_deg(D[:, :3, :3])))


def jitter_test(X: np.ndarray, E: List) -> Dict:
    Ye, rec = F.solve(X, E, priors=(), fixed=(0,), max_iters=100)
    rx, ry = gap1_resid(X, E), gap1_resid(Ye, E)
    ratio = (rx[0] / ry[0], rx[1] / ry[1])
    return {"jitter": bool(ratio[0] > JIT_THR or ratio[1] > JIT_THR), "ratio_trans": float(ratio[0]),
            "ratio_rot": float(ratio[1]), "median_gap1_X": list(rx), "median_gap1_Ye": list(ry),
            "edges_only_solve_end_state": rec["end_state"], "threshold": JIT_THR}


def priors_to(T: np.ndarray) -> List:
    return [(i, T[i], F.PRIOR_SIGMA) for i in range(len(T))]


def b1(X: np.ndarray, E: List) -> Tuple[np.ndarray, Dict]:
    return F.solve(X, E, priors=priors_to(X))


def path_s(X: np.ndarray) -> np.ndarray:
    d = np.linalg.norm(np.diff(X[:, :3, 3], axis=0), axis=1)
    L = np.concatenate([[0.0], np.cumsum(d)])
    return L / max(L[-1], 1e-9)


def apply_drift(X: np.ndarray, theta, s: np.ndarray) -> np.ndarray:
    """theta = (kappa, w1, w2, w3); E1 uses kappa = 0."""
    kappa, w = theta[0], np.asarray(theta[1:4])
    Rs = F.so3_exp(s[:, None] * w[None, :])
    C = X[:, :3, 3]
    dC = np.einsum("nij,nj->ni", Rs[:-1], np.diff(C, axis=0)) * (1.0 + kappa)
    out = X.copy()
    out[:, :3, :3] = Rs @ X[:, :3, :3]
    out[:, :3, 3] = C[0] + np.concatenate([np.zeros((1, 3)), np.cumsum(dC, axis=0)])
    return out


def _irls_fit(resid_terms, theta0: np.ndarray, shrink: np.ndarray, iters: int = IRLS_ITERS) -> np.ndarray:
    """minimise sum rho_H(|e_t(theta)|) + |theta / shrink|^2 / 2 by IRLS around scipy least_squares."""
    from scipy.optimize import least_squares

    th = np.asarray(theta0, dtype=np.float64)
    for _ in range(iters):
        r = np.linalg.norm(resid_terms(th), axis=1)
        w = np.where(r > 1.0, 1.0 / np.maximum(r, 1e-12), 1.0)
        sw = np.sqrt(w)[:, None]
        sol = least_squares(lambda t: np.concatenate([(resid_terms(t) * sw).ravel(), t / shrink]), th, method="lm",
                            x_scale=shrink)
        if np.abs(sol.x - th).max() < 1e-9:
            th = sol.x
            break
        th = sol.x
    return th


def fit_rot_drift(X: np.ndarray, terms: List) -> Tuple[np.ndarray, np.ndarray]:
    """(w, D_(0, w)(X)): rotation-only drift that makes the input agree with the relative measurements."""
    s = path_s(X)
    ii = np.array([t[0] for t in terms])
    jj = np.array([t[1] for t in terms])
    Zinv = F.inv(np.array([t[2] for t in terms]))

    def res(w):
        Xp = apply_drift(X, np.concatenate([[0.0], w]), s)
        return F.se3_log(Zinv @ F.inv(Xp[jj]) @ Xp[ii]) / F.EDGE_SIGMA
    w = _irls_fit(res, np.zeros(3), SHRINK_OMEGA)
    return w, apply_drift(X, np.concatenate([[0.0], w]), s)
