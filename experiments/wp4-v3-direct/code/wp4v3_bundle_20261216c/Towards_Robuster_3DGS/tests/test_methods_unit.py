"""Unit tests of the custom method's building blocks (CPU only, no training)."""
import json
from pathlib import Path

import numpy as np
import pytest
import torch

from conftest import REAL_TINY, ROOT
from robust3dgs.adapters.base import RunContext, get_adapter
from robust3dgs.methods.camera import (RobustCameraOptimizerConfig, preconditioner, projection_jacobian, skew)
from robust3dgs.methods.data import backproject_depth, laplacian_variance, relative_sharpness
from robust3dgs.methods.model import RobustSplatfactoModelConfig, blur_loss_weight, depth_loss_schedule

INTR = dict(fx=535.4, fy=539.2, cx=320.1, cy=247.6, width=640, height=480)


def random_rotation(seed=0):
    g = torch.Generator().manual_seed(seed)
    q, _ = torch.linalg.qr(torch.randn(3, 3, generator=g, dtype=torch.float64))
    return q * torch.sign(torch.linalg.det(q))


# ------------------------------------------------------------ preconditioning
def test_projection_jacobian_matches_autograd():
    from nerfstudio.cameras.lie_groups import exp_map_SO3xR3

    R = random_rotation()
    us = torch.linspace(0.5, 639.5, 6, dtype=torch.float64)
    vs = torch.linspace(0.5, 479.5, 6, dtype=torch.float64)
    ds = torch.logspace(np.log10(0.5), np.log10(6.0), 4, dtype=torch.float64)
    u, v, d = torch.meshgrid(us, vs, ds, indexing="ij")
    x = torch.stack([(u - INTR["cx"]) / INTR["fx"] * d, -(v - INTR["cy"]) / INTR["fy"] * d, -d], -1).reshape(-1, 3)
    world = x @ R.T  # camera at the origin

    def project(delta):
        # start slightly off zero: nerfstudio's exp map clamps the angle at 0.01 rad
        adj = exp_map_SO3xR3(delta[None])[0]
        R2, c2 = adj[:, :3] @ R, adj[:, 3]
        cam = (world - c2) @ R2
        return torch.stack([cam[:, 0] / cam[:, 2], cam[:, 1] / cam[:, 2]], -1).reshape(-1)

    eps = 1e-6
    num = torch.stack([(project(torch.eye(6, dtype=torch.float64)[i] * eps) - project(-torch.eye(6, dtype=torch.float64)[i] * eps)) / (2 * eps)
                       for i in range(6)], -1)
    J = projection_jacobian(R, near=0.5, far=6.0, **INTR)
    assert J.shape == (6 * 6 * 4 * 2, 6)
    assert torch.allclose(J, num, atol=1e-5)


def test_preconditioner_whitens():
    J = projection_jacobian(random_rotation(1), near=0.5, far=6.0, **INTR)
    P = preconditioner(J, 0.0, 0.0)
    sigma = J.T @ J / (J.shape[0] / 2)
    assert torch.allclose(P.T @ sigma @ P, torch.eye(6, dtype=torch.float64), atol=1e-6)
    assert torch.allclose(P, P.T, atol=1e-10)
    damped = preconditioner(J, 0.1, 1e-8)
    assert torch.linalg.eigvalsh(damped).min() > 0 and not torch.allclose(P, damped)


def test_skew():
    a, b = torch.tensor([1.0, 2.0, 3.0]), torch.tensor([-0.5, 0.3, 2.0])
    assert torch.allclose(skew(a) @ b, torch.linalg.cross(a, b))


def make_camera(idx=0):
    from nerfstudio.cameras.cameras import Cameras

    c2w = torch.eye(4)[:3][None].clone()
    c2w[0, :3, :3] = random_rotation(3).float()
    cam = Cameras(camera_to_worlds=c2w, fx=INTR["fx"], fy=INTR["fy"], cx=INTR["cx"], cy=INTR["cy"], width=640, height=480)
    cam.metadata = {"cam_idx": idx}
    return cam


