import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from conftest import ROOT
from robust3dgs import degrade
from robust3dgs.degrade import build_degraded_dataset, load_degradation_config, op_rng, resolve_ops
from robust3dgs.degrade.ops import DegradeContext, Exposure, MotionBlur, PoseDrift, PoseJitter, from_linear, get_op, to_linear
from robust3dgs.geometry import rotation_angle_deg, so3_log

CFG = load_degradation_config(ROOT)


def big_ctx(n=4000, test_every=8):
    frames = [{"stem": f"f{i:05d}", "split": "test" if i % test_every == test_every - 1 else "train", "stream_index": i * 10,
               "timestamp": i / 3.0} for i in range(n)]
    return DegradeContext(clean_dir=Path("."), frames=frames, train_stems=[f["stem"] for f in frames if f["split"] == "train"])


def build(fake_tum, ops, seed=0, name="d", **kw):
    root, _, clean = fake_tum
    return build_degraded_dataset(clean, {"name": name, "ops": ops}, seed, root=root, config=CFG, **kw)


def load(d):
    return json.loads((d / "transforms.json").read_text()), json.loads((d / "manifest.json").read_text())


# ------------------------------------------------------------- resolution
def test_brief_default_severities():
    assert [CFG["pose_jitter"]["severity"][s]["rot_sigma_deg"] for s in (1, 2, 3, 4)] == [0.25, 0.5, 1.0, 2.0]
    assert [CFG["pose_jitter"]["severity"][s]["trans_sigma_cm"] for s in (1, 2, 3, 4)] == [0.5, 1.0, 2.0, 4.0]
    assert [CFG["pose_drift"]["severity"][s]["end_trans_cm"] for s in (1, 2, 3, 4)] == [2.0, 5.0, 10.0, 20.0]
    assert [CFG["exposure"]["severity"][s]["max_ev"] for s in (1, 2, 3, 4)] == [0.5, 1.0, 1.5, 2.0]
    assert [CFG["motion_blur"]["severity"][s]["n_frames"] for s in (1, 2, 3, 4)] == [3, 5, 9, 13]


def test_resolve_precedence_and_order():
    r = resolve_ops([{"type": "pose_jitter", "severity": 2, "trans_sigma_cm": 7.0}, {"type": "motion_blur", "severity": 1},
                     {"type": "exposure", "max_ev": 0.3}], CFG)
    assert [o["type"] for o in r] == ["motion_blur", "exposure", "pose_jitter"]  # canonical, not listing order
    jit = r[2]["params"]
    assert jit["trans_sigma_cm"] == 7.0 and jit["rot_sigma_deg"] == 0.5 and jit["sigma_mode"] == "per_axis"
    assert r[1]["severity"] is None and r[1]["params"]["max_ev"] == 0.3 and r[1]["params"]["gamma"] == "srgb"


def test_resolve_errors():
    with pytest.raises(KeyError, match="unknown degradation"):
        resolve_ops([{"type": "fog", "severity": 1}], CFG)
    with pytest.raises(KeyError, match="severity"):
        resolve_ops([{"type": "exposure", "severity": 9}], CFG)
    with pytest.raises(ValueError, match="missing parameters"):
        resolve_ops([{"type": "exposure"}], CFG)
    with pytest.raises(ValueError, match="once"):
        resolve_ops([{"type": "exposure", "severity": 1}, {"type": "exposure", "severity": 2}], CFG)


# ------------------------------------------------------------- statistics
@pytest.mark.parametrize("mode,per_axis_factor", [("per_axis", 1.0), ("magnitude", 1 / np.sqrt(3))])
def test_jitter_statistics(mode, per_axis_factor):
    op = PoseJitter({"rot_sigma_deg": 1.0, "trans_sigma_cm": 2.0, "sigma_mode": mode})
    rec = op.sample(big_ctx(), np.random.default_rng(0))
    xi = np.array([r["xi"] for r in rec.values()])
    assert len(xi) == 3500
    assert np.allclose(xi.mean(0), 0, atol=3e-3)
    assert np.allclose(xi[:, :3].std(0), 0.02 * per_axis_factor, rtol=0.06)
    assert np.allclose(np.degrees(xi[:, 3:].std(0)), 1.0 * per_axis_factor, rtol=0.06)


