#!/usr/bin/env python
"""WP2 pure functions for the training-pose jitter (EXPERIMENT_PLAN §2, frozen 2026-12-01; §13 item 1).
Written for this workspace (no file copied). numpy only: no nerfstudio, no torch, no GPU, no file I/O.

Conventions (plan §2):
  * poses: c2w in the TUM world frame (metres), OpenCV camera axes (x right, y down, z forward), 4x4 float64.
  * isotropic Gaussian per training frame: z_i ~ N(0, I3), z = default_rng(seed).standard_normal((217, 3)) float64,
    seed(family, draw) = 20261201 + 100000*f + draw, f = 1 (rot) / 2 (trn), draw in {0,1,2}  (common random numbers:
    the same z for every level of a (family, draw); only the scale changes).
  * nominal level l = RMS magnitude sqrt(E|v|^2); per-axis sigma = l / sqrt(3).
      rot: r_i = (l_deg*pi/180 / sqrt3) z_i [rad], R_i' = R_i Exp([r_i]x) (camera-frame right multiplication), C_i' = C_i
      trn: t_i = (l_cm/100 / sqrt3) z_i [m],     C_i' = C_i + t_i (world frame),                         R_i' = R_i
  * family "zero" (E0): no random numbers at all; z = 0, vec = 0, seed = -1 (recorded as "none").
"""
import math

import numpy as np

SEED_BASE = 20261201
FAMILY_CODE = {"rot": 1, "trn": 2}
FAMILY_UNIT = {"rot": "deg", "trn": "cm", "zero": "none"}
VEC_UNIT = {"rot": "rad (axis-angle, OpenCV camera frame)", "trn": "m (world frame)", "zero": "none"}
N_TRAIN = 217
DRAWS = (0, 1, 2)
SQRT3 = math.sqrt(3.0)
# plan §2.4 derived pixel displacement
DPX_STRIDE = 8
DPX_DMIN_M, DPX_DMAX_M = 0.1, 5.0
DPX_MIN_PROJ_DEPTH_M = 0.1          # projected depth <= this -> dropped and counted
# plan §10.2 P05
P05_ANGLE_TOL_RAD = 1e-9
P05_ROT_CENTRE_TOL_M = 1e-9
P05_TRN_TOL_M = 1e-12
P05_RMS_RATIO_RANGE = (0.85, 1.15)


# ------------------------------------------------------------------------------------------------ seeds / z
def seed_for(family, draw):
    if family not in FAMILY_CODE:
        raise ValueError("family %r has no seed (zero family uses no random numbers)" % (family,))
    if draw not in DRAWS:
        raise ValueError("draw %r not in %s" % (draw, DRAWS))
    return SEED_BASE + 100000 * FAMILY_CODE[family] + int(draw)


def draw_z(family, draw, n=N_TRAIN):
    """(n, 3) float64 standard normal from the frozen seed; zero family -> zeros (no generator used)"""
    if family == "zero":
        return np.zeros((n, 3), dtype=np.float64)
    return np.random.default_rng(seed_for(family, draw)).standard_normal((n, 3))


def level_si(family, level):
    """nominal level in its plan unit (deg / cm) -> SI (rad / m)"""
    if family == "rot":
        return float(level) * math.pi / 180.0
    if family == "trn":
        return float(level) / 100.0
    if family == "zero":
        if float(level) != 0.0:
            raise ValueError("zero family needs level 0")
        return 0.0
    raise ValueError("unknown family %r" % (family,))


def sigma_per_axis_si(family, level):
    return level_si(family, level) / SQRT3


def noise_vec(family, level, z):
    """vec = (l_si / sqrt3) * z, float64 (rad axis-angle for rot, m for trn); zero family -> zeros"""
    z = np.asarray(z, dtype=np.float64)
    if family == "zero":
        return np.zeros_like(z)
    return sigma_per_axis_si(family, level) * z


# ------------------------------------------------------------------------------------------------ rotations
def skew(r):
    x, y, z = (float(v) for v in r)
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])


def rodrigues(r):
    """Exp([r]x) for an axis-angle vector r (rad), float64. Exp(0) = I exactly. Requires |r| < pi (plan §2.2)."""
    r = np.asarray(r, dtype=np.float64)
    th = float(np.linalg.norm(r))
    if not th < math.pi:
        raise ValueError("rotation angle %.6g rad is not < pi" % th)
    if th == 0.0:
        return np.eye(3)
    K = skew(r / th)
    return np.eye(3) + math.sin(th) * K + (1.0 - math.cos(th)) * (K @ K)


