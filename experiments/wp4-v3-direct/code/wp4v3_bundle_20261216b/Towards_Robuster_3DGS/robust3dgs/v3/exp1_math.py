"""Experiment 1: map transforms U/T/R/S estimated without GT, and the unaligned trajectory metrics (pure numpy, float64).

Frozen values (wp4-v3-direct/refine-logs/DECISIONS.md):
  E1  input = v2 export ``step-030000.npz``: P = ``c2w_metric_cv`` (final), X = ``c2w_input_metric_cv`` (input), paired by
      ``names``; unit checks: metric (both centre sets within 10 m of each other's mean), rotation blocks orthonormal
      (||R^T R - I||_F <= 1e-5), det in [1 - 1e-5, 1 + 1e-5], last row exactly (0, 0, 0, 1).
  E2  T: d_i = C(X_i) - C(P_i); Weiszfeld from the coordinate-wise median, distances floored at 1e-6 m, <= 50 iterations,
      stop when the update < 1e-6 m; A_T = (I, t).
      R: scale-free Kabsch of the centres P -> X; iteration 0 unweighted; r0 = residuals after it; delta =
      max(1.5 median(r0), 0.01 m) fixed; exactly 10 weighted refits, w = 1 (r <= delta) else delta / r with r from the
      previous fit; det correction diag(1, 1, sign det); det R = +1 asserted (1e-9).  n < 3 or sv2/sv1 < 1e-3 of the
      centred P centres -> R := T, flag ``R_fallback_T``.  A maps the map onto the input: A . P ~ X.
  E3  S: first training frame (index 0 of the time-ordered names); A_S = X_0 P_0^-1.  Implemented as its nearest rigid
      transform (R_S = proj_SO3(R_X0 R_P0^T), t_S = C(X_0) - R_S C(P_0)), so that every branch is exactly rigid (E4c);
      bitwise-equal X_0, P_0 -> A_S = I exactly (the deviation from X_0 inv(P_0) is recorded).
  E6  P == X bitwise (historical fixed): A_T = I and A_S = I bitwise, A_R within 1e-9 of I.
  S1  unaligned centre RMSE (cm) and mean rotation error (deg) of A.P vs G; RPE lag 1 / 10 (v2 definition, no alignment).
"""
from __future__ import annotations

import hashlib
import math
from typing import Dict, List, Tuple

import numpy as np

BRANCHES = ("U", "T", "R", "S")
EXPORT_KEYS = ("step", "refined", "c2w_scene_gl", "c2w_input_scene_gl", "pose_trans", "pose_rot", "names",
               "c2w_metric_cv", "c2w_input_metric_cv")                      # E1: the complete key list (no GT key)
EXPORT_NAME = "step-030000.npz"

ORTHO_TOL = 1e-5                 # E1
DET_TOL = 1e-5                   # E1
METRIC_SPREAD_M = 10.0           # E1
WEISZFELD_FLOOR_M = 1e-6         # E2
WEISZFELD_MAX_IT = 50            # E2
WEISZFELD_TOL_M = 1e-6           # E2
HUBER_K = 1.5                    # E2
HUBER_FLOOR_M = 0.01             # E2
HUBER_ITERS = 10                 # E2
COLLINEAR_SV_RATIO = 1e-3        # E2
DET_ASSERT_TOL = 1e-9            # E2
E6_R_TOL = 1e-9                  # E6 (rotation entries and translation in m)


class EstimatorInputError(RuntimeError):
    """An E1 unit check failed: stop, the coordinates are not read as expected."""


# ----------------------------------------------------------------------------------------------- helpers
def name_key(path) -> str:
    """'.../rgb/<ts>.png' -> 'rgb/<ts>.png' (as protocol.name_key)."""
    p = str(path).replace("\\", "/").rstrip("/").split("/")
    return "/".join(p[-2:])


def sha_text(lines: List[str]) -> str:
    """sha256 of the newline-joined lines (s00 inventory ``train_names_sha256``)."""
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def centres(M) -> np.ndarray:
    return np.asarray(M, dtype=np.float64)[:, :3, 3]


def proj_so3(M) -> np.ndarray:
    """nearest rotation (SVD with determinant fix)."""
    U, _, Vt = np.linalg.svd(np.asarray(M, dtype=np.float64))
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(U @ Vt)) or 1.0
    return U @ D @ Vt