def test_jitter_apply_camera_vs_world():
    T = np.eye(4); T[:3, :3] = cv2.Rodrigues(np.array([0.0, 0.0, np.pi / 2]))[0]; T[:3, 3] = [1, 2, 3]
    rec = {"xi": [0.1, 0, 0, 0, 0, 0]}
    cam = PoseJitter({"rot_sigma_deg": 1, "trans_sigma_cm": 1, "frame": "camera"}).apply_pose(T, rec)
    wor = PoseJitter({"rot_sigma_deg": 1, "trans_sigma_cm": 1, "frame": "world"}).apply_pose(T, rec)
    assert np.allclose(cam[:3, 3], [1, 2.1, 3])  # camera x axis points along world y
    assert np.allclose(wor[:3, 3], [1.1, 2, 3])
    rot = {"xi": [0, 0, 0, 0, 0, np.radians(10)]}
    for frame in ("camera", "world"):
        out = PoseJitter({"rot_sigma_deg": 1, "trans_sigma_cm": 1, "frame": frame}).apply_pose(T, rot)
        assert np.allclose(out[:3, 3], T[:3, 3])  # pure rotation keeps the camera centre
        assert rotation_angle_deg(T[:3, :3].T @ out[:3, :3]) == pytest.approx(10.0)


def test_drift_hits_target_and_accumulates():
    op = PoseDrift({"end_trans_cm": 10.0, "end_rot_deg": 5.0})
    ctx = big_ctx(n=400, test_every=401)  # all train
    rec = op.sample(ctx, np.random.default_rng(1))
    xi = np.array([rec[s]["xi"] for s in ctx.train_stems])
    assert np.allclose(xi[0], 0)
    assert np.linalg.norm(xi[-1, :3]) == pytest.approx(0.10) and np.degrees(np.linalg.norm(xi[-1, 3:])) == pytest.approx(5.0)
    steps = np.diff(xi, axis=0)
    # a random walk: steps are small compared with the accumulated error and uncorrelated
    assert np.abs(steps[:, :3]).max() < 0.05
    assert abs(np.corrcoef(steps[:-1, 0], steps[1:, 0])[0, 1]) < 0.2
    out = op.apply_pose(np.eye(4), {"xi": xi[-1].tolist()})
    assert np.degrees(np.linalg.norm(so3_log(out[:3, :3]))) == pytest.approx(5.0)
    assert np.linalg.norm(out[:3, 3]) == pytest.approx(0.10, rel=0.01)


def test_drift_only_reports_training_frames():
    ctx = big_ctx(n=40)
    rec = PoseDrift({"end_trans_cm": 5, "end_rot_deg": 1}).sample(ctx, np.random.default_rng(0))
    assert set(rec) == set(ctx.train_stems)


def test_exposure_bounds_and_linear_gain():
    op = Exposure({"max_ev": 1.5, "gamma": "srgb"})
    rec = op.sample(big_ctx(), np.random.default_rng(2))
    ev = np.array([r["ev"] for r in rec.values()])
    assert ev.min() >= -1.5 and ev.max() <= 1.5 and ev.std() == pytest.approx(1.5 / np.sqrt(3), rel=0.05)
    assert all(r["gain"] == pytest.approx(2 ** r["ev"]) for r in rec.values())
    img = np.full((4, 4, 3), 0.5, np.float32)
    out = op.apply_image(img, {"ev": 1.0, "gain": 2.0}, None)
    assert to_linear(out, "srgb")[0, 0, 0] == pytest.approx(2 * to_linear(np.float32(0.5), "srgb"), rel=1e-4)
    assert op.apply_image(img, {"ev": 5.0, "gain": 32.0}, None).max() == 1.0  # clipped
    assert np.allclose(op.apply_image(img, {"ev": 0.0, "gain": 1.0}, None), img, atol=1e-6)
    g22 = Exposure({"max_ev": 1, "gamma": 2.2}).apply_image(img, {"gain": 0.5}, None)
    assert g22[0, 0, 0] == pytest.approx(0.5 * 0.5 ** (1 / 2.2), rel=1e-5)


@pytest.mark.parametrize("gamma", ["srgb", 2.2])
def test_gamma_roundtrip(gamma):
    x = np.linspace(0, 1, 101)
    assert np.allclose(from_linear(to_linear(x, gamma), gamma), x, atol=1e-6)
    assert to_linear(np.array(0.5), gamma) < 0.5


def test_blur_window_is_centred_and_clipped():
    ctx = big_ctx(n=10)
    ctx.stream_rgb = [f"rgb/{i}.png" for i in range(95)]
    ctx.raw_dir = Path(".")
    rec = MotionBlur({"n_frames": 5}).sample(ctx, np.random.default_rng(0))
    assert rec["f00001"]["stream_indices"] == [8, 9, 10, 11, 12]
    assert rec["f00000"]["stream_indices"] == [0, 1, 2]           # clipped at the start
    assert rec["f00009"]["stream_indices"] == [88, 89, 90, 91, 92]
    ctx.stream_rgb = ctx.stream_rgb[:91]
    assert MotionBlur({"n_frames": 5}).sample(ctx, np.random.default_rng(0))["f00009"]["stream_indices"] == [88, 89, 90]