def test_optimizer_without_extras_equals_stock():
    from nerfstudio.cameras.camera_optimizers import CameraOptimizerConfig

    torch.manual_seed(0)
    z = torch.randn(4, 6) * 0.01
    ours = RobustCameraOptimizerConfig(mode="SO3xR3").setup(num_cameras=4, device="cpu")
    stock = CameraOptimizerConfig(mode="SO3xR3").setup(num_cameras=4, device="cpu")
    ours.pose_adjustment.data, stock.pose_adjustment.data = z.clone(), z.clone()
    idx = torch.arange(4)
    assert torch.equal(ours(idx), stock(idx))
    a, b = {}, {}
    ours.get_loss_dict(a), stock.get_loss_dict(b)
    assert a.keys() == b.keys() and torch.equal(a["camera_opt_regularizer"], b["camera_opt_regularizer"])
    assert "precond_inv" not in ours.state_dict()
    off = RobustCameraOptimizerConfig(mode="off", precondition=True).setup(num_cameras=4, device="cpu")
    assert len(list(off.parameters())) == 0 and not off.preconditioned


def test_preconditioned_optimizer():
    opt = RobustCameraOptimizerConfig(mode="SO3xR3", precondition=True).setup(num_cameras=3, device="cpu")
    cam = make_camera(idx=1)
    out = opt.apply_to_camera(cam)
    assert torch.allclose(out, cam.camera_to_worlds, atol=1e-5)  # zero latent -> unchanged pose (up to exp-map clamp)
    assert opt.precond_ready.tolist() == [False, True, False]
    P = opt.precond_inv[1]
    assert not torch.allclose(P, torch.eye(6))
    z = torch.tensor([0.01, -0.02, 0.005, 0.01, 0.0, -0.01])
    opt.pose_adjustment.data[1] = z
    assert torch.allclose(opt.pose_delta(torch.tensor([1]))[0], P @ z)
    assert torch.allclose(opt.pose_delta()[0], torch.zeros(6))  # unseen cameras stay at identity
    # translation actually applied equals the de-whitened delta
    moved = opt.apply_to_camera(cam)
    assert torch.allclose(moved[0, :, 3] - cam.camera_to_worlds[0, :, 3], (P @ z)[:3], atol=1e-6)
    sd = opt.state_dict()
    assert {"pose_adjustment", "precond_inv", "precond_ready"} <= set(sd)  # survives a checkpoint
    again = RobustCameraOptimizerConfig(mode="SO3xR3", precondition=True).setup(num_cameras=3, device="cpu")
    again.load_state_dict(sd)
    assert torch.equal(again(torch.arange(3)), opt(torch.arange(3)))
    groups = {}
    opt.get_param_groups(groups)
    assert len(groups["camera_opt"]) == 1  # buffers are not optimised


def test_pose_prior_loss_value():
    opt = RobustCameraOptimizerConfig(mode="SO3xR3", prior_weight=2.0, prior_trans_sigma=0.05, prior_rot_sigma_deg=2.0).setup(num_cameras=2, device="cpu")
    opt.pose_adjustment.data[0] = torch.tensor([0.05, 0, 0, 0, 0, 0])               # exactly 1 sigma in translation
    opt.pose_adjustment.data[1] = torch.tensor([0, 0, 0, 0, np.radians(4.0), 0])    # 2 sigma in rotation
    losses = {}
    opt.get_loss_dict(losses)
    assert losses["pose_prior"].item() == pytest.approx(2.0 * (0.5 * 1 / 2 + 0.5 * 4 / 2), rel=1e-4)
    none = {}
    RobustCameraOptimizerConfig(mode="SO3xR3").setup(num_cameras=2, device="cpu").get_loss_dict(none)
    assert "pose_prior" not in none
    m = {}
    opt.get_metrics_dict(m)
    assert m["camera_opt_translation_max"].item() == pytest.approx(0.05) and m["camera_opt_rotation_max"].item() == pytest.approx(4.0, rel=1e-4)


# ------------------------------------------------------------------ schedules
def test_depth_loss_schedule():
    assert depth_loss_schedule(10, 0.0, 0, 0) == 0.0
    assert depth_loss_schedule(0, 0.5, 0, 0) == 0.5
    assert depth_loss_schedule(99, 0.5, 100, 0) == 0.0 and depth_loss_schedule(100, 0.5, 100, 0) == 0.5
    ramp = [depth_loss_schedule(s, 1.0, 100, 50) for s in (99, 100, 124, 149, 500)]
    assert ramp == pytest.approx([0.0, 0.02, 0.5, 1.0, 1.0])


