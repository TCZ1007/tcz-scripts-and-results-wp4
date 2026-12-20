"""BAD-Gaussians (Zhao et al. 2024, github.com/WU-CVGL/BAD-Gaussians).

Models motion blur by optimising a short camera trajectory per image and
averaging renders along it.  It always optimises poses; the pose reported as
"refined" is the mid-exposure pose of each trajectory, and test views are
rendered sharp at the (aligned) clean test poses.
"""
from __future__ import annotations

from robust3dgs.adapters.base import MethodAdapter, RunContext, register
from robust3dgs.adapters.nerfstudio_common import ns_export_command, ns_train_command


@register
class BadGaussiansAdapter(MethodAdapter):
    name = "bad_gaussians"
    env = "r3dgs-bad"
    setup_hint = "envs/setup_external.sh bad_gaussians"
    default_flags = {
        "trajectory": "linear",      # linear | cubic  (spline through the exposure)
        "num_virtual_views": 10,     # renders averaged per training image
        "pose_lr": None,             # trajectory learning rate (default 1e-3)
        "exposure": "none",          # none | scalar: our per-image gain added on top (robust3dgs/adapters/bad_exposure.py)
        "exposure_reg": 0.0,         # penalty on the mean log-gain (needs exposure: scalar)
    }
    EXPOSURE_METHOD = "bad-gaussians-exposure=robust3dgs.adapters.bad_exposure:bad_gaussians_exposure"

    def resolve_flags(self, flags: dict) -> dict:
        f = super().resolve_flags(flags)
        if f["trajectory"] not in ("linear", "cubic"):
            raise ValueError(f"trajectory must be linear or cubic, got {f['trajectory']!r}")
        if f["exposure"] not in ("none", "scalar"):
            raise ValueError(f"exposure must be none or scalar, got {f['exposure']!r}")
        if f["exposure"] == "none" and f["exposure_reg"] > 0:
            raise ValueError("exposure_reg needs exposure: scalar")
        return f

    def environment(self, ctx: RunContext) -> dict[str, str]:
        # registers the extended method with Nerfstudio without installing anything in the env
        return {"NERFSTUDIO_METHOD_CONFIGS": self.EXPOSURE_METHOD} if self.resolve_flags(ctx.flags)["exposure"] == "scalar" else {}

    def train_commands(self, ctx: RunContext) -> list[list[str]]:
        f = self.resolve_flags(ctx.flags)
        args = [
            "--pipeline.model.camera-optimizer.mode", str(f["trajectory"]),
            "--pipeline.model.camera-optimizer.num-virtual-views", str(int(f["num_virtual_views"])),
        ]
        if f["pose_lr"] is not None:
            args += ["--optimizers.camera-opt.optimizer.lr", str(f["pose_lr"])]
        method = "bad-gaussians"
        if f["exposure"] == "scalar":
            method = "bad-gaussians-exposure"
            args += ["--pipeline.model.exposure-reg-weight", str(float(f["exposure_reg"]))]
        return [ns_train_command(ctx, method, args)]

    def export_commands(self, ctx: RunContext) -> list[list[str]]:
        return [ns_export_command(ctx)]