def make_A(R, t) -> np.ndarray:
    A = np.eye(4)
    A[:3, :3] = R
    A[:3, 3] = t
    return A


def rigid_inverse(A) -> np.ndarray:
    """inverse of a rigid 4x4 [R t; 0 1] as [R^T, -R^T t] (exact for an orthonormal R up to round-off)."""
    A = np.asarray(A, dtype=np.float64)
    R, t = A[:3, :3], A[:3, 3]
    return make_A(R.T, -R.T @ t)


def apply_A(A, M) -> np.ndarray:
    """A . M_i for every pose (n, 4, 4)."""
    return np.einsum("ij,njk->nik", np.asarray(A, dtype=np.float64), np.asarray(M, dtype=np.float64))


def rot_angle(R) -> np.ndarray:
    """[..., 3, 3] -> angle (rad), stable for small angles (v2 geometry.rot_angle)."""
    R = np.asarray(R, dtype=np.float64)
    v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
    return np.arctan2(np.linalg.norm(v, axis=-1), (np.trace(R, axis1=-2, axis2=-1) - 1.0) / 2.0)


# ----------------------------------------------------------------------------------------------- E1 checks
def unit_checks(P, X) -> Dict:
    """E1 unit checks of the final (P) and input (X) poses; raises EstimatorInputError on any failure."""
    out = {}
    for lab, M in (("P", P), ("X", X)):
        M = np.asarray(M)
        if M.ndim != 3 or M.shape[1:] != (4, 4) or M.dtype != np.float64:
            raise EstimatorInputError("%s: expected float64 (n,4,4), got %s %s" % (lab, M.dtype, M.shape))
        if not np.isfinite(M).all():
            raise EstimatorInputError("%s: non-finite entries" % lab)
        last = M[:, 3, :]
        last_ok = bool((last == np.array([0.0, 0.0, 0.0, 1.0])).all())
        R = M[:, :3, :3]
        orth = np.linalg.norm(np.einsum("nji,njk->nik", R, R) - np.eye(3), axis=(1, 2))
        det = np.linalg.det(R)
        out[lab] = {"n": int(len(M)), "last_row_exact": last_ok, "orth_fro_max": float(orth.max()),
                    "det_min": float(det.min()), "det_max": float(det.max())}
        if not last_ok:
            raise EstimatorInputError("%s: last row is not exactly (0,0,0,1)" % lab)
        if orth.max() > ORTHO_TOL:
            raise EstimatorInputError("%s: rotation not orthonormal (%.3g > %g)" % (lab, orth.max(), ORTHO_TOL))
        if det.min() < 1 - DET_TOL or det.max() > 1 + DET_TOL:
            raise EstimatorInputError("%s: det outside [1-%g, 1+%g]" % (lab, DET_TOL, DET_TOL))
    if len(P) != len(X):
        raise EstimatorInputError("P and X differ in length")
    CP, CX = centres(P), centres(X)
    sp = float(np.linalg.norm(CP - CX.mean(0), axis=1).max())
    sx = float(np.linalg.norm(CX - CP.mean(0), axis=1).max())
    out["metric"] = {"max_dist_P_to_meanX_m": sp, "max_dist_X_to_meanP_m": sx, "limit_m": METRIC_SPREAD_M}
    if sp > METRIC_SPREAD_M or sx > METRIC_SPREAD_M:
        raise EstimatorInputError("centre sets not within %g m of each other's mean (metric check)" % METRIC_SPREAD_M)
    return out


# ----------------------------------------------------------------------------------------------- E2 / E3
def weiszfeld(d) -> Tuple[np.ndarray, Dict]:
    """geometric median of the rows of d (E2): start at the coordinate-wise median, distances floored at 1e-6 m,
    at most 50 iterations, stop when the update is below 1e-6 m."""
    d = np.asarray(d, dtype=np.float64)
    y = np.median(d, axis=0)
    it, step, conv = 0, float("nan"), False
    for it in range(1, WEISZFELD_MAX_IT + 1):
        r = np.maximum(np.linalg.norm(d - y, axis=1), WEISZFELD_FLOOR_M)
        w = 1.0 / r
        y_new = (w[:, None] * d).sum(0) / w.sum()
        step = float(np.linalg.norm(y_new - y))
        y = y_new
        if step < WEISZFELD_TOL_M:
            conv = True
            break
    return y, {"iterations": it, "last_update_m": step, "converged": conv}


