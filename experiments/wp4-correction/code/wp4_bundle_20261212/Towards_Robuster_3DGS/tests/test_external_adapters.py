"""External-method adapters: command construction (fast) and one short run each (GPU)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from conftest import ROOT, requires_gpu_data
from robust3dgs.adapters.base import RunContext, available_adapters, get_adapter
from robust3dgs.runner.execute import child_environment, conda_env_exists

EXTERNAL = {"splatfacto_w": ("r3dgs-sfw", "splatfacto-w-light"), "dn_splatter": ("r3dgs-dn", "dn-splatter"),
            "bad_gaussians": ("r3dgs-bad", "bad-gaussians")}


def ctx(flags=None):
    return RunContext(run_dir=Path("/r"), data_dir=Path("/d"), gt_dir=Path("/g"), flags=flags or {}, seed=1,
                      train={"max_iterations": 50}, eval={"alignment": "se3"}, dataset={"depth_scale": 5000.0})


def value(cmd, key):
    return cmd[cmd.index(key) + 1]


def test_all_adapters_registered():
    assert set(available_adapters()) == {"dummy", "splatfacto", "robust_splatfacto", *EXTERNAL}


@pytest.mark.parametrize("name", EXTERNAL)
def test_external_adapter_contract(name):
    ad = get_adapter(name)
    env, method = EXTERNAL[name]
    assert ad.env == env and "setup_external.sh" in ad.setup_hint
    train = ad.train_commands(ctx())
    assert len(train) == 1 and train[0][:3] == ["python", "-m", "robust3dgs.adapters.ns_train"]
    assert method in train[0] and value(train[0], "--data") == "/d" and value(train[0], "--max-num-iterations") == "50"
    # poses must reach every method untouched (metric scene)
    for k, v in (("--orientation-method", "none"), ("--center-method", "none"), ("--auto-scale-poses", "False")):
        assert value(train[0], k) == v
    export = ad.export_commands(ctx())[0]
    assert export[:3] == ["python", "-m", "robust3dgs.adapters.ns_export"] and value(export, "--alignment") == "se3"
    assert value(export, "--gt-data") == "/g" and value(export, "--out") == "/r"
    with pytest.raises(ValueError, match="unknown flags"):
        ad.train_commands(ctx({"nonsense": 1}))


def test_dn_splatter_flags():
    cmd = get_adapter("dn_splatter").train_commands(ctx({"depth_loss": 0.5, "normal_loss": False, "pose_opt": "SO3xR3", "pose_lr": 0.001}))[0]
    m = "--pipeline.model."
    assert value(cmd, m + "use-depth-loss") == "True" and value(cmd, m + "depth-lambda") == "0.5"
    assert value(cmd, m + "use-normal-loss") == "False" and value(cmd, m + "normal-supervision") == "depth"
    assert value(cmd, m + "camera-optimizer.mode") == "SO3xR3" and value(cmd, "--optimizers.camera-opt.optimizer.lr") == "0.001"
    tail = cmd[cmd.index("normal-nerfstudio"):]
    assert value(tail, "--load-normals") == "False" and value(tail, "--load-depths") == "True"
    assert value(tail, "--depth-unit-scale-factor") == repr(1 / 5000.0)
    off = get_adapter("dn_splatter").train_commands(ctx({"depth_loss": 0}))[0]
    assert value(off, m + "use-depth-loss") == "False"


def test_bad_gaussians_flags():
    ad = get_adapter("bad_gaussians")
    cmd = ad.train_commands(ctx({"trajectory": "cubic", "num_virtual_views": 5, "pose_lr": 0.002}))[0]
    assert value(cmd, "--pipeline.model.camera-optimizer.mode") == "cubic"
    assert value(cmd, "--pipeline.model.camera-optimizer.num-virtual-views") == "5"
    assert value(cmd, "--optimizers.camera-opt.optimizer.lr") == "0.002" and "nerfstudio-data" in cmd
    with pytest.raises(ValueError, match="trajectory"):
        ad.train_commands(ctx({"trajectory": "zigzag"}))


def test_bad_gaussians_exposure_variant():
    ad = get_adapter("bad_gaussians")
    assert ad.environment(ctx()) == {}
    c = ctx({"exposure": "scalar", "exposure_reg": 1.0})
    cmd = ad.train_commands(c)[0]
    assert "bad-gaussians-exposure" in cmd and value(cmd, "--pipeline.model.exposure-reg-weight") == "1.0"
    env = ad.environment(c)
    assert env["NERFSTUDIO_METHOD_CONFIGS"] == "bad-gaussians-exposure=robust3dgs.adapters.bad_exposure:bad_gaussians_exposure"
    for flags, msg in (({"exposure": "affine"}, "none or scalar"), ({"exposure_reg": 1.0}, "needs exposure")):
        with pytest.raises(ValueError, match=msg):
            ad.train_commands(ctx(flags))


def test_adapter_environment_reaches_the_commands(tmp_path):
    from robust3dgs.runner.execute import _run_commands

    _run_commands([["python", "-c", "import os; print('VALUE=' + os.environ['R3DGS_TEST_VAR'])"]], None, tmp_path / "log", tmp_path, 60,
                  {"R3DGS_TEST_VAR": "hello"})
    assert "VALUE=hello" in (tmp_path / "log").read_text()


def test_splatfacto_w_flags():
    cmd = get_adapter("splatfacto_w").train_commands(ctx({"pose_opt": False}))[0]
    assert value(cmd, "--pipeline.model.camera-optimizer.mode") == "off"


def test_child_environment_exposes_package():
    env = child_environment()
    first = env["PYTHONPATH"].split(":")[0]
    assert (Path(first) / "robust3dgs" / "adapters" / "ns_export.py").exists()


def test_missing_environment_is_reported_not_crashed(tmp_path, monkeypatch):
    from robust3dgs.adapters import base
    from robust3dgs.runner.__main__ import run_matrix

    class Ghost(base.MethodAdapter):
        name, env, setup_hint = "ghost", "env-that-does-not-exist", "envs/setup_external.sh ghost"

        def train_commands(self, c):
            return [["python", "-c", "pass"]]

        export_commands = train_commands

    monkeypatch.setitem(base._REGISTRY, "ghost", Ghost)
    from conftest import fake_dataset_cfg, make_fake_tum

    make_fake_tum(tmp_path / "raw" / "fake")
    (tmp_path / "ds.yaml").write_text(yaml.safe_dump(fake_dataset_cfg(tmp_path)))
    (tmp_path / "m.yaml").write_text(yaml.safe_dump({"name": "g", "results_dir": "res", "datasets": ["ds.yaml"],
                                                     "methods": [{"name": "ghost", "adapter": "ghost"}]}))
    state = run_matrix(tmp_path / "m.yaml", tmp_path, log=lambda *_: None)[0]
    assert state["status"] == "failed" and "does not exist" in state["error"] and "setup_external.sh" in state["error"]


# ------------------------------------------------------------------ GPU runs
@pytest.mark.gpu
@requires_gpu_data
@pytest.mark.parametrize("name", EXTERNAL)
def test_external_method_end_to_end(name, tmp_path):
    from robust3dgs.runner.__main__ import run_matrix

    if not conda_env_exists(EXTERNAL[name][0]):
        pytest.skip(f"environment {EXTERNAL[name][0]} not set up (envs/setup_external.sh {name})")
    blocked = (ROOT / "BLOCKED.md").read_text()
    if f"adapter `{name}`: BLOCKED" in blocked:
        pytest.skip(f"{name} is recorded as blocked in BLOCKED.md")
    matrix = {"name": "ext", "results_dir": str(tmp_path / "res"), "datasets": ["configs/datasets/tum_fr3_office_tiny.yaml"],
              "methods": [{"name": name, "adapter": name}], "seeds": [0], "train": {"max_iterations": 300}}
    (tmp_path / "m.yaml").write_text(yaml.safe_dump(matrix))
    state = run_matrix(tmp_path / "m.yaml", ROOT, log=print)[0]
    assert state["status"] == "done", f"{state.get('error')}\n{state.get('error_log_tail')}"
    r = pd.read_csv(tmp_path / "res" / "results.csv").iloc[0]
    assert r["num_test_images"] == 3 and 8 < r["psnr"] < 40 and np.isfinite(r["depth_l1"]) and r["num_gaussians"] > 0
    assert r["train_time_s"] > 0 and r["peak_gpu_mem_mb"] > 0
    if name == "bad_gaussians":
        assert r["poses_refined"] and r["test_poses_aligned"]


@pytest.mark.gpu
@requires_gpu_data
def test_bad_gaussians_with_exposure_term(tmp_path):
    """Stage 2 alternative: BAD-Gaussians plus our per-image gain, on blurred frames with exposure changes."""
    import json

    from robust3dgs.runner.__main__ import run_matrix

    if not conda_env_exists("r3dgs-bad"):
        pytest.skip("environment r3dgs-bad not set up (envs/setup_external.sh bad_gaussians)")
    matrix = {"name": "badexp", "results_dir": str(tmp_path / "res"), "datasets": ["configs/datasets/tum_fr3_office_tiny.yaml"],
              "degradations": [{"name": "blur+exp", "ops": [{"type": "motion_blur", "severity": 2}, {"type": "exposure", "severity": 3}]}],
              "methods": [{"name": "bad+exp", "adapter": "bad_gaussians", "flags": {"exposure": "scalar", "exposure_reg": 1.0}}],
              "seeds": [0], "train": {"max_iterations": 300}}
    (tmp_path / "m.yaml").write_text(yaml.safe_dump(matrix))
    state = run_matrix(tmp_path / "m.yaml", ROOT, log=print)[0]
    assert state["status"] == "done", f"{state.get('error')}\n{state.get('error_log_tail')}"
    r = pd.read_csv(tmp_path / "res" / "results.csv").iloc[0]
    assert r["switch_method"] == "bad-gaussians-exposure" and r["poses_refined"]
    gains = json.loads((Path(r["run_dir"]) / "method_state.json").read_text())["exposure_log_gain"]
    manifest = json.loads((Path(state["data_dir"]) / "manifest.json").read_text())
    ev = {f["stem"]: f["exposure"]["ev"] for f in manifest["frames"] if f["split"] == "train"}
    assert np.corrcoef([ev[s] for s in gains], [gains[s][0] for s in gains])[0, 1] > 0.8
