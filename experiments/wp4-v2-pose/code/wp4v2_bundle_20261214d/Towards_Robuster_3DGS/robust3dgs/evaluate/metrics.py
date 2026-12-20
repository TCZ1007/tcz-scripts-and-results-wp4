"""Image, depth and pose metrics.  Pure functions, no method knowledge."""
from __future__ import annotations

import math

import numpy as np

from robust3dgs.geometry import align_poses, apply_alignment, rotation_angle_deg, to4x4


# ----------------------------------------------------------------- images
class ImageMetrics:
    """PSNR / SSIM / LPIPS with the same definitions Nerfstudio uses.

    Inputs are HxWx3 uint8 arrays.  LPIPS (AlexNet) needs network weights; if
    they cannot be loaded the metric is reported as NaN instead of failing.
    """

    def __init__(self, lpips: bool = True, device: str | None = None):
        import torch

        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.lpips_fn = None
        self.lpips_error = None
        if lpips:
            try:
                from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity

                self.lpips_fn = LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True).to(self.device)
            except Exception as e:  # offline, missing weights, ...
                self.lpips_error = f"{type(e).__name__}: {e}"

    def _prep(self, img: np.ndarray):
        t = self.torch.from_numpy(np.ascontiguousarray(img)).to(self.device).float() / 255.0
        return t.permute(2, 0, 1)[None]

    def __call__(self, pred: np.ndarray, gt: np.ndarray) -> dict[str, float]:
        from torchmetrics.functional.image import structural_similarity_index_measure

        if pred.shape != gt.shape:
            raise ValueError(f"render {pred.shape} and ground truth {gt.shape} differ in size")
        p, g = self._prep(pred), self._prep(gt)
        mse = float(((p - g) ** 2).mean())
        out = {
            "psnr": 100.0 if mse <= 1e-10 else -10.0 * math.log10(mse),
            "ssim": float(structural_similarity_index_measure(p, g, data_range=1.0)),
            "lpips": float("nan"),
        }
        if self.lpips_fn is not None:
            with self.torch.no_grad():
                out["lpips"] = float(self.lpips_fn(p, g))
        return out


def color_correct(pred: np.ndarray, gt: np.ndarray) -> np.ndarray:
    """Best per-channel affine map (gain, offset) of ``pred`` onto ``gt``; uint8 in, uint8 out.

    Removes a global brightness / colour-balance difference, so the metric that
    follows measures structure only.  Used for the ``cc_psnr`` column.
    """
    p = pred.astype(np.float64) / 255.0
    g = gt.astype(np.float64) / 255.0
    out = np.empty_like(p)
    for c in range(p.shape[-1]):
        x, y = p[..., c].ravel(), g[..., c].ravel()
        var = x.var()
        a = ((x - x.mean()) * (y - y.mean())).mean() / var if var > 1e-12 else 1.0
        b = y.mean() - a * x.mean()
        out[..., c] = a * p[..., c] + b
    return (np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)


def psnr_uint8(pred: np.ndarray, gt: np.ndarray) -> float:
    mse = float(((pred.astype(np.float64) - gt.astype(np.float64)) ** 2).mean()) / 255.0**2
    return 100.0 if mse <= 1e-10 else -10.0 * math.log10(mse)


# ------------------------------------------------------------------ depth
def depth_metrics(pred_m: np.ndarray, gt_m: np.ndarray, max_depth: float | None = None) -> dict[str, float]:
    """L1 and RMSE (metres) on pixels where the sensor depth is valid.

    Pixels where the render has no depth (0) still count: they are compared as-is,
    so holes in the reconstruction are penalised.
    """
    valid = gt_m > 0
    if max_depth:
        valid &= gt_m <= max_depth
    n = int(valid.sum())
    if n == 0:
        return {"depth_l1": float("nan"), "depth_rmse": float("nan"), "depth_valid_px": 0}
    diff = pred_m[valid].astype(np.float64) - gt_m[valid].astype(np.float64)
    return {"depth_l1": float(np.abs(diff).mean()), "depth_rmse": float(np.sqrt((diff**2).mean())), "depth_valid_px": n}


# ------------------------------------------------------------------ poses
def pose_metrics(est_c2w: np.ndarray, gt_c2w: np.ndarray, alignment: str = "sim3") -> dict[str, float]:
    """Trajectory errors of estimated vs ground-truth camera-to-world poses.

    * ``ate_cm``: RMSE of camera centres after aligning est onto gt (ATE).
    * ``rot_deg``: mean rotation angle between aligned est and gt orientations.
    * ``raw_*``: the same without any alignment.
    """
    est, gt = to4x4(np.asarray(est_c2w)), to4x4(np.asarray(gt_c2w))
    if len(est) == 0:
        return {k: float("nan") for k in ("ate_cm", "rot_deg", "raw_trans_cm", "raw_rot_deg", "align_scale")}

    def errs(a):
        d = np.linalg.norm(a[:, :3, 3] - gt[:, :3, 3], axis=1)
        r = np.array([rotation_angle_deg(g[:3, :3].T @ e[:3, :3]) for e, g in zip(a, gt)])
        return float(np.sqrt((d**2).mean()) * 100.0), float(r.mean())

    raw_t, raw_r = errs(est)
    al = align_poses(est, gt, alignment)
    ate, rot = errs(apply_alignment(est, al))
    return {"ate_cm": ate, "rot_deg": rot, "raw_trans_cm": raw_t, "raw_rot_deg": raw_r, "align_scale": float(al["s"])}