def weighted_kabsch(Cp, Cx, w) -> Tuple[np.ndarray, np.ndarray]:
    """rotation R and translation t minimising sum w_i |R Cp_i + t - Cx_i|^2 (no scale, det correction)."""
    w = np.asarray(w, dtype=np.float64)
    W = w.sum()
    mp = (w[:, None] * Cp).sum(0) / W
    mx = (w[:, None] * Cx).sum(0) / W
    H = ((Cx - mx) * w[:, None]).T @ (Cp - mp) / W              # weighted cross-covariance (dst x src^T)
    U, _, Vt = np.linalg.svd(H)
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(U) * np.linalg.det(Vt)) or 1.0
    R = U @ D @ Vt
    return R, mx - R @ mp


def estimate_T(P, X) -> Tuple[np.ndarray, Dict]:
    t, info = weiszfeld(centres(X) - centres(P))
    return make_A(np.eye(3), t), info


def estimate_R(P, X, A_T=None) -> Tuple[np.ndarray, Dict]:
    """E2 robust rigid fit P -> X; falls back to T (n < 3, near-collinear centres)."""
    Cp, Cx = centres(P), centres(X)
    n = len(Cp)
    info = {"n": n}
    if n >= 3:
        sv = np.linalg.svd(Cp - Cp.mean(0), compute_uv=False)
        info["sv"] = [float(x) for x in sv]
        degenerate = not (sv[0] > 0 and sv[1] >= COLLINEAR_SV_RATIO * sv[0])
    else:
        degenerate = True
    if degenerate:
        if A_T is None:
            A_T, _ = estimate_T(P, X)
        info.update({"R_fallback_T": True, "reason": "n < 3" if n < 3 else "sv2/sv1 < %g" % COLLINEAR_SV_RATIO})
        return np.array(A_T, dtype=np.float64), info
    R, t = weighted_kabsch(Cp, Cx, np.ones(n))
    r = np.linalg.norm(Cp @ R.T + t - Cx, axis=1)
    delta = max(HUBER_K * float(np.median(r)), HUBER_FLOOR_M)
    info.update({"R_fallback_T": False, "r0_median_m": float(np.median(r)), "delta_m": delta})
    for _ in range(HUBER_ITERS):
        w = np.where(r <= delta, 1.0, delta / np.maximum(r, 1e-300))
        R, t = weighted_kabsch(Cp, Cx, w)
        r = np.linalg.norm(Cp @ R.T + t - Cx, axis=1)
    det = float(np.linalg.det(R))
    if abs(det - 1.0) > DET_ASSERT_TOL:
        raise AssertionError("det R = %r, not +1 within %g" % (det, DET_ASSERT_TOL))
    info.update({"refits": HUBER_ITERS, "det": det, "final_residual_median_m": float(np.median(r)),
                 "final_weight_min": float(np.where(r <= delta, 1.0, delta / np.maximum(r, 1e-300)).min()),
                 "n_downweighted": int((r > delta).sum())})
    return make_A(R, t), info


def estimate_S(P, X) -> Tuple[np.ndarray, Dict]:
    """E3 first training frame (index 0): A_S = X_0 P_0^-1 as a rigid transform."""
    P0, X0 = np.asarray(P, dtype=np.float64)[0], np.asarray(X, dtype=np.float64)[0]
    if np.array_equal(P0, X0):
        return np.eye(4), {"branch": "identity", "frame_index": 0, "dev_from_X0_invP0_max": 0.0}
    R = proj_so3(X0[:3, :3] @ P0[:3, :3].T)
    A = make_A(R, X0[:3, 3] - R @ P0[:3, 3])
    dev = float(np.abs(A - X0 @ np.linalg.inv(P0)).max())
    return A, {"branch": "rigid", "frame_index": 0, "dev_from_X0_invP0_max": dev}


def estimate_all(P, X) -> Tuple[Dict[str, np.ndarray], Dict[str, Dict]]:
    """the four branches U, T, R, S (E2, E3); U = I."""
    A_T, iT = estimate_T(P, X)
    A_R, iR = estimate_R(P, X, A_T)
    A_S, iS = estimate_S(P, X)
    return {"U": np.eye(4), "T": A_T, "R": A_R, "S": A_S}, {"U": {"branch": "identity"}, "T": iT, "R": iR, "S": iS}


