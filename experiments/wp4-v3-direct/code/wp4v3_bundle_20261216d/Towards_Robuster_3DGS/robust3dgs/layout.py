"""The common per-run output layout that every method must produce.

    <run_dir>/
      run.json                 spec + stage status + cost (written by the runner)
      train.log, export.log    captured output of the method commands
      train/                   method-private files (checkpoints, configs)
      renders/test/<stem>.png  8-bit RGB renders of the clean held-out views
      depth/test/<stem>.png    uint16 rendered depth, metres * export.json["depth_scale"]
      poses_refined.json       training poses the model ended up with (world frame)
      export.json              num_gaussians, alignment used for test poses, switches
      cost_inprocess.json      optional: peak torch GPU memory measured in-process
      metrics.json             written by the evaluator

``<stem>`` is the file stem of the test image in the dataset (frame_00007).
Poses are 4x4 camera-to-world, OpenGL camera axes, in the dataset world frame,
i.e. directly comparable with ``transforms.json`` of the clean dataset.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

EXPORT_DEPTH_SCALE = 5000.0  # uint16 value / scale = metres (max 13.1 m)


def renders_dir(run_dir: Path, split: str = "test") -> Path:
    return Path(run_dir) / "renders" / split


def depth_dir(run_dir: Path, split: str = "test") -> Path:
    return Path(run_dir) / "depth" / split


def load_transforms(data_dir: Path) -> dict:
    return json.loads((Path(data_dir) / "transforms.json").read_text())


def split_frames(transforms: dict, split: str) -> list[dict]:
    """Frames of a split, in file order.  Falls back to all frames if no split lists exist."""
    key = f"{split}_filenames"
    if key not in transforms:
        return list(transforms["frames"])
    wanted = set(transforms[key])
    return [f for f in transforms["frames"] if f["file_path"] in wanted]


def poses_by_stem(frames: list[dict]) -> dict[str, np.ndarray]:
    return {Path(f["file_path"]).stem: np.array(f["transform_matrix"], dtype=float) for f in frames}


def write_poses(path: Path, stems: list[str], c2w: np.ndarray, refined: bool, extra: dict | None = None) -> None:
    data = {
        "refined": bool(refined),
        "convention": "camera-to-world 4x4, OpenGL camera axes, dataset world frame",
        "frames": [{"stem": s, "transform_matrix": np.asarray(T, dtype=float).tolist()} for s, T in zip(stems, c2w)],
    }
    if extra:
        data.update(extra)
    Path(path).write_text(json.dumps(data, indent=1))


def read_poses(path: Path) -> tuple[dict[str, np.ndarray], bool]:
    data = json.loads(Path(path).read_text())
    return {f["stem"]: np.array(f["transform_matrix"], dtype=float) for f in data["frames"]}, bool(data.get("refined", False))


def encode_depth(depth_m: np.ndarray) -> np.ndarray:
    d = np.nan_to_num(np.asarray(depth_m, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    return np.clip(np.round(d * EXPORT_DEPTH_SCALE), 0, 65535).astype(np.uint16)
