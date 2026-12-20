"""Small SE(3)/Sim(3) helpers shared by degradations, export and evaluation.

All poses are 4x4 camera-to-world matrices unless stated otherwise.  Only numpy
is used so that this module can be imported in any method environment.
"""
from __future__ import annotations

import numpy as np


def hat(w: np.ndarray) -> np.ndarray:
    return np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]], dtype=float)


def so3_exp(w: np.ndarray) -> np.ndarray:
    """Rodrigues formula: rotation vector (rad) -> 3x3 rotation matrix."""
    w = np.asarray(w, dtype=float)
    th = np.linalg.norm(w)
    K = hat(w)
    if th < 1e-8:
        return np.eye(3) + K + 0.5 * K @ K
    return np.eye(3) + np.sin(th) / th * K + (1 - np.cos(th)) / th**2 * K @ K


def so3_log(R: np.ndarray) -> np.ndarray:
    """3x3 rotation matrix -> rotation vector (rad)."""
    c = np.clip((np.trace(R) - 1) / 2, -1.0, 1.0)
    th = np.arccos(c)
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    if th < 1e-8:
        return v / 2
    if np.pi - th < 1e-6:  # near pi: use the symmetric part
        A = (R + np.eye(3)) / 2
        axis = np.sqrt(np.clip(np.diag(A), 0, None))
        k = int(np.argmax(axis))
        axis = A[:, k] / axis[k]
        return th * axis / np.linalg.norm(axis)
    return th / (2 * np.sin(th)) * v


def se3_exp(xi: np.ndarray) -> np.ndarray:
    """Twist [v (3), w (3)] -> 4x4 transform (true SE(3) exponential)."""
    xi = np.asarray(xi, dtype=float)
    v, w = xi[:3], xi[3:]
    th = np.linalg.norm(w)
    K = hat(w)
    R = so3_exp(w)
    if th < 1e-8:
        V = np.eye(3) + 0.5 * K
    else:
        V = np.eye(3) + (1 - np.cos(th)) / th**2 * K + (th - np.sin(th)) / th**3 * K @ K
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = V @ v
    return T


def rotation_angle_deg(R: np.ndarray) -> float:
    """Geodesic angle of a rotation matrix, in degrees."""
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1.0, 1.0))))


def to4x4(T: np.ndarray) -> np.ndarray:
    T = np.asarray(T, dtype=float)
    if T.shape[-2:] == (4, 4):
        return T
    out = np.zeros(T.shape[:-2] + (4, 4))
    out[..., :3, :] = T
    out[..., 3, 3] = 1.0
    return out


def umeyama(src: np.ndarray, dst: np.ndarray, with_scale: bool = True) -> tuple[float, np.ndarray, np.ndarray]:
    """Least-squares similarity (s, R, t) with ``dst ~= s * R @ src + t``.

    src, dst: [N, 3].  Falls back to identity when the problem is degenerate
    (fewer than 3 points or points that are all the same).
    """
    src = np.asarray(src, dtype=float)
    dst = np.asarray(dst, dtype=float)
    n = src.shape[0]
    if n < 3:
        return 1.0, np.eye(3), np.zeros(3)
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    var_s = (xs**2).sum() / n
    if var_s < 1e-12:
        return 1.0, np.eye(3), mu_d - mu_s
    cov = xd.T @ xs / n
    U, D, Vt = np.linalg.svd(cov)
    S = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        S[2, 2] = -1
    R = U @ S @ Vt
    s = float(np.trace(np.diag(D) @ S) / var_s) if with_scale else 1.0
    t = mu_d - s * R @ mu_s
    return s, R, t


def mean_rotation(Rs: np.ndarray) -> np.ndarray:
    """Chordal mean of rotation matrices [N,3,3] (projection of their average onto SO(3))."""
    U, _, Vt = np.linalg.svd(np.asarray(Rs, dtype=float).mean(axis=0))
    S = np.diag([1.0, 1.0, np.sign(np.linalg.det(U @ Vt))])
    return U @ S @ Vt


def align_poses(src_c2w: np.ndarray, dst_c2w: np.ndarray, mode: str = "sim3") -> dict:
    """Alignment mapping the frame of ``src`` poses onto the frame of ``dst`` poses.

    mode: "sim3" (scale + rotation + translation), "se3" (no scale) or "none".
    Normally estimated from camera centres only (Umeyama), like ATE.  If the
    centres are (nearly) collinear the rotation about that line is not
    determined by positions; the rotation is then taken from the camera
    orientations instead and scale/translation are fitted given that rotation.
    """
    if mode == "none":
        return {"mode": mode, "s": 1.0, "R": np.eye(3), "t": np.zeros(3)}
    if mode not in ("sim3", "se3"):
        raise ValueError(f"unknown alignment mode {mode!r}")
    src, dst = to4x4(src_c2w), to4x4(dst_c2w)
    ps, pd = src[:, :3, 3], dst[:, :3, 3]
    with_scale = mode == "sim3"
    sv = np.linalg.svd(ps - ps.mean(0), compute_uv=False) if len(ps) >= 3 else np.zeros(3)
    if len(ps) >= 3 and sv[0] > 1e-9 and sv[1] > 1e-3 * sv[0]:
        s, R, t = umeyama(ps, pd, with_scale=with_scale)
        return {"mode": mode, "s": s, "R": R, "t": t, "rotation_from": "positions"}
    if len(ps) == 0:
        return {"mode": mode, "s": 1.0, "R": np.eye(3), "t": np.zeros(3), "rotation_from": "none"}
    R = mean_rotation(dst[:, :3, :3] @ np.transpose(src[:, :3, :3], (0, 2, 1)))
    xs, xd = (ps - ps.mean(0)) @ R.T, pd - pd.mean(0)
    denom = float((xs**2).sum())
    s = float((xs * xd).sum() / denom) if (with_scale and denom > 1e-12) else 1.0
    if s <= 0:
        s = 1.0
    t = pd.mean(0) - s * R @ ps.mean(0)
    return {"mode": mode, "s": s, "R": R, "t": t, "rotation_from": "orientations"}


def apply_alignment(c2w: np.ndarray, al: dict) -> np.ndarray:
    """Move camera-to-world poses into the aligned frame (rotations stay orthonormal)."""
    c2w = to4x4(c2w).copy()
    out = c2w.copy()
    out[..., :3, :3] = al["R"] @ c2w[..., :3, :3]
    out[..., :3, 3] = (al["s"] * (al["R"] @ c2w[..., :3, 3, None])[..., 0]) + al["t"]
    return out


def alignment_to_json(al: dict) -> dict:
    return {"mode": al["mode"], "s": float(al["s"]), "R": np.asarray(al["R"]).tolist(), "t": np.asarray(al["t"]).tolist()}
