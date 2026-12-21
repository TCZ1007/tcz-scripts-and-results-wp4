"""Rotation plus constant translation drift of the round-4 back end E1t (FROZEN_RULES_v4_pose.md 18.2 C1 and 18.5 C1g).
Port of experiments/wp4-v4-pilot/scripts/drift_trans_screen.py (apply_wv, irls, fit_C1) and drift_trans_noharm_k45.py
(c1g), same operations in the same order.

Drift model: R'_i = Exp(s_i w) R_i, C'_0 = C_0, C'_{i+1} = C'_i + Exp(s_i w)(C_{i+1} - C_i) + v (s_{i+1} - s_i), s = normalised
path length of X (so v is the translation drift accumulated over the whole path).  (w, v) fitted to gap edges + loops by
IRLS Huber (threshold 1 on the normalised 6-D residual, sigma 5 cm / 3 deg) with priors w_c ~ N(0, (10 deg)^2),
v_c ~ N(0, (10 cm)^2).
C1g: |v| >= 1.40 cm -> the joint (w, v) correction; else E1's rotation-only w (kappa = 0) if |w| >= 0.5 deg (= E1-dz);
else Y = X.  Reads only X and the method's own edges / loops; never a reference pose.
"""
from __future__ import annotations

import math
from typing import Dict, List, Tuple

import numpy as np
from scipy.optimize import least_squares

from robust3dgs.v4p import backend as BE
from robust3dgs.v4p import fastpg as F

DZ_W_DEG = 0.5
V0_CM = 1.40
V_PRIOR = 0.10


def params() -> Dict:
    return {"dz_w_deg": DZ_W_DEG, "v0_cm": V0_CM, "w_prior_deg": 10.0, "v_prior_m": V_PRIOR,
            "rule": "|v| >= v0: joint (w, v); elif |w_E1| >= dz: E1 rotation-only; else input"}


def apply_wv(X, w, v, s):
    out = BE.apply_drift(X, np.concatenate([[0.0], w]), s)
    out[:, :3, 3] += np.outer(s - s[0], v)
    return out


def irls(res_terms, prior, theta0, iters=BE.IRLS_ITERS):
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


def fit_wv(X, terms: List, s) -> Tuple[np.ndarray, np.ndarray]:
    shrink = np.array([math.radians(10.0)] * 3 + [V_PRIOR] * 3)
    ii = np.array([t[0] for t in terms])
    jj = np.array([t[1] for t in terms])
    Zinv = F.inv(np.array([t[2] for t in terms]))

    def res(th):
        Xp = apply_wv(X, th[:3], th[3:], s)
        return F.se3_log(Zinv @ F.inv(Xp[jj]) @ Xp[ii]) / F.EDGE_SIGMA
    th = irls(res, lambda t: t / shrink, np.zeros(6))
    return th[:3], th[3:]


def c1g(X: np.ndarray, terms: List) -> Tuple[np.ndarray, Dict]:
    """(Y, record) for an input without jitter and with >= 10 accepted loops (terms = gap edges + loops)."""
    s = BE.path_s(X)
    w0, Y0 = BE.fit_rot_drift(X, terms)
    w1, v1 = fit_wv(X, terms, s)
    rec = {"w_e1_deg": [float(x) for x in np.degrees(w0)], "w_e1_norm_deg": float(np.degrees(np.linalg.norm(w0))),
           "w_joint_deg": [float(x) for x in np.degrees(w1)], "v_joint_cm": [float(x) for x in 100 * v1],
           "v_norm_cm": float(100 * np.linalg.norm(v1))}
    if rec["v_norm_cm"] >= V0_CM:
        return apply_wv(X, w1, v1, s), dict(rec, branch="joint (w, v)")
    if rec["w_e1_norm_deg"] >= DZ_W_DEG:
        return Y0, dict(rec, branch="rotation only (E1-dz)")
    return X.copy(), dict(rec, branch="input")
