#!/usr/bin/env python
"""WP2 v2 perturbation definitions (EXPERIMENT_PLAN §4.1-§4.4, §4.7 #2/#3), written for this workspace in s03 (2026-12-02).
Pure numpy (+ cv2 only through v2_common image io); no nerfstudio/gsplat. Poses are metric OpenCV c2w in the TUM world;
images are 8-bit sRGB RGB arrays; depth is the clean registered depth in metres.

Every function implements one row of the plan §4.2 table literally; the measured value l_hat (the x axis) is computed from
the produced inputs, not copied from the request. Known-answer tests: tests/test_offline.py.
"""
import math

import numpy as np

import v2_common as V

SQRT3 = math.sqrt(3.0)


# ======================================================================================= pose kinds (plan §4.2)
def up_axis(R_clean):
    """plan §4.2 drift_yaw: u = normalised mean of the GL y axis (= -OpenCV y column) of the clean training cameras"""
    u = -np.asarray(R_clean, dtype=np.float64)[:, :, 1].mean(0)
    nu = float(np.linalg.norm(u))
    if not (math.isfinite(nu) and nu > 1e-9):
        raise RuntimeError("up axis undefined (mean GL y axis has norm %r)" % nu)
    return u / nu


def path_length(C):
    """s_0 = 0, s_j = s_{j-1} + |C_j - C_{j-1}| (m)"""
    C = np.asarray(C, dtype=np.float64)
    s = np.zeros(len(C))
    for j in range(1, len(C)):
        s[j] = s[j - 1] + float(np.linalg.norm(C[j] - C[j - 1]))
    return s


def perturb_poses(kind, level, c2w_clean, z=None):
    """plan §4.2: returns (c2w_input (n,4,4) float64, per-frame dict). level in the kind's native unit.
    pose_rot   : r_j = (l_rad/sqrt3) z_j; R'_j = R_j Exp([r_j]x) (right-multiplied, camera frame); C' = C
    pose_trans : t_j = (l_m/sqrt3) z_j (world); C' = C + t; R' = R
    drift_scale: C'_j = C_0 + (1+eps)(C_j - C_0), eps = l/100; R' = R
    drift_yaw  : psi_j = psi_{j-1} + l (s_j - s_{j-1}) (deg, no wrap); R'_j = R_u(psi_j) R_j;
                 C'_0 = C_0, C'_j = C'_{j-1} + R_u(psi_j)(C_j - C_{j-1})
    drift_trans: WP4 v4 (FROZEN_RULES_v4_pose.md section 18): W_0 = 0, W_j = W_{j-1} + sqrt(d_j) z_j (d_j = |C_j - C_{j-1}|, world frame);
                 C' = C + a W with a = (l/100) / RMS_j |W_j| (RMS centre error = l cm); R' = R""" 
    P = np.asarray(c2w_clean, dtype=np.float64)
    n = len(P)
    R, C = P[:, :3, :3], P[:, :3, 3]
    Rn, Cn = R.copy(), C.copy()
    per = {}
    level = float(level)
    if kind == "pose_rot":
        assert z is not None and z.shape == (n, 3)
        r = (math.radians(level) / SQRT3) * z
        Rn = np.array([R[j] @ V.exp_so3(r[j]) for j in range(n)])
        per["r_rad"] = r
    elif kind == "pose_trans":
        assert z is not None and z.shape == (n, 3)
        t = (level / 100.0 / SQRT3) * z
        Cn = C + t
        per["t_m"] = t
    elif kind == "drift_scale":
        eps = level / 100.0
        Cn = C[0] + (1.0 + eps) * (C - C[0])
    elif kind == "drift_yaw":
        u = up_axis(R)
        s = path_length(C)
        psi = np.zeros(n)
        for j in range(1, n):
            psi[j] = psi[j - 1] + level * (s[j] - s[j - 1])
        Ru = [V.exp_so3(u * math.radians(psi[j])) for j in range(n)]
        Rn = np.array([Ru[j] @ R[j] for j in range(n)])
        Cn = np.zeros_like(C)
        Cn[0] = C[0]
        for j in range(1, n):
            Cn[j] = Cn[j - 1] + Ru[j] @ (C[j] - C[j - 1])
        per.update(u=u, s_m=s, psi_deg=psi)
    elif kind == "drift_trans":
        assert z is not None and z.shape == (n, 3)
        d = np.concatenate([[0.0], np.linalg.norm(np.diff(C, axis=0), axis=1)])
        W = np.cumsum(np.sqrt(d)[:, None] * z, axis=0)                   # d_0 = 0 -> W_0 = 0
        rms = math.sqrt(float((W * W).sum(1).mean()))
        a = (level / 100.0) / rms
        Cn = C + a * W
        per.update(walk_m=W, a=a)
    else:
        raise ValueError(kind)
    out = np.repeat(np.eye(4)[None], n, axis=0)
    out[:, :3, :3] = Rn
    out[:, :3, 3] = Cn
    return out, per


