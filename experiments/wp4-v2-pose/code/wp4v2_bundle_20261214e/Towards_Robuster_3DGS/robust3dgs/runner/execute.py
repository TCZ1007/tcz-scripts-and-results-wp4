"""Runs one spec through its stages: data -> train -> export -> eval.

Each stage records its status in ``run.json``.  A finished stage is never
repeated, so an interrupted or failed run resumes at the first unfinished
stage.  If the spec of an existing run directory changed, it is started over.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from robust3dgs.adapters.base import RunContext, get_adapter

STAGES = ("train", "export", "eval")


# ------------------------------------------------------------ environments
def conda_exe() -> str | None:
    for cand in (os.environ.get("CONDA_EXE"), shutil.which("conda"), str(Path.home() / "miniforge3/bin/conda"),
                 str(Path.home() / "miniconda3/bin/conda")):
        if cand and Path(cand).exists():
            return cand
    return None


def conda_env_exists(env: str) -> bool:
    exe = conda_exe()
    if not exe:
        return False
    try:
        out = subprocess.run([exe, "env", "list", "--json"], capture_output=True, text=True, timeout=60).stdout
        return any(Path(p).name == env for p in json.loads(out).get("envs", []))
    except Exception:
        return False


def wrap_command(cmd: list[str], env: str | None) -> list[str]:
    """Make ``cmd`` run inside conda env ``env`` (None = this interpreter)."""
    cmd = list(cmd)
    in_env = env is None or os.environ.get("CONDA_DEFAULT_ENV") == env
    if in_env:
        if cmd[0] == "python":
            cmd[0] = sys.executable
        return cmd
    exe = conda_exe()
    if not exe:
        raise RuntimeError(f"conda not found, cannot run in environment {env!r}")
    return [exe, "run", "-n", env, "--no-capture-output"] + cmd


# ------------------------------------------------------------- GPU memory
class GpuMemoryPoller:
    """Samples total GPU memory in use via nvidia-smi (method independent).

    Reports the peak increase over the level before the stage started.  Other
    processes on the GPU add noise; PyTorch's in-process number is preferred
    when a method can provide it.
    """

    def __init__(self, interval: float = 1.0):
        self.interval = interval
        self.baseline = self._read()
        self.peak = self.baseline
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    @staticmethod
    def _read() -> float | None:
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=10).stdout
            return float(out.strip().splitlines()[0])
        except Exception:
            return None

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            v = self._read()
            if v is not None and (self.peak is None or v > self.peak):
                self.peak = v

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=5)

    @property
    def peak_increase_mb(self) -> float | None:
        if self.baseline is None or self.peak is None:
            return None
        return max(0.0, self.peak - self.baseline)


# ------------------------------------------------------------------ state
def load_state(run_dir: Path) -> dict | None:
    p = Path(run_dir) / "run.json"
    return json.loads(p.read_text()) if p.exists() else None


def save_state(run_dir: Path, state: dict) -> None:
    tmp = Path(run_dir) / "run.json.tmp"
    tmp.write_text(json.dumps(state, indent=1, default=str))
    tmp.replace(Path(run_dir) / "run.json")


def is_finished(run_dir: Path, spec: dict) -> bool:
    st = load_state(run_dir)
    return bool(st and st.get("spec_hash") == spec["hash"] and st.get("status") == "done"
                and (Path(run_dir) / "metrics.json").exists())


def child_environment() -> dict:
    """Environment for method commands: this package is put on PYTHONPATH.

    Method environments therefore do not need ``robust3dgs`` installed (installing
    it there would also register the ``robust-splatfacto`` plugin, which may not
    import under the older Nerfstudio an external method needs).
    """
    import robust3dgs

    pkg_root = str(Path(robust3dgs.__file__).resolve().parents[1])
    env = dict(os.environ)
    env["PYTHONPATH"] = pkg_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def _run_commands(cmds: list[list[str]], env: str | None, log_path: Path, cwd: Path, timeout: float | None,
                  extra_env: dict | None = None) -> None:
    child_env = {**child_environment(), **(extra_env or {})}
    with open(log_path, "a") as log:
        for cmd in cmds:
            full = wrap_command(cmd, env)
            log.write(f"\n$ {' '.join(full)}\n")
            log.flush()
            proc = subprocess.Popen(full, stdout=log, stderr=subprocess.STDOUT, cwd=str(cwd), env=child_env)
            try:
                code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise RuntimeError(f"timed out after {timeout} s: {' '.join(cmd[:4])} ...")
            except BaseException:
                proc.terminate()
                raise
            if code != 0:
                raise RuntimeError(f"exit code {code}: {' '.join(cmd[:4])} ... (see {log_path})")


def _tail(path: Path, n: int = 15) -> str:
    try:
        return "\n".join(Path(path).read_text(errors="replace").splitlines()[-n:])
    except Exception:
        return ""


def execute(spec: dict, results_dir: Path, root: Path = Path("."), force: bool = False, log=print) -> dict:
    """Run (or resume) one spec.  Returns the final state dict; never raises for method failures."""
    from robust3dgs.data import load_dataset_config, prepare
    from robust3dgs.degrade import build_degraded_dataset
    from robust3dgs.evaluate.evaluator import evaluate_run

    root = Path(root).resolve()
    run_dir = (Path(root) / results_dir / "runs" / spec["run_id"]).resolve()
    state = load_state(run_dir)
    if state and (force or state.get("spec_hash") != spec["hash"]):
        log(f"  spec changed or --force: restarting {spec['run_id']}")
        shutil.rmtree(run_dir)
        state = None
    run_dir.mkdir(parents=True, exist_ok=True)
    if state is None:
        state = {"spec": spec, "spec_hash": spec["hash"], "stages": {}, "status": "running"}
    state["status"] = "running"
    state.pop("failed_stage", None)
    state.pop("error", None)
    save_state(run_dir, state)

    stage = "data"
    try:
        ds_cfg = load_dataset_config(root / spec["dataset_config"])
        gt_dir = prepare(ds_cfg, root)
        data_dir = build_degraded_dataset(gt_dir, spec["degradation"], spec["data_seed"], root=root)
        state["data_dir"], state["gt_dir"] = str(data_dir), str(gt_dir)
        adapter = get_adapter(spec["method"]["adapter"])
        state["env"] = adapter.env
        if adapter.env and os.environ.get("CONDA_DEFAULT_ENV") != adapter.env and not conda_env_exists(adapter.env):
            raise RuntimeError(f"conda environment {adapter.env!r} for adapter {adapter.name!r} does not exist "
                               f"(create it with: {adapter.setup_hint})")
        ctx = RunContext(run_dir=run_dir, data_dir=Path(data_dir), gt_dir=Path(gt_dir), flags=spec["method"]["flags"],
                         seed=spec["seed"], train=spec["train"], eval=spec["eval"], dataset=ds_cfg)
        adapter.resolve_flags(ctx.flags)
        timeout = spec["train"].get("timeout_s")

        for stage in STAGES:
            if state["stages"].get(stage, {}).get("status") == "done":
                continue
            t0 = time.time()
            info = {"status": "running", "started": time.strftime("%Y-%m-%d %H:%M:%S")}
            state["stages"][stage] = info
            save_state(run_dir, state)
            if stage == "train":
                if ctx.work_dir.exists():  # leftovers of an interrupted training
                    shutil.rmtree(ctx.work_dir)
                (run_dir / "train.log").unlink(missing_ok=True)
                with GpuMemoryPoller() as gpu:
                    _run_commands(adapter.train_commands(ctx), adapter.env, run_dir / "train.log", root, timeout, adapter.environment(ctx))
                info["peak_gpu_mem_smi_mb"] = gpu.peak_increase_mb
            elif stage == "export":
                (run_dir / "export.log").unlink(missing_ok=True)
                _run_commands(adapter.export_commands(ctx), adapter.env, run_dir / "export.log", root, timeout, adapter.environment(ctx))
            else:
                evaluate_run(run_dir, gt_dir, data_dir, spec["eval"])
            info.update(status="done", time_s=round(time.time() - t0, 2))
            save_state(run_dir, state)
        state["status"] = "done"
    except KeyboardInterrupt:
        state["status"] = "interrupted"
        state["failed_stage"] = stage
        save_state(run_dir, state)
        raise
    except Exception as e:
        state["status"] = "failed"
        state["failed_stage"] = stage
        log_file = run_dir / f"{stage}.log"
        state["error"] = f"{type(e).__name__}: {e}"
        state["error_log_tail"] = _tail(log_file) if log_file.exists() else ""
        if stage in state["stages"]:
            state["stages"][stage]["status"] = "failed"
    save_state(run_dir, state)
    return state