def rot_angle(R):
    """rotation angle of R in [0, pi], numerically accurate for small angles (atan2 of the skew part and the trace)"""
    R = np.asarray(R, dtype=np.float64)
    s = 0.5 * math.sqrt((R[2, 1] - R[1, 2]) ** 2 + (R[0, 2] - R[2, 0]) ** 2 + (R[1, 0] - R[0, 1]) ** 2)
    c = 0.5 * (np.trace(R) - 1.0)
    return math.atan2(s, c)


# ------------------------------------------------------------------------------------------------ perturbation
def perturb(c2w_cv_clean, family, vec):
    """c2w_cv_clean (N,4,4) float64 OpenCV c2w, vec (N,3) -> c2w_cv_pert (N,4,4) float64 (plan §2.2/§2.3).
    zero: exact copy. rot: R' = R @ Exp(r), C' = C (copied). trn: R' = R (copied), C' = C + t."""
    P = np.array(c2w_cv_clean, dtype=np.float64, copy=True)
    vec = np.asarray(vec, dtype=np.float64)
    if P.ndim != 3 or P.shape[1:] != (4, 4) or vec.shape != (P.shape[0], 3):
        raise ValueError("shapes %s / %s" % (P.shape, vec.shape))
    if family == "zero":
        if np.any(vec != 0):
            raise ValueError("zero family with a non-zero vec")
        return P
    for i in range(P.shape[0]):
        if family == "rot":
            P[i, :3, :3] = P[i, :3, :3] @ rodrigues(vec[i])
        elif family == "trn":
            P[i, :3, 3] = P[i, :3, 3] + vec[i]
        else:
            raise ValueError("unknown family %r" % (family,))
    return P


# ------------------------------------------------------------------------------------------------ naming
def level_str(level):
    """3 significant digits, '.' -> 'p' (plan §6 naming): 0.125 -> '0p125', 16 -> '16', 0.354 -> '0p354'"""
    s = "%.3g" % float(level)
    if "e" in s or float(level) <= 0:
        raise ValueError("level %r cannot be named" % (level,))
    return s.replace(".", "p")


def run_name(family, level, draw, init=False):
    if family == "zero":
        if init:
            raise ValueError("no INIT variant of E0")
        return "E0"
    if family not in FAMILY_CODE or draw not in DRAWS:
        raise ValueError("bad family/draw %r %r" % (family, draw))
    ls = level_str(level)
    if float(ls.replace("p", ".")) != float(level):
        raise ValueError("level %r is not exactly representable with 3 significant digits (%s)" % (level, ls))
    return "%s%s_%s%s_d%d" % ("init_" if init else "", family, ls, FAMILY_UNIT[family], draw)


def parse_run(name):
    """'E0' | '[init_]{rot|trn}_<level><deg|cm>_d<draw>' -> dict(family, level, draw, init). Raises on anything else."""
    import re
    if name == "E0":
        return {"family": "zero", "level": 0.0, "draw": 0, "init": False, "unit": "none"}
    m = re.fullmatch(r"(init_)?(rot|trn)_([0-9]+(?:p[0-9]+)?)(deg|cm)_d([0-9])", name)
    if not m:
        raise ValueError("run name %r does not follow the plan §6 naming" % (name,))
    init, fam, ls, unit, d = m.groups()
    if unit != FAMILY_UNIT[fam]:
        raise ValueError("unit %s does not belong to family %s" % (unit, fam))
    level, draw = float(ls.replace("p", ".")), int(d)
    if run_name(fam, level, draw, bool(init)) != name:
        raise ValueError("run name %r is not canonical (expected %s)" % (name, run_name(fam, level, draw, bool(init))))
    if fam == "rot" and not level < 180.0:
        raise ValueError("rotation level must be < 180 deg")
    return {"family": fam, "level": level, "draw": draw, "init": bool(init), "unit": unit}