def recover_yaw(R_clean, R_in, u, s):
    """plan §4.2 drift_yaw measured value: W_j = R'_j R_j^T; psi_hat_0 = sang(W_0); psi_hat_j = psi_hat_{j-1} +
    sang(W_j W_{j-1}^T); kappa_hat = sum psi_hat_j s_j / sum s_j^2 (deg/m). Returns (kappa_hat, psi_hat_deg)."""
    W = np.einsum("nij,nkj->nik", np.asarray(R_in, dtype=np.float64), np.asarray(R_clean, dtype=np.float64))
    n = len(W)
    psi = np.zeros(n)
    psi[0] = V.sang(W[0], u)
    for j in range(1, n):
        psi[j] = psi[j - 1] + V.sang(W[j] @ W[j - 1].T, u)
    psi = np.degrees(psi)
    s = np.asarray(s, dtype=np.float64)
    den = float((s * s).sum())
    return (float((psi * s).sum() / den) if den > 0 else float("nan")), psi


def recover_yaw_wrapped_variant(R_clean, R_in, u, s):
    """NEGATIVE CONTROL ONLY (plan §4.7 #2): the historical bug = principal-value yaw per frame wrap(sang(W_j)) in
    (-180, 180] regressed directly. Never used for real data."""
    W = np.einsum("nij,nkj->nik", np.asarray(R_in, dtype=np.float64), np.asarray(R_clean, dtype=np.float64))
    psi = np.degrees([V.sang(Wj, u) for Wj in W])
    psi = np.where(psi <= -180.0, psi + 360.0, psi)               # principal value in (-180, 180] (plan §4.7 #2)
    s = np.asarray(s, dtype=np.float64)
    return float((psi * s).sum() / (s * s).sum()), psi


