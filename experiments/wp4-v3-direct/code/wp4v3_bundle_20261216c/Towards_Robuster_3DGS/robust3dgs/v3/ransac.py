"""R3 RANSAC and R7 Uniform relative motion per candidate edge (P-solve, float64).

Convention: points p_i in camera i (OpenCV, metres) and p_j in camera j of the same matches; the edge transform
Z_{j<-i} = [R | t] maps p_j ~ R p_i + t (= Y_j^-1 Y_i for c2w poses Y).
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

from robust3dgs.v3 import proto as PR

REASONS = ("few_candidates", "few_inliers", "collinear", "svd_bad")


def kabsch(P: np.ndarray, Q: np.ndarray):
    """R, t, singular values of the cross-covariance: Q ~ R P + t, rotation with det correction, no scale."""
    cP, cQ = P.mean(0), Q.mean(0)
    H = (P - cP).T @ (Q - cQ)
    try:
        U, S, Vt = np.linalg.svd(H)
    except np.linalg.LinAlgError:                        # SVD did not converge: a non-finite fit (-> svd_bad / degenerate)
        nan3 = np.full((3, 3), np.nan)
        return nan3, np.full(3, np.nan), np.full(3, np.nan)
    D = np.eye(3)
    D[2, 2] = 1.0 if np.linalg.det(Vt.T @ U.T) >= 0 else -1.0
    R = Vt.T @ D @ U.T
    return R, cQ - R @ cP, S


def sv_ratio(P: np.ndarray) -> float:
    """sv_2 / sv_1 of the centred points (0 if degenerate)."""
    if len(P) < 2:
        return 0.0
    try:
        s = np.linalg.svd(P - P.mean(0), compute_uv=False)
    except np.linalg.LinAlgError:
        return 0.0
    return float(s[1] / s[0]) if s[0] > 0 and np.isfinite(s).all() else 0.0


def noncollinear(P: np.ndarray) -> bool:
    return sv_ratio(P) >= PR.NONCOLLINEAR_RATIO


def to_T(R, t) -> np.ndarray:
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = t
    return M


def edge_rng(scene_id: int, k: int, i: int, j: int) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([PR.ENTROPY_V3, scene_id, k, i, j])))


def _reject(reason, n, **kw) -> Dict:
    return dict({"accepted": False, "reason": reason, "n_candidates": int(n), "n_inliers": int(kw.pop("n_inliers", 0)),
                 "Z": None}, **kw)


def ransac(Pi: np.ndarray, Pj: np.ndarray, rng: np.random.Generator, iters: int = PR.RANSAC_ITERS,
           thr: float = PR.RANSAC_INLIER_M) -> Dict:
    """R3: 3-point samples (degenerate samples count toward the iterations), no early stop, inlier <= thr; best = most
    inliers, then smaller summed inlier residual, then earlier iteration; refit once on all inliers of the best."""
    n = len(Pi)
    if n < PR.MIN_CAND:
        return _reject("few_candidates", n)
    best = None
    n_degenerate = 0
    for it in range(iters):
        idx = rng.choice(n, 3, replace=False)
        if not (noncollinear(Pi[idx]) and noncollinear(Pj[idx])):
            n_degenerate += 1
            continue
        R, t, S = kabsch(Pi[idx], Pj[idx])
        if not (np.isfinite(R).all() and np.isfinite(t).all() and np.isfinite(S).all()):
            n_degenerate += 1
            continue
        res = np.linalg.norm(Pi @ R.T + t - Pj, axis=1)
        inl = res <= thr
        ni = int(inl.sum())
        ss = float(res[inl].sum())
        if best is None or ni > best[0] or (ni == best[0] and ss < best[1]):
            best = (ni, ss, it, inl)
    if best is None or best[0] < PR.MIN_INLIERS:
        return _reject("few_inliers", n, n_inliers=0 if best is None else best[0], n_degenerate=n_degenerate)
    inl = best[3]
    if not (noncollinear(Pi[inl]) and noncollinear(Pj[inl])):
        return _reject("collinear", n, n_inliers=best[0], n_degenerate=n_degenerate)
    R, t, S = kabsch(Pi[inl], Pj[inl])
    if not (np.isfinite(S).all() and np.isfinite(R).all() and np.isfinite(t).all()) or not S[1] >= PR.SVD_RATIO * S[0]:
        return _reject("svd_bad", n, n_inliers=best[0], n_degenerate=n_degenerate)
    res = np.linalg.norm(Pi[inl] @ R.T + t - Pj[inl], axis=1)
    return {"accepted": True, "reason": None, "n_candidates": int(n), "n_inliers": int(best[0]), "Z": to_T(R, t),
            "best_iteration": int(best[2]), "best_inlier_residual_sum_m": best[1], "refit_rms_m": float(np.sqrt((res ** 2).mean())),
            "n_degenerate": n_degenerate, "inliers": np.nonzero(inl)[0]}


def uniform(Pi: np.ndarray, Pj: np.ndarray) -> Dict:
    """R7: all sampled candidates with equal weights, one Kabsch fit; accept iff >= 16 candidates, non-collinear (all
    matches, both frames) and the SVD finite."""
    n = len(Pi)
    if n < PR.MIN_CAND:
        return _reject("few_candidates", n)
    if not (noncollinear(Pi) and noncollinear(Pj)):
        return _reject("collinear", n, n_inliers=n)
    R, t, S = kabsch(Pi, Pj)
    if not (np.isfinite(S).all() and np.isfinite(R).all() and np.isfinite(t).all()):
        return _reject("svd_bad", n, n_inliers=n)
    res = np.linalg.norm(Pi @ R.T + t - Pj, axis=1)
    return {"accepted": True, "reason": None, "n_candidates": int(n), "n_inliers": int(n), "Z": to_T(R, t),
            "refit_rms_m": float(np.sqrt((res ** 2).mean())), "sv_ratio_cross": float(S[1] / S[0]) if S[0] > 0 else None}
