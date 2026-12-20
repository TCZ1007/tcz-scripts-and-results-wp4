"""N12 first-frame lock (method cl): camera index 0 (first training frame in time order) keeps its input pose.

``LockedSplitPoseCameraOptimizer`` = v2's ``SplitPoseCameraOptimizer`` with a mask (1 for every camera, 0 for camera 0;
a plain tensor attribute, not a buffer, so the state dict and slim.ckpt keep exactly cf's keys) applied in ``pose_adjustment`` (both split groups), plus gradient hooks that multiply the parameter
gradients by the same mask.  Hence for camera 0: the forward delta is exactly 0 (exp map of 0 = [I | 0] exactly, so
P_0 = X^C_0 bitwise in the scene frame), the parameter rows get an exactly-zero gradient, and Adam (m = v = 0 throughout)
applies an exactly-zero update.  The stock regulariser averages over the same N cameras as cf (camera 0 contributes 0).
Exposure parameters are untouched (camera 0's gain stays learnable, as in nf/cf).
Installed by ``robust3dgs.v3.ns_train_v3 --lock-first-frame`` through ``install()`` (the camera config's ``setup`` looks
the class up in ``robust3dgs.methods.camera`` at model construction).  config.yml is therefore identical to cf; the lock is
recorded in the run's argv / run_meta and checked at every export (robust3dgs.v3.pmap_inner).
"""
from __future__ import annotations

import torch

from robust3dgs.methods import camera as C

LOCKED_INDEX = 0


class LockedSplitPoseCameraOptimizer(C.SplitPoseCameraOptimizer):
    def __init__(self, config, num_cameras, device, non_trainable_camera_indices=None, **kwargs) -> None:
        super().__init__(config, num_cameras, device, non_trainable_camera_indices, **kwargs)
        mask = torch.ones((num_cameras, 1), device=device)
        mask[LOCKED_INDEX] = 0.0
        self._lock_mask = mask
        self._hooks = []
        for name in ("pose_trans", "pose_rot"):
            p = getattr(self, name)
            if isinstance(p, torch.nn.Parameter):
                self._hooks.append(p.register_hook(self._mask_grad))

    def _mask_grad(self, g: torch.Tensor) -> torch.Tensor:
        return g * self._lock_mask.to(g.device, g.dtype)

    @property
    def pose_adjustment(self) -> torch.Tensor:
        m = self._lock_mask.to(self.pose_trans.device, self.pose_trans.dtype)
        return torch.cat([self.pose_trans * m, self.pose_rot * m], dim=-1)


def install() -> None:
    """Make every split-group camera optimiser built from now on in this process a locked one."""
    C.SplitPoseCameraOptimizer = LockedSplitPoseCameraOptimizer
