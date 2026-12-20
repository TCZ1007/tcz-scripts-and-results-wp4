"""Unit tests of the shared pose corrections (time offset, spline) and the linear exposure model (CPU only)."""
import numpy as np
import pytest
import torch

from robust3dgs.methods import cli
from robust3dgs.methods.camera import (RobustCameraOptimizerConfig, rotvec_from_matrix, spline_weights,
                                       trajectory_velocities)
from robust3dgs.methods.data import timestamps_from_filenames
from robust3dgs.methods.model import linear_to_srgb, srgb_to_linear


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def trajectory(times, omega=0.8, vel=(0.3, -0.1, 0.05)):
    """Camera turning about z at omega rad/s while moving at constant velocity."""
    P = np.zeros((len(times), 3, 4))
    for i, t in enumerate(times):
        P[i, :, :3] = rot_z(omega * t) @ rot_z(0.3)
        P[i, :, 3] = np.array(vel) * t + [1.0, 2.0, 3.0]
    return P


def make_opt(n, **cfg):
    return RobustCameraOptimizerConfig(**cfg).setup(num_cameras=n, device="cpu")


def test_rotvec_and_velocities():
    assert np.allclose(rotvec_from_matrix(rot_z(0.2)), [0, 0, 0.2])
    assert np.allclose(rotvec_from_matrix(np.eye(3)), 0)
    t = np.array([0.0, 0.1, 0.2, 0.35, 0.5])[[2, 0, 4, 1, 3]]   # any order
    v, w = trajectory_velocities(t, trajectory(t))
    assert np.allclose(v, [0.3, -0.1, 0.05]) and np.allclose(w, [0, 0, 0.8])


def test_spline_weights():
    W = spline_weights(np.array([0.0, 1.0, 2.5, 4.0, 10.0]), 3)
    assert np.allclose(W.sum(1), 1) and np.allclose(W[0], [1, 0, 0]) and np.allclose(W[-1], [0, 0, 1])
    assert np.allclose(W[3], [0.2, 0.8, 0])          # t = 4 of 10 -> position 0.8 between knots 0 and 1
    assert np.allclose(spline_weights(np.zeros(3), 4)[:, 0], 1)


def test_all_off_is_stock_and_groups():
    off = make_opt(4, mode="off")
    assert not off.active and list(off.parameters()) == []
    groups = {}
    off.get_param_groups(groups)
    assert groups == {}
    so3 = make_opt(4, mode="SO3xR3")
    so3.get_param_groups(groups)
    assert list(groups) == ["camera_opt"] and groups["camera_opt"][0] is so3.pose_adjustment
    both = make_opt(4, mode="SO3xR3", time_offset=True, spline_knots=3)
    groups = {}
    both.get_param_groups(groups)
    assert set(groups) == {"camera_opt", "camera_time", "camera_spline"}
    assert sum(p.numel() for p in both.parameters()) == 4 * 6 + 1 + 3 * 6


def test_time_offset_moves_poses_along_the_trajectory():
    t = np.linspace(0, 1, 21)
    P = trajectory(t)
    opt = make_opt(len(t), mode="off", time_offset=True)
    with pytest.raises(RuntimeError, match="pose_trajectory"):
        opt(torch.arange(3))                         # training mode without trajectory
    opt.set_trajectory(t, P)
    opt.time_offset.data[:] = 2.0                    # 2 units of 10 ms = 20 ms
    adj = opt(torch.arange(len(t))).detach().double().numpy()
    moved = np.einsum("nij,njk->nik", adj[:, :, :3], P[:, :, :3])
    expect = trajectory(t + 0.02)
    assert np.allclose(moved, expect[:, :, :3], atol=1e-5)
    assert np.allclose(P[:, :, 3] + adj[:, :, 3], expect[:, :, 3], atol=1e-6)


def test_shared_corrections_compose_with_per_frame():
    t = np.linspace(0, 1, 5)
    opt = make_opt(5, mode="SO3xR3", time_offset=True, spline_knots=2)
    opt.set_trajectory(t, trajectory(t))
    opt.pose_adjustment.data[1] = torch.tensor([0.01, 0.0, 0.0, 0.0, 0.02, 0.0])
    opt.spline_knots.data[:] = torch.tensor([[0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0.0, 0.04, 0.0, 0.0, 0.0, 0.1]])
    opt.time_offset.data[:] = -1.0
    from nerfstudio.cameras.lie_groups import exp_map_SO3xR3

    i = torch.tensor([1])
    out = opt(i)[0]
    f = exp_map_SO3xR3(opt.pose_delta(i))[0]
    tt, ts = opt.shared_tangent(i)
    s, m = exp_map_SO3xR3(ts)[0], exp_map_SO3xR3(tt)[0]
    assert torch.allclose(out[:, :3], f[:, :3] @ s[:, :3] @ m[:, :3], atol=1e-6)
    assert torch.allclose(out[:, 3], f[:, 3] + s[:, 3] + m[:, 3], atol=1e-7)
    assert torch.allclose(ts[0], torch.tensor([0.0, 0.01, 0.0, 0.0, 0.0, 0.025]), atol=1e-7)  # 1/4 of the way
    loss = {}
    make_opt(5, mode="off", spline_knots=3, spline_prior_weight=2.0).get_loss_dict(loss)
    assert float(loss["pose_spline_prior"].detach()) == 0.0


