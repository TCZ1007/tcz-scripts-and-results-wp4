"""The evaluator on hand-made run directories (no GPU, no training)."""
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from robust3dgs import geometry as g, layout
from robust3dgs.evaluate.evaluator import evaluate_run


def make_run(run_dir: Path, clean: Path, noise=0.0, depth_bias=0.0, poses=None, refined=False, skip=()):
    tf = layout.load_transforms(clean)
    layout.renders_dir(run_dir).mkdir(parents=True)
    layout.depth_dir(run_dir).mkdir(parents=True)
    rng = np.random.default_rng(0)
    for f in layout.split_frames(tf, "test"):
        stem = Path(f["file_path"]).stem
        if stem in skip:
            continue
        img = cv2.imread(str(clean / f["file_path"])).astype(float)
        cv2.imwrite(str(layout.renders_dir(run_dir) / f"{stem}.png"), np.clip(img + rng.normal(0, noise, img.shape), 0, 255).astype(np.uint8))
        d = cv2.imread(str(clean / f["depth_file_path"]), -1) / 5000.0
        cv2.imwrite(str(layout.depth_dir(run_dir) / f"{stem}.png"), layout.encode_depth(d + depth_bias))
    if poses is not None:
        layout.write_poses(run_dir / "poses_refined.json", list(poses), np.array(list(poses.values())), refined)
    return run_dir


def test_perfect_run_scores_perfectly(fake_tum, tmp_path):
    _, _, clean = fake_tum
    m = evaluate_run(make_run(tmp_path / "run", clean), clean, eval_cfg={"lpips": False})
    assert m["num_test_images"] == 5 and m["psnr"] == 100.0 and m["cc_psnr"] == 100.0 and m["ssim"] == pytest.approx(1.0, abs=1e-5)
    assert m["depth_l1"] == pytest.approx(0.0, abs=1e-4) and m["depth_rmse"] == pytest.approx(0.0, abs=1e-4)
    assert m["pose_ate_cm"] < 1e-6 and not m["poses_refined"] and np.isnan(m["lpips"])
    per_image = json.loads((tmp_path / "run" / "metrics_per_image.json").read_text())
    assert len(per_image) == 5 and {"stem", "psnr", "ssim", "cc_psnr", "depth_l1"} <= set(per_image[0])
    assert json.loads((tmp_path / "run" / "metrics.json").read_text())["psnr"] == 100.0


def test_depth_bias_and_noise_are_measured(fake_tum, tmp_path):
    _, _, clean = fake_tum
    m = evaluate_run(make_run(tmp_path / "run", clean, noise=8.0, depth_bias=0.05), clean, eval_cfg={"lpips": False})
    assert 28 < m["psnr"] < 33 and m["depth_l1"] == pytest.approx(0.05, abs=2e-3) and m["depth_rmse"] == pytest.approx(0.05, abs=2e-3)
    # the one invalid sensor pixel per image (depth 0) is excluded, otherwise the error would be larger
    far = evaluate_run(make_run(tmp_path / "run2", clean, depth_bias=0.05), clean, eval_cfg={"lpips": False, "depth_max_m": 1.0})
    assert np.isnan(far["depth_l1"])  # all sensor depth (2 m) is beyond the limit


def test_missing_render_is_an_error(fake_tum, tmp_path):
    _, _, clean = fake_tum
    first = Path(layout.split_frames(layout.load_transforms(clean), "test")[0]["file_path"]).stem
    with pytest.raises(FileNotFoundError, match="1 test renders missing"):
        evaluate_run(make_run(tmp_path / "run", clean, skip={first}), clean, eval_cfg={"lpips": False})


def test_refined_poses_are_compared_with_ground_truth_not_with_the_input(fake_tum, tmp_path):
    from conftest import ROOT
    from robust3dgs.degrade import build_degraded_dataset, load_degradation_config

    root, _, clean = fake_tum
    noisy = build_degraded_dataset(clean, {"name": "j", "ops": [{"type": "pose_jitter", "severity": 4}]}, 0, root=root,
                                   config=load_degradation_config(ROOT))
    gt = layout.poses_by_stem(layout.split_frames(layout.load_transforms(clean), "train"))
    # a method that fully recovered the true poses
    m = evaluate_run(make_run(tmp_path / "fixed", clean, poses=gt, refined=True), clean, noisy, {"lpips": False})
    assert m["init_pose_ate_cm"] > 3 and m["pose_ate_cm"] < 1e-6 and m["poses_refined"]
    # a method that did nothing: no pose file -> final error equals the injected error
    m = evaluate_run(make_run(tmp_path / "nothing", clean), clean, noisy, {"lpips": False})
    assert m["pose_ate_cm"] == pytest.approx(m["init_pose_ate_cm"]) and not m["poses_refined"]
    # a method that reports only some frames
    some = dict(list(gt.items())[:10])
    m = evaluate_run(make_run(tmp_path / "some", clean, poses=some, refined=True), clean, noisy, {"lpips": False})
    assert m["pose_frames_missing"] == 5 and m["pose_ate_cm"] < 1e-6


def test_pose_error_is_invariant_to_the_models_frame(fake_tum, tmp_path):
    """Refined poses expressed in a rotated, scaled frame must still score zero after sim3 alignment."""
    _, _, clean = fake_tum
    gt = layout.poses_by_stem(layout.split_frames(layout.load_transforms(clean), "train"))
    moved = g.apply_alignment(np.array(list(gt.values())), {"mode": "sim3", "s": 1.5, "R": g.so3_exp([0.2, 0.1, -0.3]), "t": np.array([1.0, 0, 2.0])})
    run = make_run(tmp_path / "run", clean, poses=dict(zip(gt, moved)), refined=True)
    sim3 = evaluate_run(run, clean, eval_cfg={"lpips": False, "alignment": "sim3"})
    assert sim3["pose_ate_cm"] < 1e-5 and sim3["pose_rot_deg"] < 1e-3 and sim3["pose_raw_trans_cm"] > 50
    assert sim3["pose_align_scale"] == pytest.approx(1 / 1.5)
    none = evaluate_run(run, clean, eval_cfg={"lpips": False, "alignment": "none"})
    assert none["pose_ate_cm"] == pytest.approx(none["pose_raw_trans_cm"]) and none["pose_ate_cm"] > 50


def test_export_metadata_is_carried_into_metrics(fake_tum, tmp_path):
    _, _, clean = fake_tum
    run = make_run(tmp_path / "run", clean)
    (run / "export.json").write_text(json.dumps({"num_gaussians": 4321, "test_poses_aligned": True, "checkpoint_step": 99,
                                                 "depth_scale": 5000.0, "switches": {"exposure": "scalar", "blur_weight": 0.5}}))
    m = evaluate_run(run, clean, eval_cfg={"lpips": False})
    assert m["num_gaussians"] == 4321 and m["test_poses_aligned"] and m["checkpoint_step"] == 99
    assert m["switch_exposure"] == "scalar" and m["switch_blur_weight"] == 0.5


def test_other_export_depth_scale_is_respected(fake_tum, tmp_path):
    _, _, clean = fake_tum
    run = make_run(tmp_path / "run", clean)
    for p in layout.depth_dir(run).iterdir():   # re-encode in millimetres
        d = cv2.imread(str(p), -1) / 5000.0
        cv2.imwrite(str(p), np.round(d * 1000).astype(np.uint16))
    (run / "export.json").write_text(json.dumps({"depth_scale": 1000.0}))
    assert evaluate_run(run, clean, eval_cfg={"lpips": False})["depth_l1"] == pytest.approx(0.0, abs=1e-3)
