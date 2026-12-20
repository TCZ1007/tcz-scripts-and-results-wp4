#!/usr/bin/env python
"""Unified evaluation step 1 (EXPERIMENT_PLAN §5.2): export the nerfstudio test renders and GT as lossless
PNGs in the official-3DGS layout, so the official metrics.py can score them exactly like E0.

Usage (nerfstudio env, cwd = workspace root, stdin </dev/null):
  python scripts/30_render_test_png.py --config outputs/<run>/splatfacto/run/config.yml \
      --out outputs/<run>/unified --out-turbo outputs/<run>/unified_gt_turbo \
      --report logs/train/<run>/render_export.json --names-out logs/train/<run>/names.txt

GT decision (2026-11-18, plan revision R1 / D3): the truck JPGs decode differently in the two envs
(gaussian_splatting: Pillow 9.2.0 / IJG libjpeg 9 == E0's GT bit for bit; nerfstudio: Pillow 10.4.0 /
libjpeg-turbo differs on all 251 images; logs/data/06_*, 07_*). So:
  <out>        main table:  renders + GT = byte copy of E0's GT PNG (same GT pixels as E0)
  <out-turbo>  sensitivity: the same renders + GT = this env's (libjpeg-turbo) decode of the JPG, which is
               exactly the uint8 image nerfstudio trained/evaluated on (asserted == its cache)
Both are <dir>/test/ours_<ckpt step>/{renders,gt}/{i:05d}.png + <dir>/names.txt (line i = image name of view i).
Nothing in nerfstudio is modified: eval_setup(config, test_mode="test") loads the final checkpoint and builds
the datamanager exactly as ns-eval does; views come from pipeline.datamanager.fixed_indices_eval_dataloader
(the list ns-eval iterates), rendered with model.get_outputs_for_camera under torch.no_grad() in eval mode.
Renders: outputs["rgb"] clamped to [0,1], torchvision.utils.save_image on the CUDA tensor (as official render.py).
Assertions (exit 1 if any fails; the caller then skips metrics.py): test names == SPLIT file; every camera
979x546, no distortion, one intrinsics set; eval state; 32 renders + 32 GT of 979x546 in both dirs, identical
render bytes in both; main GT bytes == E0 GT bytes; turbo GT == nerfstudio cache (and lossless round trip).
Recorded, not asserted: per view, how much the turbo GT differs from E0's GT.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

TRUCK = "/home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck"
SPLIT_REF = "/home/ryan/ws/vamr/3dgs/outputs/SPLIT_truck_llffhold8.txt"
E0_GT_DIR = "/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/gt"
W_EXP, H_EXP, N_TEST, N_ALL = 979, 546, 32, 251


def cams_table(cameras, names):
    rows = []
    for i in range(cameras.shape[0]):
        c = cameras[i]
        dist = c.distortion_params
        rows.append({
            "name": names[i], "width": int(c.width.item()), "height": int(c.height.item()),
            "fx": float(c.fx.item()), "fy": float(c.fy.item()), "cx": float(c.cx.item()), "cy": float(c.cy.item()),
            "camera_type": int(c.camera_type.item()),
            "distortion_all_zero": bool(dist is None or float(dist.abs().max().item()) == 0.0),
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True, help="main: GT = copy of E0's GT PNGs")
    ap.add_argument("--out-turbo", required=True, help="sensitivity: GT = this env's libjpeg-turbo decode")
    ap.add_argument("--report", required=True)
    ap.add_argument("--names-out")
    a = ap.parse_args()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import collect_run as cr                   # noqa: E402  (guard only; no side effects)
    cr.require_root_and_devnull()

    import numpy as np
    import torch
    import torchvision
    from PIL import Image
    import PIL
    from nerfstudio.utils.eval_utils import eval_setup

    rep = {"config": a.config, "out": a.out, "start_epoch": time.time(), "checks": {}, "errors": [],
           "versions": {"torch": torch.__version__, "torchvision": torchvision.__version__, "PIL": PIL.__version__,
                        "numpy": np.__version__}}
    chk = rep["checks"]
    ok_all = False
    try:
        config, pipeline, ckpt_path, step = eval_setup(Path(a.config), test_mode="test")
        rep.update(checkpoint=str(ckpt_path), checkpoint_step=int(step), method_name=config.method_name)
        model, dm = pipeline.model, pipeline.datamanager
        pipeline.eval()                        # eval_setup already does this; explicit, harmless
        model.eval()
        bg = [float(x) for x in model.background_color.flatten()]
        rep["model_state_after_load"] = st = {
            "model.step": int(model.step), "training": bool(model.training),
            "sh_degree_used": min(int(model.step) // model.config.sh_degree_interval, model.config.sh_degree),
            "eval_background_color": bg, "downscale_factor_eval": model._get_downscale_factor(),
        }
        # splatfacto.py:300-302 fixed eval background (Viser default colour) — recorded, and must be the default
        chk["eval_state_ok"] = (not model.training and st["downscale_factor_eval"] == 1
                                and int(step) == config.max_num_iterations - 1
                                and all(abs(x - y) < 1e-3 for x, y in zip(bg, (0.1490, 0.1647, 0.2157))) and len(bg) == 3)
        test_names = [Path(f).name for f in dm.eval_dataset._dataparser_outputs.image_filenames]
        train_names = [Path(f).name for f in dm.train_dataset._dataparser_outputs.image_filenames]
        rep["test_image_filenames_sample"] = [str(f) for f in dm.eval_dataset._dataparser_outputs.image_filenames[:2]]
        rep["test_names"], rep["n_train"], rep["n_test"] = test_names, len(train_names), len(test_names)
        ref = [l.strip() for l in open(SPLIT_REF) if l.strip()]
        chk["test_names_equal_split_ref"] = test_names == ref
        all_names = sorted(os.listdir(os.path.join(TRUCK, "images")))
        chk["train_test_partition_ok"] = (len(train_names) == N_ALL - N_TEST and len(test_names) == N_TEST
                                          and not set(train_names) & set(test_names)
                                          and sorted(train_names + test_names) == all_names)
        cams = {"train": cams_table(dm.train_dataset.cameras, train_names),
                "test": cams_table(dm.eval_dataset.cameras, test_names)}
        rep["cameras"] = cams
        allc = cams["train"] + cams["test"]
        chk["all_cameras_979x546"] = all(c["width"] == W_EXP and c["height"] == H_EXP for c in allc)
        chk["no_distortion"] = all(c["distortion_all_zero"] for c in allc)
        intr = sorted({(c["fx"], c["fy"], c["cx"], c["cy"]) for c in allc})
        rep["distinct_intrinsics"] = [list(x) for x in intr]
        chk["single_intrinsics_set"] = len(intr) == 1

        method_dir = "ours_%d" % step
        rep["method_dir"] = method_dir
        dirs = {}
        for key, base in (("main", a.out), ("turbo", a.out_turbo)):
            dirs[key] = (os.path.join(base, "test", method_dir, "renders"), os.path.join(base, "test", method_dir, "gt"))
            for d in dirs[key]:
                os.makedirs(d)                 # refuse to overwrite an earlier export
        e0_files = sorted(os.listdir(E0_GT_DIR))
        rep["e0_gt_dir"], rep["e0_gt_n_files"] = E0_GT_DIR, len(e0_files)

        torch.cuda.reset_peak_memory_stats()
        per_view, t0 = [], time.time()
        loader = dm.fixed_indices_eval_dataloader
        assert len(loader) == len(test_names), (len(loader), len(test_names))
        sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
        with torch.no_grad():
            for i, (camera, batch) in enumerate(loader):
                assert int(batch["image_idx"]) == i, ("image_idx", batch["image_idx"], i)
                name, fn = test_names[i], "%05d.png" % i
                outputs = model.get_outputs_for_camera(camera=camera)
                rgb = outputs["rgb"].clamp(0.0, 1.0)                      # [H, W, 3]
                rp = os.path.join(dirs["main"][0], fn)
                torchvision.utils.save_image(rgb.permute(2, 0, 1), rp)   # CUDA tensor, as official render.py
                rp2 = os.path.join(dirs["turbo"][0], fn)
                shutil.copyfile(rp, rp2)                                  # identical render bytes in both dirs
                # main GT: byte copy of E0's GT PNG
                e0p, gp = os.path.join(E0_GT_DIR, fn), os.path.join(dirs["main"][1], fn)
                shutil.copyfile(e0p, gp)
                e0 = np.array(Image.open(gp).convert("RGB"))
                # sensitivity GT: this env's decode of the original JPG == what nerfstudio trained/evaluated on
                turbo = np.array(Image.open(os.path.join(TRUCK, "images", name)))      # uint8 HxWx3
                cache = batch["image"].cpu().numpy()
                eq_cache = cache.dtype == np.uint8 and cache.shape == turbo.shape and bool((cache == turbo).all())
                tp = os.path.join(dirs["turbo"][1], fn)
                Image.fromarray(turbo).save(tp)
                d = np.abs(turbo.astype(int) - e0.astype(int)) if turbo.shape == e0.shape else None
                rimg = Image.open(rp)
                per_view.append({
                    "i": i, "name": name, "render_size": list(rimg.size), "gt_size": [e0.shape[1], e0.shape[0]],
                    "turbo_gt_size": [turbo.shape[1], turbo.shape[0]],
                    "render_bytes_identical": sha(rp) == sha(rp2),
                    "main_gt_bytes_equal_e0": sha(gp) == sha(e0p),
                    "turbo_gt_equals_cache": eq_cache,
                    "turbo_gt_png_roundtrip_exact": bool((np.array(Image.open(tp)) == turbo).all()),
                    # recorded only (decoder difference, plan R1): turbo decode vs E0 GT
                    "turbo_vs_e0_frac_px_diff": None if d is None else round(float((d.max(2) > 0).mean()), 5),
                    "turbo_vs_e0_mean_abs": None if d is None else round(float(d.mean()), 5),
                    "turbo_vs_e0_max_abs": None if d is None else int(d.max()),
                })
        torch.cuda.synchronize()
        rep["render_wall_s"] = round(time.time() - t0, 2)
        rep["per_view"] = per_view
        for base in (a.out, a.out_turbo):
            with open(os.path.join(base, "names.txt"), "w") as f:
                f.write("\n".join(test_names) + "\n")
        if a.names_out:
            with open(a.names_out, "w") as f:
                f.write("\n".join(test_names) + "\n")
        want = ["%05d.png" % i for i in range(N_TEST)]
        chk["n_renders_gt_32"] = e0_files == want and all(sorted(os.listdir(d)) == want for k in dirs for d in dirs[k])
        chk["png_sizes_979x546"] = all(p["render_size"] == p["gt_size"] == p["turbo_gt_size"] == [W_EXP, H_EXP] for p in per_view)
        chk["render_bytes_identical_in_both_dirs"] = all(p["render_bytes_identical"] for p in per_view)
        chk["main_gt_bytes_equal_e0_gt"] = all(p["main_gt_bytes_equal_e0"] for p in per_view)
        chk["turbo_gt_equals_nerfstudio_cache"] = all(p["turbo_gt_equals_cache"] and p["turbo_gt_png_roundtrip_exact"] for p in per_view)
        vals = [p for p in per_view if p["turbo_vs_e0_mean_abs"] is not None]
        rep["turbo_vs_e0_gt_summary"] = {
            "n_views_differing": sum(p["turbo_vs_e0_frac_px_diff"] > 0 for p in vals),
            "frac_px_diff_mean": sum(p["turbo_vs_e0_frac_px_diff"] for p in vals) / max(1, len(vals)),
            "mean_abs_mean": sum(p["turbo_vs_e0_mean_abs"] for p in vals) / max(1, len(vals)),
            "max_abs_max": max([p["turbo_vs_e0_max_abs"] for p in vals] or [None]),
            "note": "recorded, not a check: libjpeg-turbo (nerfstudio env) vs IJG libjpeg 9 (E0's GT)"}
        rep["torch"] = {"max_memory_allocated_MiB": round(torch.cuda.max_memory_allocated() / 2 ** 20, 1),
                        "max_memory_reserved_MiB": round(torch.cuda.max_memory_reserved() / 2 ** 20, 1),
                        "note": "peaks reset after eval_setup (rendering loop only)"}
        ok_all = all(chk.values()) and len(chk) == 11
    except Exception:
        rep["errors"].append(traceback.format_exc()[-4000:])
    rep["ok"] = ok_all
    rep["end_epoch"] = time.time()
    os.makedirs(os.path.dirname(os.path.abspath(a.report)), exist_ok=True)
    with open(a.report, "w") as f:
        json.dump(rep, f, indent=2)
    print(json.dumps({"ok": ok_all, "checks": chk, "errors": rep["errors"],
                      "turbo_vs_e0_gt_summary": rep.get("turbo_vs_e0_gt_summary"),
                      "distinct_intrinsics": rep.get("distinct_intrinsics"),
                      "model_state_after_load": rep.get("model_state_after_load")}, indent=2))
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
