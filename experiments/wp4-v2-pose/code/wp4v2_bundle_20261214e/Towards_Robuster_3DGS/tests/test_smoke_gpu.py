"""End-to-end smoke tests on the real tiny TUM subset.  A few hundred iterations each."""
from pathlib import Path

import pandas as pd
import pytest
import yaml

from conftest import ROOT, requires_gpu_data
from robust3dgs.runner.__main__ import run_matrix

pytestmark = [pytest.mark.gpu, requires_gpu_data]
DATASET = "configs/datasets/tum_fr3_office_tiny.yaml"


def run(tmp_path: Path, methods, degradations=None, iters=300, **over) -> pd.DataFrame:
    matrix = {"name": "smoke", "results_dir": str(tmp_path / "res"), "datasets": [DATASET], "methods": methods,
              "degradations": degradations or [{"name": "clean", "ops": []}], "seeds": [0],
              "train": {"max_iterations": iters}, "eval": {"alignment": "sim3"}}
    matrix.update(over)
    tmp_path.mkdir(parents=True, exist_ok=True)
    p = tmp_path / "matrix.yaml"
    p.write_text(yaml.safe_dump(matrix))
    states = run_matrix(p, ROOT, log=print)
    for s in states:
        assert s["status"] == "done", f"{s['spec']['run_id']}: {s.get('error')}\n{s.get('error_log_tail')}"
    return pd.read_csv(tmp_path / "res" / "results.csv").set_index("method")


def test_baseline_splatfacto_end_to_end(tmp_path):
    df = run(tmp_path, [{"name": "baseline", "adapter": "splatfacto"}])
    r = df.loc["baseline"]
    # the uncorrected baseline really has both built-in corrections off
    assert r["switch_camera_optimizer_mode"] == "off" and not r["switch_use_bilateral_grid"]
    assert not r["poses_refined"] and not r["test_poses_aligned"]
    assert r["num_test_images"] == 3 and 10 < r["psnr"] < 40 and 0 < r["ssim"] <= 1 and 0 <= r["lpips"] < 1.5
    assert r["depth_l1"] > 0 and r["depth_rmse"] >= r["depth_l1"]
    assert r["pose_ate_cm"] < 1e-3 and r["num_gaussians"] > 0
    assert r["train_time_s"] > 0 and r["peak_gpu_mem_mb"] > 0 and r["peak_gpu_mem_source"] == "torch"


def test_baseline_on_degraded_data(tmp_path):
    """All three disturbances combined, uncorrected baseline: must run and show the injected pose error."""
    degr = [{"name": "all3", "ops": [{"type": "pose_jitter", "severity": 3}, {"type": "exposure", "severity": 2},
                                    {"type": "motion_blur", "severity": 2}]}]
    df = run(tmp_path, [{"name": "baseline", "adapter": "splatfacto"}], degradations=degr, iters=200)
    r = df.loc["baseline"]
    assert r["degradation"] == "all3" and 2.0 < r["init_pose_ate_cm"] < 6.0
    assert r["pose_ate_cm"] == pytest.approx(r["init_pose_ate_cm"], rel=1e-3)  # nothing corrected the poses
    assert not r["poses_refined"] and r["psnr"] > 8


# ---------------------------------------------------------------------------
# Custom method: the example matrix configs/matrices/smoke_switches.yaml is run
# once (16 short runs) and each switch is then checked in its own test.
# ---------------------------------------------------------------------------
import json  # noqa: E402

import numpy as np  # noqa: E402