def test_apply_to_camera_uses_shared_corrections():
    from nerfstudio.cameras.cameras import Cameras

    t = np.linspace(0, 1, 3)
    P = trajectory(t)
    opt = make_opt(3, mode="off", time_offset=True)
    opt.set_trajectory(t, P)
    opt.time_offset.data[:] = 1.0
    cams = Cameras(camera_to_worlds=torch.from_numpy(P).float(), fx=1.0, fy=1.0, cx=0.5, cy=0.5, width=1, height=1)
    cam = cams[1:2]
    cam.metadata = {"cam_idx": 1}
    out = opt.apply_to_camera(cam)[0].detach().double().numpy()
    assert np.allclose(out, trajectory(t + 0.01)[1], atol=1e-5)


def test_linear_exposure_curve():
    x = torch.linspace(0, 1, 101)
    assert torch.allclose(linear_to_srgb(srgb_to_linear(x)), x, atol=1e-6)
    mid = torch.tensor([0.5])
    assert torch.allclose(linear_to_srgb(2 * srgb_to_linear(mid)), torch.tensor([0.6858]), atol=1e-3)  # +1 EV
    y = torch.tensor([0.0, 0.02, 0.9, 1.0], requires_grad=True)
    linear_to_srgb(srgb_to_linear(y) * 1.5).sum().backward()
    assert torch.isfinite(y.grad).all()


def test_model_linear_exposure():
    from nerfstudio.data.scene_box import SceneBox

    from robust3dgs.methods.model import RobustSplatfactoModelConfig

    m = RobustSplatfactoModelConfig(num_random=64, exposure="linear").setup(
        scene_box=SceneBox(aabb=torch.tensor([[-1.0, -1, -1], [1, 1, 1]])), num_train_data=3, metadata={}, device="cpu")
    assert m.exposure_log_gain.shape == (3, 1) and "exposure" in m.get_param_groups()
    rgb = torch.full((2, 2, 3), 0.5)
    assert torch.allclose(m.apply_exposure(rgb, 0), rgb, atol=1e-6)
    m.exposure_log_gain.data[0] = np.log(2.0)
    assert torch.allclose(m.apply_exposure(rgb, 0), torch.full((2, 2, 3), 0.6858), atol=1e-3)
    m.exposure_log_gain.data[:] = 0.2
    assert m.exposure_reg().item() == pytest.approx(0.04, rel=1e-5)


def test_model_hands_trajectory_to_optimizer():
    from nerfstudio.data.scene_box import SceneBox

    from robust3dgs.methods.data import TRAJECTORY_KEY
    from robust3dgs.methods.model import RobustSplatfactoModelConfig

    t = np.linspace(0, 1, 4)
    cfg = RobustSplatfactoModelConfig(num_random=64, camera_optimizer=RobustCameraOptimizerConfig(mode="off", time_offset=True))
    m = cfg.setup(scene_box=SceneBox(aabb=torch.tensor([[-1.0, -1, -1], [1, 1, 1]])), num_train_data=4,
                  metadata={TRAJECTORY_KEY: {"times": t, "c2w": trajectory(t)}}, device="cpu")
    assert bool(m.camera_optimizer.traj_ready)
    assert np.allclose(m.camera_optimizer.traj_angular_velocity.numpy(), [0, 0, 0.8], atol=1e-6)


def test_timestamps_from_filenames():
    assert np.allclose(timestamps_from_filenames(["a/rgb/1305031453.359684.png", "1.5.png"]), [1305031453.359684, 1.5])
    with pytest.raises(ValueError, match="timestamps"):
        timestamps_from_filenames(["frame_0001.png"])


@pytest.mark.parametrize("flags,msg", [
    ({"pose_opt": "SE3", "pose_time_offset": True}, "SO3xR3 only"), ({"pose_spline_knots": 1}, ">= 2"),
    ({"pose_spline_prior": 1.0}, "needs pose_spline_knots"), ({"exposure": "gamma"}, "exposure must be"),
])
def test_cli_rejects(flags, msg):
    with pytest.raises(ValueError, match=msg):
        cli.resolve_flags(flags)


def test_cli_new_flags_parse_with_nerfstudio():
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion

    args = ["robust-splatfacto"] + cli.model_cli_args({"pose_opt": "SO3xR3", "pose_time_offset": True, "pose_spline_knots": 8,
                                                        "pose_spline_prior": 0.5, "pose_time_lr": 0.002, "exposure": "linear",
                                                        "exposure_reg": 1.0})
    cfg = tyro.cli(AnnotatedBaseConfigUnion, args=args + ["nerfstudio-data"])
    co = cfg.pipeline.model.camera_optimizer
    assert co.time_offset and co.spline_knots == 8 and co.spline_prior_weight == 0.5 and co.mode == "SO3xR3"
    assert cfg.pipeline.datamanager.pose_trajectory and cfg.pipeline.model.exposure == "linear"
    assert cfg.optimizers["camera_time"]["optimizer"].lr == 0.002
    off = tyro.cli(AnnotatedBaseConfigUnion, args=["robust-splatfacto"] + cli.model_cli_args({}) + ["nerfstudio-data"])
    assert not off.pipeline.datamanager.pose_trajectory and off.pipeline.model.camera_optimizer.spline_knots == 0
