"""Runner logic, exercised with the GPU-free dummy adapter."""
import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from conftest import fake_dataset_cfg, make_fake_tum
from robust3dgs.runner import results as results_mod
from robust3dgs.runner.__main__ import main, run_matrix
from robust3dgs.runner.execute import wrap_command
from robust3dgs.runner.spec import expand, load_matrix


def write_matrix(root: Path, methods, **over) -> Path:
    make_fake_tum(root / "raw" / "fake") if not (root / "raw" / "fake").exists() else None
    (root / "ds.yaml").write_text(yaml.safe_dump(fake_dataset_cfg(root)))
    from conftest import ROOT

    matrix = {"name": "t", "results_dir": "res", "datasets": ["ds.yaml"], "methods": methods, "seeds": [0],
              "train": {"max_iterations": 5}, "eval": {"lpips": False},
              "degradation_config": str(ROOT / "configs" / "degradations.yaml")}
    matrix.update(over)
    p = root / "matrix.yaml"
    p.write_text(yaml.safe_dump(matrix))
    return p


def test_expand_product_and_ids(tmp_path):
    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}, {"name": "b", "adapter": "dummy", "flags": {"noise": 1.0}}],
                     seeds=[0, 1], degradations=[{"name": "clean", "ops": []}, {"name": "j1", "ops": [{"type": "pose_jitter", "severity": 1}]}])
    specs = expand(load_matrix(p), tmp_path)
    assert len(specs) == 8
    assert len({s["run_id"] for s in specs}) == 8 and len({s["hash"] for s in specs}) == 8
    assert specs[0]["run_id"] == "fake-tum__clean__d0__a__s0"  # "_" in names becomes "-" so "__" stays a clean separator


def test_expand_groups_and_duplicates(tmp_path):
    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}],
                     groups=[{"methods": [{"name": "b", "adapter": "dummy"}], "seeds": [3]}])
    specs = expand(load_matrix(p), tmp_path)
    assert [(s["method"]["name"], s["seed"]) for s in specs] == [("a", 0), ("b", 3)]
    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}, {"name": "a", "adapter": "dummy"}])
    with pytest.raises(ValueError, match="duplicate"):
        expand(load_matrix(p), tmp_path)


def test_hash_changes_with_flags_only(tmp_path):
    a = expand(load_matrix(write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}])), tmp_path)[0]
    b = expand(load_matrix(write_matrix(tmp_path, [{"name": "a", "adapter": "dummy", "flags": {"noise": 9.0}}])), tmp_path)[0]
    c = expand(load_matrix(write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}], name="other")), tmp_path)[0]
    assert a["hash"] != b["hash"] and a["hash"] == c["hash"]


def test_run_skip_and_table(tmp_path):
    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}, {"name": "b", "adapter": "dummy", "flags": {"noise": 20.0}}])
    logs = []
    states = run_matrix(p, tmp_path, log=logs.append)
    assert [s["status"] for s in states] == ["done", "done"]
    df = pd.read_csv(tmp_path / "res" / "results.csv")
    assert len(df) == 2 and set(df["status"]) == {"done"}
    by = df.set_index("method")
    assert by.loc["a", "psnr"] > by.loc["b", "psnr"] > 15  # more noise -> lower PSNR
    assert by.loc["a", "depth_l1"] == pytest.approx(0.01, abs=1e-3)
    assert by.loc["a", "num_gaussians"] == 1234 and by.loc["a", "train_time_s"] >= 0
    run_dir = Path(by.loc["a", "run_dir"])
    mtime = (run_dir / "metrics.json").stat().st_mtime
    logs.clear()
    run_matrix(p, tmp_path, log=logs.append)
    assert sum("finished, skipping" in l for l in logs) == 2
    assert (run_dir / "metrics.json").stat().st_mtime == mtime