@pytest.fixture(scope="module")
def switches(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("switches")
    matrix = yaml.safe_load((ROOT / "configs/matrices/smoke_switches.yaml").read_text())
    matrix["results_dir"] = str(tmp / "res")
    p = tmp / "matrix.yaml"
    p.write_text(yaml.safe_dump(matrix))
    states = run_matrix(p, ROOT, log=print)
    failed = [f"{s['spec']['run_id']}: {s.get('error')}\n{s.get('error_log_tail')}" for s in states if s["status"] != "done"]
    assert not failed, "\n".join(failed)
    df = pd.read_csv(tmp / "res" / "results.csv")
    return df.set_index(["degradation", "method"])


def state_of(row) -> dict:
    return json.loads((Path(row["run_dir"]) / "method_state.json").read_text())


def manifest_of(row) -> dict:
    data_dir = json.loads((Path(row["run_dir"]) / "run.json").read_text())["data_dir"]
    return json.loads((Path(data_dir) / "manifest.json").read_text())


def test_all_switches_off_equals_stock_splatfacto(switches):
    stock, off = switches.loc[("clean", "stock")], switches.loc[("clean", "all_off")]
    assert off["switch_method"] == "robust-splatfacto" and stock["switch_method"] == "splatfacto"
    assert off["switch_camera_optimizer_mode"] == "off" and not off["switch_use_bilateral_grid"]
    assert off["switch_exposure"] == "none" and not off["switch_pose_precond"] and not off["switch_depth_init"]
    assert off["switch_depth_loss_weight"] == 0 and off["switch_blur_weight"] == 0 and off["switch_pose_prior_weight"] == 0
    assert abs(off["psnr"] - stock["psnr"]) < 0.3 and abs(off["depth_l1"] - stock["depth_l1"]) < 0.05
    assert off["num_gaussians"] == stock["num_gaussians"]


def test_switch_pose_opt(switches):
    off, on = switches.loc[("jitter_s3", "all_off")], switches.loc[("jitter_s3", "pose_opt")]
    assert not off["poses_refined"] and not off["test_poses_aligned"]
    assert on["switch_camera_optimizer_mode"] == "SO3xR3" and on["poses_refined"] and on["test_poses_aligned"]
    assert on["init_pose_ate_cm"] == pytest.approx(off["init_pose_ate_cm"]) and on["init_pose_ate_cm"] > 2
    assert abs(on["pose_ate_cm"] - on["init_pose_ate_cm"]) > 0.05          # the poses really moved
    delta = np.array(list(state_of(on)["pose_delta"].values()))
    assert delta.shape == (21, 6) and np.abs(delta).max() > 1e-3
    assert 0.5 < on["pose_align_scale"] < 2.0 and np.isfinite(on["psnr"])
    # with a sensible initialisation the optimiser removes part of the injected error
    good = switches.loc[("jitter_s3", "pose_opt+depth_init")]
    assert good["pose_ate_cm"] < 0.9 * good["init_pose_ate_cm"] and good["pose_rot_deg"] < 0.8 * good["init_pose_rot_deg"]
    assert good["psnr"] > off["psnr"] + 1.5


def test_switch_exposure_scalar(switches):
    row = switches.loc[("exposure_s3", "exp_scalar")]
    assert row["switch_exposure"] == "scalar" and not row["switch_use_bilateral_grid"]
    true = {f["stem"]: f["exposure"]["ev"] * np.log(2) for f in manifest_of(row)["frames"] if f["split"] == "train"}
    learned = {k: v[0] for k, v in state_of(row)["exposure_log_gain"].items()}
    a, b = np.array([true[s] for s in learned]), np.array([learned[s] for s in learned])
    assert np.corrcoef(a, b)[0, 1] > 0.85      # the learned gains follow the injected exposure changes
    assert np.polyfit(a, b, 1)[0] > 0.1        # and move in the right direction
    assert row["cc_psnr"] >= row["psnr"]


def test_switch_depth_loss(switches):
    off, on = switches.loc[("clean", "all_off")], switches.loc[("clean", "depth_loss")]
    assert on["switch_depth_loss_weight"] == 0.2 and on["switch_load_depth"] and not off["switch_load_depth"]
    assert on["depth_l1"] < 0.6 * off["depth_l1"] and on["depth_rmse"] < off["depth_rmse"]


def test_switch_blur_weight(switches):
    off, on = switches.loc[("blur_s3_half", "all_off")], switches.loc[("blur_s3_half", "blur_weight")]
    assert on["switch_blur_weight"] == 0.8 and on["switch_sharpness"] and not off["switch_sharpness"]
    log = (Path(on["run_dir"]) / "train.log").read_text()
    assert "sharpness: relative score" in log
    assert abs(on["psnr"] - off["psnr"]) < 3.0   # weights average to one: no collapse of the loss


def test_switch_pose_precond(switches):
    row = switches.loc[("jitter_s3", "pose_opt+precond")]
    assert row["switch_pose_precond"] and row["poses_refined"] and row["test_poses_aligned"]
    st = state_of(row)
    assert st["precond_ready_frames"] == 21 and all(0.05 < d < 50 for d in st["precond_inv_diag_mean"])
    assert np.abs(np.array(list(st["pose_delta"].values()))).max() > 1e-3 and np.isfinite(row["pose_ate_cm"])


def test_switch_pose_prior(switches):
    free, tied = switches.loc[("jitter_s3", "pose_opt")], switches.loc[("jitter_s3", "pose_opt+prior")]
    assert tied["switch_pose_prior_weight"] == 1.0 and tied["poses_refined"]
    norm = lambda r: np.linalg.norm(np.array(list(state_of(r)["pose_delta"].values()))[:, :3], axis=1).mean()  # noqa: E731
    assert norm(tied) < 0.5 * norm(free)        # the prior keeps poses near their initial values
    assert abs(tied["pose_ate_cm"] - tied["init_pose_ate_cm"]) < abs(free["pose_ate_cm"] - free["init_pose_ate_cm"])


def test_switch_exposure_affine_bilateral_grid_and_reg(switches):
    affine = switches.loc[("exposure_s3", "exp_affine")]
    st = state_of(affine)
    assert affine["switch_exposure"] == "affine" and len(next(iter(st["exposure_log_gain"].values()))) == 3 and "exposure_offset" in st
    true = {f["stem"]: f["exposure"]["ev"] for f in manifest_of(affine)["frames"] if f["split"] == "train"}
    a = np.array([true[s] for s in st["exposure_log_gain"]])
    b = np.array([np.mean(v) for v in st["exposure_log_gain"].values()])
    assert np.corrcoef(a, b)[0, 1] > 0.85
    grid = switches.loc[("exposure_s3", "exp_bilagrid")]
    assert grid["switch_exposure"] == "bilateral_grid" and grid["switch_use_bilateral_grid"] and np.isfinite(grid["psnr"])
    reg = switches.loc[("exposure_s3", "exp_scalar+reg")]
    assert reg["switch_exposure_reg_weight"] == 1.0
    gains = np.array([v[0] for v in state_of(reg)["exposure_log_gain"].values()])
    assert abs(gains.mean()) < 0.05 and gains.std() > 0.05   # mean offset pinned, per-image differences still learned


def test_switch_depth_init(switches):
    off, on = switches.loc[("clean", "all_off")], switches.loc[("clean", "depth_init")]
    assert on["switch_depth_init"] and "depth_init:" in (Path(on["run_dir"]) / "train.log").read_text()
    assert on["num_gaussians"] > 1.5 * off["num_gaussians"]       # 100k seed points instead of 50k random ones
    assert on["psnr"] > off["psnr"] + 3 and on["depth_l1"] < 0.5 * off["depth_l1"]


def test_test_pose_alignment_is_needed_and_works(tmp_path):
    """All training poses share one rigid offset (30 cm, 10 degrees).  The scene is then built in a
    shifted frame: rendering the clean test poses directly must be poor, rendering them after
    alignment to the training frame must be as good as without the offset."""
    degr = [{"name": "offset", "ops": [{"type": "pose_offset", "trans_cm": 30.0, "rot_deg": 10.0}]}]
    method = [{"name": "depth_init", "adapter": "robust_splatfacto", "flags": {"depth_init": True}}]
    never = run(tmp_path / "never", method, degradations=degr, eval={"alignment": "se3", "align_test_poses": "never"}).loc["depth_init"]
    always = run(tmp_path / "always", method, degradations=degr, eval={"alignment": "se3", "align_test_poses": "always"}).loc["depth_init"]
    clean = run(tmp_path / "clean", method).loc["depth_init"]
    assert not never["test_poses_aligned"] and always["test_poses_aligned"]
    assert always["init_pose_raw_trans_cm"] > 5 and always["init_pose_ate_cm"] < 1e-3     # a pure frame change
    assert always["psnr"] > never["psnr"] + 3 and always["depth_l1"] < never["depth_l1"]
    assert abs(always["psnr"] - clean["psnr"]) < 1.0 and abs(always["depth_l1"] - clean["depth_l1"]) < 0.05
