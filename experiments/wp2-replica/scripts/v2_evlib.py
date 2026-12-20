#!/usr/bin/env python
"""WP2 v2 part B (s04) evaluation helpers that need no GPU (EXPERIMENT_PLAN §3.3 depth metrics, §5.1 aligned held-out
cameras, §5.4 pose export conversion, §8.3 clean-check quantities). numpy (+ cv2 for phase correlation); the evaluator
s04_30_evaluate.py calls these on GPU outputs moved to the CPU. Written in s04 (2026-12-02).

Conventions (plan §2.4): metric world = TUM world, OpenCV c2w (metres). Scene c2w (nerfstudio, OpenGL) of a metric pose G:
  G_gl = G @ diag(1,-1,-1,1);  S = T34 @ G_gl (T = norm.json 3x4 float32, applied in float32 like the condition builder);
  scene translation *= s (dataparser --scale-factor s, orientation/center 'none').
Inverse (export, §5.4): R_w = R_T^T R_sc, C_w = R_T^T (C_sc / s - t_T), then GL -> CV (right-multiply diag(1,-1,-1)).
"""
import math

import numpy as np

import v2_common as V

DEPTH_ACC_MIN = 0.5               # plan §3.3: supported pixel needs accumulation >= 0.5
CLEAN_SHIFT_MAX_PX = 3.0          # plan §8.3
CLEAN_DEPTH_RATIO = (0.95, 1.05)  # plan §8.3
CLEAN_PSNR_MIN = 15.0             # plan §8.3
CLEAN_COV_MIN = 0.5               # plan §8.3
EXPORT_TOL_SCENE = 1e-5           # plan §5.4 export vs pose_adjustment recompute (scene units)
ROUNDTRIP_TOL_M = 1e-6            # plan §5.4 zero offsets / round trip (metres)
CAMERA_TOL_SCENE = 1e-6           # A = I: our held-out camera = dataparser camera (plan §2.4 N1 tolerance)


# ======================================================================================= depth (§3.3)
def depth_metrics(pred_m, gt_m, acc):
    """plan §3.3: reference = GT finite and > 0; supported = reference & pred finite & acc >= 0.5.
    MAE, RMSE (m), AbsRel = mean(|p-g|/g) on supported pixels; coverage = supported / reference (NaN if no reference
    pixel); no supported pixel -> MAE/RMSE/AbsRel NaN (counted by the caller, never 0)."""
    p = np.asarray(pred_m, dtype=np.float64)
    g = np.asarray(gt_m, dtype=np.float64)
    a = np.asarray(acc, dtype=np.float64)
    if not (p.shape == g.shape == a.shape):
        raise ValueError("shape mismatch %s %s %s" % (p.shape, g.shape, a.shape))
    ref = np.isfinite(g) & (g > 0)
    sup = ref & np.isfinite(p) & np.isfinite(a) & (a >= DEPTH_ACC_MIN)
    n_ref, n_sup = int(ref.sum()), int(sup.sum())
    cov = n_sup / n_ref if n_ref else float("nan")
    if n_sup == 0:
        return {"mae": float("nan"), "rmse": float("nan"), "absrel": float("nan"), "cov": cov, "n_ref": n_ref,
                "n_sup": 0, "ratio_median": float("nan")}
    d = p[sup] - g[sup]
    return {"mae": float(np.mean(np.abs(d))), "rmse": float(np.sqrt(np.mean(d * d))),
            "absrel": float(np.mean(np.abs(d) / g[sup])), "cov": cov, "n_ref": n_ref, "n_sup": n_sup,
            "ratio_median": float(np.median(p[sup] / g[sup]))}


def depth_ratios(pred_m, gt_m, acc):
    """pred/GT on supported pixels (for the pooled median of the clean check, plan §8.3), float32 to bound memory"""
    p = np.asarray(pred_m, dtype=np.float64)
    g = np.asarray(gt_m, dtype=np.float64)
    a = np.asarray(acc, dtype=np.float64)
    sup = np.isfinite(g) & (g > 0) & np.isfinite(p) & np.isfinite(a) & (a >= DEPTH_ACC_MIN)
    return (p[sup] / g[sup]).astype(np.float32)


def gt_depth_m(depth_u16):
    """TUM depth PNG (uint16, 5000 = 1 m; 0 = no measurement) -> metres float64 (0 stays 0 = not a reference pixel)"""
    return np.asarray(depth_u16, dtype=np.float64) / V.DEPTH_PNG_PER_METRE


# ================================================================================ clean check (§8.3)
def luma(rgb):
    x = np.asarray(rgb, dtype=np.float64)
    if x.max() <= 1.0 + 1e-9 and x.dtype != np.uint8:
        x = x * 255.0
    return 0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]


def rgb_shift_px(render_rgb, gt_rgb):
    """plan §8.3: |cv2.phaseCorrelate(GT luma, render luma)| in px"""
    import cv2
    a = luma(gt_rgb).astype(np.float32)
    b = luma(render_rgb).astype(np.float32)
    (dx, dy), _ = cv2.phaseCorrelate(a, b)
    return float(math.hypot(dx, dy)), [float(dx), float(dy)]