def measured_pose(kind, c2w_clean, c2w_in):
    """plan §4.2 'measured l_hat' column for the geometric kinds + per-kind extras (independent of the request)"""
    P = np.asarray(c2w_clean, dtype=np.float64)
    Q = np.asarray(c2w_in, dtype=np.float64)
    R, C, Rn, Cn = P[:, :3, :3], P[:, :3, 3], Q[:, :3, :3], Q[:, :3, 3]
    out = {}
    if kind == "pose_rot":
        ang = np.degrees(V.rot_angles(np.einsum("nji,njk->nik", R, Rn)))           # angle(R_j^T R'_j)
        out.update(l_hat=float(np.sqrt((ang ** 2).mean())), max_angle_deg=float(ang.max()), per_frame_angle_deg=ang)
    elif kind == "pose_trans":
        d = np.linalg.norm(Cn - C, axis=1) * 100.0
        out.update(l_hat=float(np.sqrt((d ** 2).mean())), max_cm=float(d.max()), per_frame_cm=d)
    elif kind == "drift_scale":
        c, _, _ = V.umeyama(C, Cn, with_scale=True)                                # src = clean, dst = input
        err = np.linalg.norm(Cn - C, axis=1) * 100.0
        out.update(l_hat=100.0 * (c - 1.0), umeyama_scale=c, path_m=path_length(C), pos_err_cm=err, end_err_cm=float(err[-1]))
    elif kind == "drift_yaw":
        u = up_axis(R)
        s = path_length(C)
        kap, psi = recover_yaw(R, Rn, u, s)
        err = np.linalg.norm(Cn - C, axis=1) * 100.0
        out.update(l_hat=kap, psi_hat_deg=psi, up_axis=u, path_m=s, pos_err_cm=err, end_err_cm=float(err[-1]))
    elif kind == "drift_trans":                                                     # WP4 v4 (FROZEN_RULES_v4_pose.md section 18)
        err = np.linalg.norm(Cn - C, axis=1) * 100.0
        out.update(l_hat=float(np.sqrt((err ** 2).mean())), max_cm=float(err.max()), path_m=path_length(C), pos_err_cm=err,
                   end_err_cm=float(err[-1]))
    else:
        raise ValueError(kind)
    return out


# ================================================================================ reprojection displacement d_bar
def dbar_frame(depth_m, c2w_clean, c2w_in, intr, grid=V.DBAR_GRID_PX):
    """plan §4.4 d_bar for one frame: pixels (8a, 8b) from (0,0) with clean depth in [0.1, 5.0] m, back-projected with the
    clean pose, projected with the input pose into the same frame; displacement |u' - u|; projected depth <= 0.1 m dropped
    (counted); points outside the image with depth > 0.1 m kept. Returns (mean or nan, n_valid_depth, n_kept, n_dropped)."""
    h, w = depth_m.shape
    vv, uu = np.meshgrid(np.arange(0, h, grid), np.arange(0, w, grid), indexing="ij")
    z = depth_m[vv, uu].astype(np.float64)
    m = (z >= V.DEPTH_MIN_M) & (z <= V.DEPTH_MAX_M)
    z, uu, vv = z[m], uu[m].astype(np.float64), vv[m].astype(np.float64)
    if len(z) == 0:
        return float("nan"), 0, 0, 0
    pc = np.stack([(uu - intr["cx"]) / intr["fx"] * z, (vv - intr["cy"]) / intr["fy"] * z, z], 1)
    Pw = pc @ c2w_clean[:3, :3].T + c2w_clean[:3, 3]
    q = (Pw - c2w_in[:3, 3]) @ c2w_in[:3, :3]
    keep = q[:, 2] > V.DBAR_MIN_PROJ_DEPTH_M
    n_drop = int((~keep).sum())
    q, uu, vv = q[keep], uu[keep], vv[keep]
    if len(q) == 0:
        return float("nan"), int(m.sum()), 0, n_drop
    u2 = intr["fx"] * q[:, 0] / q[:, 2] + intr["cx"]
    v2 = intr["fy"] * q[:, 1] / q[:, 2] + intr["cy"]
    d = np.hypot(u2 - uu, v2 - vv)
    return float(d.mean()), int(m.sum()), int(len(q)), n_drop


def dbar_frames(depths_m, c2w_clean, c2w_in, intr, strict=True):
    """mean over frames of the per-frame mean. strict: a frame without valid depth or kept points raises (plan §4.4)"""
    if not (len(depths_m) == len(c2w_clean) == len(c2w_in)) or len(depths_m) == 0:
        raise ValueError("d_bar: mismatched/empty inputs (%d depths, %d clean, %d input poses)" % (
            len(depths_m), len(c2w_clean), len(c2w_in)))
    per, n_drop = [], 0
    for d, a, b in zip(depths_m, c2w_clean, c2w_in):
        mu, nv, nk, nd = dbar_frame(d, a, b, intr)
        n_drop += nd
        if not math.isfinite(mu):
            if strict:
                raise RuntimeError("d_bar: frame without valid depth (%d) or kept points (%d)" % (nv, nk))
        per.append(mu)
    per = np.array(per)
    fin = np.isfinite(per)
    return {"d_bar_px": float(per[fin].mean()) if fin.any() else float("nan"), "per_frame_px": per,
            "n_frames_nan": int((~fin).sum()), "n_dropped_proj_depth": n_drop}


