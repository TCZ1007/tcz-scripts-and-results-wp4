#!/usr/bin/env python3
"""Test-time pose optimisation (TTO), the literature protocol of FROZEN_RULES_v4_pose.md 23.6 (report only, no verdict).
Validation views only.  For each view: start at the scoring pose (the reference pose, as in every other score); the map
is frozen (Gaussians and exposure model); only the view's 6-DoF pose is optimised (increment in the camera frame:
R = R0 Exp(w), t = t0 + R0 v), Adam, learning rate 1e-3 (rotation in rad, translation in normalised scene units), 300
steps, loss = mean |rgb - image| (RGB, values in [0, 1]); configurations with the exposure gain render with that view's
P (section 13, from the run's P file).  Reports PSNR / SSIM / LPIPS before and after, and the pose change.
Inside WSL with the bundle environment:
    python scripts/tto_v23.py --pkg-root <pkg root> --wp2-data <WP2 data> --expoP <dir of P files> --out <dir> <run dir>...
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

STEPS, LR = 300, 1e-3
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}


def so3_exp(w):
    import torch

    th = torch.sqrt((w * w).sum() + 1e-24)
    K = torch.zeros(3, 3, dtype=w.dtype, device=w.device)
    K[0, 1], K[0, 2], K[1, 0], K[1, 2], K[2, 0], K[2, 1] = -w[2], w[1], w[2], -w[0], -w[1], w[0]
    I = torch.eye(3, dtype=w.dtype, device=w.device)
    return I + torch.sin(th) / th * K + (1 - torch.cos(th)) / (th * th) * (K @ K)


def tto_run(rdir: Path, pkg_root: Path, wp2_data: Path, expo_dir: Path, max_views: int = 0) -> dict:
    import torch
    from PIL import Image

    from robust3dgs.methods.model import linear_to_srgb, srgb_to_linear
    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.v3 import package as PK
    from robust3dgs.v3 import score_v3 as SC
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    t0 = time.time()
    dv = SC.verify_delivery(rdir)
    if not dv["pass"]:
        raise RuntimeError("%s: delivery / access checks failed" % rdir.name)
    meta, pkg = dv["meta"], dv["pkg"]
    scene, n_cell = meta["scene"], meta["n_cell"]
    doc, z = SC.score_pkg(pkg_root, scene, n_cell)
    T, s = PK.load_norm_cell(pkg / "norm_cell.json")
    names_v = [str(x) for x in z["names_val"]]
    Gv = np.asarray(z["G_val"], dtype=np.float64)
    if max_views:                                             # smoke tests only; formal runs use every view
        names_v, Gv = names_v[:max_views], Gv[:max_views]
    pfile = expo_dir / ("%s.json" % rdir.name)
    gains = None
    if pfile.exists():
        pv = json.load(open(pfile))
        if pv.get("kind") == "gain model":
            gains = {n: pv["per_view"][n]["gain_P"] for n in names_v}
    P.register_method_env()
    _, pipeline, step = load_pipeline(E.find_config(rdir), rdir / "slim.ckpt", "val")
    model = pipeline.model
    model.eval()
    for p in model.parameters():
        p.requires_grad_(False)
    dev = torch.device("cuda")
    cams = SC.make_cameras(SC.scene_query(Gv, T, s), doc["intrinsics"])
    frames_dir = Path(doc["frames_dir"])
    rows = {}
    for v, n in enumerate(names_v):
        gt_np = np.array(Image.open(frames_dir / n))[..., :3]
        gt = torch.from_numpy(gt_np)
        ref = gt.to(dev).float() / 255.0
        cam0 = cams[v:v + 1].to(dev)
        base = cam0.camera_to_worlds[0].detach().clone()                 # (3, 4)
        g = 0.0 if gains is None else float(gains[n])

        def render(delta, grad: bool):
            R0, t0_ = base[:, :3], base[:, 3]
            R = R0 @ so3_exp(delta[:3])
            t = t0_ + R0 @ delta[3:]
            c2w = torch.cat([R, t[:, None]], dim=1)[None]
            cam = cam0.__class__(camera_to_worlds=c2w, fx=cam0.fx, fy=cam0.fy, cx=cam0.cx, cy=cam0.cy, width=cam0.width,
                                 height=cam0.height, camera_type=cam0.camera_type)
            with torch.set_grad_enabled(grad):
                out = model.get_outputs(cam)
                rgb = out["rgb"] if gains is None else linear_to_srgb(srgb_to_linear(out["rgb"]) * math.exp(g))
            return out, rgb

        def metrics(delta):
            with torch.no_grad():
                out, rgb = render(delta, False)
                m, _ = model.get_image_metrics_and_images(dict(out, rgb=rgb), {"image": gt})
            return {k: float(m[k]) for k in ("psnr", "ssim", "lpips")}

        delta = torch.zeros(6, device=dev, requires_grad=True)
        before = metrics(delta.detach())
        opt = torch.optim.Adam([delta], lr=LR)
        for _ in range(STEPS):
            opt.zero_grad()
            _, rgb = render(delta, True)
            loss = (rgb - ref).abs().mean()
            loss.backward()
            opt.step()
        d = delta.detach()
        after = metrics(d)
        rows[n] = {"before": before, "after": after, "rot_change_deg": float(torch.linalg.norm(d[:3]) * 180 / math.pi),
                   "trans_change_scene": float(torch.linalg.norm(d[3:])), "trans_change_cm": float(torch.linalg.norm(d[3:]) / s * 100)}
    mean = lambda w, k: float(np.mean([rows[n][w][k] for n in names_v]))
    res = {"run": rdir.name, "scene": scene, "step": step, "n_val": len(names_v), "gain": "P" if gains is not None else "none",
           "steps": STEPS, "lr": LR, "before": {k: mean("before", k) for k in ("psnr", "ssim", "lpips")},
           "after": {k: mean("after", k) for k in ("psnr", "ssim", "lpips")},
           "median_rot_change_deg": float(np.median([rows[n]["rot_change_deg"] for n in names_v])),
           "median_trans_change_cm": float(np.median([rows[n]["trans_change_cm"] for n in names_v])),
           "per_view": rows, "wall_s": round(time.time() - t0, 1)}
    del pipeline, model
    torch.cuda.empty_cache()
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pkg-root", type=Path, required=True)
    ap.add_argument("--wp2-data", type=Path, required=True)
    ap.add_argument("--expoP", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--max-views", type=int, default=0, help="smoke test only")
    ap.add_argument("runs", nargs="+", type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for rd in a.runs:
        res = tto_run(rd.resolve(), a.pkg_root, a.wp2_data, a.expoP, a.max_views)
        json.dump(res, open(a.out / ("%s.json" % rd.name), "w"), indent=1)
        print("%-40s gain %-4s PSNR %.2f -> %.2f  (median change %.2f deg, %.2f cm; %.0f s)" % (
            res["run"], res["gain"], res["before"]["psnr"], res["after"]["psnr"], res["median_rot_change_deg"],
            res["median_trans_change_cm"], res["wall_s"]), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
