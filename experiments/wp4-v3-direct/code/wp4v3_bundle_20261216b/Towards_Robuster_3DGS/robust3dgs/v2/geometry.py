"""Epipolar geometry of the single-pair term (torch, float64) and trajectory metrics (numpy, float64).

Conventions (SOURCE_FACTS §1, plan §3.3 E3-8): Nerfstudio c2w are scene-frame OpenGL (x right, y up, looking along -z);
OpenCV rotation = R_gl . diag(1, -1, -1), camera centre unchanged.  Relative pose of camera i in camera j:
R_ji = R_j^T R_i, t_ji = R_j^T (C_i - C_j);  F_ji = K^-T [t_ji / |t_ji|]_x R_ji K^-1, so that x_j^T F_ji x_i = 0.
"""
from __future__ import annotations

from typing import Dict, Tuple

import numpy as np

GL_TO_CV = (1.0, -1.0, -1.0)
LINE_NORM_MIN = 1e-12                      # E3-9: a point is skipped if either epipolar line has |(a, b)| below this
BASELINE_MIN_M = 1e-3                      # E3-9: a pair is skipped if the metric baseline is below 1 mm


# ------------------------------------------------------------------------------------------------ torch part
def _torch():
    import torch

    return torch


def skew(v):
    """[3] -> [3,3] cross-product matrix (torch)."""
    torch = _torch()
    z = torch.zeros((), dtype=v.dtype, device=v.device)
    return torch.stack([torch.stack([z, -v[2], v[1]]), torch.stack([v[2], z, -v[0]]), torch.stack([-v[1], v[0], z])])


def fundamental_ji(c2w_i, c2w_j, K):
    """F_ji (float64 [3,3]) from scene-frame OpenGL c2w [3,4] of cameras i and j and intrinsics K [3,3].
    Also returns the baseline |C_i - C_j| (scene units)."""
    torch = _torch()
    flip = torch.tensor(GL_TO_CV, dtype=torch.float64, device=c2w_i.device)
    Pi, Pj = c2w_i.to(torch.float64), c2w_j.to(torch.float64)
    Ri, Rj = Pi[:, :3] * flip, Pj[:, :3] * flip           # R_gl . diag(1,-1,-1): scales the columns
    Ci, Cj = Pi[:, 3], Pj[:, 3]
    Rji = Rj.T @ Ri
    t = Rj.T @ (Ci - Cj)
    base = torch.linalg.norm(Ci - Cj)
    that = t / torch.linalg.norm(t).clamp_min(1e-300)
    Kinv = torch.linalg.inv(K.to(torch.float64))
    return Kinv.T @ skew(that) @ Rji @ Kinv, base


def symmetric_residuals(F, xi, xj):
    """r = (d(x_j, F x_i) + d(x_i, F^T x_j)) / 2 in px, and the mask of points whose two lines are both
    non-degenerate (|(a, b)| >= 1e-12).  xi, xj: [n, 2] pixel coordinates (float64)."""
    torch = _torch()
    one = torch.ones(xi.shape[0], 1, dtype=torch.float64, device=xi.device)
    hi, hj = torch.cat([xi.to(torch.float64), one], 1), torch.cat([xj.to(torch.float64), one], 1)
    lj = hi @ F.T                                          # lines in image j: F x_i
    li = hj @ F                                            # lines in image i: F^T x_j
    nj = torch.sqrt(lj[:, 0] ** 2 + lj[:, 1] ** 2)
    ni = torch.sqrt(li[:, 0] ** 2 + li[:, 1] ** 2)
    valid = (nj >= LINE_NORM_MIN) & (ni >= LINE_NORM_MIN)
    safe = lambda n: torch.where(valid, n, torch.ones_like(n))
    dj = (hj * lj).sum(1).abs() / safe(nj)
    di = (hi * li).sum(1).abs() / safe(ni)
    return 0.5 * (di + dj), valid


def huber(x, delta: float = 1.0):
    """Huber_delta(x): 0.5 x^2 for |x| <= delta, delta (|x| - 0.5 delta) beyond (torch)."""
    torch = _torch()
    a = x.abs()
    return torch.where(a <= delta, 0.5 * x * x, delta * (a - 0.5 * delta))


def pair_loss(c2w_i, c2w_j, K, xi, xj, scale: float):
    """Loss of one pair: mean over non-skipped points of Huber_1(r / 2).  Returns (loss or None, info dict).
    None when the pair is skipped (metric baseline < 1 mm) or every point is skipped."""
    F, base = fundamental_ji(c2w_i, c2w_j, K)
    base_m = float(base.detach()) / float(scale)
    if base_m < BASELINE_MIN_M:
        return None, {"skip_pair": 1, "skip_points": 0, "n": 0, "baseline_m": base_m}
    r, valid = symmetric_residuals(F, xi, xj)
    nv = int(valid.sum())
    info = {"skip_pair": 0, "skip_points": int(valid.numel() - nv), "n": nv, "baseline_m": base_m}
    if nv == 0:
        return None, info
    rv = r[valid]
    info["r_mean"] = float(rv.detach().mean())
    return huber(rv / 2.0).mean(), info


# ------------------------------------------------------------------------------------------------ numpy part
def rot_angle(R) -> np.ndarray:
    """[..., 3, 3] -> rotation angle (rad), stable for small angles."""
    R = np.asarray(R, dtype=np.float64)
    v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
    return np.arctan2(np.linalg.norm(v, axis=-1), (np.trace(R, axis1=-2, axis2=-1) - 1.0) / 2.0)


