"""Datamanager for the robust Splatfacto method.

Adds three optional things on top of Nerfstudio's full-image datamanager:
  * ``load_depth``: sensor depth in every training batch (for the depth loss),
  * ``depth_init``: seed points back-projected from sensor depth with the
    training poses as given (possibly perturbed: no ground truth is used),
  * ``sharpness``: a relative sharpness score per training frame (for blur
    down-weighting), computed from the training images themselves,
  * ``pose_trajectory``: timestamps (parsed from the image file names, TUM
    style ``<seconds>.png``) and the training poses as given, handed to the
    model for the shared pose corrections (time offset, spline).
With all of them off it is the stock datamanager.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Type

import numpy as np
import torch
from nerfstudio.data.datamanagers.full_images_datamanager import FullImageDatamanager, FullImageDatamanagerConfig
from nerfstudio.data.datasets.base_dataset import InputDataset
from nerfstudio.data.utils.data_utils import get_depth_image_from_path
from nerfstudio.utils.rich_utils import CONSOLE


class RobustDataset(InputDataset):
    """InputDataset that can also return the sensor depth map (never invents one)."""

    exclude_batch_keys_from_device = InputDataset.exclude_batch_keys_from_device + ["depth_image"]

    def __init__(self, dataparser_outputs, scale_factor: float = 1.0, load_depth: bool = False):
        super().__init__(dataparser_outputs, scale_factor)
        self.depth_filenames = self.metadata.get("depth_filenames")
        self.depth_unit_scale_factor = self.metadata.get("depth_unit_scale_factor", 1.0)
        self.load_depth = bool(load_depth)
        if self.load_depth and not self.depth_filenames:
            raise ValueError("depth was requested (depth loss / depth init) but the dataset has no depth files")

    def depth_scale(self) -> float:
        """Raw depth value -> scene units (metres times the dataparser scale)."""
        return float(self.depth_unit_scale_factor) * float(self._dataparser_outputs.dataparser_scale)

    def get_metadata(self, data: Dict) -> Dict:
        if not self.load_depth:
            return {}
        idx = data["image_idx"]
        h, w = data["image"].shape[:2]
        return {"depth_image": get_depth_image_from_path(self.depth_filenames[idx], height=h, width=w, scale_factor=self.depth_scale())}


def laplacian_variance(image: torch.Tensor) -> float:
    """Variance of the Laplacian of the grey image: the classic focus/sharpness measure.

    image: [H, W, 3] uint8 or float in [0, 1].
    """
    img = image.float()
    if image.dtype == torch.uint8:
        img = img / 255.0
    grey = (img[..., :3] * torch.tensor([0.299, 0.587, 0.114], device=img.device)).sum(-1)[None, None]
    k = torch.tensor([[0.0, 1.0, 0.0], [1.0, -4.0, 1.0], [0.0, 1.0, 0.0]], device=img.device)[None, None]
    return float(torch.nn.functional.conv2d(grey, k).var())


def relative_sharpness(scores: np.ndarray, window: int) -> np.ndarray:
    """Sharpness of each frame relative to the median of its temporal neighbours, clipped to [0, 1].

    Neighbouring frames see almost the same content, so a frame that is much
    less sharp than its neighbours is blurred rather than merely texture-poor.
    ``window`` <= 0 or >= number of frames uses the global median.
    """
    scores = np.asarray(scores, dtype=np.float64)
    n = len(scores)
    if n == 0:
        return scores
    if window <= 0 or window >= n:
        ref = np.full(n, np.median(scores))
    else:
        half = window // 2
        # Symmetric window that shrinks towards the ends of the sequence: a one-sided
        # window would mistake a trend in scene texture for blur.  The very first and
        # last frame are therefore never flagged.
        ref = np.array([np.median(scores[i - min(half, i, n - 1 - i): i + min(half, i, n - 1 - i) + 1]) for i in range(n)])
    return np.clip(scores / np.maximum(ref, 1e-12), 0.0, 1.0)


def backproject_depth(depth: np.ndarray, rgb: np.ndarray, c2w: np.ndarray, fx, fy, cx, cy, num: int,
                      rng: np.random.Generator, max_depth: float = 0.0):
    """Random valid pixels of one frame -> world points (OpenGL camera convention) and their colours."""
    valid = depth > 0
    if max_depth > 0:
        valid &= depth <= max_depth
    v, u = np.nonzero(valid)
    if len(u) == 0:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.uint8)
    pick = rng.choice(len(u), size=min(num, len(u)), replace=False)
    u, v = u[pick], v[pick]
    d = depth[v, u]
    cam = np.stack([(u + 0.5 - cx) / fx * d, -(v + 0.5 - cy) / fy * d, -d], -1)
    world = cam @ c2w[:3, :3].T + c2w[:3, 3]
    return world.astype(np.float32), rgb[v, u].astype(np.uint8)


@dataclass
class RobustDataManagerConfig(FullImageDatamanagerConfig):
    _target: Type = field(default_factory=lambda: RobustDataManager)
    load_depth: bool = False
    """Provide sensor depth in the training batches."""
    depth_init: bool = False
    """Initialise Gaussians from back-projected sensor depth instead of SfM points / random."""
    depth_init_num_points: int = 100_000
    """Total number of seed points, spread evenly over the training frames."""
    depth_init_max_depth: float = 0.0
    """Ignore depth beyond this value in scene units (0 = no limit)."""
    depth_init_seed: int = 0
    sharpness: bool = False
    """Compute the relative sharpness score of every training frame."""
    sharpness_window: int = 9
    """Number of temporal neighbours the score is taken relative to (0 = all frames)."""
    pose_trajectory: bool = False
    """Hand the training timestamps and poses (as given) to the model, for the time-offset / spline pose corrections."""
    epipolar: bool = False
    """WP4 v2: hand the training cameras as given (input poses, scene frame), their file names, K and the scene scale to
    the model for the single-pair epipolar term (robust3dgs.v2.epipolar).  No clean pose is used."""
    exposure_oracle: str = ""
    """Diagnostic only: JSON {image file name: log2 gain}; the model's linear exposure gains are set to these and
    frozen (upper bound of what a per-image exposure model can recover).  Empty = off."""


TRAJECTORY_KEY = "r3dgs_trajectory"
EPIPOLAR_KEY = "r3dgs_epipolar"
EXPOSURE_ORACLE_KEY = "r3dgs_exposure_oracle"


def exposure_oracle_gains(path, filenames) -> np.ndarray:
    """JSON {file name: log2 gain} -> natural-log gains in the order of `filenames` (matched by base name)."""
    import json

    with open(path) as fh:
        table = {str(k).replace("\\", "/").rsplit("/", 1)[-1]: float(v) for k, v in json.load(fh).items()}
    out = []
    for f in filenames:
        key = str(f).replace("\\", "/").rsplit("/", 1)[-1]
        if key not in table:
            raise KeyError("exposure_oracle: no gain for %s" % key)
        out.append(table[key] * float(np.log(2.0)))
    return np.asarray(out, dtype=np.float64)


def timestamps_from_filenames(filenames) -> np.ndarray:
    """TUM-style image names ``<seconds>.png`` -> seconds (float64).  Raises if a name is not a number."""
    out = []
    for f in filenames:
        stem = str(f).replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
        try:
            out.append(float(stem))
        except ValueError:
            raise ValueError("pose_trajectory needs timestamps as image names (<seconds>.png), got %r" % (str(f),))
    return np.asarray(out, dtype=np.float64)


class RobustDataManager(FullImageDatamanager[RobustDataset]):
    config: RobustDataManagerConfig

    def __init__(self, config: RobustDataManagerConfig, *args, **kwargs):
        super().__init__(config, *args, **kwargs)
        if self.config.depth_init:
            self._seed_from_depth()
        if self.config.pose_trajectory:
            ds = self.train_dataset
            traj = {"times": timestamps_from_filenames(ds.image_filenames),
                    "c2w": ds.cameras.camera_to_worlds.detach().cpu().numpy().astype(np.float64)}
            # the model receives train_dataset.metadata (a copy of the dataparser's)
            ds.metadata[TRAJECTORY_KEY] = traj
            CONSOLE.log("pose_trajectory: %d frames over %.2f s" % (len(traj["times"]), float(np.ptp(traj["times"]))))
        if self.config.epipolar:
            ds = self.train_dataset
            cams = ds.cameras
            fx, fy = cams.fx.reshape(-1).double(), cams.fy.reshape(-1).double()
            cx, cy = cams.cx.reshape(-1).double(), cams.cy.reshape(-1).double()
            if any(float((v - v[0]).abs().max()) > 0 for v in (fx, fy, cx, cy)):
                raise ValueError("epipolar: the training cameras do not share one K")
            K = np.array([[float(fx[0]), 0.0, float(cx[0])], [0.0, float(fy[0]), float(cy[0])], [0.0, 0.0, 1.0]])
            ds.metadata[EPIPOLAR_KEY] = {"c2w": cams.camera_to_worlds.detach().cpu().numpy().astype(np.float64),
                                         "names": [str(x) for x in ds.image_filenames], "K": K,
                                         "wh": [int(cams.width.reshape(-1)[0]), int(cams.height.reshape(-1)[0])],
                                         "scale": float(self.train_dataparser_outputs.dataparser_scale)}
            CONSOLE.log("epipolar: %d training cameras handed to the model" % len(ds))
        if self.config.exposure_oracle:
            ds = self.train_dataset
            g = exposure_oracle_gains(self.config.exposure_oracle, ds.image_filenames)
            ds.metadata[EXPOSURE_ORACLE_KEY] = g
            CONSOLE.log("exposure_oracle: %d gains, sd %.3f EV (diagnostic)" % (len(g), float(np.std(g) / np.log(2.0))))

    def create_train_dataset(self) -> RobustDataset:
        return RobustDataset(self.train_dataparser_outputs, self.config.camera_res_scale_factor,
                             load_depth=self.config.load_depth)

    def create_eval_dataset(self) -> RobustDataset:
        return RobustDataset(self.dataparser.get_dataparser_outputs(split=self.test_split),
                             self.config.camera_res_scale_factor, load_depth=False)

    # ------------------------------------------------------------------ depth init
    def _seed_from_depth(self) -> None:
        import cv2

        ds = self.train_dataset
        if not ds.depth_filenames:
            raise ValueError("depth_init needs depth files in the dataset")
        cams = ds.cameras
        n = len(ds)
        per_frame = max(1, self.config.depth_init_num_points // n)
        rng = np.random.default_rng(self.config.depth_init_seed)
        pts, cols = [], []
        for i in range(n):
            depth = cv2.imread(str(ds.depth_filenames[i]), cv2.IMREAD_ANYDEPTH).astype(np.float32) * ds.depth_scale()
            rgb = cv2.cvtColor(cv2.imread(str(ds.image_filenames[i])), cv2.COLOR_BGR2RGB)
            if rgb.shape[:2] != depth.shape[:2]:
                depth = cv2.resize(depth, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
            sx = rgb.shape[1] / float(cams.width[i])  # in case cameras were rescaled
            p, c = backproject_depth(depth, rgb, cams.camera_to_worlds[i].numpy().astype(np.float64),
                                     float(cams.fx[i]) * sx, float(cams.fy[i]) * sx, float(cams.cx[i]) * sx, float(cams.cy[i]) * sx,
                                     per_frame, rng, self.config.depth_init_max_depth)
            pts.append(p)
            cols.append(c)
        xyz = torch.from_numpy(np.concatenate(pts))
        rgb = torch.from_numpy(np.concatenate(cols))
        self.train_dataparser_outputs.metadata["points3D_xyz"] = xyz
        self.train_dataparser_outputs.metadata["points3D_rgb"] = rgb
        CONSOLE.log(f"depth_init: {len(xyz)} seed points from {n} depth maps")

    # ------------------------------------------------------------------- caching
    def _load_images(self, split: Literal["train", "eval"], cache_images_device: Literal["cpu", "gpu"]) -> List[Dict[str, torch.Tensor]]:
        cache = super()._load_images(split, cache_images_device)
        if split != "train":
            return cache
        if cache_images_device == "gpu":
            for c in cache:
                if "depth_image" in c:
                    c["depth_image"] = c["depth_image"].to(self.device)
        if self.config.sharpness:
            scores = np.array([laplacian_variance(c["image"]) for c in cache])
            rel = relative_sharpness(scores, self.config.sharpness_window)
            mean = float(rel.mean())
            for c, r in zip(cache, rel):
                c["sharpness_rel"] = torch.tensor(float(r))
                c["sharpness_rel_mean"] = torch.tensor(mean)
            self.sharpness_scores, self.sharpness_rel = scores, rel
            CONSOLE.log(f"sharpness: relative score min {rel.min():.2f}, mean {mean:.2f} over {len(rel)} frames")
        return cache