def test_blur_loss_weight():
    rel = torch.tensor([1.0, 1.0, 0.2, 0.6])
    for s in (0.3, 0.8, 1.0):
        w = blur_loss_weight(rel, rel.mean(), s)
        lin = (1 - s) + s * rel
        assert torch.allclose(w, lin / lin.mean()) and w[2] < w[3] < w[0]
        assert abs(w.mean().item() - 1.0) < 0.1
    assert torch.allclose(blur_loss_weight(rel, rel.mean(), 0.0), torch.ones(4))


# ------------------------------------------------------------------ sharpness
def test_laplacian_variance_drops_with_blur():
    import cv2

    rng = np.random.default_rng(0)
    img = (rng.random((96, 128, 3)) * 255).astype(np.uint8)
    blurred = cv2.GaussianBlur(img, (0, 0), 2.0)
    s, b = laplacian_variance(torch.from_numpy(img)), laplacian_variance(torch.from_numpy(blurred))
    assert b < 0.1 * s
    assert laplacian_variance(torch.from_numpy(img).float() / 255) == pytest.approx(s, rel=1e-4)  # uint8 and float agree


def test_relative_sharpness():
    scores = np.array([10, 10, 2, 10, 10, 30, 10.0])
    rel = relative_sharpness(scores, window=5)
    assert rel[2] == pytest.approx(0.2) and rel[5] == 1.0 and rel[0] == 1.0  # blurred frame flagged, sharper-than-neighbours clipped
    assert np.allclose(relative_sharpness(scores, 0), np.clip(scores / 10, 0, 1))
    # a slow change of scene texture is not mistaken for blur
    trend = np.linspace(100, 10, 50)
    assert relative_sharpness(trend, 9).min() > 0.95 and relative_sharpness(trend, 0).min() < 0.3
    assert len(relative_sharpness(np.array([]), 5)) == 0


@pytest.mark.skipif(not (REAL_TINY / "transforms.json").exists(), reason="needs the converted tiny TUM subset")
def test_sharpness_score_finds_the_blurred_frames_on_real_data():
    import cv2

    from robust3dgs.degrade import build_degraded_dataset

    out = build_degraded_dataset(REAL_TINY, {"name": "test_half_blur", "ops": [{"type": "motion_blur", "severity": 3, "fraction": 0.5}]}, 0, root=ROOT)
    man = json.loads((out / "manifest.json").read_text())
    train = [f for f in man["frames"] if f["split"] == "train"]
    blurred = np.array([f["motion_blur"]["mode"] != "none" for f in train])
    assert 3 < blurred.sum() < len(train) - 3
    scores = np.array([laplacian_variance(torch.from_numpy(cv2.imread(str(out / "images" / f"{f['stem']}.png")))) for f in train])
    rel = relative_sharpness(scores, 9)
    assert rel[blurred].mean() < 0.7 * rel[~blurred].mean()
    assert (rel[~blurred] > 0.8).mean() > 0.8


# ----------------------------------------------------------------- depth init
def test_backproject_depth_geometry():
    depth = np.zeros((480, 640), np.float32)
    depth[100, 200] = 2.0
    rgb = np.zeros((480, 640, 3), np.uint8)
    rgb[100, 200] = [10, 20, 30]
    c2w = np.eye(4)
    c2w[:3, 3] = [1.0, 2.0, 3.0]
    pts, cols = backproject_depth(depth, rgb, c2w, INTR["fx"], INTR["fy"], INTR["cx"], INTR["cy"], 10, np.random.default_rng(0))
    assert pts.shape == (1, 3) and cols.tolist() == [[10, 20, 30]]
    expect = np.array([(200.5 - 320.1) / 535.4 * 2, -(100.5 - 247.6) / 539.2 * 2, -2.0]) + [1, 2, 3]
    assert np.allclose(pts[0], expect, atol=1e-5)
    depth[:] = 9.0
    far, _ = backproject_depth(depth, rgb, c2w, 500, 500, 320, 240, 50, np.random.default_rng(0), max_depth=5.0)
    assert len(far) == 0
    some, _ = backproject_depth(depth, rgb, c2w, 500, 500, 320, 240, 50, np.random.default_rng(0))
    assert len(some) == 50 and np.allclose(some[:, 2], 3.0 - 9.0)