# ------------------------------------------------------------------------------------------------ d_px (§2.4)
def backproject_grid(depth_m, intr, stride=DPX_STRIDE, dmin=DPX_DMIN_M, dmax=DPX_DMAX_M):
    """pixels (u, v) = (stride*a, stride*b) from (0, 0), no +0.5; keep dmin <= depth <= dmax (NaN/0 invalid);
    -> camera-frame points (OpenCV) (M,3), u (M,), v (M,)"""
    h, w = depth_m.shape
    vv, uu = np.meshgrid(np.arange(0, h, stride), np.arange(0, w, stride), indexing="ij")
    z = np.asarray(depth_m, dtype=np.float64)[vv, uu]
    m = (z >= dmin) & (z <= dmax)
    z, uu, vv = z[m], uu[m].astype(np.float64), vv[m].astype(np.float64)
    x = (uu - intr["cx"]) / intr["fx"] * z
    y = (vv - intr["cy"]) / intr["fy"] * z
    return np.stack([x, y, z], axis=1), uu, vv


def frame_dpx(depth_m, c2w_clean, c2w_pert, intr):
    """one frame: back-project with the CLEAN pose, project with the PERTURBED pose (both OpenCV c2w).
    -> dict(n_points, n_dropped, mean, median) [px]; points with projected depth <= 0.1 m are dropped (counted),
    points outside the image but in front are kept."""
    pc, u, v = backproject_grid(depth_m, intr)
    Rc, tc = c2w_clean[:3, :3], c2w_clean[:3, 3]
    X = pc @ Rc.T + tc
    Rp, tp = c2w_pert[:3, :3], c2w_pert[:3, 3]
    q = (X - tp) @ Rp                       # = Rp^T (X - tp)
    keep = q[:, 2] > DPX_MIN_PROJ_DEPTH_M
    q, u, v = q[keep], u[keep], v[keep]
    u2 = intr["fx"] * q[:, 0] / q[:, 2] + intr["cx"]
    v2 = intr["fy"] * q[:, 1] / q[:, 2] + intr["cy"]
    d = np.hypot(u2 - u, v2 - v)
    return {"n_points": int(len(d)), "n_dropped": int((~keep).sum()),
            "mean": float(d.mean()) if len(d) else float("nan"), "median": float(np.median(d)) if len(d) else float("nan")}


def dpx_over_frames(depths_m, c2w_clean, c2w_pert, intr):
    """plan §2.4: frame mean, then mean over frames (d_px_mean); mean of frame medians (d_px_median).
    Frames without any kept point are excluded and counted."""
    per = [frame_dpx(d, c, p, intr) for d, c, p in zip(depths_m, c2w_clean, c2w_pert)]
    good = [f for f in per if f["n_points"] > 0]
    return {"d_px_mean": float(np.mean([f["mean"] for f in good])) if good else float("nan"),
            "d_px_median": float(np.mean([f["median"] for f in good])) if good else float("nan"),
            "n_frames": len(per), "n_frames_without_points": len(per) - len(good),
            "n_points_total": int(sum(f["n_points"] for f in per)), "n_dropped_total": int(sum(f["n_dropped"] for f in per)),
            "stride": DPX_STRIDE, "depth_range_m": [DPX_DMIN_M, DPX_DMAX_M], "min_projected_depth_m": DPX_MIN_PROJ_DEPTH_M}


# ------------------------------------------------------------------------------------------------ statistics (§2.5)
def _stats(x):
    x = np.asarray(x, dtype=np.float64)
    return {"rms": float(np.sqrt(np.mean(x ** 2))), "mean": float(np.mean(x)), "median": float(np.median(x)),
            "p95": float(np.percentile(x, 95)), "max": float(np.max(x)), "min": float(np.min(x))}


def per_frame_measured(family, c2w_clean, c2w_pert):
    """recomputed from the poses themselves: rotation angle of R^T R' [rad] and centre displacement [m] per frame"""
    ang = np.array([rot_angle(c[:3, :3].T @ p[:3, :3]) for c, p in zip(c2w_clean, c2w_pert)])
    disp = np.array([np.linalg.norm(p[:3, 3] - c[:3, 3]) for c, p in zip(c2w_clean, c2w_pert)])
    return ang, disp