def e6_check(A: Dict[str, np.ndarray]) -> Dict:
    """E6 (historical fixed, P == X bitwise): A_T and A_S bitwise identity, A_R within 1e-9 (rotation entries, metres)."""
    I = np.eye(4)
    rdev = float(np.abs(A["R"][:3, :3] - np.eye(3)).max())
    tdev = float(np.abs(A["R"][:3, 3]).max())
    out = {"A_T_bitwise_identity": A["T"].tobytes() == I.tobytes(),
           "A_S_bitwise_identity": A["S"].tobytes() == I.tobytes(),
           "A_U_bitwise_identity": A["U"].tobytes() == I.tobytes(),
           "A_R_rot_maxdev": rdev, "A_R_trans_maxdev_m": tdev, "tolerance": E6_R_TOL}
    out["pass"] = bool(out["A_T_bitwise_identity"] and out["A_S_bitwise_identity"] and out["A_U_bitwise_identity"]
                       and rdev <= E6_R_TOL and tdev <= E6_R_TOL)
    return out


# ----------------------------------------------------------------------------------------------- S1 metrics
def rpe_pairs(P, G, lag: int) -> Tuple[np.ndarray, np.ndarray]:
    """per-pair RPE errors (translation m, rotation deg) at index gap lag: E_i = (G_i^-1 G_i+lag)^-1 (P_i^-1 P_i+lag)."""
    P = np.asarray(P, dtype=np.float64)
    G = np.asarray(G, dtype=np.float64)
    n = len(P) - lag
    if n < 1:
        return np.zeros(0), np.zeros(0)
    dg = np.linalg.inv(G[:n]) @ G[lag:]
    dp = np.linalg.inv(P[:n]) @ P[lag:]
    E = np.linalg.inv(dg) @ dp
    return np.linalg.norm(E[:, :3, 3], axis=1), np.degrees(rot_angle(E[:, :3, :3]))


def unaligned_metrics(M, G) -> Dict:
    """S1: unaligned centre RMSE (cm), mean / RMS rotation error (deg), RPE lag 1 and 10 (cm / deg RMS)."""
    M = np.asarray(M, dtype=np.float64)
    G = np.asarray(G, dtype=np.float64)
    dC = np.linalg.norm(centres(M) - centres(G), axis=1)
    ang = np.degrees(rot_angle(np.einsum("nji,njk->nik", G[:, :3, :3], M[:, :3, :3])))
    out = {"centre_rmse_cm": float(np.sqrt((dC ** 2).mean())) * 100.0, "rot_err_mean_deg": float(ang.mean()),
           "rot_err_rms_deg": float(np.sqrt((ang ** 2).mean())), "n": int(len(M)),
           "first_frame_centre_err_cm": float(dC[0]) * 100.0, "first_frame_rot_err_deg": float(ang[0])}
    for lag in (1, 10):
        t, r = rpe_pairs(M, G, lag)
        out["rpe%d" % lag] = {"trans_rms_cm": float(np.sqrt((t ** 2).mean())) * 100.0 if len(t) else float("nan"),
                              "rot_rms_deg": float(np.sqrt((r ** 2).mean())) if len(r) else float("nan"), "n": int(len(t))}
    return out


def invariance_check(A, P, G) -> Dict:
    """E4c: pairwise centre distances and per-pair RPE (lag 1, 10) of A.P vs G equal those of P (max abs differences,
    metres and degrees)."""
    AP = apply_A(A, P)
    C0, C1 = centres(P), centres(AP)
    d0 = np.linalg.norm(C0[:, None] - C0[None], axis=2)
    d1 = np.linalg.norm(C1[:, None] - C1[None], axis=2)
    out = {"pairwise_centre_dist_maxdiff_m": float(np.abs(d1 - d0).max())}
    for lag in (1, 10):
        t0, r0 = rpe_pairs(P, G, lag)
        t1, r1 = rpe_pairs(AP, G, lag)
        out["rpe%d_trans_maxdiff_m" % lag] = float(np.abs(t1 - t0).max()) if len(t0) else 0.0
        out["rpe%d_rot_maxdiff_deg" % lag] = float(np.abs(r1 - r0).max()) if len(r0) else 0.0
    return out


def angle_deg(R) -> float:
    return float(math.degrees(rot_angle(np.asarray(R, dtype=np.float64)[None])[0]))
