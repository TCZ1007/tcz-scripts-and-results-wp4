#!/usr/bin/env python3
"""Copy the small records of the final experiment from WSL into the repository: every run that the result table uses, no models,
no renderings, no training logs.  Run it again after every scoring; files that have not changed are left alone.

    ~/miniforge3/envs/r3dgs-sfw/bin/python collect_final_v23.py

outputs/final_v23/
  runs/<scene>/<run>/    run_meta.json, cost.json, record_check.json, access_check.json   how the run was trained, its time and its checks
                         val_summary.json, val_metrics.json, val_record.json              scores without exposure prediction (N), mean and per view
                         expoP.json                                                       scores with the predicted exposure (P), mean and per view
                         val_summary_extra_exposure.json                                  scores with an exposure fitted to every view, diagnosis only
                         tto.json                                                         scores after optimising the pose of every view, report only
                         poses.npz                                                        c2w (N, 3, 4) float32, metres, OpenCV axes; names (N,)
                                                                                          = the training poses of the finished map
  solve/<scene>/<input>_e1h.json                                                          Method B on every input: checks, decision, solver record
  logs/                                                                                   queue, orchestrator and command logs
Checked by checks/check_collected_v23.py, which needs only the repository.
"""
import json
import shutil
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

SRC = Path.home() / "wp4v4p" / "outputs"
F = SRC / "final_v23"
DST = Path(__file__).resolve().parents[1] / "outputs" / "final_v23"
RUN_FILES = {"run_meta.json": "run_meta.json", "cost.json": "cost.json", "record_check.json": "record_check.json",
             "access_check.json": "access/check.json", "val_summary.json": "eval_v3/val_summary.json",
             "val_metrics.json": "eval_v3/val_metrics.json", "val_record.json": "eval_v3/val_record.json",
             "val_summary_extra_exposure.json": "eval_v3/val_summary_extra_exposure.json"}
LOGS = ("orchestrator.log", "commands.log", "final_v23_log.tsv", "queue_*.log")


def copy(src: Path, dst: Path) -> str:
    a, b = src.stat(), dst.stat() if dst.exists() else None
    if b and b.st_size == a.st_size and abs(b.st_mtime - a.st_mtime) < 2:
        return "unchanged"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return "new or changed"


def poses(src: Path, dst: Path) -> str:
    if dst.exists():                                          # the final cameras of a finished run never change
        return "unchanged"
    z = np.load(src, allow_pickle=False)
    names = np.array(["/".join(str(n).replace("\\", "/").split("/")[-2:]) for n in z["names"]], dtype="S")
    o = np.argsort(names)
    dst.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(dst, c2w=z["c2w_metric_cv"][o, :3, :4].astype(np.float32), names=names[o])
    return "new or changed"


def main() -> None:
    doc = json.loads((F / "tables" / "final_v23.json").read_text())
    runs, jobs = sorted({v["run"] for v in doc["metrics"].values()}), []
    for r in runs:
        s = r.split("_")[0]
        rd, out = SRC / s / "runs" / r, DST / "runs" / s / r
        jobs += [(copy, rd / path, out / name) for name, path in RUN_FILES.items()]
        jobs += [(copy, F / x / (r + ".json"), out / (x + ".json")) for x in ("expoP", "tto") if (F / x / (r + ".json")).exists()]
        jobs.append((poses, rd / "delivery" / "cameras_final.npz", out / "poses.npz"))
    for d in doc["jitter_decisions"]:
        s, seed = d["cell"].split("_")[0], "_k%d" % d["k"]    # conditions with a random perturbation carry the seed in their name
        n = d["cell"] + ("" if d["cell"].endswith(seed) else seed) + "_e1h"
        jobs.append((copy, SRC / s / "traj" / n / "solve_record.json", DST / "solve" / s / (n + ".json")))
    jobs += [(copy, f, DST / "logs" / f.name) for p in LOGS for f in sorted(F.glob(p))]
    with ThreadPoolExecutor(8) as pool:
        count = Counter(pool.map(lambda x: x[0](x[1], x[2]), jobs))
    print("table of %s: %d runs, %d inputs of Method B, files %s" % (doc["written"], len(runs), len(doc["jitter_decisions"]), dict(count)))


if __name__ == "__main__":
    main()
