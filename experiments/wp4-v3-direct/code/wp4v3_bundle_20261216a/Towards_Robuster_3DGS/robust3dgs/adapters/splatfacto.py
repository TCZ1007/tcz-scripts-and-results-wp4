"""Stock Nerfstudio Splatfacto, unmodified.

This is the reference the custom subclass is checked against, and it covers
Stage 0 (built-in pose optimizer and bilateral grid).
"""
from __future__ import annotations

from robust3dgs.adapters.base import MethodAdapter, RunContext, register
from robust3dgs.adapters.nerfstudio_common import ns_export_command, ns_train_command


@register
class SplatfactoAdapter(MethodAdapter):
    name = "splatfacto"
    default_flags = {
        "pose_opt": "off",         # off | SO3xR3 | SE3
        "bilateral_grid": False,   # Nerfstudio's built-in bilateral grid
        "pose_lr": None,           # camera optimizer learning rate (default 1e-4)
        "pose_lr_warmup_steps": None,  # default 1000; set small for short runs
    }

    def train_commands(self, ctx: RunContext) -> list[list[str]]:
        f = self.resolve_flags(ctx.flags)
        if f["pose_opt"] is False:  # YAML reads a bare `off` as boolean false
            f["pose_opt"] = "off"
        model_args = [
            "--pipeline.model.camera-optimizer.mode", str(f["pose_opt"]),
            "--pipeline.model.use-bilateral-grid", str(bool(f["bilateral_grid"])),
        ]
        if f["pose_lr"] is not None:
            model_args += ["--optimizers.camera-opt.optimizer.lr", str(f["pose_lr"])]
        if f["pose_lr_warmup_steps"] is not None:
            model_args += ["--optimizers.camera-opt.scheduler.warmup-steps", str(f["pose_lr_warmup_steps"])]
        return [ns_train_command(ctx, "splatfacto", model_args)]

    def export_commands(self, ctx: RunContext) -> list[list[str]]:
        return [ns_export_command(ctx)]
