"""Shared fixtures: a synthetic TUM-format sequence so tests need no download."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def make_fake_tum(raw: Path, n: int = 80, hz: float = 30.0, size=(64, 48)) -> Path:
    """Camera slides along +x looking at a textured plane at z = 2 m."""
    (raw / "rgb").mkdir(parents=True)
    (raw / "depth").mkdir()
    w, h = size
    rng = np.random.default_rng(0)
    texture = (rng.random((h, w * 4, 3)) * 255).astype(np.uint8)
    texture = cv2.GaussianBlur(texture, (0, 0), 2)
    t0 = 1000.0
    rgb_lines, depth_lines, gt_lines = ["# rgb"], ["# depth"], ["# gt"]
    for i in range(n):
        t = t0 + i / hz
        shift = i  # 1 px per frame
        img = texture[:, shift : shift + w]
        cv2.imwrite(str(raw / "rgb" / f"{t:.6f}.png"), img)
        depth = np.full((h, w), 2.0 * 5000, np.uint16)
        depth[0, 0] = 0  # one invalid pixel
        td = t + 0.001
        cv2.imwrite(str(raw / "depth" / f"{td:.6f}.png"), depth)
        rgb_lines.append(f"{t:.6f} rgb/{t:.6f}.png")
        depth_lines.append(f"{td:.6f} depth/{td:.6f}.png")
    for k in range(int(n / hz * 100) + 20):  # 100 Hz mocap
        t = t0 - 0.05 + k / 100.0
        x = (t - t0) * hz * 0.01  # 1 cm per frame
        gt_lines.append(f"{t:.4f} {x:.6f} 0 0 0 0 0 1")
    (raw / "rgb.txt").write_text("\n".join(rgb_lines) + "\n")
    (raw / "depth.txt").write_text("\n".join(depth_lines) + "\n")
    (raw / "groundtruth.txt").write_text("\n".join(gt_lines) + "\n")
    return raw


def fake_dataset_cfg(root: Path, **over) -> dict:
    cfg = {
        "name": "fake_tum",
        "type": "tum",
        "raw_dir": "raw/fake",
        "out_dir": "processed/fake",
        "intrinsics": {"fx": 60.0, "fy": 60.0, "cx": 32.0, "cy": 24.0},
        "depth_scale": 5000.0,
        "frame_step": 4,
        "frame_offset": 0,
        "max_frames": None,
        "test_every": 4,
        "max_assoc_dt": 0.02,
    }
    cfg.update(over)
    return cfg


@pytest.fixture()
def fake_tum(tmp_path):
    """Returns (root, cfg, processed_dir) for a converted synthetic sequence."""
    from robust3dgs.data.tum import convert

    make_fake_tum(tmp_path / "raw" / "fake")
    cfg = fake_dataset_cfg(tmp_path)
    out = convert(cfg, tmp_path)
    return tmp_path, cfg, out


REAL_TINY = ROOT / "data" / "processed" / "tum_fr3_office_tiny"


def has_gpu() -> bool:
    try:
        import torch

        return torch.cuda.is_available()
    except Exception:
        return False


requires_gpu_data = pytest.mark.skipif(
    not (has_gpu() and (REAL_TINY / "transforms.json").exists()),
    reason="needs CUDA and data/processed/tum_fr3_office_tiny (python -m robust3dgs.data.tum configs/datasets/tum_fr3_office_tiny.yaml)",
)
