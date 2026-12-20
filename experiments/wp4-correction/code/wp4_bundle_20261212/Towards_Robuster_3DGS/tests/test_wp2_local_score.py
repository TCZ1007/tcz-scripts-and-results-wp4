"""protocol.local_heldout: the "local" held-out pose (global alignment made local)."""
import numpy as np

from robust3dgs.wp2 import protocol as P


def _rand_pose(rng, t_scale=1.0):
    w = rng.normal(size=3) * 0.3
    return P.make_pose(P._exp_rot(w), rng.normal(size=3) * t_scale)


def _setup(n=20, seed=0):
    rng = np.random.default_rng(seed)
    Q = np.array([_rand_pose(rng) for _ in range(n)])
    t = np.sort(rng.uniform(0, 10, size=n))
    G = np.array([_rand_pose(rng) for _ in range(5)])
    tg = np.array([-1.0, 2.5, 5.0, 7.3, 11.0])
    return Q, t, G, tg


def test_identity_returns_ground_truth():
    Q, t, G, tg = _setup()
    out = P.local_heldout(G, tg, Q, Q, t)
    assert np.allclose(out, G, atol=1e-12)


def test_constant_transform_equals_global_alignment():
    Q, t, G, tg = _setup()
    rng = np.random.default_rng(1)
    B = _rand_pose(rng)                       # P = B Q for all frames -> A = B^-1
    Pm = np.einsum("ij,njk->nik", B, Q)
    out = P.local_heldout(G, tg, Pm, Q, t)
    ref = P.aligned_heldout(G, np.linalg.inv(B))
    assert np.allclose(out, ref, atol=1e-9)


def test_order_invariant_and_interpolates_between_neighbours():
    Q, t, G, tg = _setup()
    rng = np.random.default_rng(2)
    B = np.array([_rand_pose(rng, 0.01) for _ in range(len(Q))])
    Pm = np.einsum("nij,njk->nik", B, Q)
    perm = rng.permutation(len(Q))
    a = P.local_heldout(G, tg, Pm, Q, t)
    b = P.local_heldout(G, tg, Pm[perm], Q[perm], t[perm])
    assert np.allclose(a, b, atol=1e-12)
    # a held-out time equal to a training time reproduces that camera's estimate
    k = 7
    out = P.local_heldout(G[:1], [t[k]], Pm, Q, t)
    assert np.allclose(out[0], Pm[k] @ np.linalg.inv(Q[k]) @ G[0], atol=1e-9)
    # rotations stay rotations
    R = a[:, :3, :3]
    assert np.allclose(np.einsum("nji,njk->nik", R, R), np.eye(3), atol=1e-9)


def test_exposure_oracle_gains_order_and_units(tmp_path):
    import json
    import math

    from robust3dgs.methods.data import exposure_oracle_gains

    f = tmp_path / "g.json"
    json.dump({"rgb/2.0.png": 1.0, "1.0.png": -0.5}, open(f, "w"))
    g = exposure_oracle_gains(f, ["/x/1.0.png", "/y/rgb/2.0.png"])
    assert np.allclose(g, [-0.5 * math.log(2), 1.0 * math.log(2)])


def test_exposure_oracle_needs_linear():
    import pytest

    from robust3dgs.methods import cli

    with pytest.raises(ValueError):
        cli.resolve_flags({"exposure": "scalar", "exposure_oracle": "x.json"})
    args = cli.model_cli_args({"exposure": "linear", "exposure_oracle": "x.json"})
    assert args[args.index("--pipeline.datamanager.exposure-oracle") + 1] == "x.json"
    assert "--pipeline.datamanager.exposure-oracle" not in cli.model_cli_args({})


def test_heldout_exposure_interpolates_in_time_and_matches_model_transform():
    import types

    import torch

    from robust3dgs.methods.model import linear_to_srgb, srgb_to_linear
    from robust3dgs.wp2.evaluate import apply_gain, heldout_exposure

    m = types.SimpleNamespace(config=types.SimpleNamespace(exposure="linear"),
                              exposure_log_gain=torch.tensor([[0.0], [1.0], [-1.0]]))
    # training images given out of time order
    g = heldout_exposure(m, [0.0, 2.0, 1.0], [-1.0, 0.5, 1.5, 3.0])
    assert [float(x[0][0]) for x in g] == [0.0, -0.5, 0.0, 1.0]
    rgb = torch.rand(4, 5, 3)
    out = apply_gain(m, rgb, g[1])
    assert torch.allclose(out, linear_to_srgb(srgb_to_linear(rgb) * torch.exp(torch.tensor(-0.5))))
    assert apply_gain(m, rgb, None) is rgb
    m.config.exposure = "bilateral_grid"
    assert heldout_exposure(m, [0.0], [0.0]) is None


