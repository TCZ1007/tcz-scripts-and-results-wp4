"""Explicit map transform of a splatfacto model (DECISIONS E4): Gaussian centres, orientations and SH coefficients.

Rendering the original map at the query A^-1 . G equals rendering the map moved by A at the query G (gsplat renders
camera-frame means and covariances and evaluates SH on world-frame view directions).  In the scene frame of the model
(scene = S_T . metric, S_T = [s R_T, s t_T; 0 1] with the old norm.json T, s) the move is M_s = S_T . A . S_T^-1:
  mu' = M_s mu   (centres; full 3x4 incl. the float32 T),
  q'  = q_R (x) q   (wxyz, R = proj_SO3(rotation block of M_s); unnormalised quaternions keep their norm),
  scales unchanged (Sigma' = R Sigma R^T), opacities unchanged,
  SH degree l = 1..3: c'_l = D_l(R) c_l per colour channel, D_l fitted in float64 by least squares on 64 fixed unit
  directions with gsplat's own SH basis (gsplat.cuda._torch_impl._eval_sh_bases_fast), so that
  SH(R^T d; c) = SH(d; D c), i.e. the colour seen along d in the old map is seen along R d in the moved map.
The 64 fit directions are a Fibonacci lattice (fixed, deterministic).  Unit tests: D_l orthogonal (max |D^T D - I| <=
1e-10), and max |SH(R^T d; c) - SH(d; D c)| <= 1e-10 on 1000 random unit directions and coefficient vectors uniform in
[-1, 1] (numpy default_rng(20261216), float64).
"""
from __future__ import annotations

import math
from typing import Dict, List

import numpy as np

N_FIT_DIRS = 64
SH_DEGREE = 3
ORTHO_TOL = 1e-10            # E4 unit test
SH_TOL = 1e-10               # E4 unit test


def fit_directions(n: int = N_FIT_DIRS) -> np.ndarray:
    """n unit vectors on a Fibonacci lattice (float64, fixed)."""
    i = np.arange(n, dtype=np.float64) + 0.5
    z = 1.0 - 2.0 * i / n
    r = np.sqrt(np.maximum(0.0, 1.0 - z * z))
    phi = i * math.pi * (3.0 - math.sqrt(5.0))
    return np.stack([r * np.cos(phi), r * np.sin(phi), z], 1)


def sh_basis(dirs: np.ndarray, degree: int = SH_DEGREE) -> np.ndarray:
    """gsplat's real SH basis (n, (degree+1)^2) at unit directions, evaluated in float64 on the CPU."""
    import torch
    from gsplat.cuda._torch_impl import _eval_sh_bases_fast

    d = torch.from_numpy(np.ascontiguousarray(dirs, dtype=np.float64))
    return _eval_sh_bases_fast((degree + 1) ** 2, d).numpy()


def sh_eval(dirs: np.ndarray, coeffs: np.ndarray, degree: int = SH_DEGREE) -> np.ndarray:
    """SH(d; c) = sum_k Y_k(d) c_k for coeffs (n, K[, C]) -- the same contraction as gsplat's _spherical_harmonics
    (without its normalisation of dirs; pass unit vectors)."""
    Y = sh_basis(dirs, degree)
    c = np.asarray(coeffs, dtype=np.float64)
    if c.ndim == 2:
        return (Y * c).sum(1)
    return np.einsum("nk,nkc->nc", Y, c)


def sh_rotation_blocks(R: np.ndarray, degree: int = SH_DEGREE) -> List[np.ndarray]:
    """[D_1, ..., D_degree] with SH(R^T d; c) = SH(d; D c) for the degree-l block (least squares, float64)."""
    R = np.asarray(R, dtype=np.float64)
    d = fit_directions()
    Y = sh_basis(d, degree)
    Yr = sh_basis(d @ R, degree)                         # rows: Y(R^T d_i)
    out = []
    for l in range(1, degree + 1):
        sl = slice(l * l, (l + 1) * (l + 1))
        D, *_ = np.linalg.lstsq(Y[:, sl], Yr[:, sl], rcond=None)
        out.append(D)
    return out


def rotate_sh(coeffs: np.ndarray, blocks: List[np.ndarray]) -> np.ndarray:
    """coeffs (N, K, C) or (N, K) in gsplat's layout (k = 0 DC, then degree blocks) -> rotated copy (float64)."""
    c = np.array(coeffs, dtype=np.float64, copy=True)
    for l, D in enumerate(blocks, start=1):
        sl = slice(l * l, (l + 1) * (l + 1))
        if sl.stop > c.shape[1]:
            break
        c[:, sl] = np.einsum("ij,nj...->ni...", D, c[:, sl])
    return c


