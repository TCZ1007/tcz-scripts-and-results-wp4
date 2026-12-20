"""A fake method that needs no GPU.  It exists to test the runner and the
evaluator, and as the smallest possible example of the adapter contract.

"Training" writes a marker file.  "Export" copies the clean test images with
some noise, the sensor depth with a bias, and (optionally) reports perturbed
training poses as if they had been refined.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs import layout
from robust3dgs.adapters.base import MethodAdapter, RunContext, register
from robust3dgs.geometry import se3_exp


@register
class DummyAdapter(MethodAdapter):
    name = "dummy"
    env = None
    default_flags = {"noise": 5.0, "depth_bias_m": 0.01, "refine_poses": False, "fail_stage": None, "sleep_s": 0.0}
    setup_hint = "none (runs in the runner's interpreter)"

    def _cmd(self, stage: str, ctx: RunContext) -> list[str]:
        flags = self.resolve_flags(ctx.flags)
        return ["python", "-m", "robust3dgs.adapters.dummy", stage, "--data", str(ctx.data_dir), "--gt-data", str(ctx.gt_dir),
                "--out", str(ctx.run_dir), "--seed", str(ctx.seed), "--flags", json.dumps(flags),
                "--iters", str(ctx.train.get("max_iterations", 0))]

    def train_commands(self, ctx):
        return [self._cmd("train", ctx)]

    def export_commands(self, ctx):
        return [self._cmd("export", ctx)]


def main() -> None:
    import cv2

    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["train", "export"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--gt-data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--iters", type=int, default=0)
    ap.add_argument("--flags", default="{}")
    a = ap.parse_args()
    flags = json.loads(a.flags)
    out, data, gt = Path(a.out), Path(a.data), Path(a.gt_data)
    if flags.get("fail_stage") == a.stage:
        print(f"dummy: failing in {a.stage} as requested", file=sys.stderr)
        sys.exit(3)
    rng = np.random.default_rng(a.seed)
    if a.stage == "train":
        time.sleep(float(flags.get("sleep_s", 0.0)))
        (out / "train").mkdir(parents=True, exist_ok=True)
        (out / "train" / "model.json").write_text(json.dumps({"iters": a.iters, "seed": a.seed}))
        print(f"dummy: trained {a.iters} iterations")
        return
    gt_tf = layout.load_transforms(gt)
    gt_scale = json.loads((gt / "frames_meta.json").read_text())["depth_scale"]
    layout.renders_dir(out).mkdir(parents=True, exist_ok=True)
    layout.depth_dir(out).mkdir(parents=True, exist_ok=True)
    for f in layout.split_frames(gt_tf, "test"):
        stem = Path(f["file_path"]).stem
        img = cv2.imread(str(gt / f["file_path"])).astype(np.float32)
        img = np.clip(img + rng.normal(0, flags["noise"], img.shape), 0, 255).astype(np.uint8)
        cv2.imwrite(str(layout.renders_dir(out) / f"{stem}.png"), img)
        d = cv2.imread(str(gt / f["depth_file_path"]), cv2.IMREAD_UNCHANGED).astype(np.float32) / gt_scale
        cv2.imwrite(str(layout.depth_dir(out) / f"{stem}.png"), layout.encode_depth(np.where(d > 0, d + flags["depth_bias_m"], 0)))
    train = layout.poses_by_stem(layout.split_frames(layout.load_transforms(data), "train"))
    stems = list(train)
    poses = np.array([train[s] for s in stems])
    if flags["refine_poses"]:  # pretend the optimiser moved every camera by ~1 mm
        poses = np.array([T @ se3_exp(np.r_[rng.normal(0, 0.001, 3), np.zeros(3)]) for T in poses])
    layout.write_poses(out / "poses_refined.json", stems, poses, refined=bool(flags["refine_poses"]))
    (out / "export.json").write_text(json.dumps({"num_gaussians": 1234, "depth_scale": layout.EXPORT_DEPTH_SCALE,
                                                  "test_poses_aligned": False, "switches": {"dummy": True}}))
    print("dummy: exported")


if __name__ == "__main__":
    main()
