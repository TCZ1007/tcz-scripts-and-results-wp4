import numpy as np
import pytest

from robust3dgs import geometry as g
from robust3dgs.evaluate.metrics import ImageMetrics, depth_metrics, pose_metrics


def test_image_metrics_identical_and_noisy():
    rng = np.random.default_rng(0)
    img = (rng.random((48, 64, 3)) * 255).astype(np.uint8)
    im = ImageMetrics(lpips=False, device="cpu")
    same = im(img, img)
    assert same["psnr"] == 100.0 and same["ssim"] == pytest.approx(1.0, abs=1e-5) and np.isnan(same["lpips"])
    noisy = np.clip(img.astype(float) + rng.normal(0, 10, img.shape), 0, 255).astype(np.uint8)
    m = im(noisy, img)
    assert 25 < m["psnr"] < 32 and m["ssim"] < 1.0


def test_image_metrics_psnr_value():
    a = np.zeros((16, 16, 3), np.uint8)
    b = np.full((16, 16, 3), 255, np.uint8)
    assert ImageMetrics(lpips=False, device="cpu")(a, b)["psnr"] == pytest.approx(0.0, abs=1e-6)


def test_image_metrics_size_mismatch():
    im = ImageMetrics(lpips=False, device="cpu")
    with pytest.raises(ValueError):
        im(np.zeros((8, 8, 3), np.uint8), np.zeros((8, 9, 3), np.uint8))


def test_depth_metrics_ignore_invalid_sensor_pixels():
    gt = np.array([[1.0, 2.0], [0.0, 4.0]])
    pred = np.array([[1.1, 2.0], [9.0, 3.8]])
    m = depth_metrics(pred, gt)
    assert m["depth_valid_px"] == 3
    assert m["depth_l1"] == pytest.approx((0.1 + 0 + 0.2) / 3)
    assert m["depth_rmse"] == pytest.approx(np.sqrt((0.01 + 0 + 0.04) / 3))
    assert depth_metrics(pred, gt, max_depth=3.0)["depth_valid_px"] == 2
    assert np.isnan(depth_metrics(pred, np.zeros_like(gt))["depth_l1"])


def test_pose_metrics_zero_for_identical_and_aligned_for_transformed():
    rng = np.random.default_rng(3)
    gt = np.array([g.se3_exp(np.r_[rng.normal(0, 1, 3), rng.normal(0, 0.3, 3)]) for _ in range(10)])
    m = pose_metrics(gt, gt)
    assert m["ate_cm"] < 1e-6 and m["rot_deg"] < 1e-4
    moved = g.apply_alignment(gt, {"mode": "sim3", "s": 2.0, "R": g.so3_exp([0, 0, 0.5]), "t": np.array([1.0, 0, 0])})
    m = pose_metrics(moved, gt, "sim3")
    assert m["ate_cm"] < 1e-6 and m["rot_deg"] < 1e-4 and m["raw_trans_cm"] > 10
    assert m["align_scale"] == pytest.approx(0.5)
    assert pose_metrics(moved, gt, "se3")["ate_cm"] > 1.0  # scale cannot be explained without sim3


def test_pose_metrics_known_offset():
    gt = np.repeat(np.eye(4)[None], 6, 0)
    gt[:, 0, 3] = np.arange(6)
    est = gt.copy()
    est[::2, 1, 3] += 0.02
    est[1::2, 1, 3] -= 0.02  # +-2 cm, zero mean: alignment cannot remove it
    m = pose_metrics(est, gt, "se3")
    assert m["ate_cm"] == pytest.approx(2.0, rel=0.05) and m["raw_trans_cm"] == pytest.approx(2.0)


def test_color_correction_removes_global_gain_and_offset():
    from robust3dgs.evaluate.metrics import color_correct, psnr_uint8

    rng = np.random.default_rng(0)
    gt = (rng.random((40, 50, 3)) * 200 + 20).astype(np.uint8)
    pred = np.clip(gt.astype(float) * np.array([0.6, 0.8, 1.1]) + np.array([20, -5, 3]), 0, 255).astype(np.uint8)
    assert psnr_uint8(pred, gt) < 25
    assert psnr_uint8(color_correct(pred, gt), gt) > 40
    assert psnr_uint8(gt, gt) == 100.0
    flat = np.full((4, 4, 3), 7, np.uint8)
    assert color_correct(flat, gt[:4, :4]).shape == (4, 4, 3)  # constant image does not divide by zero
