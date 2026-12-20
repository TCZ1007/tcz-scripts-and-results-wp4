"""Scores one run directory.  Identical for every method.

    python -m robust3dgs.evaluate.evaluator <run_dir> --gt-data <clean dataset> [--train-data <dataset used for training>]

Reads only the common output layout (see robust3dgs/layout.py) and the clean
dataset, never method internals.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from robust3dgs import layout
from robust3dgs.evaluate.metrics import ImageMetrics, color_correct, depth_metrics, pose_metrics, psnr_uint8

DEFAULT_EVAL = {"alignment": "sim3", "depth_max_m": None, "lpips": True}


def _mean(values: list[float]) -> float:
    vals = [v for v in values if v == v]  # drop NaN
    return float(np.mean(vals)) if vals else float("nan")


def evaluate_run(run_dir: Path, gt_dir: Path, train_data_dir: Path | None = None, eval_cfg: dict | None = None) -> dict:
    import cv2

    cfg = {**DEFAULT_EVAL, **(eval_cfg or {})}
    run_dir, gt_dir = Path(run_dir), Path(gt_dir)
    train_data_dir = Path(train_data_dir) if train_data_dir else gt_dir
    gt_tf = layout.load_transforms(gt_dir)
    gt_meta_path = gt_dir / "frames_meta.json"
    gt_depth_scale = json.loads(gt_meta_path.read_text())["depth_scale"] if gt_meta_path.exists() else 1000.0
    export = json.loads((run_dir / "export.json").read_text()) if (run_dir / "export.json").exists() else {}
    out_depth_scale = export.get("depth_scale", layout.EXPORT_DEPTH_SCALE)

    # ---- image + depth metrics on clean held-out views
    test_frames = layout.split_frames(gt_tf, "test")
    im = ImageMetrics(lpips=cfg["lpips"])
    per_image, missing = [], []
    for f in test_frames:
        stem = Path(f["file_path"]).stem
        render_path = layout.renders_dir(run_dir) / f"{stem}.png"
        if not render_path.exists():
            missing.append(stem)
            continue
        pred = cv2.cvtColor(cv2.imread(str(render_path)), cv2.COLOR_BGR2RGB)
        gt = cv2.cvtColor(cv2.imread(str(gt_dir / f["file_path"])), cv2.COLOR_BGR2RGB)
        row = {"stem": stem, **im(pred, gt), "cc_psnr": psnr_uint8(color_correct(pred, gt), gt)}
        dpath = layout.depth_dir(run_dir) / f"{stem}.png"
        if dpath.exists() and "depth_file_path" in f:
            pred_d = cv2.imread(str(dpath), cv2.IMREAD_UNCHANGED).astype(np.float32) / out_depth_scale
            gt_d = cv2.imread(str(gt_dir / f["depth_file_path"]), cv2.IMREAD_UNCHANGED).astype(np.float32) / gt_depth_scale
            row.update(depth_metrics(pred_d, gt_d, cfg["depth_max_m"]))
        per_image.append(row)
    if missing:
        raise FileNotFoundError(f"{len(missing)} test renders missing in {layout.renders_dir(run_dir)}, e.g. {missing[:3]}")

    metrics = {"num_test_images": len(per_image)}
    for k in ("psnr", "ssim", "lpips", "cc_psnr", "depth_l1", "depth_rmse"):
        metrics[k] = _mean([r[k] for r in per_image if k in r])
    if im.lpips_error:
        metrics["lpips_error"] = im.lpips_error

    # ---- pose metrics on training frames
    gt_train = layout.poses_by_stem(layout.split_frames(gt_tf, "train"))
    init_train = layout.poses_by_stem(layout.split_frames(layout.load_transforms(train_data_dir), "train"))
    stems = [s for s in gt_train if s in init_train]
    gt_arr = np.array([gt_train[s] for s in stems])
    init = pose_metrics(np.array([init_train[s] for s in stems]), gt_arr, cfg["alignment"])
    metrics.update({f"init_pose_{k}": v for k, v in init.items()})
    refined = False
    final = init
    poses_path = run_dir / "poses_refined.json"
    if poses_path.exists():
        est, refined = layout.read_poses(poses_path)
        common = [s for s in stems if s in est]
        if len(common) != len(stems):
            metrics["pose_frames_missing"] = len(stems) - len(common)
        final = pose_metrics(np.array([est[s] for s in common]), np.array([gt_train[s] for s in common]), cfg["alignment"])
    metrics.update({f"pose_{k}": v for k, v in final.items()})
    metrics["poses_refined"] = bool(refined)
    metrics["pose_alignment"] = cfg["alignment"]

    # ---- cost + bookkeeping from the export
    for k in ("num_gaussians", "test_poses_aligned", "checkpoint_step"):
        if k in export:
            metrics[k] = export[k]
    for k, v in (export.get("switches") or {}).items():
        metrics[f"switch_{k}"] = v

    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=1))
    (run_dir / "metrics_per_image.json").write_text(json.dumps(per_image, indent=1))
    return metrics


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate one run directory.")
    ap.add_argument("run_dir")
    ap.add_argument("--gt-data", required=True, help="clean dataset directory (ground truth)")
    ap.add_argument("--train-data", default=None, help="dataset the run was trained on (default: gt-data)")
    ap.add_argument("--alignment", default="sim3", choices=["sim3", "se3", "none"])
    ap.add_argument("--no-lpips", action="store_true")
    args = ap.parse_args()
    m = evaluate_run(Path(args.run_dir), Path(args.gt_data), args.train_data, {"alignment": args.alignment, "lpips": not args.no_lpips})
    print(json.dumps(m, indent=1))


if __name__ == "__main__":
    main()
