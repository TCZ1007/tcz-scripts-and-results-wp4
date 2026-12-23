#!/usr/bin/env python3
"""FROZEN_RULES_v4_pose.md 23.21: is the depth a run was supervised with in the right unit?  Renders training views of each
run at their training poses and compares the rendered depth with the sensor depth of the same frames (TUM PNG, 5000 units
per metre), both in metres.  Prints the median of rendered / sensor over the pixels with valid sensor depth and
accumulation > 0.5.  About 1 for a correct unit; about 5 for the runs voided by 23.21.  Uses no reference pose, no score.
    python check_depth_unit.py --range 0.9 1.1 <run dir> [...]      exit 1 when a median is outside the range"""
import argparse
import json
from pathlib import Path

import numpy as np


def ratio(rdir: Path, n: int) -> dict:
    import torch
    from PIL import Image

    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.v3 import package as PK
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    meta = json.load(open(rdir / "run_meta.json"))
    pkg = Path(meta["argv"][meta["argv"].index("--data") + 1])
    _, s = PK.load_norm_cell(pkg / "norm_cell.json")
    P.register_method_env()
    _, pipeline, step = load_pipeline(E.find_config(rdir), rdir / "slim.ckpt", "val")
    ds = pipeline.datamanager.train_dataset
    files = {Path(f["file_path"]).name: pkg / f["depth_file_path"] for f in json.load(open(pkg / "transforms.json"))["frames"]}
    idx = np.linspace(0, len(ds) - 1, n).round().astype(int)
    r = []
    for i in idx:
        with torch.no_grad():
            out = pipeline.model.get_outputs_for_camera(camera=ds.cameras[int(i):int(i) + 1].to("cuda"))
        d = out["depth"][..., 0].cpu().numpy() / float(s)
        acc = out["accumulation"][..., 0].cpu().numpy()
        g = P.gt_depth_m(np.array(Image.open(files[Path(str(ds.image_filenames[int(i)])).name])))
        ok = (g > 0) & (acc > 0.5)
        r.append(d[ok] / g[ok])
    r = np.concatenate(r)
    return {"run": rdir.name, "method": meta["method"], "step": step, "views": len(idx), "median": float(np.median(r)),
            "p10": float(np.percentile(r, 10)), "p90": float(np.percentile(r, 90))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--range", nargs=2, type=float, default=(0.9, 1.1))
    ap.add_argument("--views", type=int, default=12)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("runs", nargs="+", type=Path)
    a = ap.parse_args()
    rows = [ratio(r.resolve(), a.views) for r in a.runs]
    for x in rows:
        x["ok"] = a.range[0] <= x["median"] <= a.range[1]
        print("%-34s %-13s rendered / sensor depth: median %.3f (p10 %.2f, p90 %.2f)  %s" % (
            x["run"], x["method"], x["median"], x["p10"], x["p90"], "in range" if x["ok"] else "OUT OF RANGE"))
    if a.out:
        json.dump({"rule": "23.21", "range": list(a.range), "rows": rows}, open(a.out, "w"), indent=1)
    raise SystemExit(0 if all(x["ok"] for x in rows) else 1)
