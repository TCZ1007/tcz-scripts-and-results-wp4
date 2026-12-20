import json

import numpy as np

from robust3dgs.data import tum


def test_split_every_fourth():
    train, test = tum.split_indices(10, 4)
    assert test == [3, 7] and len(train) == 8 and not set(train) & set(test)


def test_split_disabled():
    train, test = tum.split_indices(5, 0)
    assert test == [] and train == [0, 1, 2, 3, 4]


def test_convert_layout_and_split(fake_tum):
    _, cfg, out = fake_tum
    tf = json.loads((out / "transforms.json").read_text())
    meta = json.loads((out / "frames_meta.json").read_text())
    assert len(tf["frames"]) == 20  # 80 frames, every 4th
    assert len(tf["test_filenames"]) == 5 and len(tf["train_filenames"]) == 15
    assert tf["val_filenames"] == tf["test_filenames"]
    assert tf["fl_x"] == 60.0 and tf["w"] == 64 and tf["h"] == 48 and tf["k1"] == 0.0
    for f in tf["frames"]:
        assert (out / f["file_path"]).exists() and (out / f["depth_file_path"]).exists()
    assert meta["stream_length"] == 80
    assert [f["stream_index"] for f in meta["frames"]][:3] == [0, 4, 8]
    assert meta["depth_unit_scale_factor"] == 1 / 5000.0


def test_pose_convention_and_interpolation(fake_tum):
    _, _, out = fake_tum
    tf = json.loads((out / "transforms.json").read_text())
    T = np.array([f["transform_matrix"] for f in tf["frames"]])
    # identity OpenCV rotation becomes diag(1,-1,-1) in OpenGL camera axes
    assert np.allclose(T[:, :3, :3], np.diag([1.0, -1.0, -1.0]), atol=1e-9)
    # camera moves 1 cm per stream frame along x; every 4th frame selected.
    # rgb timestamps are written with 1e-6 s resolution -> sub-micron error.
    assert np.allclose(np.diff(T[:, 0, 3]), 0.04, atol=1e-5)
    assert np.allclose(T[:, 1:3, 3], 0.0)


def test_max_frames_and_idempotent(tmp_path):
    from conftest import fake_dataset_cfg, make_fake_tum

    make_fake_tum(tmp_path / "raw" / "fake", n=40)
    cfg = fake_dataset_cfg(tmp_path, max_frames=6)
    out = tum.convert(cfg, tmp_path)
    tf = json.loads((out / "transforms.json").read_text())
    assert len(tf["frames"]) == 6
    mtime = (out / "transforms.json").stat().st_mtime
    tum.convert(cfg, tmp_path)  # second call is a no-op
    assert (out / "transforms.json").stat().st_mtime == mtime


def test_frames_without_pose_are_dropped(tmp_path):
    from conftest import fake_dataset_cfg, make_fake_tum

    raw = make_fake_tum(tmp_path / "raw" / "fake", n=40)
    lines = (raw / "groundtruth.txt").read_text().splitlines()
    (raw / "groundtruth.txt").write_text("\n".join(lines[:60]) + "\n")  # mocap stops early
    out = tum.convert(fake_dataset_cfg(tmp_path), tmp_path)
    tf = json.loads((out / "transforms.json").read_text())
    assert 0 < len(tf["frames"]) < 10
