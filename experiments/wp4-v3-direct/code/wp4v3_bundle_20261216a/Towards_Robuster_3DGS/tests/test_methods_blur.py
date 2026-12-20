"""Motion-blur model (robust3dgs/methods/blur.py): geometry of the moved cameras, averaging, flags."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")

from robust3dgs.methods import blur, cli  # noqa: E402


def random_c2w(seed=0):
    rng = np.random.default_rng(seed)
    w = torch.tensor(rng.normal(size=(1, 3)), dtype=torch.float64)
    return torch.cat([blur.exp_so3(w), torch.tensor(rng.normal(size=(1, 3, 1)), dtype=torch.float64)], -1)


def test_exp_log_so3_roundtrip_and_small_angles():
    for s in (1e-7, 1e-3, 0.3, 2.0):
        w = torch.tensor([[0.2, -0.5, 0.4]], dtype=torch.float64) * s
        R = blur.exp_so3(w)[0]
        assert torch.allclose(R @ R.T, torch.eye(3, dtype=torch.float64), atol=1e-9)
        assert torch.allclose(blur.log_so3(R), w[0], atol=1e-8)


def test_moved_viewmats_match_moved_camera_poses():
    get_viewmat = pytest.importorskip("nerfstudio.models.splatfacto").get_viewmat
    c2w = random_c2w()
    v, w = torch.tensor([0.3, -0.2, 0.5], dtype=torch.float64), torch.tensor([0.4, 0.1, -0.6], dtype=torch.float64)
    dt = torch.tensor([-0.02, 0.0, 0.013], dtype=torch.float64)
    got = blur.moved_viewmats(get_viewmat(c2w), v[None] * dt[:, None], w[None] * dt[:, None])
    for j, d in enumerate(dt):
        moved = torch.cat([blur.exp_so3(w[None] * d)[0] @ c2w[0, :, :3], (c2w[0, :, 3] + v * d)[:, None]], -1)
        assert torch.allclose(got[j], get_viewmat(moved[None])[0].to(got), atol=1e-6)


def test_moved_viewmats_gradient_reaches_time_and_pose():
    V = torch.eye(4)[None].clone().requires_grad_(True)
    T = torch.tensor([0.02], requires_grad=True)
    s = torch.tensor([[-0.4], [0.4]]) * T
    out = blur.moved_viewmats(V, s * torch.tensor([[1.0, 0, 0]]), s * torch.tensor([[0, 1.0, 0]]))
    (out[0, 0, 3] ** 2 + out[1, 0, 3]).backward()
    assert float(T.grad.abs().sum()) > 0 and float(V.grad.abs().sum()) > 0


def test_neighbours_in_time_unordered():
    prev, nxt, ta, tb = blur.neighbours_in_time([3.0, 1.0, 2.0, 10.0])
    assert prev.tolist() == [2, 1, 1, 0] and nxt.tolist() == [3, 2, 0, 3]
    assert ta.tolist() == [-1.0, 0.0, -1.0, -7.0] and tb.tolist() == [7.0, 1.0, 1.0, 0.0]
    assert blur.neighbours_in_time([5.0])[3].tolist() == [0.0]


def test_velocity_at_is_the_parabola_times_the_agreement():
    f = lambda t: torch.tensor([2.0 * t + 3.0 * t * t, -t])
    c = blur.agreement(f(-0.1) / -0.1, f(0.25) / 0.25)
    assert torch.allclose(blur.velocity_at(f(-0.1), -0.1, f(0.25), 0.25), torch.tensor([2.0, -1.0]) * c, atol=1e-5)
    g = lambda t: torch.tensor([2.0 * t, -t])                 # constant velocity: no reduction
    assert torch.allclose(blur.velocity_at(g(-0.1), -0.1, g(0.25), 0.25), torch.tensor([2.0, -1.0]), atol=1e-5)
    assert torch.allclose(blur.velocity_at(f(0.0), 0.0, f(0.25), 0.25), f(0.25) / 0.25)
    assert torch.allclose(blur.velocity_at(f(-0.1), -0.1, f(0.0), 0.0), f(-0.1) / -0.1)
    assert float(blur.velocity_at(f(0.0), 0.0, f(0.0), 0.0).abs().sum()) == 0.0


def test_jitter_makes_no_velocity():
    j = torch.tensor([0.05, 0.0, -0.02])                      # a frame displaced by itself: both neighbours lie on the same side
    assert float(blur.velocity_at(j, -0.07, j, 0.07).abs().sum()) == 0.0
    assert float(blur.agreement(torch.zeros(3), torch.zeros(3))) == 0.0


def test_sample_offsets_cover_the_exposure():
    assert blur.sample_offsets(4, False).tolist() == pytest.approx([-0.375, -0.125, 0.125, 0.375])
    for _ in range(20):
        s = blur.sample_offsets(5, True)
        assert bool((s >= -0.5).all()) and bool((s <= 0.5).all()) and bool((s[1:] > s[:-1]).all())


def test_blurred_rasterization_averages_in_linear_light():
    from robust3dgs.methods.model import linear_to_srgb, srgb_to_linear
    seen = {}

    def fake(**kw):
        seen.update(kw)
        n = len(kw["viewmats"])
        rgb = torch.tensor([0.1, 0.9])[:n].reshape(n, 1, 1, 1).expand(n, 2, 3, 3)
        return torch.cat([rgb, torch.arange(n, dtype=torch.float32).reshape(n, 1, 1, 1).expand(n, 2, 3, 1)], -1), torch.ones(n, 2, 3, 1), {"n": n}

    f = blur.blurred_rasterization(fake, lambda V: V.expand(2, 4, 4), linear_to_srgb, srgb_to_linear)
    out, alpha, info = f(viewmats=torch.eye(4)[None], Ks=torch.eye(3)[None])
    want = linear_to_srgb(srgb_to_linear(torch.tensor([0.1, 0.9])).mean())
    assert out.shape == (1, 2, 3, 4) and alpha.shape == (1, 2, 3, 1) and info["n"] == 2
    assert torch.allclose(out[..., :3], want.expand(1, 2, 3, 3)) and torch.allclose(out[..., 3], torch.tensor(0.5))
    assert seen["Ks"].shape == (2, 3, 3)


def test_flags():
    args = cli.model_cli_args({"blur_model": "shared", "blur_samples": 3})
    assert args[args.index("--pipeline.model.blur-model") + 1] == "shared"
    assert args[args.index("--pipeline.model.blur-samples") + 1] == "3"
    assert args[args.index("--pipeline.datamanager.pose-trajectory") + 1] == "True"
    assert not any("blur-model" in a for a in cli.model_cli_args({}))
    with pytest.raises(ValueError):
        cli.model_cli_args({"blur_samples": 3})
    with pytest.raises(ValueError):
        cli.model_cli_args({"blur_model": "other"})