# ---------------------------------------------------------------------- model
@pytest.fixture(scope="module")
def tiny_model_factory():
    from nerfstudio.data.scene_box import SceneBox

    def make(**cfg):
        config = RobustSplatfactoModelConfig(num_random=64, **cfg)
        return config.setup(scene_box=SceneBox(aabb=torch.tensor([[-1.0, -1, -1], [1, 1, 1]])), num_train_data=5, metadata={}, device="cpu")

    return make


def test_model_exposure_parameters_and_groups(tiny_model_factory):
    assert "exposure" not in tiny_model_factory().get_param_groups()
    scalar = tiny_model_factory(exposure="scalar")
    assert scalar.exposure_log_gain.shape == (5, 1) and len(scalar.get_param_groups()["exposure"]) == 1
    affine = tiny_model_factory(exposure="affine")
    assert affine.exposure_log_gain.shape == (5, 3) and len(affine.get_param_groups()["exposure"]) == 2
    grid = tiny_model_factory(exposure="bilateral_grid")
    assert grid.config.use_bilateral_grid and "bilateral_grid" in grid.get_param_groups() and "exposure" not in grid.get_param_groups()
    assert tiny_model_factory(depth_loss_weight=0.1).config.output_depth_during_training
    assert not tiny_model_factory().config.output_depth_during_training


def test_model_apply_exposure_and_reg(tiny_model_factory):
    m = tiny_model_factory(exposure="affine")
    rgb = torch.full((4, 4, 3), 0.4)
    assert torch.allclose(m.apply_exposure(rgb, 2), rgb)  # identity at initialisation
    m.exposure_log_gain.data[2] = torch.log(torch.tensor([2.0, 1.0, 0.5]))
    m.exposure_offset.data[2] = torch.tensor([0.0, 0.1, 0.0])
    out = m.apply_exposure(rgb, 2)
    assert torch.allclose(out[0, 0], torch.tensor([0.8, 0.5, 0.2]))
    assert m.apply_exposure(torch.full((1, 1, 3), 0.9), 2).max() == 1.0  # clipped like a sensor
    expect = (m.exposure_log_gain.mean(0) ** 2).sum() + (m.exposure_offset.mean(0) ** 2).sum()
    assert torch.allclose(m.exposure_reg(), expect) and m.exposure_reg() > 0
    s = tiny_model_factory(exposure="scalar")
    s.exposure_log_gain.data[:] = torch.tensor([[0.5], [-0.5], [0.2], [-0.2], [0.0]])
    assert s.exposure_reg().item() == pytest.approx(0.0, abs=1e-12)  # zero-mean offsets are free
    s.exposure_log_gain.data += 0.3
    assert s.exposure_reg().item() == pytest.approx(0.09, rel=1e-5)   # a common drift is penalised
    assert tiny_model_factory(exposure="bilateral_grid").exposure_reg().item() == pytest.approx(0.0, abs=1e-10)
    assert tiny_model_factory().exposure_reg().item() == 0.0


def test_model_depth_loss(tiny_model_factory):
    m = tiny_model_factory(depth_loss_weight=1.0, depth_loss_max_depth=5.0)
    gt = torch.tensor([[1.0, 2.0], [0.0, 8.0]])[..., None]
    pred = torch.tensor([[1.5, 2.0], [7.0, 1.0]])[..., None]
    assert m.depth_loss(pred, gt).item() == pytest.approx(0.25)  # invalid (0) and too-far (8) pixels ignored
    big = gt.repeat_interleave(2, 0).repeat_interleave(2, 1)     # sensor depth at twice the render resolution
    assert m.depth_loss(pred, big).item() == pytest.approx(0.25)
    assert m.depth_loss(pred, torch.zeros_like(gt)).item() == 0.0