def proj_so3(M) -> np.ndarray:
    U, _, Vt = np.linalg.svd(np.asarray(M, dtype=np.float64))
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(U @ Vt)) or 1.0
    return U @ D @ Vt


def scene_matrix(T34, s) -> np.ndarray:
    """S_T: metric world point -> scene point (x_s = s (R_T x + t_T)), as protocol.metric_to_scene64 for centres."""
    T = np.asarray(T34, dtype=np.float64)
    S = np.eye(4)
    S[:3, :4] = T
    S[:3, :] *= float(s)
    return S


def scene_transform(A_metric, T34, s) -> Dict[str, np.ndarray]:
    """M_s = S_T A S_T^-1 (4x4, float64) and its rigid parts: R = proj_SO3(M_s[:3,:3]), t = M_s[:3,3]."""
    S = scene_matrix(T34, s)
    Ms = S @ np.asarray(A_metric, dtype=np.float64) @ np.linalg.inv(S)
    R = proj_so3(Ms[:3, :3])
    return {"M_s": Ms, "R": R, "t": Ms[:3, 3].copy(), "rot_block_dev_from_SO3": float(np.abs(Ms[:3, :3] - R).max())}


def rotmat_to_quat(R) -> np.ndarray:
    """rotation matrix -> unit quaternion (w, x, y, z), w >= 0 (Shepperd)."""
    R = np.asarray(R, dtype=np.float64)
    tr = np.trace(R)
    if tr > 0:
        S = math.sqrt(tr + 1.0) * 2
        q = [0.25 * S, (R[2, 1] - R[1, 2]) / S, (R[0, 2] - R[2, 0]) / S, (R[1, 0] - R[0, 1]) / S]
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        S = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        q = [(R[2, 1] - R[1, 2]) / S, 0.25 * S, (R[0, 1] + R[1, 0]) / S, (R[0, 2] + R[2, 0]) / S]
    elif R[1, 1] > R[2, 2]:
        S = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        q = [(R[0, 2] - R[2, 0]) / S, (R[0, 1] + R[1, 0]) / S, 0.25 * S, (R[1, 2] + R[2, 1]) / S]
    else:
        S = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        q = [(R[1, 0] - R[0, 1]) / S, (R[0, 2] + R[2, 0]) / S, (R[1, 2] + R[2, 1]) / S, 0.25 * S]
    q = np.array(q)
    q /= np.linalg.norm(q)
    return q if q[0] >= 0 else -q


def quat_mul(a, b) -> np.ndarray:
    """Hamilton product a (x) b, wxyz, broadcasting over leading axes of b."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    aw, ax, ay, az = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bw, bx, by, bz = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([aw * bw - ax * bx - ay * by - az * bz,
                     aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw], -1)


def transform_gaussians(params: Dict[str, np.ndarray], A_metric, T34, s) -> Dict[str, np.ndarray]:
    """Moved copy (float64) of splatfacto's gauss_params {means [N,3], quats [N,4] wxyz, scales [N,3] (log),
    opacities [N,1], features_dc [N,3], features_rest [N,15,3]} by the metric map transform A (map -> input frame)."""
    tf = scene_transform(A_metric, T34, s)
    Ms, R = tf["M_s"], tf["R"]
    out = {k: np.array(v, dtype=np.float64, copy=True) for k, v in params.items()}
    out["means"] = out["means"] @ Ms[:3, :3].T + Ms[:3, 3]
    out["quats"] = quat_mul(rotmat_to_quat(R), out["quats"])
    if "features_rest" in out and out["features_rest"].shape[1] > 0:
        deg = int(round(math.sqrt(out["features_rest"].shape[1] + 1))) - 1
        blocks = sh_rotation_blocks(R, deg)
        full = np.concatenate([out["features_dc"][:, None, :], out["features_rest"]], 1)
        out["features_rest"] = rotate_sh(full, blocks)[:, 1:]
    return out


def apply_to_model(model, A_metric, T34, s) -> Dict[str, "object"]:
    """Replace the model's gauss_params by the moved ones (same dtype/device); returns the originals for restore_model."""
    import torch

    names = ["means", "quats", "scales", "opacities", "features_dc", "features_rest"]
    orig = {k: model.gauss_params[k].detach().clone() for k in names}
    moved = transform_gaussians({k: orig[k].cpu().double().numpy() for k in names}, A_metric, T34, s)
    with torch.no_grad():
        for k in names:
            model.gauss_params[k].data.copy_(torch.from_numpy(moved[k]).to(orig[k].dtype).to(orig[k].device))
    return orig


def restore_model(model, orig) -> None:
    import torch

    with torch.no_grad():
        for k, v in orig.items():
            model.gauss_params[k].data.copy_(v)