def gbar(imgs_u8):
    """plan §4.4: Y = 0.299R + 0.587G + 0.114B (8-bit clean), interior central differences, frame mean, mean of frames"""
    vals = []
    for im in imgs_u8:
        Y = np.asarray(im, dtype=np.float64) @ np.array([0.299, 0.587, 0.114])
        gx = (Y[1:-1, 2:] - Y[1:-1, :-2]) / 2.0
        gy = (Y[2:, 1:-1] - Y[:-2, 1:-1]) / 2.0
        vals.append(float(np.sqrt(gx ** 2 + gy ** 2).mean()))
    return float(np.mean(vals)), vals


# ============================================================================================= image kinds
def exposure_apply(img_u8, g):
    """plan §4.2 exposure: L' = 2^g L (linear light), clip [0,1], sRGB encode (rint). Returns (out, new_clip, base)"""
    L = V.srgb_decode_u8(img_u8)
    L2 = (2.0 ** float(g)) * L
    new_clip = int(((L2 > 1.0) & (L < 1.0)).sum())
    base = int((L < 1.0).sum())
    return V.srgb_encode_u8(np.clip(L2, 0.0, 1.0)), new_clip, base


# DECISIONS S03-5: g_hat (record-only statistic, plan §4.2 "estimated from the image") uses the mid-tone values whose 8-bit
# value lies in [16, 239] in BOTH the clean and the output image (per value, per channel); it never schedules or gates.
EXPO_MIDTONE = (16, 239)


def estimate_gain(clean_u8, out_u8):
    """g_hat = median log2(L_out / L_clean) over mid-tone values (both 8-bit values in [16, 239]); nan if none"""
    a = np.asarray(clean_u8)
    b = np.asarray(out_u8)
    m = (a >= EXPO_MIDTONE[0]) & (a <= EXPO_MIDTONE[1]) & (b >= EXPO_MIDTONE[0]) & (b <= EXPO_MIDTONE[1])
    if not m.any():
        return float("nan"), 0
    r = np.log2(V.srgb_decode_u8(b[m]) / V.srgb_decode_u8(a[m]))
    return float(np.median(r)), int(m.sum())


def noise_apply(img_u8, level, z):
    """plan §4.2 noise: I' = clip(rint(I + l z), 0, 255); clipped = values with I + l z < -0.5 or >= 255.5"""
    v = np.asarray(img_u8, dtype=np.float64) + float(level) * z
    n_clip = int(((v < -0.5) | (v >= 255.5)).sum())
    return np.clip(np.rint(v), 0, 255).astype(np.uint8), n_clip


# ============================================================================================ blur (plan §4.3)
def quat_to_rot_batch(q):
    """(m,4) xyzw (normalised here) -> (m,3,3); same formula as tum_lib.quat_to_rot"""
    q = np.asarray(q, dtype=np.float64)
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    x, y, z, w = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    return np.stack([
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
        np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
        np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], 1)


