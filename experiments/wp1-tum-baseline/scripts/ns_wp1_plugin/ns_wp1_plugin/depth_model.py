"""SplatfactoDepthModel (EXPERIMENT_PLAN §7): splatfacto plus exactly one extra loss term
    depth_loss = depth_lambda * mean over valid pixels of |pred - gt|      (scene units, valid = GT > 0)
Nothing else changes: the parent's loss dict is computed first and returned unchanged, the extra key is added.
The model renders depth during training through the existing switch output_depth_during_training (splatfacto.py:201,588).
GT depth (batch["depth_image"], excluded from the automatic device transfer) is moved to the device here and resized to
the current render size with nearest-neighbour sampling (no new values are invented). The extra term exists only in
training mode (like the camera-optimizer term), so evaluation logging is unchanged."""
from dataclasses import dataclass, field
from typing import Dict, Type

import torch
import torch.nn.functional as F

from nerfstudio.models.splatfacto import SplatfactoModel, SplatfactoModelConfig


@dataclass
class SplatfactoDepthModelConfig(SplatfactoModelConfig):
    """splatfacto config + depth_lambda (0.2 = DN-Splatter README recommendation; not tuned, plan §3)"""

    _target: Type = field(default_factory=lambda: SplatfactoDepthModel)
    depth_lambda: float = 0.2
    """weight of the sensor-depth L1 term"""
    output_depth_during_training: bool = True
    """needed so that outputs['depth'] exists in training (splatfacto's own switch)"""


def resize_depth_nearest(depth_hw1, size_hw):
    """[H,W,1] -> [h,w,1] nearest neighbour (output values are a subset of the input values)"""
    h, w = int(size_hw[0]), int(size_hw[1])
    if tuple(depth_hw1.shape[:2]) == (h, w):
        return depth_hw1
    x = depth_hw1.permute(2, 0, 1)[None].float()
    return F.interpolate(x, size=(h, w), mode="nearest")[0].permute(1, 2, 0)


def masked_depth_l1(pred_hw1, gt_hw1):
    """mean |pred-gt| over pixels with gt > 0; denominator clamp(min=1) so a frame without valid depth gives 0.
    Pixels are selected BEFORE the reduction, so a non-finite prediction at an invalid pixel cannot poison the loss."""
    gt = resize_depth_nearest(gt_hw1.to(pred_hw1.device), pred_hw1.shape[:2])
    valid = gt > 0
    n = valid.sum().clamp(min=1)
    return torch.abs(pred_hw1 - gt)[valid].sum() / n


class SplatfactoDepthModel(SplatfactoModel):
    config: SplatfactoDepthModelConfig

    def get_loss_dict(self, outputs, batch, metrics_dict=None) -> Dict[str, torch.Tensor]:
        loss_dict = super().get_loss_dict(outputs, batch, metrics_dict)
        if self.training:
            if "depth_image" not in batch:
                raise RuntimeError("WP1: batch has no depth_image")
            loss_dict["depth_loss"] = self.config.depth_lambda * masked_depth_l1(outputs["depth"], batch["depth_image"])
        return loss_dict
