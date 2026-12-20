"""Command builders shared by all Nerfstudio-based adapters."""
from __future__ import annotations

from pathlib import Path

from robust3dgs.adapters.base import RunContext

# Poses are passed through untouched so the scene stays metric (see DECISIONS.md #14).
DATAPARSER_ARGS = ["--orientation-method", "none", "--center-method", "none", "--auto-scale-poses", "False"]


def ns_train_command(ctx: RunContext, method: str, model_args: list[str], dataparser: str = "nerfstudio-data",
                     dataparser_args: list[str] | None = None, extra: list[str] | None = None) -> list[str]:
    iters = int(ctx.train.get("max_iterations", 30000))
    depth_unit = 1.0 / float(ctx.dataset.get("depth_scale", 1000.0))
    cmd = [
        "python", "-m", "robust3dgs.adapters.ns_train", "--r3dgs-cost-file", str(ctx.run_dir / "cost_inprocess.json"),
        method,
        "--data", str(ctx.data_dir),
        "--output-dir", str(ctx.work_dir), "--experiment-name", "exp", "--timestamp", "run",
        "--max-num-iterations", str(iters),
        "--machine.seed", str(ctx.seed),
        "--vis", "tensorboard",
        "--viewer.quit-on-train-completion", "True",
        "--steps-per-save", str(max(iters, 1)),
        "--steps-per-eval-batch", "0", "--steps-per-eval-image", "0", "--steps-per-eval-all-images", "0",
    ]
    cmd += model_args + list(ctx.train.get("extra_args", [])) + (extra or [])
    cmd += [dataparser] + (DATAPARSER_ARGS if dataparser_args is None else dataparser_args)
    if dataparser == "nerfstudio-data":
        cmd += ["--depth-unit-scale-factor", repr(depth_unit), "--load-3D-points", "False"]
    return cmd


def find_config(ctx: RunContext) -> Path:
    """Nerfstudio writes <work>/exp/<method>/run/config.yml; the method folder name varies."""
    found = sorted(ctx.work_dir.glob("exp/*/run/config.yml"))
    return found[0] if found else ctx.work_dir / "exp" / "METHOD" / "run" / "config.yml"


def ns_export_command(ctx: RunContext) -> list[str]:
    return [
        "python", "-m", "robust3dgs.adapters.ns_export",
        "--config", str(find_config(ctx)), "--out", str(ctx.run_dir), "--gt-data", str(ctx.gt_dir),
        "--alignment", str(ctx.eval.get("alignment", "sim3")),
        "--align-test-poses", str(ctx.eval.get("align_test_poses", "auto")),
    ]