class Trajectory:
    """groundtruth.txt motion-capture trajectory: translation linear, rotation SLERP; queries outside [t_first, t_last]
    are clamped to the end points and counted (plan §4.3)."""

    def __init__(self, rows):
        self.t = np.array([r[0] for r in rows], dtype=np.float64)
        if not np.all(np.diff(self.t) > 0):
            raise RuntimeError("groundtruth timestamps not strictly increasing")
        vals = np.array([[float(x) for x in r[2][:7]] for r in rows], dtype=np.float64)
        self.p = vals[:, :3]
        q = vals[:, 3:7]
        self.q = q / np.linalg.norm(q, axis=1, keepdims=True)

    def poses(self, times):
        times = np.atleast_1d(np.asarray(times, dtype=np.float64))
        n_clamp = int(((times < self.t[0]) | (times > self.t[-1])).sum())
        tt = np.clip(times, self.t[0], self.t[-1])
        i = np.clip(np.searchsorted(self.t, tt, side="right") - 1, 0, len(self.t) - 2)
        a = (tt - self.t[i]) / (self.t[i + 1] - self.t[i])
        C = self.p[i] + a[:, None] * (self.p[i + 1] - self.p[i])
        q0, q1 = self.q[i], self.q[i + 1].copy()
        dot = (q0 * q1).sum(1)
        q1[dot < 0] *= -1
        dot = np.abs(dot)
        th = np.arccos(np.clip(dot, -1.0, 1.0))
        sth = np.sin(th)
        small = sth < 1e-9
        w0 = np.where(small, 1.0 - a, np.sin((1.0 - a) * th) / np.where(small, 1.0, sth))
        w1 = np.where(small, a, np.sin(a * th) / np.where(small, 1.0, sth))
        q = w0[:, None] * q0 + w1[:, None] * q1
        return quat_to_rot_batch(q), C, n_clamp


def traj_rel_fn(traj, t0):
    """relative poses P_m = P(t0)^-1 P(t0 + dt_m) as (R_rel (m,3,3), t_rel (m,3), n_clamped); dt relative to t0 (s).
    Returns (rel, n_clamped_t0) — the caller adds n_clamped_t0 to the frame's clamp count."""
    R0, C0, nc0 = traj.poses([t0])
    R0, C0 = R0[0], C0[0]

    def rel(dts):
        R, C, nc = traj.poses(t0 + np.asarray(dts, dtype=np.float64))
        Rr = np.einsum("ji,njk->nik", R0, R)                  # R0^T R_m
        tr = (C - C0) @ R0                                    # R0^T (C_m - C0)
        return Rr, tr, nc
    return rel, nc0