def test_heldout_exposure_removes_injected_gains():
    import math
    import types

    import torch

    from robust3dgs.wp2.evaluate import heldout_exposure

    real = np.array([0.1, 0.2, 0.3])                  # smooth real exposure (natural log)
    inj = np.array([1.0, -2.0, 0.5])                  # WP2's injected gains (log2)
    m = types.SimpleNamespace(config=types.SimpleNamespace(exposure="linear"),
                              exposure_log_gain=torch.tensor(real + inj * math.log(2.0))[:, None].float())
    g = heldout_exposure(m, [0.0, 1.0, 2.0], [0.5, 1.5], injected_log2=inj)
    assert np.allclose([float(x[0][0]) for x in g], [0.15, 0.25], atol=1e-6)
    m.config.exposure = "scalar"                      # sRGB-space gain: injected part / 2.2
    m.exposure_log_gain = torch.tensor(real + inj * math.log(2.0) / 2.2)[:, None].float()
    g = heldout_exposure(m, [0.0, 1.0, 2.0], [0.5], injected_log2=inj)
    assert abs(float(g[0][0][0]) - 0.15) < 1e-6


# ---------------------------------------------------------------- the same, averaged over several training images
def test_window_identity_constant_transform_and_order():
    Q, t, G, tg = _setup()
    assert np.allclose(P.local_heldout_window(G, tg, Q, Q, t), G, atol=1e-9)
    rng = np.random.default_rng(1)
    B = _rand_pose(rng)
    Pm = np.einsum("ij,njk->nik", B, Q)
    out = P.local_heldout_window(G, tg, Pm, Q, t)
    assert np.allclose(out, P.aligned_heldout(G, np.linalg.inv(B)), atol=1e-9)
    J = np.array([_rand_pose(rng, 0.01) for _ in range(len(Q))])
    Pm = np.einsum("nij,njk->nik", J, Q)
    perm = rng.permutation(len(Q))
    assert np.allclose(P.local_heldout_window(G, tg, Pm, Q, t), P.local_heldout_window(G, tg, Pm[perm], Q[perm], t[perm]), atol=1e-9)


def test_window_averages_jitter_away_but_follows_drift():
    rng = np.random.default_rng(3)
    n = 200
    t = np.arange(n) * 0.07
    Q = np.array([P.make_pose(np.eye(3), [0.1 * x, 0.0, 0.0]) for x in t])
    tg = t[5:-5:8] + 0.035
    G = np.array([P.make_pose(np.eye(3), [0.1 * x, 0.0, 0.0]) for x in tg])
    Pj = Q.copy()
    Pj[:, :3, 3] += rng.normal(size=(n, 3)) * 0.02                       # independent jitter: the map stays where it is
    err = lambda out: float(np.linalg.norm(out[:, :3, 3] - G[:, :3, 3], axis=1).mean())
    assert err(P.local_heldout_window(G, tg, Pj, Q, t)) < 0.7 * err(P.local_heldout(G, tg, Pj, Q, t))
    drift = np.stack([0.01 * t, np.zeros(n), np.zeros(n)], -1)           # slow drift: the map moves with it
    Pd = Q.copy()
    Pd[:, :3, 3] += drift
    want = G.copy()
    want[:, 0, 3] += 0.01 * tg
    assert np.allclose(P.local_heldout_window(G, tg, Pd, Q, t)[2:-2], want[2:-2], atol=2e-4)


def test_window_is_the_neighbours_when_images_are_sparse():
    t = np.array([0.0, 4.0, 8.0])
    assert P.local_window_sigma(t) == 0.7 and P.local_window_sigma([0.0, 0.1, 0.2]) < 0.21
    Q = np.array([np.eye(4)] * 3)
    Pm = np.array([P.make_pose(np.eye(3), [x, 0, 0]) for x in (1.0, 2.0, 3.0)])
    out = P.local_heldout_window(np.eye(4)[None], [4.3], Pm, Q, t)
    assert np.allclose(out[0, 0, 3], 2.0, atol=1e-3)