def test_blur_kernel():
    k = MotionBlur.line_kernel(9.0, 0.0)
    assert k.shape == (9, 9) and k.sum() == pytest.approx(1.0) and (k[4] > 0).all() and k[0].sum() == 0
    kv = MotionBlur.line_kernel(9.0, 90.0)
    assert (kv[:, 4] > 0).all()
    op = MotionBlur({"n_frames": 5, "mode": "kernel"})
    rec = op.sample(big_ctx(n=16), np.random.default_rng(0))  # works without a raw stream
    assert all(r["length_px"] == pytest.approx(7.5) and 0 <= r["angle_deg"] < 180 for r in rec.values())
    img = np.zeros((21, 21, 3), np.float32); img[10, 10] = 1.0
    out = op.apply_image(img, {"mode": "kernel", "length_px": 7.0, "angle_deg": 0.0}, None)
    assert (out[10, 7:14, 0] > 0).all() and out[8].sum() == 0  # smeared along x only
    with pytest.raises(ValueError, match="full-rate stream"):
        MotionBlur({"n_frames": 5}).sample(big_ctx(n=16), np.random.default_rng(0))


# ------------------------------------------------------------ full datasets
def test_test_frames_stay_clean_and_train_frames_change(fake_tum):
    _, _, clean = fake_tum
    out = build(fake_tum, [{"type": "pose_jitter", "severity": 3}, {"type": "exposure", "severity": 2}, {"type": "motion_blur", "severity": 2}])
    tf_c = json.loads((clean / "transforms.json").read_text())
    tf_d, man = load(out)
    assert tf_d["test_filenames"] == tf_c["test_filenames"] and tf_d["train_filenames"] == tf_c["train_filenames"]
    test = set(tf_c["test_filenames"])
    changed_img = changed_pose = 0
    for fc, fd in zip(tf_c["frames"], tf_d["frames"]):
        same_img = (clean / fc["file_path"]).read_bytes() == (out / fd["file_path"]).read_bytes()
        same_pose = fc["transform_matrix"] == fd["transform_matrix"]
        if fc["file_path"] in test:
            assert same_img and same_pose
        else:
            changed_img += not same_img
            changed_pose += not same_pose
        assert (clean / fc["depth_file_path"]).read_bytes() == (out / fd["depth_file_path"]).read_bytes()
    assert changed_img == 15 and changed_pose == 15
    assert man["num_train"] == 15 and man["num_test"] == 5
    for fr in man["frames"]:
        if fr["split"] == "test":
            assert set(fr) == {"stem", "split"}
        else:
            assert {"pose_jitter", "exposure", "motion_blur"} <= set(fr)


def test_manifest_reproduces_poses_exactly(fake_tum):
    _, _, clean = fake_tum
    out = build(fake_tum, [{"type": "pose_drift", "severity": 2}, {"type": "pose_jitter", "severity": 1}])
    tf_c = {Path(f["file_path"]).stem: np.array(f["transform_matrix"]) for f in json.loads((clean / "transforms.json").read_text())["frames"]}
    tf_d, man = load(out)
    got = {Path(f["file_path"]).stem: np.array(f["transform_matrix"]) for f in tf_d["frames"]}
    assert [o["type"] for o in man["ops"]] == ["pose_drift", "pose_jitter"]
    ops = {o["type"]: get_op(o["type"])(o["params"]) for o in man["ops"]}
    for fr in man["frames"]:
        T = tf_c[fr["stem"]]
        if fr["split"] == "train":
            T = ops["pose_jitter"].apply_pose(ops["pose_drift"].apply_pose(T, fr["pose_drift"]), fr["pose_jitter"])
        assert np.allclose(got[fr["stem"]], T, atol=1e-12)
    assert man["pose_error_summary"]["trans_rmse_cm"] > 0


def test_deterministic_and_seed_dependent(fake_tum):
    ops = [{"type": "pose_jitter", "severity": 2}, {"type": "exposure", "severity": 2}]
    a = build(fake_tum, ops, seed=0, name="a")
    b = build(fake_tum, ops, seed=0, name="b")
    c = build(fake_tum, ops, seed=1, name="c")
    ma, mb, mc = (load(d)[1] for d in (a, b, c))
    assert ma["frames"] == mb["frames"] and ma["hash"] == mb["hash"]
    assert ma["frames"] != mc["frames"] and ma["hash"] != mc["hash"]
    for f in sorted((a / "images").iterdir()):
        assert f.read_bytes() == (b / "images" / f.name).read_bytes()


