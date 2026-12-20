"""Checks on the converted real TUM sequence (skipped when it has not been converted)."""
import json

import cv2
import numpy as np
import pytest

from conftest import ROOT

FULL = ROOT / "data" / "processed" / "tum_fr3_office"
pytestmark = pytest.mark.skipif(not (FULL / "transforms.json").exists(),
                                reason="needs data/processed/tum_fr3_office (python -m robust3dgs.data.tum configs/datasets/tum_fr3_office.yaml)")


@pytest.fixture(scope="module")
def tf():
    return json.loads((FULL / "transforms.json").read_text())


def test_brief_defaults_frame_count_and_split(tf):
    assert 240 <= len(tf["frames"]) <= 260                       # "roughly 250 frames (every ~10th)"
    files = [f["file_path"] for f in tf["frames"]]
    assert tf["test_filenames"] == files[7::8]                   # every 8th selected frame is held out
    assert set(tf["train_filenames"]) | set(tf["test_filenames"]) == set(files)
    assert not set(tf["train_filenames"]) & set(tf["test_filenames"])
    meta = json.loads((FULL / "frames_meta.json").read_text())
    steps = np.diff([f["stream_index"] for f in meta["frames"]])
    assert np.median(steps) == 10 and meta["stream_length"] > 2500


def test_verified_fr3_intrinsics(tf):
    assert (tf["fl_x"], tf["fl_y"], tf["cx"], tf["cy"]) == (535.4, 539.2, 320.1, 247.6)
    assert (tf["w"], tf["h"]) == (640, 480) and all(tf[k] == 0.0 for k in ("k1", "k2", "k3", "p1", "p2"))


def test_poses_are_rigid_and_trajectory_is_plausible(tf):
    T = np.array([f["transform_matrix"] for f in tf["frames"]])
    R = T[:, :3, :3]
    assert np.allclose(R @ np.transpose(R, (0, 2, 1)), np.eye(3), atol=1e-9) and np.allclose(np.linalg.det(R), 1.0)
    steps = np.linalg.norm(np.diff(T[:, :3, 3], axis=0), axis=1)
    assert steps.max() < 0.5 and 0.02 < np.median(steps) < 0.3    # hand-held camera, 1/3 s between frames
    extent = T[:, :3, 3].max(0) - T[:, :3, 3].min(0)
    assert (extent < 8).all() and extent.max() > 2                 # an office-sized loop, in metres


def test_depth_reprojects_consistently_between_neighbouring_frames(tf):
    """Poses, intrinsics, depth scale and the OpenGL/OpenCV flip are right only if depth agrees across views."""
    K = np.array([[tf["fl_x"], 0, tf["cx"]], [0, tf["fl_y"], tf["cy"]], [0, 0, 1]])
    flip = np.diag([1, -1, -1, 1.0])

    def load(i):
        f = tf["frames"][i]
        return cv2.imread(str(FULL / f["depth_file_path"]), -1) / 5000.0, np.array(f["transform_matrix"]) @ flip

    medians = []
    for i, j in [(0, 1), (60, 61), (120, 121), (200, 201)]:
        di, Ti = load(i)
        dj, Tj = load(j)
        v, u = np.mgrid[0:480, 0:640]
        ok = di > 0
        X = np.linalg.inv(K) @ np.stack([u[ok], v[ok], np.ones(ok.sum())]) * di[ok]
        Xj = np.linalg.inv(Tj) @ Ti @ np.vstack([X, np.ones(X.shape[1])])
        p = K @ Xj[:3]
        uu, vv = np.round(p[0] / p[2]).astype(int), np.round(p[1] / p[2]).astype(int)
        k = (uu >= 0) & (uu < 640) & (vv >= 0) & (vv < 480) & (Xj[2] > 0)
        ref = dj[vv[k], uu[k]]
        kk = ref > 0
        assert kk.sum() > 50_000
        medians.append(np.median(np.abs(ref[kk] - Xj[2][k][kk])))
    assert max(medians) < 0.04    # centimetre-level agreement
