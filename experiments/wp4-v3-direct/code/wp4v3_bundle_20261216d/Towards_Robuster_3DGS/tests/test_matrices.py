"""Every matrix shipped in configs/matrices must expand and build valid commands."""
from pathlib import Path

import pytest

from conftest import ROOT
from robust3dgs.runner.__main__ import load, validate
from robust3dgs.runner.spec import expand

MATRICES = sorted((ROOT / "configs" / "matrices").glob("*.yaml"))


def test_expected_matrices_exist():
    names = {p.stem for p in MATRICES}
    assert {"stage0_builtin", "stage1_single", "stage2_joint", "smoke_baseline", "smoke_degradations", "smoke_switches", "smoke_external"} <= names


@pytest.mark.parametrize("path", MATRICES, ids=lambda p: p.stem)
def test_matrix_is_valid(path):
    summary = validate(load(path), ROOT)
    assert summary["runs"] > 0
    smoke = validate(load(path, smoke=50), ROOT)
    assert smoke["runs"] == summary["runs"]


def specs_of(name):
    return expand(load(ROOT / "configs" / "matrices" / f"{name}.yaml"), ROOT)


def test_stage0_covers_builtin_options_alone_and_together():
    specs = specs_of("stage0_builtin")
    assert {s["method"]["adapter"] for s in specs} == {"splatfacto"}
    flags = {s["method"]["name"]: s["method"]["flags"] for s in specs}
    assert flags["baseline"] == {} and flags["pose_opt"] == {"pose_opt": "SO3xR3"} and flags["bilagrid"] == {"bilateral_grid": True}
    assert flags["pose_opt+bilagrid"] == {"pose_opt": "SO3xR3", "bilateral_grid": True}
    degr = {s["degradation"]["name"] for s in specs}
    assert "clean" in degr and all(f"{t}_s{k}" in degr for t in ("jitter", "drift", "exposure", "blur") for k in (1, 2, 3, 4))


def test_stage1_single_disturbances_with_and_without_depth():
    specs = specs_of("stage1_single")
    for s in specs:  # one disturbance type at a time
        assert len(s["degradation"]["ops"]) <= 1
    ours = [s for s in specs if s["method"]["adapter"] == "robust_splatfacto"]
    names = {s["method"]["name"] for s in ours}
    assert all(n.endswith("@rgb") or n.endswith("@depth") for n in names)
    for s in ours:
        has_depth = bool(s["method"]["flags"].get("depth_init")) and s["method"]["flags"].get("depth_loss", 0) > 0
        assert has_depth == s["method"]["name"].endswith("@depth")
    assert {s["method"]["adapter"] for s in specs} == {"robust_splatfacto", "dn_splatter", "splatfacto_w", "bad_gaussians"}
    # blur down-weighting is only tested where some frames are sharp
    for s in specs:
        if s["method"]["flags"].get("blur_weight", 0) > 0:
            assert s["degradation"]["ops"][0]["params"]["fraction"] < 1.0


def test_stage2_joint_disturbances_and_target_combination():
    specs = specs_of("stage2_joint")
    kinds = {tuple(sorted(o["type"] for o in s["degradation"]["ops"])) for s in specs}
    assert ("exposure", "pose_jitter") in kinds and ("motion_blur", "pose_jitter") in kinds and ("exposure", "motion_blur", "pose_jitter") in kinds
    assert all(len(s["degradation"]["ops"]) >= 2 for s in specs)
    target = [s for s in specs if s["method"]["name"].startswith("pose+exposure+blur@")]
    assert {s["method"]["name"].split("@")[1] for s in target} == {"rgb", "depth"}
    f = target[0]["method"]["flags"]
    assert f["pose_opt"] != "off" and f["exposure"] != "none" and f["blur_weight"] > 0
    assert any(s["method"]["adapter"] == "bad_gaussians" for s in specs)


def test_full_matrices_use_the_full_dataset_and_smoke_uses_the_tiny_one():
    for name in ("stage0_builtin", "stage1_single", "stage2_joint"):
        assert {s["dataset"] for s in specs_of(name)} == {"tum_fr3_office"}
        smoke = expand(load(ROOT / "configs" / "matrices" / f"{name}.yaml", smoke=200), ROOT)
        assert {s["dataset"] for s in smoke} == {"tum_fr3_office_tiny"} and {s["train"]["max_iterations"] for s in smoke} == {200}
