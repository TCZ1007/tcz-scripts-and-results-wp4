#!/usr/bin/env python3
"""Recompute the numbers of the result table of the final experiment from the records in this repository (no GPU, needs only numpy):

    python experiments/wp4-v4-pilot/code/checks/check_collected_v23.py

For every entry of outputs/final_v23/final_v23.json (condition, configuration, scene, seed)
  PSNR, SSIM and LPIPS   = mean over the views in the run's expoP.json (configurations with exposure gain) or val_metrics.json (plain ones)
  depth error            = mean over the views in val_metrics.json
  trajectory errors      = the run's poses.npz against the reference poses in data/tool/data/pkg/<scene>/<scene>_clean/train/X.npz
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

E = Path(__file__).resolve().parents[2]
D = E / "outputs" / "final_v23"
TOL = {"psnr": 1e-6, "ssim": 1e-6, "lpips": 1e-6, "depth_mae_m": 1e-6, "centre_rmse_cm": 0.01, "ate_se3_cm": 0.01, "rot_rms_deg": 0.02}   # poses are stored as float32


def rj(p):
    return json.loads(p.read_text(encoding="utf-8"))


def view_means(run: Path, score: str) -> dict:
    n = list(rj(run / "val_metrics.json")["branches"]["U"].values())
    v = [x["P"] for x in rj(run / "expoP.json")["per_view"].values()] if score == "P" else n
    out = {k: float(np.mean([x[k] for x in v])) for k in ("psnr", "ssim", "lpips")}
    return {**out, "depth_mae_m": float(np.mean([x["mae"] for x in n if not x["depth_missing"]]))}


def trajectory(run: Path, scene: str) -> dict:
    z = np.load(E / "data" / "tool" / "data" / "pkg" / scene / (scene + "_clean") / "train" / "X.npz", allow_pickle=False)
    ref = dict(zip(("/".join(str(n).split("/")[-2:]) for n in z["names"]), z["X"].astype(float)))
    p = np.load(run / "poses.npz", allow_pickle=False)
    names = [n.decode() for n in p["names"]]
    assert sorted(names) == sorted(ref), run.name
    P, G = p["c2w"].astype(float), np.stack([ref[n] for n in names])
    A, B = P[:, :3, 3], G[:, :3, 3]
    U, _, Vt = np.linalg.svd((A - A.mean(0)).T @ (B - B.mean(0)))
    R = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
    rms = lambda x: float(np.sqrt((x ** 2).mean()))  # noqa: E731
    angle = 2 * np.arcsin(np.clip(np.linalg.norm(P[:, :3, :3] - G[:, :3, :3], axis=(1, 2)) / 8 ** 0.5, 0, 1))
    return {"centre_rmse_cm": 100 * rms(np.linalg.norm(A - B, axis=1)), "rot_rms_deg": rms(np.degrees(angle)),
            "ate_se3_cm": 100 * rms(np.linalg.norm((A - A.mean(0)) @ R.T + B.mean(0) - B, axis=1))}


def main() -> int:
    M = rj(D / "final_v23.json")["metrics"]
    worst, bad, cache = dict.fromkeys(TOL, 0.0), [], {}
    todo = {(v["run"], v["score"], key.split("|")[2]) for key, v in M.items()}

    def one(x):
        run = D / "runs" / x[2] / x[0]
        return x[0], {**view_means(run, x[1]), **trajectory(run, x[2])}

    with ThreadPoolExecutor(8) as pool:
        cache.update(pool.map(one, sorted(todo)))
    assert len(cache) == len(todo), "a run is scored in two ways"
    for key, v in M.items():
        for k, tol in TOL.items():
            d = abs(cache[v["run"]][k] - v[k])
            worst[k] = max(worst[k], d)
            if not d <= tol:
                bad.append((key, k, v[k], cache[v["run"]][k]))
    print("%d entries from %d runs; largest difference to the table: %s" % (len(M), len(cache), ", ".join("%s %.2g" % x for x in worst.items())))
    print("\n".join("DIFFERENT %s %s: table %.6g, recomputed %.6g" % b for b in bad[:20]) or "all numbers of the table are reproduced")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
