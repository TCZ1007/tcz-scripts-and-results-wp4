import numpy as np
import pytest

from robust3dgs import geometry as g


def random_poses(n, rng, spread=2.0):
    return np.array([g.se3_exp(np.r_[rng.normal(0, spread, 3), rng.normal(0, 0.5, 3)]) for _ in range(n)])


def test_so3_exp_log_roundtrip():
    rng = np.random.default_rng(0)
    for _ in range(20):
        w = rng.normal(0, 1, 3)
        assert np.allclose(g.so3_log(g.so3_exp(w)), w, atol=1e-8)
    assert np.allclose(g.so3_exp(np.zeros(3)), np.eye(3))


def test_so3_log_near_pi():
    w = np.array([0.0, np.pi - 1e-9, 0.0])
    back = g.so3_log(g.so3_exp(w))
    assert np.isclose(np.linalg.norm(back), np.pi, atol=1e-6)


def test_se3_exp_is_rigid_and_matches_small_angle():
    T = g.se3_exp(np.array([0.1, -0.2, 0.3, 0.4, 0.5, -0.6]))
    assert np.allclose(T[:3, :3] @ T[:3, :3].T, np.eye(3), atol=1e-12)
    assert np.isclose(np.linalg.det(T[:3, :3]), 1.0)
    pure = g.se3_exp(np.array([1.0, 2.0, 3.0, 0, 0, 0]))
    assert np.allclose(pure[:3, 3], [1, 2, 3]) and np.allclose(pure[:3, :3], np.eye(3))


def test_rotation_angle():
    assert np.isclose(g.rotation_angle_deg(g.so3_exp(np.radians([0, 0, 30.0]))), 30.0)


@pytest.mark.parametrize("mode,scale", [("sim3", 1.7), ("se3", 1.0)])
def test_alignment_recovers_known_transform(mode, scale):
    rng = np.random.default_rng(1)
    src = random_poses(12, rng)
    R, t = g.so3_exp([0.3, -0.2, 0.9]), np.array([0.5, -1.0, 2.0])
    truth = {"mode": mode, "s": scale, "R": R, "t": t}
    dst = g.apply_alignment(src, truth)
    al = g.align_poses(src, dst, mode)
    assert np.isclose(al["s"], scale) and np.allclose(al["R"], R, atol=1e-9) and np.allclose(al["t"], t, atol=1e-9)
    assert np.allclose(g.apply_alignment(src, al), dst, atol=1e-9)


def test_alignment_keeps_rotations_orthonormal():
    rng = np.random.default_rng(2)
    src = random_poses(5, rng)
    out = g.apply_alignment(src, {"mode": "sim3", "s": 3.0, "R": g.so3_exp([0.1, 0.2, 0.3]), "t": np.ones(3)})
    for T in out:
        assert np.allclose(T[:3, :3].T @ T[:3, :3], np.eye(3), atol=1e-12)


@pytest.mark.parametrize("mode,scale", [("sim3", 0.6), ("se3", 1.0)])
def test_alignment_of_a_straight_line_trajectory_uses_orientations(mode, scale):
    """Camera centres on a line: positions alone cannot fix the roll about that line."""
    rng = np.random.default_rng(4)
    src = np.repeat(np.eye(4)[None], 10, axis=0)
    for i in range(10):
        src[i, :3, :3] = g.so3_exp(rng.normal(0, 0.2, 3))
        src[i, :3, 3] = [0.2 * i, 0.0, 0.0]
    truth = {"mode": mode, "s": scale, "R": g.so3_exp([0.7, -0.3, 0.5]), "t": np.array([1.0, 2.0, -0.5])}
    dst = g.apply_alignment(src, truth)
    al = g.align_poses(src, dst, mode)
    assert al["rotation_from"] == "orientations"
    assert np.allclose(al["R"], truth["R"], atol=1e-8) and np.isclose(al["s"], scale) and np.allclose(al["t"], truth["t"], atol=1e-8)
    assert g.align_poses(random_poses(8, rng), random_poses(8, rng), mode)["rotation_from"] == "positions"
    still = np.repeat(src[:1], 5, axis=0)                      # a camera that never moves
    al = g.align_poses(still, g.apply_alignment(still, truth), mode)
    assert np.allclose(al["R"], truth["R"], atol=1e-8) and al["s"] == 1.0


def test_mean_rotation():
    R = g.so3_exp([0.3, 0.2, -0.1])
    assert np.allclose(g.mean_rotation(np.stack([R, R, R])), R)
    noisy = np.stack([g.so3_exp(np.array([0, 0, a])) for a in (-0.1, 0.0, 0.1)])
    assert np.allclose(g.mean_rotation(noisy), np.eye(3), atol=1e-9)


def test_alignment_degenerate_inputs_do_not_crash():
    one = np.eye(4)[None]
    al = g.align_poses(one, one, "sim3")
    assert al["s"] == 1.0 and np.allclose(al["R"], np.eye(3))
    same = np.repeat(np.eye(4)[None], 4, 0)
    al = g.align_poses(same, same, "sim3")
    assert np.isfinite(al["s"])
    with pytest.raises(ValueError):
        g.align_poses(same, same, "bogus")


def test_umeyama_handles_reflection_case():
    # mirrored point sets must still give a proper rotation (det +1)
    src = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1.0]])
    dst = src * np.array([1, 1, -1.0])
    _, R, _ = g.umeyama(src, dst)
    assert np.isclose(np.linalg.det(R), 1.0)


def test_to4x4_accepts_3x4():
    T = np.zeros((2, 3, 4)); T[:, :3, :3] = np.eye(3)
    out = g.to4x4(T)
    assert out.shape == (2, 4, 4) and np.allclose(out[:, 3], [0, 0, 0, 1])
