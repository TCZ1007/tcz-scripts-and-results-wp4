"""Robust Splatfacto: stock Splatfacto plus independent correction switches.

Every switch defaults to "off"; with all of them off the model is stock
Splatfacto.  Switches (CLI names under ``--pipeline.model.``):

    camera-optimizer.mode          pose_opt      off | SO3xR3 | SE3
    camera-optimizer.precondition  pose_precond  CamP-style preconditioning
    camera-optimizer.prior-weight  pose_prior    pull refined poses to their initial values
    exposure                       exposure      none | bilateral_grid | scalar | affine
    exposure-reg-weight            exposure_reg  penalty on the mean exposure offset
    depth-loss-weight (+ start/warm-up)  depth_loss
    blur-weight                    blur_weight   down-weight blurred frames
    blur-model                     blur_model    none | shared (robust3dgs/methods/blur.py)
and under ``--pipeline.datamanager.``:  depth-init, load-depth, sharpness.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Type

import torch
import nerfstudio.models.splatfacto as ns_splatfacto
from nerfstudio.models.splatfacto import SplatfactoModel, SplatfactoModelConfig

from robust3dgs.methods import blur
from robust3dgs.methods.camera import RobustCameraOptimizerConfig


@dataclass
class RobustSplatfactoModelConfig(SplatfactoModelConfig):
    _target: Type = field(default_factory=lambda: RobustSplatfactoModel)
    camera_optimizer: RobustCameraOptimizerConfig = field(default_factory=lambda: RobustCameraOptimizerConfig(mode="off"))
    exposure: Literal["none", "bilateral_grid", "scalar", "affine", "linear"] = "none"
    """Per-image exposure compensation applied to the render during training.  ``linear``: one gain per image
    applied in linear light (sRGB decode, gain, clip, encode), like a camera's exposure time."""
    exposure_reg_weight: float = 0.0
    """Penalty on the mean exposure offset over all images, so the scene brightness cannot drift (0 = off)."""
    depth_loss_weight: float = 0.0
    """Weight of the L1 loss between rendered and sensor depth (0 = off)."""
    depth_loss_start_step: int = 0
    """Step at which the depth loss switches on."""
    depth_loss_warmup_steps: int = 0
    """Number of steps over which the depth-loss weight ramps up linearly from zero."""
    depth_loss_max_depth: float = 0.0
    """Ignore sensor depth beyond this value in scene units (0 = no limit)."""
    blur_weight: float = 0.0
    """Strength in [0, 1] of the down-weighting of blurred frames in the image loss (0 = off)."""
    blur_model: Literal["none", "shared", "frame"] = "none"
    """Motion-blur model of the training images.  ``shared``: average of sharp renders along the camera motion, with
    velocities from the (refined) training poses and one learnable exposure time for all frames.  ``frame``: the same plus
    a learnable 6-D correction of every frame's motion."""
    blur_samples: int = 4
    """Renders per training step of the blur model."""
    blur_init_ms: float = 10.0
    """Initial exposure time (ms).  Must not be 0: the loss is flat there."""
    blur_linear: bool = True
    """Average the renders in linear light, like a sensor (False: average the sRGB values, as BAD-Gaussians does)."""
    blur_start_step: int = 5000
    """First step with the blur model (the refined poses that give the velocities need a moment to settle)."""
    # ---- WP4 v2 (all off / empty = round 1); robust3dgs/v2
    epipolar: bool = False
    """Single-pair symmetric epipolar term on the pose parameters (needs the datamanager's ``epipolar``)."""
    epipolar_weight: float = 0.0
    """lambda; the term is added as lambda * w(step) * L_E.  0 with ``epipolar`` on: evaluated and logged, not added."""
    epipolar_cache: str = ""
    """Match cache ``matches.npz`` (robust3dgs.v2.matches) of the training images."""
    epipolar_seed: int = 0
    """k: seeds the term's own generator PCG64(SeedSequence([20261214, k]))."""
    epipolar_w_start: int = 3000
    """w(t) = 1 before this step, then linear to 0."""
    epipolar_w_end: int = 9000
    """w(t) = 0 (term not evaluated) from this step on."""
    v2_record_dir: str = ""
    """Folder for the v2 per-run record (lr_log.tsv, loss_log.tsv, epi_log.tsv, camera exports, snapshots, final state);
    empty = off."""
    v2_max_iters: int = 30000
    """Run length the record points (exports at 0/10/30/60/100 %, snapshots) refer to."""
    v2_snapshots: bool = False
    """Curve runs: save the pipeline state at 0/10/30/60 % of the run."""
    v2_lr_log_every: int = 100
    """lr_log.tsv / loss_log.tsv every this many steps (plus the fixed steps of plan §3.2)."""


