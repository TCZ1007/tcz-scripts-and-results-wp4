"""P-map GPU probe (s04, inside the sandbox; no training): gsplat's JIT extension loads from the read-only O6 cache, the
robust-splatfacto pipeline is set up on a training package (dataparser with the package's per-cell scale, datamanager,
model from the package's sparse_pc.ply) and the first training camera is rendered once.

    python -m robust3dgs.v3.probe_gpu --pkg <pkg>/train --out <json>
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pkg", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    t0 = time.time()
    rec = {"pkg": str(a.pkg)}
    import torch

    rec["cuda_available"] = bool(torch.cuda.is_available())
    rec["device_name"] = torch.cuda.get_device_name(0) if rec["cuda_available"] else None
    from gsplat.cuda import _backend

    rec["gsplat_C_loaded"] = _backend._C is not None
    rec["gsplat_C_file"] = getattr(_backend._C, "__file__", None)
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion

    from robust3dgs.methods import cli
    from robust3dgs.v3 import package as PK

    T, s = PK.load_norm_cell(a.pkg / "norm_cell.json")
    args = (["robust-splatfacto", "--output-dir", str(a.out.parent / "ns"), "--vis", "tensorboard"]
            + cli.model_cli_args({"exposure": "linear", "exposure_reg": 1.0})
            + ["nerfstudio-data", "--data", str(a.pkg), "--orientation-method", "none", "--center-method", "none",
               "--auto-scale-poses", "False", "--scale-factor", repr(float(s))])
    cfg = tyro.cli(AnnotatedBaseConfigUnion, args=args)
    pipe = cfg.pipeline.setup(device="cuda", test_mode="val", world_size=1, local_rank=0)
    dm = pipe.datamanager
    rec["n_train"] = len(dm.train_dataset)
    rec["n_eval"] = len(dm.eval_dataset)
    rec["eval_names"] = [str(Path(x).name) for x in dm.eval_dataset.image_filenames]
    rec["train_first"] = str(Path(dm.train_dataset.image_filenames[0]).name)
    tf = json.load(open(a.pkg / "transforms.json"))
    M0 = np.array(tf["frames"][0]["transform_matrix"], dtype=np.float64)[:3, :4].copy()
    M0[:, 3] *= s
    c0 = dm.train_dataset.cameras.camera_to_worlds[0].double().numpy()
    rec["dataparser_cam0_vs_package_max_abs"] = float(np.abs(c0 - M0).max())
    rec["n_gaussians_init"] = int(pipe.model.means.shape[0])
    cam = dm.train_dataset.cameras[0:1].to("cuda")
    pipe.eval()                                   # render as the scorer does (training mode needs the trainer's optimizers)
    t1 = time.time()
    with torch.no_grad():
        out = pipe.model.get_outputs(cam)
    torch.cuda.synchronize()
    rgb = out["rgb"].detach().float().cpu().numpy()
    rec["render_s"] = round(time.time() - t1, 3)
    rec["render_shape"] = list(rgb.shape)
    rec["render_mean"] = float(rgb.mean())
    rec["render_finite"] = bool(np.isfinite(rgb).all())
    rec["peak_gpu_mem_mb"] = torch.cuda.max_memory_allocated() / 2**20
    rec["wall_s"] = round(time.time() - t0, 2)
    rec["pass"] = bool(rec["gsplat_C_loaded"] and rec["render_finite"] and rec["n_eval"] == 1
                       and rec["eval_names"] == [rec["train_first"]] and rec["dataparser_cam0_vs_package_max_abs"] < 1e-6)
    with open(a.out, "w") as fh:
        json.dump(rec, fh, indent=1)
    print(json.dumps(rec, indent=1))
    return 0 if rec["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
