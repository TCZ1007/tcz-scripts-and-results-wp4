"""Camera optimizer with optional additions to Nerfstudio's:

* ``precondition`` (CamP-style): the optimised variables are a whitened latent
  ``z``; the actual pose delta is ``P^-1 z`` where ``P^-1 = Sigma^(-1/2)`` and
  ``Sigma = J^T J`` is built from the Jacobian of projected points with respect
  to the six pose parameters.  Every parameter then has a comparable effect on
  the image, whatever the scene scale and camera orientation.
* ``prior_weight``: a quadratic penalty pulling the refined pose back to its
  initial value (a Gaussian prior with the given sigmas).
* ``time_offset``: ONE learnable time offset delta shared by all frames.  Each
  pose moves along the given (input) trajectory by its velocity times delta:
  ``R' = exp(omega_i delta) R``, ``c' = c + v_i delta``.  Motivation: on TUM the
  per-frame corrections of SO3xR3 are identical across seeds and their rotation
  part follows the angular velocity with delta ~ -10 ms (WP2 v2 analysis), i.e. a
  timing error between images and motion capture.  One parameter instead of 6N.
* ``spline_knots``: a smooth, low-frequency pose correction: K knots of 6-D
  deltas over the training time span, linearly interpolated per frame.  It can
  represent slowly accumulating errors (drift) but not per-frame noise.

The shared corrections compose with the per-frame SO3xR3 delta (or work alone
with ``mode="off"``), all applied like Nerfstudio's SO3xR3: rotation
left-multiplied about the camera centre, translation added in the world frame.
``R' = R_frame R_spline R_time R``,  ``c' = c + t_frame + t_spline + t_time``.

With every addition off this class behaves exactly like the stock ``CameraOptimizer``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Type

import numpy as np
import torch
from nerfstudio.cameras.camera_optimizers import CameraOptimizer, CameraOptimizerConfig
from nerfstudio.cameras.lie_groups import exp_map_SE3, exp_map_SO3xR3


@dataclass
class RobustCameraOptimizerConfig(CameraOptimizerConfig):
    _target: Type = field(default_factory=lambda: RobustCameraOptimizer)
    precondition: bool = False
    """CamP-style preconditioning of the pose parameters."""
    precond_near: float = 0.5
    """Nearest depth (scene units) of the points used to build the preconditioner."""
    precond_far: float = 6.0
    """Farthest depth (scene units) of the points used to build the preconditioner."""
    precond_diag_damping: float = 0.1
    """CamP lambda: relative damping added to the diagonal of Sigma."""
    precond_abs_damping: float = 1e-8
    """CamP mu: absolute damping added to the diagonal of Sigma."""
    prior_weight: float = 0.0
    """Weight of the pose prior (0 = off)."""
    prior_trans_sigma: float = 0.05
    """Standard deviation of the translation prior, scene units (metres)."""
    prior_rot_sigma_deg: float = 2.0
    """Standard deviation of the rotation prior, degrees."""
    time_offset: bool = False
    """Learn one time offset shared by all frames (poses move along the trajectory by velocity x offset)."""
    time_offset_unit: float = 0.01
    """Seconds per unit of the optimised offset parameter (its learning rate is in these units)."""
    spline_knots: int = 0
    """>= 2: smooth pose correction, linearly interpolated over time between this many knots (0 = off)."""
    spline_prior_weight: float = 0.0
    """Weight of a Gaussian prior on the knot values (sigmas of the pose prior); 0 = off."""
    split_groups: bool = False
    """WP4 v2: rotation and translation of the per-frame SO3xR3 correction as two [N,3] parameters in the optimizer
    groups ``camera_opt_rot`` / ``camera_opt_trans`` (SplitPoseCameraOptimizer).  False = round 1 (one [N,6] group)."""
    dof: str = "both"
    """WP4 v2, with split_groups: both | rot | trans.  The closed part is a zero buffer, not a parameter, not optimised."""

    def setup(self, **kwargs):
        if self.split_groups:
            return SplitPoseCameraOptimizer(self, **kwargs)
        return self._target(self, **kwargs)


def skew(v: torch.Tensor) -> torch.Tensor:
    """[..., 3] -> [..., 3, 3] cross-product matrices."""
    z = torch.zeros_like(v[..., 0])
    return torch.stack([torch.stack([z, -v[..., 2], v[..., 1]], -1),
                        torch.stack([v[..., 2], z, -v[..., 0]], -1),
                        torch.stack([-v[..., 1], v[..., 0], z], -1)], -2)


def projection_jacobian(R_c2w: torch.Tensor, fx: float, fy: float, cx: float, cy: float, width: int, height: int,
                        near: float, far: float, grid: int = 6, n_depths: int = 4) -> torch.Tensor:
    """Jacobian [P*2, 6] of normalised image coordinates of sampled frustum points
    with respect to Nerfstudio's pose delta ``[t (3), r (3)]`` at zero.

    Nerfstudio applies the delta in the world frame about the camera centre:
    ``R' = exp(r) R`` and ``c' = c + t``.  A point ``x`` in camera coordinates
    then moves as  dx = -R^T dt + R^T [R x]_x dr.
    """
    dev, dt = R_c2w.device, torch.float64
    R = R_c2w.to(dt)
    us = torch.linspace(0.5, width - 0.5, grid, dtype=dt, device=dev)
    vs = torch.linspace(0.5, height - 0.5, grid, dtype=dt, device=dev)
    ds = torch.logspace(torch.log10(torch.tensor(near)).item(), torch.log10(torch.tensor(far)).item(), n_depths, dtype=dt, device=dev)
    u, v, d = torch.meshgrid(us, vs, ds, indexing="ij")
    # OpenGL camera: x right, y up, looking along -z
    x = torch.stack([(u - cx) / fx * d, -(v - cy) / fy * d, -d], -1).reshape(-1, 3)
    dx_dt = -R.T.expand(x.shape[0], 3, 3)
    dx_dr = R.T @ skew(x @ R.T)                      # [P,3,3]
    dx = torch.cat([dx_dt, dx_dr], dim=-1)           # [P,3,6]
    X, Y, Z = x[:, 0], x[:, 1], x[:, 2]
    zero = torch.zeros_like(Z)
    dpi = torch.stack([torch.stack([1 / Z, zero, -X / Z**2], -1), torch.stack([zero, 1 / Z, -Y / Z**2], -1)], -2)  # [P,2,3]
    return (dpi @ dx).reshape(-1, 6)


def inverse_sqrt_psd(sigma: torch.Tensor) -> torch.Tensor:
    w, V = torch.linalg.eigh(sigma)
    return (V * w.clamp_min(1e-20).rsqrt()) @ V.T


def preconditioner(J: torch.Tensor, diag_damping: float, abs_damping: float) -> torch.Tensor:
    """CamP: P^-1 = (Sigma + lambda diag(Sigma) + mu I)^(-1/2) with Sigma = J^T J / P."""
    sigma = J.T @ J / (J.shape[0] / 2)
    sigma = sigma + diag_damping * torch.diag(torch.diagonal(sigma)) + abs_damping * torch.eye(6, dtype=J.dtype, device=J.device)
    return inverse_sqrt_psd(sigma)


# ------------------------------------------------------------------ trajectory helpers (numpy, float64)
def rotvec_from_matrix(R: np.ndarray) -> np.ndarray:
    """[..., 3, 3] rotation -> rotation vector (angle < pi), accurate for small angles."""
    R = np.asarray(R, dtype=np.float64)
    v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
    s = np.linalg.norm(v, axis=-1, keepdims=True)
    c = (np.trace(R, axis1=-2, axis2=-1)[..., None] - 1.0) / 2.0
    ang = np.arctan2(s, c)
    scale = np.where(s > 1e-12, ang / np.maximum(s, 1e-300), 1.0)
    return v * scale


def trajectory_velocities(times: np.ndarray, c2w: np.ndarray):
    """Linear [N,3] and angular [N,3] velocity (world frame, per second) of a pose sequence.

    ``times`` [N] in seconds (any order; differences are taken in time order),
    ``c2w`` [N,3,4] or [N,4,4].  Central differences, one-sided at the ends.
    The angular velocity is the left (world-frame) increment: R(t + d) ~ exp(w d) R(t).
    """
    t = np.asarray(times, dtype=np.float64)
    P = np.asarray(c2w, dtype=np.float64)
    n = len(t)
    v = np.zeros((n, 3))
    w = np.zeros((n, 3))
    if n < 2:
        return v, w
    order = np.argsort(t, kind="stable")
    for rank, i in enumerate(order):
        a = order[max(rank - 1, 0)]
        b = order[min(rank + 1, n - 1)]
        dt = t[b] - t[a]
        if dt <= 0:
            continue
        v[i] = (P[b, :3, 3] - P[a, :3, 3]) / dt
        w[i] = rotvec_from_matrix(P[b, :3, :3] @ P[a, :3, :3].T) / dt
    return v, w


def spline_weights(times: np.ndarray, knots: int) -> np.ndarray:
    """[N, K] linear-interpolation weights of each time on K knots spread evenly over [min, max]."""
    t = np.asarray(times, dtype=np.float64)
    W = np.zeros((len(t), knots))
    span = float(t.max() - t.min()) if len(t) else 0.0
    if span <= 0:
        W[:, 0] = 1.0
        return W
    pos = (t - t.min()) / span * (knots - 1)
    k0 = np.clip(np.floor(pos).astype(int), 0, knots - 2)
    frac = pos - k0
    W[np.arange(len(t)), k0] = 1.0 - frac
    W[np.arange(len(t)), k0 + 1] = frac
    return W


class RobustCameraOptimizer(CameraOptimizer):
    config: RobustCameraOptimizerConfig

    def __init__(self, config, num_cameras, device, non_trainable_camera_indices=None, **kwargs) -> None:
        super().__init__(config, num_cameras, device, non_trainable_camera_indices, **kwargs)
        if self.config.mode != "off" and self.config.precondition:
            # Filled lazily the first time each training camera is seen (the model has
            # no access to the cameras when it is built).  Stored in the checkpoint.
            self.register_buffer("precond_inv", torch.eye(6).repeat(num_cameras, 1, 1))
            self.register_buffer("precond_ready", torch.zeros(num_cameras, dtype=torch.bool))
        if self.has_time_offset:
            self.time_offset = torch.nn.Parameter(torch.zeros(1, device=device))
            self.register_buffer("traj_velocity", torch.zeros(num_cameras, 3))
            self.register_buffer("traj_angular_velocity", torch.zeros(num_cameras, 3))
        if self.has_spline:
            self.spline_knots = torch.nn.Parameter(torch.zeros(int(self.config.spline_knots), 6, device=device))
            self.register_buffer("spline_weights", torch.zeros(num_cameras, int(self.config.spline_knots)))
        if self.has_shared:
            # set by set_trajectory() (training) or loaded from the checkpoint (evaluation)
            self.register_buffer("traj_ready", torch.zeros((), dtype=torch.bool))

    # ------------------------------------------------------------------ switches
    @property
    def preconditioned(self) -> bool:
        return self.config.mode != "off" and self.config.precondition

    @property
    def has_time_offset(self) -> bool:
        return bool(self.config.time_offset)

    @property
    def has_spline(self) -> bool:
        return int(self.config.spline_knots) >= 2

    @property
    def has_shared(self) -> bool:
        """Any correction shared by all frames (time offset or spline)."""
        return self.has_time_offset or self.has_spline

    @property
    def active(self) -> bool:
        return self.config.mode != "off" or self.has_shared

    def time_offset_seconds(self) -> torch.Tensor:
        return self.time_offset * float(self.config.time_offset_unit)

    def set_trajectory(self, times: np.ndarray, c2w: np.ndarray) -> None:
        """Velocities and spline weights from the training poses as given (no ground truth)."""
        if not self.has_shared:
            return
        times = np.asarray(times, dtype=np.float64)
        if len(times) != self.num_cameras:
            raise ValueError("set_trajectory: %d times for %d cameras" % (len(times), self.num_cameras))
        if self.has_time_offset:
            v, w = trajectory_velocities(times, c2w)
            self.traj_velocity.copy_(torch.from_numpy(v).to(self.traj_velocity))
            self.traj_angular_velocity.copy_(torch.from_numpy(w).to(self.traj_angular_velocity))
        if self.has_spline:
            W = spline_weights(times, int(self.config.spline_knots))
            self.spline_weights.copy_(torch.from_numpy(W).to(self.spline_weights))
        self.traj_ready.fill_(True)

    # ------------------------------------------------------------ preconditioning
    def _ensure_preconditioner(self, camera) -> None:
        if camera.metadata is None or "cam_idx" not in camera.metadata:
            return
        idx = int(camera.metadata["cam_idx"])
        if bool(self.precond_ready[idx]):
            return
        c = self.config
        J = projection_jacobian(camera.camera_to_worlds.reshape(3, 4)[:, :3].detach(),
                                float(camera.fx.reshape(-1)[0]), float(camera.fy.reshape(-1)[0]),
                                float(camera.cx.reshape(-1)[0]), float(camera.cy.reshape(-1)[0]),
                                int(camera.width.reshape(-1)[0]), int(camera.height.reshape(-1)[0]),
                                c.precond_near, c.precond_far)
        self.precond_inv[idx] = preconditioner(J, c.precond_diag_damping, c.precond_abs_damping).to(self.precond_inv)
        self.precond_ready[idx] = True

    def pose_delta(self, indices: Optional[torch.Tensor] = None) -> torch.Tensor:
        """Per-frame pose deltas [n, 6] = [t, r] (after undoing the preconditioning)."""
        z = self.pose_adjustment if indices is None else self.pose_adjustment[indices]
        if not self.preconditioned:
            return z
        P = self.precond_inv if indices is None else self.precond_inv[indices]
        return torch.einsum("nij,nj->ni", P, z)

    # ------------------------------------------------------------------- forward
    def _per_frame(self, indices: torch.Tensor) -> torch.Tensor:
        if not self.preconditioned:
            return super().forward(indices)
        indices = indices.to(self.pose_adjustment.device)
        delta = self.pose_delta(indices)
        return exp_map_SO3xR3(delta) if self.config.mode == "SO3xR3" else exp_map_SE3(delta)

    def shared_tangent(self, indices: torch.Tensor):
        """(time-offset tangent [n,6], spline tangent [n,6]) in the SO3xR3 layout [t, r]; None if off."""
        tt = ts = None
        if self.has_time_offset:
            idx = indices.to(self.traj_velocity.device)
            d = self.time_offset_seconds()
            tt = torch.cat([self.traj_velocity[idx] * d, self.traj_angular_velocity[idx] * d], dim=-1)
        if self.has_spline:
            idx = indices.to(self.spline_weights.device)
            ts = self.spline_weights[idx] @ self.spline_knots
        return tt, ts

    def forward(self, indices):
        out = self._per_frame(indices)
        if self.has_shared:
            if self.training and not bool(self.traj_ready):
                raise RuntimeError("time_offset/spline need the training trajectory: set the datamanager's pose_trajectory")
            tt, ts = self.shared_tangent(indices)
            ref = tt if tt is not None else ts
            out = out.to(ref.device)
            R, t = out[:, :3, :3], out[:, :3, 3:]
            if ts is not None:
                Ms = exp_map_SO3xR3(ts)
                R, t = R @ Ms[:, :3, :3], t + Ms[:, :3, 3:]
            if tt is not None:
                Mt = exp_map_SO3xR3(tt)
                R, t = R @ Mt[:, :3, :3], t + Mt[:, :3, 3:]
            out = torch.cat([R, t], dim=-1)
        if self.non_trainable_camera_indices is not None and (self.preconditioned or self.has_shared):
            fixed = torch.isin(indices.to(out.device), self.non_trainable_camera_indices.to(out.device))
            out = out.clone()
            out[fixed] = torch.eye(4, device=out.device)[:3, :4]
        return out

    def apply_to_camera(self, camera):
        if self.preconditioned:
            self._ensure_preconditioner(camera)
        if not self.has_shared:
            return super().apply_to_camera(camera)
        if camera.metadata is None or "cam_idx" not in camera.metadata:
            return camera.camera_to_worlds
        adj = self(torch.tensor([camera.metadata["cam_idx"]], dtype=torch.long)).to(camera.device)
        c2w = camera.camera_to_worlds
        return torch.cat([torch.bmm(adj[..., :3, :3], c2w[..., :3, :3]), c2w[..., :3, 3:] + adj[..., :3, 3:]], dim=-1)

    # ---------------------------------------------------------- params and losses
    def get_param_groups(self, param_groups: dict) -> None:
        if self.config.mode != "off":
            param_groups["camera_opt"] = [self.pose_adjustment]   # exactly the stock group
        if self.has_time_offset:
            param_groups["camera_time"] = [self.time_offset]
        if self.has_spline:
            param_groups["camera_spline"] = [self.spline_knots]

    def prior_loss(self) -> torch.Tensor:
        d = self.pose_delta()
        return self._gauss_prior(d)

    def _gauss_prior(self, d: torch.Tensor) -> torch.Tensor:
        st = self.config.prior_trans_sigma
        sr = torch.deg2rad(torch.tensor(self.config.prior_rot_sigma_deg)).item()
        return 0.5 * ((d[:, :3] / st) ** 2).sum(-1).mean() + 0.5 * ((d[:, 3:] / sr) ** 2).sum(-1).mean()

    def get_loss_dict(self, loss_dict: dict) -> None:
        super().get_loss_dict(loss_dict)
        if self.config.mode != "off" and self.config.prior_weight > 0:
            loss_dict["pose_prior"] = self.config.prior_weight * self.prior_loss()
        if self.has_spline and self.config.spline_prior_weight > 0:
            loss_dict["pose_spline_prior"] = self.config.spline_prior_weight * self._gauss_prior(self.spline_knots)

    def get_metrics_dict(self, metrics_dict: dict) -> None:
        if self.config.mode != "off":
            d = self.pose_delta().detach()
            trans, rot = d[:, :3].norm(dim=-1), d[:, 3:].norm(dim=-1)
            metrics_dict["camera_opt_translation_max"] = trans.max()
            metrics_dict["camera_opt_translation_mean"] = trans.mean()
            metrics_dict["camera_opt_rotation_mean"] = torch.rad2deg(rot.mean())
            metrics_dict["camera_opt_rotation_max"] = torch.rad2deg(rot.max())
        if self.has_time_offset:
            metrics_dict["camera_time_offset_ms"] = self.time_offset_seconds().detach()[0] * 1000.0
        if self.has_spline:
            k = self.spline_knots.detach()
            metrics_dict["camera_spline_translation_max"] = k[:, :3].norm(dim=-1).max()
            metrics_dict["camera_spline_rotation_max"] = torch.rad2deg(k[:, 3:].norm(dim=-1).max())


class SplitPoseCameraOptimizer(RobustCameraOptimizer):
    """WP4 v2 (plan §2.2, DECISIONS E2-4, E2-7): the per-frame SO3xR3 delta ``[t, r]`` held as two [N,3] tensors.

    ``pose_adjustment`` is the concatenation ``[pose_trans, pose_rot]``, so the stock forward (exp map, identity for
    non-trainable cameras), ``apply_to_camera``, the stock regulariser ``1e-2 mean|t| + 1e-3 mean|r|`` and the metrics
    are unchanged.  Adam acts element-wise, so with equal hyperparameters and schedules in both groups the update equals
    round 1's single [N,6] group.  DOF runs: the closed part is a registered zero buffer (saved, never optimised)."""

    def __init__(self, config, num_cameras, device, non_trainable_camera_indices=None, **kwargs) -> None:
        if config.mode != "SO3xR3":
            raise ValueError("split_groups needs mode SO3xR3, got %r" % (config.mode,))
        if config.precondition or config.time_offset or int(config.spline_knots) or config.prior_weight > 0:
            raise ValueError("split_groups does not compose with precondition / time_offset / spline / prior")
        if config.dof not in ("both", "rot", "trans"):
            raise ValueError("dof must be both, rot or trans, got %r" % (config.dof,))
        super().__init__(config, num_cameras, device, non_trainable_camera_indices, **kwargs)
        del self._parameters["pose_adjustment"]                    # created by the stock __init__; replaced below
        for name, part in (("pose_trans", "trans"), ("pose_rot", "rot")):
            z = torch.zeros((num_cameras, 3), device=device)
            if config.dof in ("both", part):
                setattr(self, name, torch.nn.Parameter(z))
            else:
                self.register_buffer(name, z)

    @property
    def pose_adjustment(self) -> torch.Tensor:
        return torch.cat([self.pose_trans, self.pose_rot], dim=-1)

    def open_groups(self):
        """{group name: parameter} of the optimised parts."""
        out = {}
        if self.config.dof in ("both", "rot"):
            out["camera_opt_rot"] = self.pose_rot
        if self.config.dof in ("both", "trans"):
            out["camera_opt_trans"] = self.pose_trans
        return out

    def get_param_groups(self, param_groups: dict) -> None:
        for name, p in self.open_groups().items():
            param_groups[name] = [p]
