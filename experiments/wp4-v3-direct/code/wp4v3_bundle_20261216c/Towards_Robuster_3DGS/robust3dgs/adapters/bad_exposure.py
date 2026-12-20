"""BAD-Gaussians plus a per-image exposure gain (the Stage 2 alternative in the brief).

This module is only imported inside the BAD-Gaussians environment: the adapter
passes it to Nerfstudio through the ``NERFSTUDIO_METHOD_CONFIGS`` environment
variable, so nothing has to be installed there.

The exposure term is the same as ``exposure: scalar`` of robust-splatfacto: one
log-gain per training image applied to the blurred render, optionally with a
penalty on the mean log-gain.  Test views are rendered without it.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field, fields
from typing import Dict, List, Type

import torch
from bad_gaussians.bad_config_method import bad_gaussians as _base_spec
from bad_gaussians.bad_gaussians import BadGaussiansModel, BadGaussiansModelConfig
from nerfstudio.engine.optimizers import AdamOptimizerConfig
from nerfstudio.plugins.types import MethodSpecification

METHOD_NAME = "bad-gaussians-exposure"


@dataclass
class BadExposureModelConfig(BadGaussiansModelConfig):
    _target: Type = field(default_factory=lambda: BadExposureModel)
    exposure_reg_weight: float = 0.0
    """Penalty on the mean log-gain over all images (0 = off)."""


class BadExposureModel(BadGaussiansModel):
    config: BadExposureModelConfig

    def populate_modules(self):
        super().populate_modules()
        self.exposure_log_gain = torch.nn.Parameter(torch.zeros(self.num_train_data, 1))

    def get_param_groups(self) -> Dict[str, List[torch.nn.Parameter]]:
        groups = super().get_param_groups()
        groups["exposure"] = [self.exposure_log_gain]
        return groups

    def get_outputs(self, camera, mode="uniform"):
        outputs = super().get_outputs(camera, mode)
        training = self.training and torch.is_grad_enabled()
        if training and "rgb" in outputs and camera.metadata is not None and "cam_idx" in camera.metadata:
            gain = torch.exp(self.exposure_log_gain[int(camera.metadata["cam_idx"])])
            outputs["rgb"] = (outputs["rgb"] * gain).clamp(0.0, 1.0)
        return outputs

    def get_loss_dict(self, outputs, batch, metrics_dict=None):
        loss_dict = super().get_loss_dict(outputs, batch, metrics_dict)
        if self.training and self.config.exposure_reg_weight > 0:
            loss_dict["exposure_reg"] = self.config.exposure_reg_weight * (self.exposure_log_gain.mean() ** 2)
        return loss_dict


def bad_gaussians_exposure() -> MethodSpecification:
    config = copy.deepcopy(_base_spec.config)
    old = config.pipeline.model
    config.pipeline.model = BadExposureModelConfig(**{f.name: getattr(old, f.name) for f in fields(old) if f.name != "_target"})
    config.method_name = METHOD_NAME
    config.optimizers["exposure"] = {"optimizer": AdamOptimizerConfig(lr=5e-3, eps=1e-15), "scheduler": None}
    return MethodSpecification(config=config, description="BAD-Gaussians with a per-image exposure gain")
