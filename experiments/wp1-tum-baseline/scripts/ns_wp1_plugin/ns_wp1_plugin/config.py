"""Method registration for WP1 (EXPERIMENT_PLAN §7): 'splatfacto-depth-wp1'.
The config is a deep copy of nerfstudio's own method_configs['splatfacto'] with ONLY these differences (test T1 enforces
the exact set): method_name, pipeline.datamanager._target (FullImageDatamanager[DepthDatasetWP1]),
pipeline.model._target (SplatfactoDepthModel), pipeline.model.output_depth_during_training (True),
pipeline.model.depth_lambda (0.2, fixed; not overridable from the command line by the run wrapper's whitelist).
Import order: nerfstudio.configs.method_configs first (the entry point is loaded from inside that module)."""
import copy
import dataclasses

from nerfstudio.configs.method_configs import method_configs
from nerfstudio.data.datamanagers.full_images_datamanager import FullImageDatamanager
from nerfstudio.models.splatfacto import SplatfactoModelConfig
from nerfstudio.plugins.types import MethodSpecification

from ns_wp1_plugin.depth_dataset import DepthDatasetWP1
from ns_wp1_plugin.depth_model import SplatfactoDepthModelConfig

METHOD_NAME = "splatfacto-depth-wp1"
DEPTH_LAMBDA = 0.2        # DN-Splatter README "0.2 recommended"; order of magnitude with a source, not tuned (plan §3)


def build_config():
    cfg = copy.deepcopy(method_configs["splatfacto"])
    cfg.method_name = METHOD_NAME
    cfg.pipeline.datamanager._target = FullImageDatamanager[DepthDatasetWP1]
    base = cfg.pipeline.model
    kw = {f.name: getattr(base, f.name) for f in dataclasses.fields(SplatfactoModelConfig) if f.name != "_target"}
    kw["depth_lambda"] = DEPTH_LAMBDA
    kw["output_depth_during_training"] = True
    cfg.pipeline.model = SplatfactoDepthModelConfig(**kw)
    return cfg


splatfacto_depth_wp1_spec = MethodSpecification(
    config=build_config(),
    description="WP1 baseline B1: splatfacto + sensor depth L1 (depth_lambda=0.2); fails fast without depth files.",
)