# --------------------------------------------------------------------- config
def test_trainer_config_mirrors_stock_splatfacto():
    from nerfstudio.configs.method_configs import all_methods, method_configs

    from robust3dgs.methods.config import robust_splatfacto

    stock, ours = method_configs["splatfacto"], robust_splatfacto.config
    assert "robust-splatfacto" in all_methods  # the entry point is installed
    for k in ("steps_per_save", "max_num_iterations", "mixed_precision", "steps_per_eval_image"):
        assert getattr(stock, k) == getattr(ours, k)
    assert set(ours.optimizers) - set(stock.optimizers) == {"exposure", "camera_time", "camera_spline", "blur", "blur_frame"}
    for name, group in stock.optimizers.items():
        assert vars(group["optimizer"]) == vars(ours.optimizers[name]["optimizer"]), name
        a, b = group["scheduler"], ours.optimizers[name]["scheduler"]
        assert (a is None and b is None) or vars(a) == vars(b), name
    sm, om = vars(stock.pipeline.model), vars(ours.pipeline.model)
    for k, v in sm.items():
        if k not in ("_target", "camera_optimizer"):
            assert om[k] == v, k
    sc, oc = vars(stock.pipeline.model.camera_optimizer), vars(ours.pipeline.model.camera_optimizer)
    assert all(oc[k] == v for k, v in sc.items() if k != "_target")
    sd, od = vars(stock.pipeline.datamanager), vars(ours.pipeline.datamanager)
    assert all(od[k] == v for k, v in sd.items() if k not in ("_target", "dataparser"))
    # every added switch defaults to off
    m, d = ours.pipeline.model, ours.pipeline.datamanager
    assert (m.exposure, m.exposure_reg_weight, m.depth_loss_weight, m.blur_weight) == ("none", 0.0, 0.0, 0.0)
    assert (m.camera_optimizer.mode, m.camera_optimizer.precondition, m.camera_optimizer.prior_weight) == ("off", False, 0.0)
    assert (m.camera_optimizer.time_offset, m.camera_optimizer.spline_knots, m.camera_optimizer.spline_prior_weight) == (False, 0, 0.0)
    assert (d.load_depth, d.depth_init, d.sharpness, d.pose_trajectory) == (False, False, False, False)
    assert m.blur_model == "none"


# -------------------------------------------------------------------- adapter
def ctx(flags):
    return RunContext(run_dir=Path("/r"), data_dir=Path("/d"), gt_dir=Path("/g"), flags=flags, seed=3,
                      train={"max_iterations": 100}, eval={}, dataset={"depth_scale": 5000.0})


def value(cmd, key):
    return cmd[cmd.index(key) + 1]


def test_adapter_defaults_are_all_off():
    cmd = get_adapter("robust_splatfacto").train_commands(ctx({}))[0]
    assert "robust-splatfacto" in cmd and value(cmd, "--machine.seed") == "3" and value(cmd, "--max-num-iterations") == "100"
    assert value(cmd, "--pipeline.model.camera-optimizer.mode") == "off"
    assert value(cmd, "--pipeline.model.exposure") == "none" and value(cmd, "--pipeline.model.use-bilateral-grid") == "False"
    for k in ("depth-loss-weight", "blur-weight", "exposure-reg-weight", "camera-optimizer.prior-weight"):
        assert float(value(cmd, "--pipeline.model." + k)) == 0.0
    for k in ("load-depth", "depth-init", "sharpness"):
        assert value(cmd, "--pipeline.datamanager." + k) == "False"
    assert value(cmd, "--depth-unit-scale-factor") == repr(1 / 5000.0)
    assert cmd.index("nerfstudio-data") > cmd.index("--pipeline.model.exposure")  # dataparser args come last