def clean_check(summary):
    """plan §8.3 on one clean reference's val summary: median shift <= 3 px, pooled median depth ratio in [0.95, 1.05],
    mean PSNR >= 15 dB, mean coverage >= 0.5; plus no non-finite SSIM/PSNR/LPIPS (plan §6.2)"""
    items = {
        "rgb_shift_median_le_3px": isf(summary.get("rgb_shift_median_px")) and summary["rgb_shift_median_px"] <= CLEAN_SHIFT_MAX_PX,
        "depth_ratio_median_in_range": isf(summary.get("depth_ratio_median_pooled")) and
        CLEAN_DEPTH_RATIO[0] <= summary["depth_ratio_median_pooled"] <= CLEAN_DEPTH_RATIO[1],
        "mean_psnr_ge_15": isf(summary.get("psnr_mean")) and summary["psnr_mean"] >= CLEAN_PSNR_MIN,
        "mean_coverage_ge_0p5": isf(summary.get("cov_mean")) and summary["cov_mean"] >= CLEAN_COV_MIN,
        "no_nonfinite_image_metric": sum((summary.get("nonfinite") or {"x": 1}).values()) == 0,
    }
    return {"ok": all(items.values()), "items": items,
            "values": {k: summary.get(k) for k in ("rgb_shift_median_px", "depth_ratio_median_pooled", "psnr_mean", "cov_mean",
                                                   "nonfinite")}}


def isf(x):
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


# ======================================================================== poses: metric <-> scene (§5.1, §5.4)
def metric_to_scene(G_cv, T34, s):
    """(n,4,4) metric OpenCV c2w -> (n,3,4) scene c2w (GL) as float64 of the float32 computation the builder uses:
    float32(T) @ float32(G_gl), translation * float32(s)"""
    G = np.asarray(G_cv, dtype=np.float64)
    gl = (G @ V.GL_FLIP4).astype(np.float32)
    T = np.asarray(T34, dtype=np.float32)
    S = np.einsum("ij,njk->nik", T, gl).astype(np.float32)          # (3x4) @ (4x4) -> (3x4)
    S[:, :, 3] = S[:, :, 3] * np.float32(s)
    return S.astype(np.float64)


def metric_to_scene64(G_cv, T34, s):
    """same in float64 (used for the aligned held-out cameras: A^-1 G is not a stored float32 pose)"""
    G = np.asarray(G_cv, dtype=np.float64)
    gl = G @ V.GL_FLIP4
    T = np.asarray(T34, dtype=np.float64)
    S = np.einsum("ij,njk->nik", T, gl)
    S[:, :, 3] *= float(s)
    return S


def scene_to_metric(S_gl, T34, s):
    """plan §5.4: (n,3,4) scene c2w (GL) -> (n,4,4) metric OpenCV c2w. R_w = R_T^T R_sc, C_w = R_T^T (C_sc/s - t_T)."""
    S = np.asarray(S_gl, dtype=np.float64)
    T = np.asarray(T34, dtype=np.float64)
    RT, tT = T[:, :3], T[:, 3]
    out = np.zeros((len(S), 4, 4))
    out[:, 3, 3] = 1.0
    Rw_gl = np.einsum("ji,njk->nik", RT, S[:, :, :3])
    Cw = np.einsum("ji,nj->ni", RT, S[:, :, 3] / float(s) - tT)
    out[:, :3, :3] = Rw_gl @ np.diag([1.0, -1.0, -1.0])
    out[:, :3, 3] = Cw
    return out


def aligned_heldout(G_cv, A):
    """plan §5.1: held-out render pose in the map frame = A^-1 . c2w_gt (metric, OpenCV)"""
    Ai = np.linalg.inv(np.asarray(A, dtype=np.float64))
    return np.einsum("ij,njk->nik", Ai, np.asarray(G_cv, dtype=np.float64))


def so3xr3_apply(S_gl, pose_adjustment):
    """independent numpy recompute of nerfstudio CameraOptimizer.apply_to_camera for SO3xR3 (camera_optimizers.py:155-177,
    lie_groups exp_map_SO3xR3): adj = [Exp(pa[3:6]) | pa[0:3]]; R' = R_adj R, t' = t + t_adj (scene units, GL)"""
    S = np.asarray(S_gl, dtype=np.float64)
    pa = np.asarray(pose_adjustment, dtype=np.float64)
    out = S.copy()
    for i in range(len(S)):
        R = V.exp_so3(pa[i, 3:6])
        out[i, :, :3] = R @ S[i, :, :3]
        out[i, :, 3] = S[i, :, 3] + pa[i, 0:3]
    return out


def name_key(path):
    """'.../rgb/<ts>.png' -> 'rgb/<ts>.png' (match training frames by file name, plan §5.4)"""
    p = str(path).replace("\\", "/").rstrip("/").split("/")
    return "/".join(p[-2:])


def match_by_name(exported, clean_frames):
    """exported: list of (file_path, 3x4 scene c2w); clean_frames: split.json training frames (time order) restricted to
    the kept set. -> (n,3,4) array in clean order; raises on any missing/duplicate/extra name"""
    by = {}
    for fp, M in exported:
        key = name_key(fp)
        if key in by:
            raise ValueError("duplicate exported frame %s" % key)
        by[key] = np.asarray(M, dtype=np.float64)
    want = [f["rgb"] for f in clean_frames]
    miss = [w for w in want if w not in by]
    extra = sorted(set(by) - set(want))
    if miss or extra:
        raise ValueError("export/name mismatch: missing %s extra %s" % (miss[:3], extra[:3]))
    return np.stack([by[w] for w in want])