def rpe(P, Q, lag: int) -> Dict[str, float]:
    """TUM RPE at index gap ``lag``: E_i = (Q_i^-1 Q_{i+lag})^-1 (P_i^-1 P_{i+lag}); translation RMS (cm), rotation
    RMS (deg); no alignment.  P, Q: [n,4,4] metric c2w in the same frame order."""
    P = np.asarray(P, dtype=np.float64)
    Q = np.asarray(Q, dtype=np.float64)
    n = len(P) - lag
    if n < 1:
        return {"trans_rms_cm": float("nan"), "rot_rms_deg": float("nan"), "n": 0}
    dq = np.linalg.inv(Q[:n]) @ Q[lag:]
    dp = np.linalg.inv(P[:n]) @ P[lag:]
    E = np.linalg.inv(dq) @ dp
    return {"trans_rms_cm": float(np.sqrt((E[:, :3, 3] ** 2).sum(1).mean())) * 100.0,
            "rot_rms_deg": float(np.degrees(np.sqrt((rot_angle(E[:, :3, :3]) ** 2).mean()))), "n": int(n)}


def trajectory_metrics(P, Q, P_in=None) -> Dict:
    """Plan §5 trajectory metrics of poses P against ground truth Q ([n,4,4] metric OpenCV c2w, same order):
    ATE RMSE (cm) after round 1's SE(3) alignment (``protocol.align_se3``, no scale), per-frame rotation error mean
    and RMS (deg) after the same alignment, RPE lag 1 and 10, Sim(3) scale diagnostic; with P_in the camera's own
    movement |C_P - C_in| (cm)."""
    from robust3dgs.wp2 import protocol as Pr

    P = np.asarray(P, dtype=np.float64)
    Q = np.asarray(Q, dtype=np.float64)
    A, info = Pr.align_se3(P, Q)
    RA, tA = A[:3, :3], A[:3, 3]
    dC = P[:, :3, 3] @ RA.T + tA - Q[:, :3, 3]
    ang = np.degrees(rot_angle(np.einsum("nji,jk,nkl->nil", Q[:, :3, :3], RA, P[:, :3, :3])))
    c, Rs, ts = Pr.umeyama(P[:, :3, 3], Q[:, :3, 3], with_scale=True)
    dS = c * P[:, :3, 3] @ Rs.T + ts - Q[:, :3, 3]
    out = {"ate_cm": float(np.sqrt((dC ** 2).sum(1).mean())) * 100.0,
           "rot_err_mean_deg": float(ang.mean()), "rot_err_rms_deg": float(np.sqrt((ang ** 2).mean())),
           "align_branch": info["branch"], "rpe1": rpe(P, Q, 1), "rpe10": rpe(P, Q, 10),
           "sim3_scale": float(c), "sim3_ate_cm": float(np.sqrt((dS ** 2).sum(1).mean())) * 100.0, "n": int(len(P))}
    if P_in is not None:
        mv = np.linalg.norm(P[:, :3, 3] - np.asarray(P_in, dtype=np.float64)[:, :3, 3], axis=1) * 100.0
        out["move_cm"] = {"mean": float(mv.mean()), "median": float(np.median(mv)), "max": float(mv.max())}
    return out


def measured_perturbation(P_in, Q) -> Dict[str, float]:
    """C2: RMS per-frame rotation angle of R_Q^T R_in (deg) and RMS |C_in - C_Q| (cm), no alignment."""
    P_in = np.asarray(P_in, dtype=np.float64)
    Q = np.asarray(Q, dtype=np.float64)
    ang = rot_angle(np.einsum("nji,njk->nik", Q[:, :3, :3], P_in[:, :3, :3]))
    d = np.linalg.norm(P_in[:, :3, 3] - Q[:, :3, 3], axis=1)
    return {"rot_rms_deg": float(np.degrees(np.sqrt((ang ** 2).mean()))), "centre_rms_cm": float(np.sqrt((d ** 2).mean())) * 100.0}


def common_support_depth(err_a, sup_a, err_b, sup_b) -> Dict[str, float]:
    """MAE / RMSE (m) of two runs on the per-view intersection of their depth supports.  err_*: [V, H, W] absolute
    error (m), sup_*: [V, H, W] bool.  Empty intersection -> NaN (missing, never 0)."""
    sa, sb = np.asarray(sup_a, bool), np.asarray(sup_b, bool)
    common = sa & sb
    ea, eb = np.asarray(err_a, dtype=np.float64), np.asarray(err_b, dtype=np.float64)
    per = []
    for v in range(len(common)):
        m = common[v]
        if m.any():
            per.append((ea[v][m].mean(), np.sqrt((ea[v][m] ** 2).mean()), eb[v][m].mean(), np.sqrt((eb[v][m] ** 2).mean()),
                        int(m.sum())))
    if not per:
        nan = float("nan")
        return {"mae_a": nan, "rmse_a": nan, "mae_b": nan, "rmse_b": nan, "n_views": 0}
    a = np.array(per)
    return {"mae_a": float(a[:, 0].mean()), "rmse_a": float(a[:, 1].mean()), "mae_b": float(a[:, 2].mean()),
            "rmse_b": float(a[:, 3].mean()), "n_views": int(len(a)), "n_pixels": int(a[:, 4].sum())}
