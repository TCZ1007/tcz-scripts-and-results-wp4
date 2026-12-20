"""Registers ``robust-splatfacto`` with Nerfstudio (entry point in pyproject.toml).

The trainer settings mirror Nerfstudio's stock ``splatfacto`` (a test checks
this), so with every switch off the two methods are the same.
"""
from __future__ import annotations

from nerfstudio.configs.base_config import ViewerConfig
from nerfstudio.data.dataparsers.nerfstudio_dataparser import NerfstudioDataParserConfig
from nerfstudio.engine.optimizers import AdamOptimizerConfig
from nerfstudio.engine.schedulers import ExponentialDecaySchedulerConfig
from nerfstudio.engine.trainer import TrainerConfig
from nerfstudio.pipelines.base_pipeline import VanillaPipelineConfig
from nerfstudio.plugins.types import MethodSpecification

from robust3dgs.methods.data import RobustDataManagerConfig
from robust3dgs.methods.model import RobustSplatfactoModelConfig
from robust3dgs.methods.schedulers import PoseExponentialDecaySchedulerConfig

METHOD_NAME = "robust-splatfacto"

robust_splatfacto = MethodSpecification(
    config=TrainerConfig(
        method_name=METHOD_NAME,
        steps_per_eval_image=100,
        steps_per_eval_batch=0,
        steps_per_save=2000,
        steps_per_eval_all_images=1000,
        max_num_iterations=30000,
        mixed_precision=False,
        pipeline=VanillaPipelineConfig(
            datamanager=RobustDataManagerConfig(
                dataparser=NerfstudioDataParserConfig(load_3D_points=True),
                cache_images_type="uint8",
            ),
            model=RobustSplatfactoModelConfig(),
        ),
        optimizers={
            "means": {
                "optimizer": AdamOptimizerConfig(lr=1.6e-4, eps=1e-15),
                "scheduler": ExponentialDecaySchedulerConfig(lr_final=1.6e-6, max_steps=30000),
            },
            "features_dc": {"optimizer": AdamOptimizerConfig(lr=0.0025, eps=1e-15), "scheduler": None},
            "features_rest": {"optimizer": AdamOptimizerConfig(lr=0.0025 / 20, eps=1e-15), "scheduler": None},
            "opacities": {"optimizer": AdamOptimizerConfig(lr=0.05, eps=1e-15), "scheduler": None},
            "scales": {"optimizer": AdamOptimizerConfig(lr=0.005, eps=1e-15), "scheduler": None},
            "quats": {"optimizer": AdamOptimizerConfig(lr=0.001, eps=1e-15), "scheduler": None},
            "camera_opt": {
                "optimizer": AdamOptimizerConfig(lr=1e-4, eps=1e-15),
                "scheduler": ExponentialDecaySchedulerConfig(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0),
            },
            "bilateral_grid": {
                "optimizer": AdamOptimizerConfig(lr=2e-3, eps=1e-15),
                "scheduler": ExponentialDecaySchedulerConfig(lr_final=1e-4, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0),
            },
            # additions (only used when the matching switch is on):
            # per-image exposure parameters (scalar / affine / linear)
            "exposure": {
                "optimizer": AdamOptimizerConfig(lr=5e-3, eps=1e-15),
                "scheduler": ExponentialDecaySchedulerConfig(lr_final=5e-4, max_steps=30000),
            },
            # shared time offset, in units of camera_optimizer.time_offset_unit (10 ms)
            "camera_time": {
                "optimizer": AdamOptimizerConfig(lr=1e-3, eps=1e-15),
                "scheduler": ExponentialDecaySchedulerConfig(lr_final=1e-5, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0),
            },
            # exposure time of the blur model, in units of 10 ms
            "blur": {
                "optimizer": AdamOptimizerConfig(lr=2e-3, eps=1e-15),
                "scheduler": ExponentialDecaySchedulerConfig(lr_final=1e-4, max_steps=30000),
            },
            # per-frame motion of the blur model (scene units, radians)
            "blur_frame": {
                "optimizer": AdamOptimizerConfig(lr=2e-4, eps=1e-15),
                "scheduler": ExponentialDecaySchedulerConfig(lr_final=2e-6, max_steps=30000),
            },
            # WP4 v2: rotation / translation of the per-frame SO3xR3 correction as two groups (camera split_groups);
            # defaults = round-1 H (lr 1e-3, cosine warm-up 1000 from 0, decay to 5e-4 lr0 at 30000); the v2 methods set
            # lr, lr_final and the D switch per group (robust3dgs.methods.cli, pose_split)
            "camera_opt_rot": {
                "optimizer": AdamOptimizerConfig(lr=1e-3, eps=1e-15),
                "scheduler": PoseExponentialDecaySchedulerConfig(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0),
            },
            "camera_opt_trans": {
                "optimizer": AdamOptimizerConfig(lr=1e-3, eps=1e-15),
                "scheduler": PoseExponentialDecaySchedulerConfig(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0),
            },
            # knots of the smooth pose correction (same units and schedule as camera_opt)
            "camera_spline": {
                "optimizer": AdamOptimizerConfig(lr=1e-4, eps=1e-15),
                "scheduler": ExponentialDecaySchedulerConfig(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0),
            },
        },
        viewer=ViewerConfig(num_rays_per_chunk=1 << 15),
        vis="viewer",
    ),
    description="Splatfacto with switchable robustness corrections (pose, exposure, depth, blur).",
)
