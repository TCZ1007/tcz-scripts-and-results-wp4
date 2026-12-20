"""Geometry helpers of the round-4 pilot back end, ported unchanged from experiments/wp4-v4-pilot/scripts/s00_diag.py.

Conventions as in round 3: c2w poses, metric OpenCV; an edge Z_{j<-i} maps p_j ~ R p_i + t (= Y_j^-1 Y_i).
"""
from __future__ import annotations

import math

import numpy as np

from robust3dgs.v3 import proto as PR


def inv(M):
    out = np.eye(4)
    out[:3, :3] = M[:3, :3].T
    out[:3, 3] = -M[:3, :3].T @ M[:3, 3]
    return out


def rot_deg(R) -> float:
    v = 0.5 * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    return math.degrees(math.atan2(float(np.linalg.norm(v)), (np.trace(R) - 1.0) / 2.0))


def proj(K, P):
    z = np.maximum(P[:, 2], 1e-9)
    return np.stack([K[0, 0] * P[:, 0] / z + K[0, 2], K[1, 1] * P[:, 1] / z + K[1, 2]], 1)


def backproject(uv, d, K):
    return np.stack([(uv[:, 0] - K[0, 2]) / K[0, 0] * d, (uv[:, 1] - K[1, 2]) / K[1, 1] * d, d], 1)


def sym_reproj(Z, K, Pi, Pj, uvi, uvj):
    """per match: forward (i -> j) and backward (j -> i) pixel residual vectors."""
    R, t = Z[:3, :3], Z[:3, 3]
    return proj(K, Pi @ R.T + t) - uvj, proj(K, (Pj - t) @ R) - uvi


def refine_reproj(Z0, K, Pi, Pj, uvi, uvj, f_scale=2.0):
    """minimise the symmetric reprojection error (Huber, px) over SE(3), starting at Z0."""
    from scipy.optimize import least_squares

    def res(xi):
        f, b = sym_reproj(PR.se3_exp(xi) @ Z0, K, Pi, Pj, uvi, uvj)
        return np.concatenate([f.ravel(), b.ravel()])

    sol = least_squares(res, np.zeros(6), loss="huber", f_scale=f_scale, x_scale=0.01)
    return PR.se3_exp(sol.x) @ Z0