def blur_apply(img_u8, depth_m, intr, rel_fn, tau, M_override=None):
    """plan §4.3 forward-flow blur. rel_fn(times_rel) -> (R_rel, t_rel, n_clamped) with times relative to t0 (s).
    Returns (out_u8, stats). Raises if the frame has no valid depth."""
    H, W = depth_m.shape
    if H < 2 or W < 2 or tuple(np.shape(img_u8)[:2]) != (H, W):
        raise ValueError("blur: image/depth shape mismatch or smaller than 2x2")
    if not (math.isfinite(float(tau)) and tau >= 0):
        raise ValueError("blur: tau must be finite and >= 0")
    D = np.asarray(depth_m, dtype=np.float64)
    valid = (D >= V.DEPTH_MIN_M) & (D <= V.DEPTH_MAX_M)
    if not valid.any():
        raise RuntimeError("blur: frame without valid depth")
    med = float(np.median(D[valid]))
    Df = np.where(valid, D, med).reshape(-1)
    ys, xs = np.mgrid[0:H, 0:W]
    xs = xs.reshape(-1).astype(np.float64)
    ys = ys.reshape(-1).astype(np.float64)
    X0 = np.stack([(xs - intr["cx"]) / intr["fx"] * Df, (ys - intr["cy"]) / intr["fy"] * Df, Df], 1)
    N = H * W
    fx, fy, cx, cy = intr["fx"], intr["fy"], intr["cx"], intr["cy"]

    def project(Rr, tr):
        q = (X0 - tr) @ Rr                                     # = Rr^T (X0 - tr): point in the camera at t_m
        z = q[:, 2]
        with np.errstate(divide="ignore", invalid="ignore"):
            u = fx * q[:, 0] / z + cx
            v = fy * q[:, 1] / z + cy
        ok = (z > 0) & (u >= 0) & (u <= W - 1) & (v >= 0) & (v <= H - 1)
        return u, v, ok

    n_clamped = 0
    Re, te, nc = rel_fn(np.array([-tau / 2.0, tau / 2.0]))
    n_clamped += nc
    ua, va, oka = project(Re[0], te[0])
    ub, vb, okb = project(Re[1], te[1])
    both = oka & okb
    blen = np.hypot(ub[both] - ua[both], vb[both] - va[both])
    if len(blen):
        p99 = float(np.percentile(blen, 99))
        M = int(min(max(math.ceil(2.0 * p99), V.BLUR_M_MIN), V.BLUR_M_MAX))
        bl_mean, bl_p90 = float(blen.mean()), float(np.percentile(blen, 90))
        n_empty_endpoint_set = 0
    else:
        p99 = bl_mean = bl_p90 = float("nan")
        M = V.BLUR_M_MIN
        n_empty_endpoint_set = 1
    if M_override is not None:                                 # offline fixtures only
        M = int(M_override)
    L = V.srgb_decode_u8(img_u8).reshape(N, 3)
    acc = np.zeros((N, 3))
    cnt = np.zeros(N, dtype=np.int64)
    times = -tau / 2.0 + tau * (np.arange(M) + 0.5) / M
    Rm, tm, nc = rel_fn(times)
    n_clamped += nc
    n_valid_total = 0
    for m in range(M):
        u, v, ok = project(Rm[m], tm[m])
        n_valid_total += int(ok.sum())
        u, v = u[ok], v[ok]
        x0 = np.minimum(np.floor(u).astype(np.int64), W - 2)
        y0 = np.minimum(np.floor(v).astype(np.int64), H - 2)
        wx = (u - x0)[:, None]
        wy = (v - y0)[:, None]
        i00 = y0 * W + x0
        val = ((1 - wx) * (1 - wy) * L[i00] + wx * (1 - wy) * L[i00 + 1] + (1 - wx) * wy * L[i00 + W] + wx * wy * L[i00 + W + 1])
        acc[ok] += val
        cnt[ok] += 1
    has = cnt > 0
    B = L.copy()
    B[has] = acc[has] / cnt[has][:, None]
    out = V.srgb_encode_u8(B.reshape(H, W, 3))
    st = {"M": M, "p99_endpoint_blur_px": p99, "mean_endpoint_blur_px": bl_mean, "p90_endpoint_blur_px": bl_p90,
          "n_endpoint_valid_px": int(both.sum()), "endpoint_set_empty": n_empty_endpoint_set,
          "projection_coverage": n_valid_total / float(N * M), "source_depth_valid_frac": float(valid.mean()),
          "n_depth_replaced": int((~valid).sum()), "n_px_no_valid_sample": int((~has).sum()),
          "n_time_clamped": n_clamped}
    return out, st


def blur_coverage_wrong_variant(stats):
    """NEGATIVE CONTROL ONLY (plan §4.7 #3): the historical bug reports the source-depth validity as coverage"""
    return stats["source_depth_valid_frac"]


# ================================================================================================== stride
def stride_keep(n, s, k):
    """plan §4.2 stride: keep training positions p = 0..n-1 with p = k (mod s)"""
    return [p for p in range(n) if p % int(s) == int(k) % int(s)]


def stride_stats(c2w_train, keep):
    P = np.asarray(c2w_train, dtype=np.float64)[keep]
    if len(P) < 2:
        return {"n_kept": len(P), "kept_positions": list(keep)}
    d = np.linalg.norm(np.diff(P[:, :3, 3], axis=0), axis=1) * 100.0
    a = np.degrees(V.rot_angles(np.einsum("nji,njk->nik", P[:-1, :3, :3], P[1:, :3, :3])))
    return {"n_kept": len(P), "kept_positions": list(keep), "mean_spacing_cm": float(d.mean()), "max_spacing_cm": float(d.max()),
            "mean_adjacent_rot_deg": float(a.mean())}
