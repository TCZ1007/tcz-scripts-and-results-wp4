import numpy as np

from robust3dgs import geometry as g, layout
from robust3dgs.adapters.ns_export import model_to_world, world_to_model


def test_dataparser_transform_roundtrip():
    rng = np.random.default_rng(0)
    poses = np.array([g.se3_exp(rng.normal(0, 1, 6)) for _ in range(5)])
    T = g.se3_exp(rng.normal(0, 1, 6))[:3]
    model = world_to_model(poses, T, 0.37)
    assert np.allclose(model[:, :3, 3], 0.37 * (poses[:, :3, 3] @ T[:3, :3].T + T[:3, 3]))
    assert np.allclose(model_to_world(model, T, 0.37), poses, atol=1e-12)


def test_pose_file_roundtrip(tmp_path):
    poses = np.array([g.se3_exp(np.r_[i, 0, 0, 0, 0.1 * i, 0]) for i in range(3)])
    layout.write_poses(tmp_path / "p.json", ["a", "b", "c"], poses, refined=True)
    back, refined = layout.read_poses(tmp_path / "p.json")
    assert refined and np.allclose(back["b"], poses[1])


def test_depth_encoding():
    d = np.array([[0.0, 1.0, np.nan, np.inf, 20.0, -1.0]])
    enc = layout.encode_depth(d)
    assert enc.dtype == np.uint16 and enc.tolist() == [[0, 5000, 0, 0, 65535, 0]]


def test_split_frames_fallback():
    tf = {"frames": [{"file_path": "images/a.png"}, {"file_path": "images/b.png"}], "test_filenames": ["images/b.png"]}
    assert [f["file_path"] for f in layout.split_frames(tf, "test")] == ["images/b.png"]
    assert len(layout.split_frames(tf, "train")) == 2  # no train list -> all frames


def test_test_pose_alignment_flow_matches_a_known_frame_change():
    """Mirror of the export: the model lives in a frame that differs from ground truth by a
    similarity; aligning on training poses must put the test poses exactly where the model expects them."""
    rng = np.random.default_rng(5)
    gt_train = np.array([g.se3_exp(np.r_[rng.normal(0, 1.5, 3), rng.normal(0, 0.4, 3)]) for _ in range(15)])
    gt_test = np.array([g.se3_exp(np.r_[rng.normal(0, 1.5, 3), rng.normal(0, 0.4, 3)]) for _ in range(4)])
    T, scale = g.se3_exp(rng.normal(0, 0.5, 6))[:3], 0.8                      # dataparser transform
    frame_change = {"mode": "sim3", "s": 1.3, "R": g.so3_exp([0.2, -0.1, 0.4]), "t": np.array([0.3, -0.2, 0.1])}
    refined_model = g.apply_alignment(world_to_model(gt_train, T, scale), frame_change)   # what the optimiser converged to
    alignment = g.align_poses(world_to_model(gt_train, T, scale), refined_model, "sim3")
    test_model = g.apply_alignment(world_to_model(gt_test, T, scale), alignment)
    assert np.allclose(test_model, g.apply_alignment(world_to_model(gt_test, T, scale), frame_change), atol=1e-9)
    # a depth rendered in that frame converts back to metres by dividing by both scales
    assert np.isclose(scale * alignment["s"], 0.8 * 1.3)
    # and the refined poses, written back to the dataset world frame, differ from ground truth only by the similarity
    from robust3dgs.evaluate.metrics import pose_metrics

    m = pose_metrics(model_to_world(refined_model, T, scale), gt_train, "sim3")
    assert m["ate_cm"] < 1e-6 and m["rot_deg"] < 1e-4 and m["raw_trans_cm"] > 1.0