def test_adapter_maps_every_flag():
    flags = {"pose_opt": "SO3xR3", "pose_lr": 0.001, "pose_lr_warmup_steps": 0, "pose_precond": True, "pose_prior": 0.5,
             "pose_prior_trans_sigma": 0.1, "pose_prior_rot_sigma_deg": 3, "exposure": "affine", "exposure_lr": 0.01,
             "exposure_reg": 2.0, "depth_loss": 0.2, "depth_loss_start": 50, "depth_loss_warmup": 100, "depth_init": True,
             "depth_init_num_points": 5000, "blur_weight": 0.7, "sharpness_window": 5,
             "pose_time_offset": True, "pose_time_lr": 0.002, "pose_spline_knots": 6, "pose_spline_lr": 0.0003,
             "pose_spline_prior": 0.1, "pose_trans_penalty": 0.5,
             "blur_model": "frame", "blur_samples": 3, "blur_init_ms": 20.0, "blur_start": 500, "blur_lr": 0.004, "blur_frame_lr": 0.0001, "blur_linear": False,
             "exposure_oracle": None}  # diagnostic; needs exposure linear, covered in test_wp2_local_score.py
    ad = get_adapter("robust_splatfacto")
    assert set(flags) == set(ad.default_flags)  # this test covers all of them
    cmd = ad.train_commands(ctx(flags))[0]
    m, d = "--pipeline.model.", "--pipeline.datamanager."
    expect = {m + "camera-optimizer.mode": "SO3xR3", m + "camera-optimizer.precondition": "True", m + "camera-optimizer.prior-weight": "0.5",
              m + "camera-optimizer.prior-trans-sigma": "0.1", m + "camera-optimizer.prior-rot-sigma-deg": "3", m + "exposure": "affine",
              m + "exposure-reg-weight": "2.0", m + "depth-loss-weight": "0.2", m + "depth-loss-start-step": "50",
              m + "depth-loss-warmup-steps": "100", m + "blur-weight": "0.7", d + "load-depth": "True", d + "depth-init": "True",
              d + "depth-init-num-points": "5000", d + "sharpness": "True", d + "sharpness-window": "5",
              "--optimizers.camera-opt.optimizer.lr": "0.001", "--optimizers.camera-opt.scheduler.warmup-steps": "0",
              "--optimizers.exposure.optimizer.lr": "0.01", m + "camera-optimizer.time-offset": "True",
              m + "camera-optimizer.trans-l2-penalty": "0.5",
              m + "camera-optimizer.spline-knots": "6", m + "camera-optimizer.spline-prior-weight": "0.1",
              d + "pose-trajectory": "True", "--optimizers.camera-time.optimizer.lr": "0.002",
              "--optimizers.camera-spline.optimizer.lr": "0.0003", m + "blur-model": "frame", m + "blur-samples": "3",
              "--optimizers.blur-frame.optimizer.lr": "0.0001", m + "blur-linear": "False",
              m + "blur-init-ms": "20.0", m + "blur-start-step": "500", "--optimizers.blur.optimizer.lr": "0.004"}
    for k, v in expect.items():
        assert value(cmd, k) == v, k
    grid = ad.train_commands(ctx({"exposure": "bilateral_grid"}))[0]
    assert value(grid, m + "use-bilateral-grid") == "True"


@pytest.mark.parametrize("flags,msg", [
    ({"pose_precond": True}, "need pose_opt"), ({"pose_prior": 1.0}, "need pose_opt"), ({"exposure_reg": 1.0}, "needs an exposure model"),
    ({"exposure": "gamma"}, "exposure must be"), ({"pose_opt": "SIM3"}, "pose_opt must be"), ({"blur_weight": 1.5}, "between 0 and 1"),
    ({"typo": 1}, "unknown flags"),
])
def test_adapter_rejects_inconsistent_flags(flags, msg):
    with pytest.raises(ValueError, match=msg):
        get_adapter("robust_splatfacto").train_commands(ctx(flags))


def test_yaml_bare_off_is_accepted():
    for name in ("robust_splatfacto", "splatfacto"):
        cmd = get_adapter(name).train_commands(ctx({"pose_opt": False}))[0]
        assert value(cmd, "--pipeline.model.camera-optimizer.mode") == "off"


def test_ns_commands_parse_with_nerfstudio_cli():
    """The generated option names must exist: let Nerfstudio's own parser read them."""
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion

    flags = {"pose_opt": "SO3xR3", "pose_lr": 0.001, "pose_lr_warmup_steps": 0, "pose_precond": True, "pose_prior": 0.5,
             "exposure": "scalar", "exposure_lr": 0.01, "exposure_reg": 2.0, "depth_loss": 0.2, "depth_loss_warmup": 100,
             "depth_init": True, "blur_weight": 0.7}
    cmd = get_adapter("robust_splatfacto").train_commands(ctx(flags))[0]
    args = cmd[cmd.index("robust-splatfacto"):]
    cfg = tyro.cli(AnnotatedBaseConfigUnion, args=args)
    assert cfg.method_name == "robust-splatfacto" and cfg.pipeline.model.exposure == "scalar"
    assert cfg.pipeline.model.camera_optimizer.precondition and cfg.pipeline.datamanager.depth_init
    assert cfg.optimizers["camera_opt"]["optimizer"].lr == 0.001 and cfg.machine.seed == 3
    stock = get_adapter("splatfacto").train_commands(ctx({"pose_opt": "SE3", "bilateral_grid": True}))[0]
    cfg = tyro.cli(AnnotatedBaseConfigUnion, args=stock[stock.index("splatfacto"):])
    assert cfg.pipeline.model.use_bilateral_grid and cfg.pipeline.model.camera_optimizer.mode == "SE3"
