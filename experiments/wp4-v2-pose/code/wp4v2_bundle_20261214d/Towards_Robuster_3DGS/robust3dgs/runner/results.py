"""One row per run.  The table is rebuilt from the run directories, so it can
never drift from what is on disk."""
from __future__ import annotations

import json
from pathlib import Path

FIRST_COLUMNS = ["run_id", "status", "dataset", "degradation", "data_seed", "method", "adapter", "seed",
                 "psnr", "ssim", "lpips", "cc_psnr", "depth_l1", "depth_rmse", "pose_ate_cm", "pose_rot_deg",
                 "init_pose_ate_cm", "init_pose_rot_deg", "train_time_s", "peak_gpu_mem_mb", "num_gaussians"]


def run_row(run_dir: Path) -> dict | None:
    state_path = Path(run_dir) / "run.json"
    if not state_path.exists():
        return None
    state = json.loads(state_path.read_text())
    spec = state["spec"]
    stages = state.get("stages", {})
    row = {
        "run_id": spec["run_id"],
        "status": state.get("status", "unknown"),
        "matrix": spec["matrix"],
        "dataset": spec["dataset"],
        "degradation": spec["degradation"]["name"],
        "degradation_ops": json.dumps(spec["degradation"]["ops"], sort_keys=True),
        "data_seed": spec["data_seed"],
        "method": spec["method"]["name"],
        "adapter": spec["method"]["adapter"],
        "flags": json.dumps(spec["method"]["flags"], sort_keys=True),
        "seed": spec["seed"],
        "max_iterations": spec["train"].get("max_iterations"),
        "spec_hash": state.get("spec_hash"),
        "failed_stage": state.get("failed_stage"),
        "train_time_s": stages.get("train", {}).get("time_s"),
        "export_time_s": stages.get("export", {}).get("time_s"),
        "peak_gpu_mem_smi_mb": stages.get("train", {}).get("peak_gpu_mem_smi_mb"),
        "run_dir": str(run_dir),
    }
    cost_path = Path(run_dir) / "cost_inprocess.json"
    in_proc = json.loads(cost_path.read_text()).get("peak_gpu_mem_allocated_mb") if cost_path.exists() else None
    # Preferred: PyTorch's own peak allocation; fallback: nvidia-smi increase over the pre-run level.
    row["peak_gpu_mem_mb"] = in_proc if in_proc is not None else row["peak_gpu_mem_smi_mb"]
    row["peak_gpu_mem_source"] = "torch" if in_proc is not None else "nvidia-smi"
    metrics_path = Path(run_dir) / "metrics.json"
    if metrics_path.exists():
        row.update(json.loads(metrics_path.read_text()))
    return row


def collect(results_dir: Path) -> "pandas.DataFrame":
    import pandas as pd

    results_dir = Path(results_dir)
    rows = [r for d in sorted((results_dir / "runs").glob("*")) if (r := run_row(d))]
    df = pd.DataFrame(rows)
    if len(df):
        cols = [c for c in FIRST_COLUMNS if c in df.columns]
        df = df[cols + [c for c in df.columns if c not in cols]]
    results_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(results_dir / "results.csv", index=False)
    try:  # Parquet only if an engine happens to be installed
        df.to_parquet(results_dir / "results.parquet", index=False)
    except Exception:
        pass
    return df
