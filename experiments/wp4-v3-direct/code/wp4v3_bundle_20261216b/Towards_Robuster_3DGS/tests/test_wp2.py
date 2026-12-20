"""WP2-protocol runner: naming, geometry and configs checked against WP2 v2's own files.

Tests that need the WP2 hand-over folder look for it in $R3DGS_WP2_ROOT and are skipped without it.
"""
import os
from pathlib import Path

import numpy as np
import pytest

from robust3dgs.wp2 import protocol as P

WP2 = Path(os.environ.get("R3DGS_WP2_ROOT", "/nonexistent"))
needs_wp2 = pytest.mark.skipif(not (WP2 / "data" / "fr1_desk" / "split.json").exists(), reason="set R3DGS_WP2_ROOT")


def test_parse_wp2_run_ids():
    assert P.parse_wp2_run_id("fr1_clean_k0_fixed") == {"scene": "fr1", "cond_base": "fr1_clean", "k": 0, "arm": "fixed", "kind": "clean"}
    r = P.parse_wp2_run_id("fr1_pose_trans_0p406cm_k3_so3")
    assert (r["cond_base"], r["k"], r["arm"], r["kind"]) == ("fr1_pose_trans_0p406cm", 3, "so3", "pose_trans")
    assert P.parse_wp2_run_id("fr3_drift_yaw_2p82degpm_k1_fixed")["kind"] == "drift_yaw"
    assert P.parse_wp2_run_id("fr1_clean_k0_so3_time", arms=("fixed",)) is None
    assert P.kind_of("fr1_pose_rot_0p1deg+exposure_0p4ev") == "joint"
    assert P.run_id("fr1_clean", 2, "so3_time") == "fr1_clean_k2_so3_time"


def test_align_se3_identity_and_rigid():
    rng = np.random.default_rng(0)
    Q = np.tile(np.eye(4), (6, 1, 1))
    Q[:, :3, 3] = rng.normal(size=(6, 3))
    A, info = P.align_se3(Q, Q)
    assert info["branch"] == "identity" and np.array_equal(A, np.eye(4))
    M = np.eye(4)
    M[:3, :3] = P.proj_so3(rng.normal(size=(3, 3)))
    M[:3, 3] = [0.1, -0.2, 0.3]
    Pm = np.einsum("ij,njk->nik", np.linalg.inv(M), Q)        # map frame = ground truth moved by M^-1
    A, info = P.align_se3(Pm, Q)
    assert info["branch"] == "umeyama_centres" and np.allclose(A, M) and P.ate_rpe(Pm, Q)["ate_trans_cm"] < 1e-9


def test_metric_scene_roundtrip():
    rng = np.random.default_rng(1)
    T = np.hstack([P.proj_so3(rng.normal(size=(3, 3))), rng.normal(size=(3, 1))]).astype(np.float32)
    G = np.tile(np.eye(4), (3, 1, 1))
    G[:, :3, :3] = [P.proj_so3(rng.normal(size=(3, 3))) for _ in range(3)]
    G[:, :3, 3] = rng.normal(size=(3, 3))
    assert np.allclose(P.scene_to_metric(P.metric_to_scene64(G, T, 0.7), T, 0.7), G, atol=1e-9)


def test_method_file_is_valid():
    from robust3dgs.wp2.train import DEFAULT_METHODS

    ms = P.load_methods(DEFAULT_METHODS)
    assert ms["fixed"]["flags"] == {} and ms["so3"]["flags"] == {"pose_opt": "SO3xR3"}
    for name, spec in ms.items():
        assert spec["targets"], name


@needs_wp2
def test_geometry_reproduces_wp2_alignment_and_ate():
    for scene in ("fr1", "fr3"):
        p = np.load(WP2 / "outputs" / scene / "runs" / ("%s_clean_k0_so3" % scene) / "a1" / "eval" / "poses.npz")
        A, info = P.align_se3(p["P_used"], p["Q"])
        assert info["branch"] == "umeyama_centres" and np.allclose(A, p["A"], atol=1e-12)
    ate = P.ate_rpe(p["P_used"], p["Q"])["ate_trans_cm"]
    assert ate == pytest.approx(0.589, abs=2e-3)                 # fr3 k0, see HANDOFF.md


def _wp2_meta(run):
    return P.read_json(WP2 / "outputs" / run[:3] / "runs" / run / "a1" / "run_meta.json")