def depth_loss_schedule(step: int, weight: float, start: int, warmup: int) -> float:
    """Weight of the depth loss at a training step."""
    if weight <= 0 or step < start:
        return 0.0
    if warmup <= 0:
        return float(weight)
    return float(weight) * min(1.0, (step - start + 1) / warmup)


def blur_loss_weight(rel: torch.Tensor, rel_mean: torch.Tensor, strength: float) -> torch.Tensor:
    """Loss weight of a frame with relative sharpness ``rel`` in [0, 1].

    ``(1 - s) + s * rel``, normalised by its mean over all frames so that the
    average weight is 1 and the overall loss scale does not change.
    """
    s = min(max(float(strength), 0.0), 1.0)
    return ((1 - s) + s * rel) / ((1 - s) + s * rel_mean).clamp_min(1e-6)


def srgb_to_linear(x: torch.Tensor) -> torch.Tensor:
    """IEC 61966-2-1 decode on [0, 1] (both branches kept finite so gradients stay finite)."""
    x = x.clamp(0.0, 1.0)
    return torch.where(x <= 0.04045, x / 12.92, ((x.clamp_min(0.04045) + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x: torch.Tensor) -> torch.Tensor:
    """IEC 61966-2-1 encode on [0, 1]."""
    x = x.clamp(0.0, 1.0)
    return torch.where(x <= 0.0031308, x * 12.92, 1.055 * x.clamp_min(0.0031308) ** (1.0 / 2.4) - 0.055)


class RobustSplatfactoModel(SplatfactoModel):
    config: RobustSplatfactoModelConfig

    def populate_modules(self):
        if self.config.exposure == "bilateral_grid":
            self.config.use_bilateral_grid = True
        if self.config.depth_loss_weight > 0:
            self.config.output_depth_during_training = True
        super().populate_modules()
        n = self.num_train_data
        if self.config.exposure in ("scalar", "linear"):
            self.exposure_log_gain = torch.nn.Parameter(torch.zeros(n, 1))
            from robust3dgs.methods.data import EXPOSURE_ORACLE_KEY

            oracle = (self.kwargs.get("metadata") or {}).get(EXPOSURE_ORACLE_KEY)
            if oracle is not None:                       # diagnostic: known gains, frozen
                if self.config.exposure != "linear" or len(oracle) != n:
                    raise ValueError("exposure_oracle needs exposure=linear and one gain per training image")
                self.exposure_log_gain.data[:, 0] = torch.as_tensor(oracle, dtype=torch.float32)
                self.exposure_log_gain.requires_grad_(False)
        elif self.config.exposure == "affine":
            self.exposure_log_gain = torch.nn.Parameter(torch.zeros(n, 3))
            self.exposure_offset = torch.nn.Parameter(torch.zeros(n, 3))
        self._cam_idx = None
        opt = self.camera_optimizer
        from robust3dgs.methods.data import TRAJECTORY_KEY

        traj = (self.kwargs.get("metadata") or {}).get(TRAJECTORY_KEY)
        self._blur_traj = None
        if self.config.blur_model != "none":
            # in units of 10 ms; the sign is irrelevant (the samples are symmetric)
            self.blur_time = torch.nn.Parameter(torch.full((1,), float(self.config.blur_init_ms) / 10.0))
            if self.config.blur_model == "frame":        # motion over the whole exposure: shift (scene units), rotation (rad)
                self.blur_motion = torch.nn.Parameter(torch.zeros(n, 6))
            if traj is not None:                         # absent in an evaluation-only setup: never used there
                prev, nxt, ta, tb = blur.neighbours_in_time(traj["times"])
                self._blur_traj = {"prev": torch.from_numpy(prev), "next": torch.from_numpy(nxt), "ta": ta, "tb": tb,
                                   "c2w": torch.as_tensor(traj["c2w"], dtype=torch.float32)[:, :3, :4]}
        if getattr(opt, "has_shared", False):
            if traj is not None:
                opt.set_trajectory(traj["times"], traj["c2w"])
            # else: evaluation-only setup; the trajectory buffers come from the checkpoint
        self._epi = None
        self._loss_rec = {}
        if self.config.epipolar:
            from robust3dgs.methods.data import EPIPOLAR_KEY

            epi = (self.kwargs.get("metadata") or {}).get(EPIPOLAR_KEY)
            if epi is not None:                          # absent in an evaluation-only setup: the term is never used there
                from robust3dgs.v2.epipolar import EpipolarTerm
                from robust3dgs.v2.matches import load_cache

                if not self.config.epipolar_cache:
                    raise ValueError("epipolar needs epipolar_cache")
                self._epi = EpipolarTerm(load_cache(self.config.epipolar_cache), epi["names"], epi["K"], epi["scale"],
                                         int(self.config.epipolar_seed))
                self.register_buffer("_epi_c2w", torch.as_tensor(epi["c2w"], dtype=torch.float64)[:, :3, :4], persistent=False)

    # ------------------------------------------------------------- parameters
    def exposure_parameters(self) -> List[torch.nn.Parameter]:
        return [p for name in ("exposure_log_gain", "exposure_offset") if (p := getattr(self, name, None)) is not None]

    def get_param_groups(self) -> Dict[str, List[torch.nn.Parameter]]:
        groups = super().get_param_groups()
        if self.exposure_parameters():
            groups["exposure"] = self.exposure_parameters()
        if self.config.blur_model != "none":
            groups["blur"] = [self.blur_time]
        if self.config.blur_model == "frame":
            groups["blur_frame"] = [self.blur_motion]
        return groups

    # ------------------------------------------------------------------- blur
    @torch.no_grad()
    def camera_velocity(self, idx: int):
        """World-frame linear [3] (scene units / s) and angular [3] (rad / s) velocity of a training camera, from the
        current poses of it and its neighbours in time (no gradient)."""
        tr = self._blur_traj
        ij = torch.stack([tr["prev"][idx], torch.tensor(idx), tr["next"][idx]])
        c2w = tr["c2w"][ij].to(self.device)
        adj = self.camera_optimizer(ij).to(self.device)
        R = adj[:, :3, :3] @ c2w[:, :3, :3]
        c = c2w[:, :3, 3] + adj[:, :3, 3]
        a, b = float(tr["ta"][idx]), float(tr["tb"][idx])
        return (blur.velocity_at(c[0] - c[1], a, c[2] - c[1], b),
                blur.velocity_at(blur.log_so3(R[0] @ R[1].T), a, blur.log_so3(R[2] @ R[1].T), b))

    def _blur_active(self, camera) -> bool:
        return (self.config.blur_model != "none" and self.training and self._blur_traj is not None and self.step >= self.config.blur_start_step
                and camera.metadata is not None and "cam_idx" in camera.metadata)

    def _render_outputs(self, camera):
        """Splatfacto's get_outputs; with the blur model on, its rasteriser is replaced by the blurred one for this call."""
        if not self._blur_active(camera):
            return super().get_outputs(camera)
        idx = int(camera.metadata["cam_idx"])
        motion = torch.cat(self.camera_velocity(idx)) * self.blur_time.abs() * 0.01   # over the whole exposure [6]
        if self.config.blur_model == "frame":
            motion = motion + self.blur_motion[idx]
        step = blur.sample_offsets(int(self.config.blur_samples), True, self.device)[:, None] * motion[None]   # [n, 6]
        stock = ns_splatfacto.rasterization
        ns_splatfacto.rasterization = blur.blurred_rasterization(stock, lambda V: blur.moved_viewmats(V, step[:, :3], step[:, 3:]),
                                                                 linear_to_srgb if self.config.blur_linear else torch.clone,
                                                                 srgb_to_linear if self.config.blur_linear else (lambda x: x.clamp(0.0, 1.0)))
        try:
            return super().get_outputs(camera)
        finally:
            ns_splatfacto.rasterization = stock

    # ---------------------------------------------------------------- exposure
    def apply_exposure(self, rgb: torch.Tensor, cam_idx: int) -> torch.Tensor:
        """rgb' = rgb * exp(a_i) (+ b_i), clipped like a sensor.

        A gain on gamma-encoded values equals a gain in linear intensity for a
        power-law response (rgb^g * k = (rgb * k^(1/g))^g), so no gamma handling is needed.
        ``linear`` does it exactly for the sRGB curve: encode(clip(exp(a_i) * decode(rgb))).
        """
        if self.config.exposure == "linear":
            return linear_to_srgb(srgb_to_linear(rgb) * torch.exp(self.exposure_log_gain[cam_idx]))
        out = rgb * torch.exp(self.exposure_log_gain[cam_idx])
        if self.config.exposure == "affine":
            out = out + self.exposure_offset[cam_idx]
        return out.clamp(0.0, 1.0)

    def exposure_reg(self) -> torch.Tensor:
        if self.config.exposure in ("scalar", "affine", "linear"):
            reg = (self.exposure_log_gain.mean(dim=0) ** 2).sum()
            if self.config.exposure == "affine":
                reg = reg + (self.exposure_offset.mean(dim=0) ** 2).sum()
            return reg
        if self.config.exposure == "bilateral_grid":
            grids = self.bil_grids.grids                     # [N, 12, L, H, W] affine colour transforms
            identity = torch.eye(3, 4, device=grids.device).reshape(12, 1, 1, 1)
            return ((grids.mean(dim=0) - identity) ** 2).mean()
        return torch.zeros((), device=self.device)

    def get_outputs(self, camera):
        outputs = self._render_outputs(camera)
        self._cam_idx = None
        if self.training and camera.metadata is not None and "cam_idx" in camera.metadata:
            self._cam_idx = int(camera.metadata["cam_idx"])
            if self.config.exposure in ("scalar", "affine", "linear") and "rgb" in outputs:
                outputs["rgb"] = self.apply_exposure(outputs["rgb"], self._cam_idx)
        return outputs

    # ------------------------------------------------------------------ losses
    def depth_loss(self, pred: torch.Tensor, gt: torch.Tensor) -> torch.Tensor:
        """Mean absolute depth error on pixels with valid sensor depth.  pred: [h,w,1]; gt: [H,W,1]."""
        gt = gt.to(pred.device)
        if gt.shape[:2] != pred.shape[:2]:  # training renders are downscaled early on
            gt = torch.nn.functional.interpolate(gt.permute(2, 0, 1)[None], size=pred.shape[:2], mode="nearest")[0].permute(1, 2, 0)
        valid = gt > 0
        if self.config.depth_loss_max_depth > 0:
            valid &= gt <= self.config.depth_loss_max_depth
        if not valid.any():
            return torch.zeros((), device=pred.device)
        return (pred[valid] - gt[valid]).abs().mean()

    def get_loss_dict(self, outputs, batch, metrics_dict=None) -> Dict[str, torch.Tensor]:
        loss_dict = super().get_loss_dict(outputs, batch, metrics_dict)
        if not self.training:
            return loss_dict
        c = self.config
        if c.blur_weight > 0 and "sharpness_rel" in batch:
            w = blur_loss_weight(batch["sharpness_rel"].to(self.device), batch["sharpness_rel_mean"].to(self.device), c.blur_weight)
            loss_dict["main_loss"] = loss_dict["main_loss"] * w
        w_depth = depth_loss_schedule(self.step, c.depth_loss_weight, c.depth_loss_start_step, c.depth_loss_warmup_steps)
        if w_depth > 0 and "depth_image" in batch and outputs.get("depth") is not None:
            loss_dict["depth_loss"] = w_depth * self.depth_loss(outputs["depth"], batch["depth_image"])
        if c.exposure_reg_weight > 0 and c.exposure != "none":
            loss_dict["exposure_reg"] = c.exposure_reg_weight * self.exposure_reg()
        if self._epi is not None and self._cam_idx is not None:
            self._epipolar_term(loss_dict)
        if c.v2_record_dir and self._record_step(self.step):
            self._loss_rec[int(self.step)] = {k: float(v.detach()) for k, v in loss_dict.items()}
        return loss_dict

    # ------------------------------------------------------------------ WP4 v2
    def _record_step(self, step: int) -> bool:
        every = max(1, int(self.config.v2_lr_log_every))
        return step % every == 0 or step == int(self.config.v2_max_iters) - 1

    def epipolar_pose(self, indices) -> torch.Tensor:
        """Refined scene-frame OpenGL c2w [n,3,4] (float64) of training cameras, as apply_to_camera: R' = R_adj R,
        c' = c + t_adj; differentiable in the pose parameters."""
        idx = torch.as_tensor(indices, dtype=torch.long)
        adj = self.camera_optimizer(idx).to(self._epi_c2w.device).to(torch.float64)
        c2w = self._epi_c2w[idx.to(self._epi_c2w.device)]
        return torch.cat([adj[:, :3, :3] @ c2w[:, :, :3], c2w[:, :, 3:] + adj[:, :3, 3:]], dim=-1)

    def _epipolar_term(self, loss_dict) -> None:
        from robust3dgs.v2.schedule import epi_weight

        c = self.config
        w = epi_weight(int(self.step), c.epipolar_w_start, c.epipolar_w_end)
        if w <= 0:
            return                                         # term not evaluated (E3-12)
        lam = float(c.epipolar_weight) * w
        if lam > 0:
            loss, _ = self._epi(self._cam_idx, self.epipolar_pose)
            if loss is not None:
                loss_dict["epipolar"] = (lam * loss).to(torch.float32)
        else:                                              # lambda * w == 0: evaluated and logged, never added
            with torch.no_grad():
                self._epi(self._cam_idx, self.epipolar_pose)

    def get_training_callbacks(self, training_callback_attributes):
        cbs = super().get_training_callbacks(training_callback_attributes)
        if self.config.v2_record_dir:
            from robust3dgs.v2.record import recorder_callbacks

            cbs += recorder_callbacks(self, training_callback_attributes)
        return cbs

    def get_metrics_dict(self, outputs, batch) -> Dict[str, torch.Tensor]:
        metrics = super().get_metrics_dict(outputs, batch)
        if self.config.exposure in ("scalar", "affine", "linear"):
            g = self.exposure_log_gain.detach()
            metrics["exposure_log_gain_mean"] = g.mean()
            metrics["exposure_log_gain_abs_max"] = g.abs().max()
        if self.config.blur_model != "none":
            metrics["blur_time_ms"] = self.blur_time.detach().abs()[0] * 10.0
        return metrics
