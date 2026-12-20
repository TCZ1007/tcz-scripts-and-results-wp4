"""Command line of the experiment runner.

    python -m robust3dgs.runner run     <matrix.yaml> [--only SUBSTR] [--force] [--dry-run] [--retry-failed/--no-retry-failed]
    python -m robust3dgs.runner list    <matrix.yaml>
    python -m robust3dgs.runner validate <matrix.yaml>      check every run can be built, without running anything
    python -m robust3dgs.runner collect <results_dir>

``run``, ``list`` and ``validate`` accept ``--smoke [N]``: the same matrix on the tiny
dataset with N iterations (default 200) and results in ``<results_dir>_smoke``.
    python -m robust3dgs.runner adapters
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from robust3dgs.runner import results as results_mod
from robust3dgs.runner.execute import execute, is_finished, load_state
from robust3dgs.runner.spec import expand, load_matrix


SMOKE_DATASET = "configs/datasets/tum_fr3_office_tiny.yaml"


def load(matrix_path: str | Path, smoke: int | None = None, smoke_dataset: str = SMOKE_DATASET) -> dict:
    """Load a matrix; with ``smoke`` turn it into a quick version of itself."""
    matrix = load_matrix(matrix_path)
    if smoke:
        matrix["results_dir"] = str(matrix["results_dir"]).rstrip("/") + "_smoke"
        for block in [matrix] + list(matrix.get("groups") or []):
            if "datasets" in block:
                block["datasets"] = [smoke_dataset]
            if "train" in block or block is matrix:
                block["train"] = {**block.get("train", {}), "max_iterations": int(smoke)}
            for m in block.get("methods") or []:
                if isinstance(m, dict) and "max_iterations" in m.get("train", {}):
                    m["train"]["max_iterations"] = int(smoke)
    return matrix


def validate(matrix: dict, root: Path = Path(".")) -> dict:
    """Build every run's commands without executing them.  Returns a summary; raises on the first invalid run."""
    from robust3dgs.adapters.base import RunContext, get_adapter
    from robust3dgs.data import load_dataset_config
    from robust3dgs.runner.execute import conda_env_exists

    specs = expand(matrix, root)
    envs, per_adapter = {}, {}
    for spec in specs:
        try:
            adapter = get_adapter(spec["method"]["adapter"])
            ctx = RunContext(run_dir=Path("/tmp/run"), data_dir=Path("/tmp/data"), gt_dir=Path("/tmp/gt"),
                             flags=spec["method"]["flags"], seed=spec["seed"], train=spec["train"], eval=spec["eval"],
                             dataset=load_dataset_config(Path(root) / spec["dataset_config"]))
            assert adapter.train_commands(ctx) and adapter.export_commands(ctx)
        except Exception as e:
            raise ValueError(f"run {spec['run_id']}: {e}") from e
        per_adapter[adapter.name] = per_adapter.get(adapter.name, 0) + 1
        if adapter.env and adapter.env not in envs:
            envs[adapter.env] = conda_env_exists(adapter.env)
    return {"runs": len(specs), "per_adapter": per_adapter, "environments": envs,
            "degradations": sorted({s["degradation"]["name"] for s in specs}),
            "methods": sorted({s["method"]["name"] for s in specs})}


def run_matrix(matrix_path: str | Path, root: Path = Path("."), only: str | None = None, force: bool = False,
               dry_run: bool = False, retry_failed: bool = True, log=print, smoke: int | None = None) -> list[dict]:
    matrix = load(matrix_path, smoke)
    specs = expand(matrix, root)
    if only:
        specs = [s for s in specs if only in s["run_id"]]
    results_dir = Path(matrix["results_dir"])
    log(f"matrix {matrix['name']}: {len(specs)} runs -> {results_dir}")
    states = []
    for i, spec in enumerate(specs, 1):
        run_dir = Path(root) / results_dir / "runs" / spec["run_id"]
        prefix = f"[{i}/{len(specs)}] {spec['run_id']}"
        prev = load_state(run_dir)
        if not force and is_finished(run_dir, spec):
            log(f"{prefix}: finished, skipping")
            states.append(prev)
            continue
        if not force and not retry_failed and prev and prev.get("status") == "failed" and prev.get("spec_hash") == spec["hash"]:
            log(f"{prefix}: failed earlier, not retrying")
            states.append(prev)
            continue
        if dry_run:
            log(f"{prefix}: would run")
            continue
        t0 = time.time()
        log(f"{prefix}: running ...")
        state = execute(spec, results_dir, root, force=force, log=log)
        msg = state["status"] if state["status"] == "done" else f"{state['status']} in stage {state.get('failed_stage')}: {state.get('error')}"
        log(f"{prefix}: {msg} ({time.time() - t0:.0f} s)")
        states.append(state)
        results_mod.collect(Path(root) / results_dir)
    if not dry_run:
        df = results_mod.collect(Path(root) / results_dir)
        log(f"results table: {Path(root) / results_dir / 'results.csv'} ({len(df)} rows)")
    return states


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m robust3dgs.runner", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run every unfinished run of a matrix")
    r.add_argument("matrix")
    r.add_argument("--root", default=".")
    r.add_argument("--only", default=None, help="only runs whose id contains this text")
    r.add_argument("--force", action="store_true", help="redo finished runs")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--no-retry-failed", action="store_true")
    l = sub.add_parser("list", help="show the runs of a matrix and their status")
    l.add_argument("matrix")
    l.add_argument("--root", default=".")
    v = sub.add_parser("validate", help="check that every run of a matrix can be built")
    v.add_argument("matrix")
    v.add_argument("--root", default=".")
    for p in (r, l, v):
        p.add_argument("--smoke", nargs="?", const=200, type=int, default=None, metavar="N",
                       help="quick version: tiny dataset, N iterations (default 200), results in <results_dir>_smoke")
    c = sub.add_parser("collect", help="rebuild results.csv from the run directories")
    c.add_argument("results_dir")
    sub.add_parser("adapters", help="list registered method adapters")
    a = ap.parse_args(argv)

    if a.cmd == "run":
        states = run_matrix(a.matrix, Path(a.root), a.only, a.force, a.dry_run, not a.no_retry_failed, smoke=a.smoke)
        return 0 if all(s and s.get("status") == "done" for s in states) else 1
    if a.cmd == "validate":
        summary = validate(load(a.matrix, a.smoke), Path(a.root))
        print(f"{summary['runs']} runs OK")
        for k in ("per_adapter", "environments", "degradations", "methods"):
            print(f"  {k}: {summary[k]}")
        missing = [e for e, ok in summary["environments"].items() if not ok]
        if missing:
            print(f"  WARNING: conda environments missing: {missing}")
        return 0
    if a.cmd == "list":
        matrix = load(a.matrix, a.smoke)
        for spec in expand(matrix, Path(a.root)):
            st = load_state(Path(a.root) / matrix["results_dir"] / "runs" / spec["run_id"])
            status = "-" if st is None else (st.get("status") if st.get("spec_hash") == spec["hash"] else "stale")
            print(f"{status:12s} {spec['run_id']}")
        return 0
    if a.cmd == "collect":
        df = results_mod.collect(Path(a.results_dir))
        print(f"{len(df)} rows -> {Path(a.results_dir) / 'results.csv'}")
        return 0
    if a.cmd == "adapters":
        from robust3dgs.adapters.base import available_adapters, get_adapter

        for name in available_adapters():
            ad = get_adapter(name)
            print(f"{name:20s} env={ad.env}  flags={ad.default_flags}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