@needs_wp2
@pytest.mark.parametrize("method,run", [("fixed", "fr1_clean_k0_fixed"), ("so3", "fr1_clean_k0_so3"), ("so3", "fr3_clean_k0_so3")])
def test_train_command_matches_wp2_argv(tmp_path, method, run):
    from robust3dgs.wp2.train import DEFAULT_METHODS, train_command

    scene = run[:3]
    flags = P.load_methods(DEFAULT_METHODS)[method]["flags"]
    cond = P.condition_dir(WP2, scene, "%s_clean" % scene, 0)
    ours = train_command(WP2, tmp_path, scene, cond, 0, run, flags)
    theirs = _wp2_meta(run)["argv"]
    i, j = ours.index("robust-splatfacto"), theirs.index("splatfacto")
    assert ours[ours.index("nerfstudio-data"):] == theirs[theirs.index("nerfstudio-data"):]   # same data + dataparser
    head_o, head_t = ours[i + 1:ours.index("--pipeline.model.camera-optimizer.mode")], theirs[j + 1:]
    for key in ("--vis", "--experiment-name", "--timestamp", "--machine.seed", "--pipeline.datamanager.train-cameras-sampling-seed"):
        assert head_o[head_o.index(key) + 1] == head_t[head_t.index(key) + 1], key
    mode = theirs[theirs.index("--pipeline.model.camera-optimizer.mode") + 1] if "--pipeline.model.camera-optimizer.mode" in theirs else "off"
    assert ours[ours.index("--pipeline.model.camera-optimizer.mode") + 1] == mode


@needs_wp2
@pytest.mark.parametrize("method,run", [("fixed", "fr1_clean_k0_fixed"), ("so3", "fr1_clean_k0_so3"), ("fixed", "fr3_clean_k0_fixed")])
def test_parsed_config_equals_wp2_config(tmp_path, method, run):
    """All-off robust-splatfacto (+ the method's switches) must give WP2's config field by field."""
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion

    from robust3dgs.wp2.check import config_diff, extras_all_off, load_config
    from robust3dgs.wp2.train import DEFAULT_METHODS, train_command

    scene = run[:3]
    flags = P.load_methods(DEFAULT_METHODS)[method]["flags"]
    cond = P.condition_dir(WP2, scene, "%s_clean" % scene, 0)
    cmd = train_command(WP2, tmp_path, scene, cond, 0, run, flags)
    ours = tyro.cli(AnnotatedBaseConfigUnion, args=cmd[cmd.index("robust-splatfacto"):])
    theirs = load_config(WP2 / "outputs" / scene / "runs" / run / "a1")
    diffs, extras = config_diff(ours, theirs)
    diffs = [d for d in diffs if not d.startswith("pipeline.datamanager.dataparser.data")]  # relative path, same folder
    assert diffs == []
    assert extras_all_off(extras) == []


@needs_wp2
def test_plan_mirrors_wp2_runs(tmp_path, capsys):
    from robust3dgs.wp2 import plan

    plan.main(["--wp2-root", str(WP2), "--out", str(tmp_path), "--methods", "fixed,so3_time,exp_linear"])
    lines = [l for l in capsys.readouterr().out.splitlines() if l and not l.startswith("#")]
    # the hand-over folder has the clean references only: fixed + so3_time + exp_linear on fr1 and fr3 clean k0
    assert len(lines) == 6 and all("--skip-existing" in l and "robust3dgs.wp2.evaluate" in l for l in lines)
    plan.main(["--wp2-root", str(WP2), "--out", str(tmp_path), "--methods", "exp_linear", "--kinds", "pose_trans"])
    assert [l for l in capsys.readouterr().out.splitlines() if l and not l.startswith("#")] == []


def test_evaluate_refuses_test_split(tmp_path):
    from robust3dgs.wp2 import evaluate

    with pytest.raises(SystemExit, match="sealed"):
        evaluate.main(["--wp2-root", str(tmp_path), "--run-dir", str(tmp_path), "--split", "test"])


def test_make_slim(tmp_path):
    import torch

    from robust3dgs.wp2.train import checkpoints, make_slim

    d = tmp_path / "ns" / "r" / "robust-splatfacto" / "run" / "nerfstudio_models"
    d.mkdir(parents=True)
    for step in (999, 1999):
        torch.save({"step": step, "pipeline": {"_model.gauss_params.means": torch.zeros(5, 3)}, "optimizers": {"x": 1}},
                   d / ("step-%09d.ckpt" % step))
    assert [c.name for c in checkpoints(tmp_path, "r")] == ["step-000000999.ckpt", "step-000001999.ckpt"]
    with pytest.raises(RuntimeError, match="!= 2999"):
        make_slim(tmp_path, "r", 2999, keep_full=True)
    rec = make_slim(tmp_path, "r", 1999, keep_full=False)
    slim = torch.load(tmp_path / "slim.ckpt", weights_only=False)
    assert sorted(slim) == ["pipeline", "step"] and rec["n_gaussians"] == 5 and checkpoints(tmp_path, "r") == []
