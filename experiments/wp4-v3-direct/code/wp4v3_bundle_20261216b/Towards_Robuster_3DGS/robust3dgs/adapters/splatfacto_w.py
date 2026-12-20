"""Splatfacto-W (Xu et al. 2024, github.com/KevinXu02/splatfacto-w).

Per-image appearance embeddings on top of Splatfacto.  We wrap the
``splatfacto-w-light`` variant, which reads ordinary Nerfstudio data; the full
variant needs the NeRF-W (Phototourism) data layout.  At test time the model
uses the average appearance embedding, i.e. no per-test-image fitting.
"""
from __future__ import annotations

from robust3dgs.adapters.base import MethodAdapter, RunContext, register
from robust3dgs.adapters.nerfstudio_common import ns_export_command, ns_train_command


@register
class SplatfactoWAdapter(MethodAdapter):
    name = "splatfacto_w"
    env = "r3dgs-sfw"
    setup_hint = "envs/setup_external.sh splatfacto_w"
    default_flags = {
        "pose_opt": "off",             # its camera optimizer is Nerfstudio's: off | SO3xR3 | SE3
        "pose_lr": None,
        "pose_lr_warmup_steps": None,
    }

    def train_commands(self, ctx: RunContext) -> list[list[str]]:
        f = self.resolve_flags(ctx.flags)
        mode = "off" if f["pose_opt"] is False else str(f["pose_opt"])
        args = ["--pipeline.model.camera-optimizer.mode", mode]
        if f["pose_lr"] is not None:
            args += ["--optimizers.camera-opt.optimizer.lr", str(f["pose_lr"])]
        if f["pose_lr_warmup_steps"] is not None:
            args += ["--optimizers.camera-opt.scheduler.warmup-steps", str(f["pose_lr_warmup_steps"])]
        return [ns_train_command(ctx, "splatfacto-w-light", args)]

    def export_commands(self, ctx: RunContext) -> list[list[str]]:
        return [ns_export_command(ctx)]
