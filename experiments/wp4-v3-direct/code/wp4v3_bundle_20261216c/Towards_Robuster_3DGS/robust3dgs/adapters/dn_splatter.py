"""DN-Splatter (Turkulainen et al. 2024, github.com/maturk/dn-splatter).

Depth and normal priors for Gaussian splatting.  We use sensor depth for the
depth loss and, optionally, normals derived from that depth, so no monocular
normal network is needed.
"""
from __future__ import annotations

from robust3dgs.adapters.base import MethodAdapter, RunContext, register
from robust3dgs.adapters.nerfstudio_common import DATAPARSER_ARGS, ns_export_command, ns_train_command


@register
class DNSplatterAdapter(MethodAdapter):
    name = "dn_splatter"
    env = "r3dgs-dn"
    setup_hint = "envs/setup_external.sh dn_splatter"
    default_flags = {
        "depth_loss": 0.2,        # DN-Splatter's depth-lambda; 0 switches the sensor-depth loss off
        "normal_loss": True,      # normal regularisation, supervised by normals computed from sensor depth
        "pose_opt": "off",        # Nerfstudio camera optimizer: off | SO3xR3 | SE3
        "pose_lr": None,
        "pose_lr_warmup_steps": None,
    }

    def train_commands(self, ctx: RunContext) -> list[list[str]]:
        f = self.resolve_flags(ctx.flags)
        mode = "off" if f["pose_opt"] is False else str(f["pose_opt"])
        m = "--pipeline.model."
        args = [
            m + "use-depth-loss", str(float(f["depth_loss"]) > 0),
            m + "depth-lambda", str(float(f["depth_loss"])),
            m + "use-normal-loss", str(bool(f["normal_loss"])),
            m + "normal-supervision", "depth",
            m + "camera-optimizer.mode", mode,
        ]
        if f["pose_lr"] is not None:
            args += ["--optimizers.camera-opt.optimizer.lr", str(f["pose_lr"])]
        if f["pose_lr_warmup_steps"] is not None:
            args += ["--optimizers.camera-opt.scheduler.warmup-steps", str(f["pose_lr_warmup_steps"])]
        depth_unit = 1.0 / float(ctx.dataset.get("depth_scale", 1000.0))
        dataparser_args = DATAPARSER_ARGS + [
            "--depth-unit-scale-factor", repr(depth_unit), "--load-3D-points", "False",
            "--load-normals", "False", "--load-pcd-normals", "False", "--load-depths", "True",
        ]
        return [ns_train_command(ctx, "dn-splatter", args, dataparser="normal-nerfstudio", dataparser_args=dataparser_args)]

    def export_commands(self, ctx: RunContext) -> list[list[str]]:
        return [ns_export_command(ctx)]
