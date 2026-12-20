"""DepthDatasetWP1 (EXPERIMENT_PLAN §7).

nerfstudio's DepthDataset silently falls back to generating ZoeDepth pseudo-depth (torch.hub download + forced ranking
loss) in __init__ when the dataparser gives no depth files (depth_dataset.py:49-103). That must never happen in WP1, so
the checks run BEFORE super().__init__ and raise RuntimeError. get_metadata additionally sets every pixel whose depth is
outside [0.1, 5.0] m (plan §3) to 0 (= invalid), so the model side needs no knowledge of the dataparser scale.
Units: depth_image comes out of DepthDataset in scene units = PNG * depth_unit_scale_factor * dataparser_scale.
"""
import os

import torch

from nerfstudio.data.datasets.depth_dataset import DepthDataset

DEPTH_MIN_M = 0.1          # plan §3 depth valid range (inclusive)
DEPTH_MAX_M = 5.0
RANGE_REL_TOL = 1e-5       # float32 round-off guard at the range ends (PNG quantisation is 2e-4 m, i.e. 4e-5 relative at 5 m)


def check_depth_metadata(dataparser_outputs):
    """Fail fast (RuntimeError) if the dataparser did not provide one existing depth file per image."""
    n = len(dataparser_outputs.image_filenames)
    md = dataparser_outputs.metadata
    fns = md.get("depth_filenames") if md is not None else None
    if not fns:
        raise RuntimeError("WP1: dataparser gave no depth_filenames; refusing to fall back to pseudo-depth (ZoeDepth)")
    if len(fns) != n:
        raise RuntimeError("WP1: %d depth files for %d images" % (len(fns), n))
    missing = [str(f) for f in fns if not os.path.isfile(str(f))]
    if missing:
        raise RuntimeError("WP1: %d depth files do not exist, first: %s" % (len(missing), missing[0]))


def mask_depth_range(depth_scene, scale):
    """depth in scene units -> same tensor with pixels outside [0.1, 5.0] m (or <= 0) set to 0"""
    lo = DEPTH_MIN_M * scale * (1.0 - RANGE_REL_TOL)
    hi = DEPTH_MAX_M * scale * (1.0 + RANGE_REL_TOL)
    ok = (depth_scene >= lo) & (depth_scene <= hi)
    return torch.where(ok, depth_scene, torch.zeros_like(depth_scene))


class DepthDatasetWP1(DepthDataset):
    """DepthDataset that refuses the pseudo-depth fallback and zeroes out-of-range depth."""

    def __init__(self, dataparser_outputs, scale_factor: float = 1.0):
        check_depth_metadata(dataparser_outputs)         # BEFORE super().__init__ (that is where ZoeDepth would start)
        super().__init__(dataparser_outputs, scale_factor)
        if self.depth_filenames is None:                 # cannot happen after the check; belt and braces
            raise RuntimeError("WP1: DepthDataset switched to pseudo-depth")

    def get_metadata(self, data):
        md = super().get_metadata(data)
        md["depth_image"] = mask_depth_range(md["depth_image"], float(self._dataparser_outputs.dataparser_scale))
        return md