def test_ops_are_independent_and_listing_order_is_irrelevant(fake_tum):
    alone = load(build(fake_tum, [{"type": "pose_jitter", "severity": 2}], name="alone"))[1]
    combo = load(build(fake_tum, [{"type": "pose_jitter", "severity": 2}, {"type": "exposure", "severity": 4},
                                  {"type": "motion_blur", "severity": 1}], name="combo"))[1]
    j1 = {f["stem"]: f["pose_jitter"] for f in alone["frames"] if f["split"] == "train"}
    j2 = {f["stem"]: f["pose_jitter"] for f in combo["frames"] if f["split"] == "train"}
    assert j1 == j2  # adding other ops did not change the jitter that was drawn
    x = build(fake_tum, [{"type": "exposure", "severity": 1}, {"type": "pose_jitter", "severity": 1}], name="same")
    y = build(fake_tum, [{"type": "pose_jitter", "severity": 1}, {"type": "exposure", "severity": 1}], name="same")
    assert x == y


def test_blur_then_exposure_order_matters_and_is_blur_first(fake_tum):
    _, _, clean = fake_tum
    out = build(fake_tum, [{"type": "exposure", "severity": 4}, {"type": "motion_blur", "severity": 2}])
    _, man = load(out)
    fr = next(f for f in man["frames"] if f["split"] == "train")
    ctx_meta = json.loads((clean / "frames_meta.json").read_text())
    raw = fake_tum[0] / "raw" / "fake"
    lin = np.mean([to_linear(cv2.cvtColor(cv2.imread(str(raw / ctx_meta["stream_rgb"][i])), cv2.COLOR_BGR2RGB) / 255.0, "srgb")
                   for i in fr["motion_blur"]["stream_indices"]], axis=0)
    expect = np.clip(from_linear(lin * fr["exposure"]["gain"], "srgb"), 0, 1)
    got = cv2.cvtColor(cv2.imread(str(out / "images" / f"{fr['stem']}.png")), cv2.COLOR_BGR2RGB) / 255.0
    assert np.abs(got - expect).max() <= 1.5 / 255


def test_single_frame_blur_is_identity(fake_tum):
    _, _, clean = fake_tum
    out = build(fake_tum, [{"type": "motion_blur", "n_frames": 1}])
    for f in sorted((clean / "images").iterdir()):
        a, b = cv2.imread(str(f)).astype(int), cv2.imread(str(out / "images" / f.name)).astype(int)
        assert np.abs(a - b).max() <= 1


def test_cache_reuse_and_overwrite(fake_tum):
    ops = [{"type": "exposure", "severity": 1}]
    a = build(fake_tum, ops)
    t = (a / "manifest.json").stat().st_mtime_ns
    assert build(fake_tum, ops) == a and (a / "manifest.json").stat().st_mtime_ns == t
    build(fake_tum, ops, overwrite=True)
    assert (a / "manifest.json").stat().st_mtime_ns != t
    assert not list(a.parent.glob("*.tmp"))


def test_no_ops_returns_clean_dir(fake_tum):
    _, _, clean = fake_tum
    assert build(fake_tum, []) == clean


def test_op_rng_streams_differ():
    assert op_rng(0, "exposure").random() != op_rng(0, "pose_jitter").random()
    assert op_rng(0, "exposure").random() == op_rng(0, "exposure").random()
    assert op_rng(0, "exposure").random() != op_rng(1, "exposure").random()


def test_registry_lists_all_four():
    assert degrade.available_ops() == ["exposure", "motion_blur", "pose_drift", "pose_jitter", "pose_offset"]


def test_pose_offset_is_one_rigid_transform_for_all_training_frames(fake_tum):
    from robust3dgs.evaluate.metrics import pose_metrics

    _, _, clean = fake_tum
    out = build(fake_tum, [{"type": "pose_offset", "trans_cm": 30.0, "rot_deg": 10.0}])
    tf_c = {Path(f["file_path"]).stem: np.array(f["transform_matrix"]) for f in json.loads((clean / "transforms.json").read_text())["frames"]}
    tf_d, man = load(out)
    got = {Path(f["file_path"]).stem: np.array(f["transform_matrix"]) for f in tf_d["frames"]}
    train = [f["stem"] for f in man["frames"] if f["split"] == "train"]
    rel = [got[s] @ np.linalg.inv(tf_c[s]) for s in train]
    assert all(np.allclose(r, rel[0], atol=1e-10) for r in rel)          # the same transform everywhere
    assert np.linalg.norm(rel[0][:3, 3]) == pytest.approx(0.30, rel=0.2) and rotation_angle_deg(rel[0][:3, :3]) == pytest.approx(10.0)
    assert all(np.allclose(got[f["stem"]], tf_c[f["stem"]]) for f in man["frames"] if f["split"] == "test")
    m = pose_metrics(np.array([got[s] for s in train]), np.array([tf_c[s] for s in train]), "se3")
    assert m["raw_trans_cm"] > 5 and m["ate_cm"] < 1e-6 and m["rot_deg"] < 1e-4   # a rigid alignment removes it completely