def test_failure_is_recorded_and_resumed_from_failed_stage(tmp_path):
    p = write_matrix(tmp_path, [{"name": "ok", "adapter": "dummy"},
                                {"name": "bad", "adapter": "dummy", "flags": {"fail_stage": "export"}}])
    states = run_matrix(p, tmp_path, log=lambda *_: None)
    assert [s["status"] for s in states] == ["done", "failed"]  # the failure did not stop the matrix
    bad = states[1]
    assert bad["failed_stage"] == "export" and bad["stages"]["train"]["status"] == "done"
    assert "failing in export" in bad["error_log_tail"]
    df = pd.read_csv(tmp_path / "res" / "results.csv").set_index("method")
    assert df.loc["bad", "status"] == "failed" and df.loc["bad", "failed_stage"] == "export"
    # --no-retry-failed leaves it alone
    logs = []
    run_matrix(p, tmp_path, retry_failed=False, log=logs.append)
    assert any("not retrying" in l for l in logs)
    # simulate a fix that keeps the spec identical: remove the failure trigger from the stored state only
    run_dir = tmp_path / "res" / "runs" / bad["spec"]["run_id"]
    marker = run_dir / "train" / "model.json"
    before = marker.stat().st_mtime
    main_states = run_matrix(p, tmp_path, log=lambda *_: None)
    assert main_states[1]["status"] == "failed"          # still failing ...
    assert marker.stat().st_mtime == before               # ... but training was not repeated


def test_changed_spec_restarts_run(tmp_path):
    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}])
    s1 = run_matrix(p, tmp_path, log=lambda *_: None)[0]
    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy", "flags": {"noise": 30.0}}])
    logs = []
    s2 = run_matrix(p, tmp_path, log=logs.append)[0]
    assert s1["spec_hash"] != s2["spec_hash"] and any("restarting" in l for l in logs)
    assert len(pd.read_csv(tmp_path / "res" / "results.csv")) == 1


def test_refined_poses_are_scored(tmp_path):
    p = write_matrix(tmp_path, [{"name": "r", "adapter": "dummy", "flags": {"refine_poses": True}}])
    run_matrix(p, tmp_path, log=lambda *_: None)
    row = pd.read_csv(tmp_path / "res" / "results.csv").iloc[0]
    assert bool(row["poses_refined"]) and 0.01 < row["pose_ate_cm"] < 1.0 and row["init_pose_ate_cm"] < 1e-6


def test_unknown_adapter_and_flag_fail_cleanly(tmp_path):
    p = write_matrix(tmp_path, [{"name": "x", "adapter": "nope"}, {"name": "y", "adapter": "dummy", "flags": {"wrong": 1}}])
    states = run_matrix(p, tmp_path, log=lambda *_: None)
    assert [s["status"] for s in states] == ["failed", "failed"]
    assert "unknown adapter" in states[0]["error"] and "unknown flags" in states[1]["error"]


def test_cli_list_collect_dry_run(tmp_path, capsys):
    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}])
    assert main(["run", str(p), "--root", str(tmp_path), "--dry-run"]) == 0
    assert not (tmp_path / "res" / "runs").exists()
    assert main(["run", str(p), "--root", str(tmp_path)]) == 0
    assert main(["list", str(p), "--root", str(tmp_path)]) == 0
    assert "done" in capsys.readouterr().out
    (tmp_path / "res" / "results.csv").unlink()
    assert main(["collect", str(tmp_path / "res")]) == 0
    assert len(pd.read_csv(tmp_path / "res" / "results.csv")) == 1
    assert main(["adapters"]) == 0


def test_wrap_command_uses_conda_run_for_other_envs(monkeypatch):
    import sys

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "r3dgs")
    assert wrap_command(["python", "-m", "x"], "r3dgs")[0] == sys.executable
    assert wrap_command(["python", "-m", "x"], None)[0] == sys.executable
    other = wrap_command(["python", "-m", "x"], "some_other_env")
    assert other[1:5] == ["run", "-n", "some_other_env", "--no-capture-output"] and other[5] == "python"


def test_results_row_without_metrics(tmp_path):
    assert results_mod.run_row(tmp_path) is None
    assert len(results_mod.collect(tmp_path)) == 0