def p05_check(family, level, vec, c2w_clean, c2w_pert):
    """plan §10.2 P05 -> dict with 'ok' and the measured errors"""
    vec = np.asarray(vec, dtype=np.float64)
    ang, disp = per_frame_measured(family, c2w_clean, c2w_pert)
    res = {"family": family}
    norms = np.linalg.norm(vec, axis=1)
    res["all_norms_lt_pi"] = bool(np.all(norms < math.pi))
    if family == "rot":
        res["max_abs_angle_minus_norm_rad"] = float(np.max(np.abs(ang - norms)))
        res["max_centre_displacement_m"] = float(np.max(disp))
        ok = res["max_abs_angle_minus_norm_rad"] <= P05_ANGLE_TOL_RAD and res["max_centre_displacement_m"] <= P05_ROT_CENTRE_TOL_M
        meas = ang * 180.0 / math.pi
    elif family == "trn":
        res["rotation_bitwise_unchanged"] = bool(all(np.array_equal(c[:3, :3], p[:3, :3]) for c, p in zip(c2w_clean, c2w_pert)))
        res["max_abs_displacement_minus_t_m"] = float(np.max(np.linalg.norm(
            np.array([p[:3, 3] - c[:3, 3] for c, p in zip(c2w_clean, c2w_pert)]) - vec, axis=1)))
        ok = res["rotation_bitwise_unchanged"] and res["max_abs_displacement_minus_t_m"] <= P05_TRN_TOL_M
        meas = disp * 100.0
    elif family == "zero":
        res["not_applicable"] = "E0 is covered by P04"
        return dict(res, ok=True)
    else:
        raise ValueError(family)
    rms = float(np.sqrt(np.mean(meas ** 2)))
    res["measured_rms"] = rms
    res["rms_over_nominal"] = rms / float(level)
    res["rms_ratio_range"] = list(P05_RMS_RATIO_RANGE)
    res["rms_ratio_ok"] = P05_RMS_RATIO_RANGE[0] <= res["rms_over_nominal"] <= P05_RMS_RATIO_RANGE[1]
    res["ok"] = bool(ok and res["all_norms_lt_pi"] and res["rms_ratio_ok"])
    return res


def noise_stats(family, level, draw, seed, vec, c2w_clean, c2w_pert, dpx):
    """plan §2.5 -> JSON-able dict"""
    vec = np.asarray(vec, dtype=np.float64)
    out = {"family": family, "level_nominal": float(level), "unit": FAMILY_UNIT[family], "draw": int(draw),
           "seed": int(seed), "n_frames": int(len(vec)),
           "sigma_per_axis": (float(level) / SQRT3) if family != "zero" else 0.0,
           "sigma_per_axis_si": sigma_per_axis_si(family, level) if family != "zero" else 0.0,
           "definition": "level = nominal RMS of |v| (plan §2.1); sigma per axis = level/sqrt(3)"}
    ang, disp = per_frame_measured(family, c2w_clean, c2w_pert)
    if family == "rot":
        mag = np.linalg.norm(vec, axis=1) * 180.0 / math.pi
        world = np.array([c[:3, :3] @ r for c, r in zip(c2w_clean, vec)]) * 180.0 / math.pi
        out["measured_deg"] = _stats(mag)
        out["mean_vector_world_deg"] = world.mean(0).tolist()
        out["mean_vector_world_norm_deg"] = float(np.linalg.norm(world.mean(0)))
        out["consistency_max_abs_angle_from_poses_minus_norm_rad"] = float(np.max(np.abs(ang - np.linalg.norm(vec, axis=1))))
        out["consistency_max_centre_displacement_m"] = float(np.max(disp))
    elif family == "trn":
        mag = np.linalg.norm(vec, axis=1) * 100.0
        out["measured_cm"] = _stats(mag)
        out["axis_rms_cm"] = (np.sqrt(np.mean((vec * 100.0) ** 2, axis=0))).tolist()
        out["mean_vector_world_cm"] = (vec.mean(0) * 100.0).tolist()
        out["mean_vector_world_norm_cm"] = float(np.linalg.norm(vec.mean(0)) * 100.0)
        out["consistency_max_abs_displacement_minus_t_m"] = float(np.max(np.linalg.norm(
            np.array([p[:3, 3] - c[:3, 3] for c, p in zip(c2w_clean, c2w_pert)]) - vec, axis=1)))
        out["consistency_max_rotation_angle_rad"] = float(np.max(ang))
    else:
        out["measured"] = {"max_abs_vec": float(np.max(np.abs(vec))), "max_angle_rad": float(np.max(ang)),
                           "max_displacement_m": float(np.max(disp))}
    if family != "zero":
        rms = out["measured_deg" if family == "rot" else "measured_cm"]["rms"]
        out["measured_rms_over_nominal"] = rms / float(level)
    out["d_px"] = dpx
    return out