def test_degraded_run_through_runner(tmp_path):
    degr = [{"name": "clean", "ops": []},
            {"name": "jit3_exp2", "ops": [{"type": "pose_jitter", "severity": 3}, {"type": "exposure", "severity": 2}]}]
    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}], degradations=degr, data_seeds=[0, 1])
    specs = expand(load_matrix(p), tmp_path)
    jit = [s for s in specs if s["degradation"]["name"] == "jit3_exp2"]
    # severities are resolved into real parameters inside the spec (and therefore the hash)
    assert jit[0]["degradation"]["ops"][1]["params"]["trans_sigma_cm"] == 2.0
    states = run_matrix(p, tmp_path, log=lambda *_: None)
    assert all(s["status"] == "done" for s in states) and len(states) == 4
    df = pd.read_csv(tmp_path / "res" / "results.csv")
    clean = df[df.degradation == "clean"]
    noisy = df[df.degradation == "jit3_exp2"]
    assert (clean.init_pose_ate_cm < 1e-6).all() and (noisy.init_pose_ate_cm > 1.0).all()
    assert noisy.init_pose_ate_cm.nunique() == 2           # different data seeds -> different perturbations
    dirs = {json.loads((Path(r) / "run.json").read_text())["data_dir"] for r in noisy.run_dir}
    assert len(dirs) == 2 and all((Path(d) / "manifest.json").exists() for d in dirs)
    # the dummy method copies clean test images: test data was not degraded
    assert (noisy.psnr > 30).all()


def test_variants_cross_methods_and_respect_adapter_filter(tmp_path):
    methods = [{"name": "ours", "adapter": "robust_splatfacto", "flags": {"pose_opt": "SO3xR3"}}, {"name": "ext", "adapter": "dummy"}]
    variants = [{"name": "rgb"}, {"name": "depth", "flags": {"depth_init": True, "depth_loss": 0.2}, "adapters": ["robust_splatfacto"]}]
    specs = expand(load_matrix(write_matrix(tmp_path, methods, variants=variants)), tmp_path)
    by = {s["method"]["name"]: s["method"]["flags"] for s in specs}
    assert set(by) == {"ours@rgb", "ours@depth", "ext@rgb"}
    assert by["ours@depth"] == {"pose_opt": "SO3xR3", "depth_init": True, "depth_loss": 0.2} and by["ours@rgb"] == {"pose_opt": "SO3xR3"}
    only_depth = [{"name": "depth", "flags": {"depth_init": True}, "adapters": ["robust_splatfacto"]}]
    specs = expand(load_matrix(write_matrix(tmp_path, methods, variants=only_depth)), tmp_path)
    assert {s["method"]["name"] for s in specs} == {"ours@depth", "ext"}   # a method no variant applies to is kept as is
    with pytest.raises(ValueError, match="unknown keys"):
        expand(load_matrix(write_matrix(tmp_path, methods, variants=[{"name": "x", "flag": {}}])), tmp_path)


def test_smoke_mode_and_validate(tmp_path):
    from robust3dgs.runner.__main__ import load, validate

    p = write_matrix(tmp_path, [{"name": "a", "adapter": "dummy"}], groups=[{"methods": [{"name": "b", "adapter": "dummy"}], "train": {"max_iterations": 9000}}])
    m = load(p, smoke=50, smoke_dataset="ds.yaml")
    assert m["results_dir"] == "res_smoke"
    specs = expand(m, tmp_path)
    assert [s["train"]["max_iterations"] for s in specs] == [50, 50]
    summary = validate(m, tmp_path)
    assert summary["runs"] == 2 and summary["per_adapter"] == {"dummy": 2} and summary["environments"] == {}
    bad = write_matrix(tmp_path, [{"name": "a", "adapter": "robust_splatfacto", "flags": {"pose_prior": 1.0}}])
    with pytest.raises(ValueError, match="need pose_opt"):
        validate(load(bad), tmp_path)
