#!/usr/bin/env python
# WP2 copy of /home/ryan/ws/vamr/wp1/scripts/30_render_test.py (sha256 e871e078e0d529809e1a7daed602596fdd10fab575f4d950c3b4ebe6af51275e); only this line 2 was added. WP1/WP2 differences come from the imported WP2 collect_run.py (WS=/home/ryan/ws/vamr/wp2, env nerfstudio_wp2, WP1 split/manifest/raw paths read-only); tests check the rest is byte-identical.
"""Unified evaluation step 1 for WP1 (EXPERIMENT_PLAN §6.1-§6.3, §12 item 8): render every test view of the final
checkpoint from ground-truth poses and export, in the official-3DGS layout,
    <out>/test/ours_<step>/renders/{i:05d}.png   lossless render (clamped to [0,1], torchvision.utils.save_image)
    <out>/test/ours_<step>/gt/{i:05d}.png        GT = byte copy of the source TUM RGB PNG
    <out>/test/ours_<step>/depth_m/{i:05d}.npy   rendered expected z-depth in METRES (scene value / dataparser scale), float32
    <out>/test/ours_<step>/alpha/{i:05d}.npy     accumulated opacity, float32
    <out>/names.txt                              line i = split-file path of view i
Adapted (copied, then changed) from /home/ryan/ws/vamr/nerfstudio/scripts/30_render_test_png.py
(sha256 991e8f1940a18721e6b9131afbc43e0ddfbf6bf787944a5f5b7f3668a1a58707); that file is not touched. Changes: TUM paths, GT is
the source PNG (no JPEG decoder issue, so one GT set), depth/alpha export, the pre-eval alignment hook --pose-transform.

  --pose-transform none (default) | identity | <file.json with {"matrix": 4x4}>
      c2w' = T @ c2w for every test camera, in nerfstudio scene coordinates (translation in scene units) (plan §6.3).
      WP1 uses only none/identity (C17) and scripts/pose_small_transform.json (interface-effectiveness check).

Nothing in nerfstudio is modified: eval_setup(config, test_mode="test") builds the pipeline exactly as ns-eval does; views
come from datamanager.fixed_indices_eval_dataloader, rendered with model.get_outputs_for_camera under torch.no_grad().
Exit 1 if any required assertion fails (the wrapper then skips metrics.py).
Usage (nerfstudio_wp1 env, cwd = workspace root, stdin </dev/null):
  python scripts/30_render_test.py --config outputs/<run>/splatfacto/run/config.yml --out outputs/<run>/unified \
      --report logs/train/<run>/render_export.json --names-out logs/train/<run>/names.txt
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect_run as cr                   # noqa: E402  (constants + guard only; no side effects)
import tum_lib as tl                       # noqa: E402

EVAL_BACKGROUND = (0.1490, 0.1647, 0.2157)   # splatfacto.py:300-302 (plan §6.1)
REQUIRED = ("eval_state_ok", "dataparser_scale_matches_file", "test_names_equal_split_file", "train_names_equal_split_file",
            "train_test_partition_ok", "val_equals_test", "all_cameras_640x480", "intrinsics_equal_plan", "no_distortion",
            "single_intrinsics_set", "n_renders_gt", "png_sizes_640x480", "gt_bytes_equal_source_manifest",
            "cache_equals_source_png", "depth_alpha_saved", "outputs_all_finite")


def relname(p):
    q = Path(p)
    return q.parent.name + "/" + q.name          # "rgb/<timestamp>.png" = the split-file / transforms.json path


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


def load_transform(arg):
    import numpy as np
    if arg in (None, "none"):
        return None, {"kind": "none"}
    if arg == "identity":
        return np.eye(4), {"kind": "identity", "matrix": np.eye(4).tolist()}
    d = json.load(open(arg))
    M = np.array(d["matrix"] if isinstance(d, dict) else d, dtype=np.float64)
    if M.shape != (4, 4) or not np.allclose(M[3], [0, 0, 0, 1]):
        raise ValueError("pose transform must be a 4x4 homogeneous matrix")
    return M, {"kind": "file", "path": arg, "sha256": tl.sha256_file(arg), "matrix": M.tolist()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--names-out")
    ap.add_argument("--pose-transform", default="none")
    a = ap.parse_args()
    cr.require_root_and_devnull()

    import numpy as np
    import torch
    import torchvision
    from PIL import Image
    import PIL
    from nerfstudio.utils.eval_utils import eval_setup

    rep = {"config": a.config, "out": a.out, "start_epoch": time.time(), "checks": {}, "errors": [],
           "versions": {"torch": torch.__version__, "torchvision": torchvision.__version__, "PIL": PIL.__version__, "numpy": np.__version__}}
    chk = rep["checks"]
    ok_all = False
    try:
        T, rep["pose_transform"] = load_transform(a.pose_transform)
        chk["pose_transform_is_none"] = T is None          # recorded; the collector requires it for the main export only
        split_rows = [l.rstrip("\n").split("\t") for l in open(cr.SPLIT_FILE) if l.strip() and not l.startswith("#")]
        split_test = [r[2] for r in split_rows if r[0] == "test"]
        split_train = [r[2] for r in split_rows if r[0] == "train"]
        cm = json.load(open(cr.CONVERT_MANIFEST))
        src_sha = {f["rgb_path"]: f["rgb_sha256"] for f in cm["selected_frames"]}
        n_test = len(split_test)

        config, pipeline, ckpt_path, step = eval_setup(Path(a.config), test_mode="test")
        rep.update(checkpoint=str(ckpt_path), checkpoint_step=int(step), method_name=config.method_name)
        model, dm = pipeline.model, pipeline.datamanager
        pipeline.eval()
        model.eval()
        bg = [float(x) for x in model.background_color.flatten()]
        rep["model_state_after_load"] = st = {
            "model.step": int(model.step), "training": bool(model.training),
            "sh_degree_used": min(int(model.step) // model.config.sh_degree_interval, model.config.sh_degree),
            "eval_background_color": bg, "downscale_factor_eval": model._get_downscale_factor()}
        chk["eval_state_ok"] = (not model.training and st["downscale_factor_eval"] == 1 and int(step) == config.max_num_iterations - 1
                                and len(bg) == 3 and all(abs(x - y) < 1e-3 for x, y in zip(bg, EVAL_BACKGROUND)))
        dpo = dm.eval_dataset._dataparser_outputs
        scale = float(dpo.dataparser_scale)
        dpt = cr.read_json(os.path.join(os.path.dirname(a.config), "dataparser_transforms.json")) or {}
        rep["dataparser_scale"], rep["dataparser_transforms_json"] = scale, dpt
        chk["dataparser_scale_matches_file"] = dpt.get("scale") is not None and abs(float(dpt["scale"]) - scale) <= 1e-9 * scale \
            and abs(float(dm.train_dataset._dataparser_outputs.dataparser_scale) - scale) <= 1e-12 * scale
        data_dir = Path(config.pipeline.datamanager.dataparser.data)
        test_names = [relname(f) for f in dpo.image_filenames]
        train_names = [relname(f) for f in dm.train_dataset._dataparser_outputs.image_filenames]
        val_names = [relname(f) for f in dm.dataparser.get_dataparser_outputs(split="val").image_filenames]
        rep["test_names"], rep["n_train"], rep["n_test"] = test_names, len(train_names), len(test_names)
        chk["test_names_equal_split_file"] = test_names == split_test
        chk["train_names_equal_split_file"] = train_names == split_train
        chk["val_equals_test"] = val_names == test_names
        tf = json.load(open(os.path.join(cr.WS, str(data_dir), "transforms.json")))
        all_frames = sorted(f["file_path"] for f in tf["frames"])
        chk["train_test_partition_ok"] = not set(train_names) & set(test_names) and sorted(train_names + test_names) == all_frames
        cams = {"train": cams_table(dm.train_dataset.cameras, train_names), "test": cams_table(dm.eval_dataset.cameras, test_names)}
        rep["cameras_summary"] = {k: len(v) for k, v in cams.items()}
        allc = cams["train"] + cams["test"]
        chk["all_cameras_640x480"] = all(c["width"] == tl.INTR["w"] and c["height"] == tl.INTR["h"] for c in allc)
        # exact equality with the plan values as stored by nerfstudio (float32)
        chk["intrinsics_equal_plan"] = all(c[k] == float(np.float32(tl.INTR[k])) for c in allc for k in ("fx", "fy", "cx", "cy"))
        chk["no_distortion"] = all(c["distortion_all_zero"] for c in allc)
        intr = sorted({(c["fx"], c["fy"], c["cx"], c["cy"]) for c in allc})
        rep["distinct_intrinsics"] = [list(x) for x in intr]
        chk["single_intrinsics_set"] = len(intr) == 1

        method_dir = "ours_%d" % step
        rep["method_dir"] = method_dir
        base = os.path.join(a.out, "test", method_dir)
        D = {k: os.path.join(base, k) for k in ("renders", "gt", "depth_m", "alpha")}
        for d in D.values():
            os.makedirs(d)                          # refuse to overwrite an earlier export

        torch.cuda.reset_peak_memory_stats()
        per_view, t0 = [], time.time()
        nonfin = {"rgb": 0, "depth": 0, "alpha": 0}
        loader = dm.fixed_indices_eval_dataloader
        assert len(loader) == len(test_names), (len(loader), len(test_names))
        with torch.no_grad():
            for i, (camera, batch) in enumerate(loader):
                assert int(batch["image_idx"]) == i, ("image_idx", batch["image_idx"], i)
                name, fn = test_names[i], "%05d" % i
                if T is not None:                   # pre-eval alignment hook (plan §6.3)
                    c2w = camera.camera_to_worlds[0].detach().cpu().numpy().astype(np.float64)
                    new = tl.apply_pose_transform(c2w, T)
                    camera.camera_to_worlds[0] = torch.from_numpy(new).to(camera.camera_to_worlds.dtype).to(camera.camera_to_worlds.device)
                outputs = model.get_outputs_for_camera(camera=camera)
                nonfin["rgb"] += int((~torch.isfinite(outputs["rgb"])).sum())          # counted BEFORE the clamp
                nonfin["depth"] += int((~torch.isfinite(outputs["depth"])).sum())
                nonfin["alpha"] += int((~torch.isfinite(outputs["accumulation"])).sum())
                rgb = outputs["rgb"].clamp(0.0, 1.0)
                rp = os.path.join(D["renders"], fn + ".png")
                torchvision.utils.save_image(rgb.permute(2, 0, 1), rp)
                src = os.path.join(cr.WS, str(data_dir), name)
                gp = os.path.join(D["gt"], fn + ".png")
                shutil.copyfile(src, gp)
                srcarr = np.array(Image.open(src))
                cache = batch["image"].cpu().numpy()
                eq_cache = cache.dtype == np.uint8 and cache.shape == srcarr.shape and bool((cache == srcarr).all())
                dep = (outputs["depth"][..., 0].float() / scale).cpu().numpy().astype(np.float32)
                alp = outputs["accumulation"][..., 0].float().cpu().numpy().astype(np.float32)
                np.save(os.path.join(D["depth_m"], fn + ".npy"), dep)
                np.save(os.path.join(D["alpha"], fn + ".npy"), alp)
                rimg = Image.open(rp)
                per_view.append({
                    "i": i, "name": name, "render_size": list(rimg.size), "gt_size": [srcarr.shape[1], srcarr.shape[0]],
                    "gt_sha256_equals_manifest": tl.sha256_file(gp) == src_sha.get(name),
                    "cache_equals_source_png": eq_cache, "depth_shape": list(dep.shape), "alpha_shape": list(alp.shape),
                    "alpha_lt_0.99_frac": round(float((alp < 0.99).mean()), 6), "alpha_lt_0.5_frac": round(float((alp < 0.5).mean()), 6),
                    "depth_finite_frac": round(float(np.isfinite(dep).mean()), 6)})
        torch.cuda.synchronize()
        rep["render_wall_s"] = round(time.time() - t0, 2)
        rep["nonfinite_counts"] = nonfin
        chk["outputs_all_finite"] = all(v == 0 for v in nonfin.values())
        rep["per_view"] = per_view
        for p in [os.path.join(a.out, "names.txt")] + ([a.names_out] if a.names_out else []):
            with open(p, "w") as f:
                f.write("\n".join(test_names) + "\n")
        want = ["%05d" % i for i in range(n_test)]
        chk["n_renders_gt"] = (len(per_view) == n_test and sorted(os.listdir(D["renders"])) == [w + ".png" for w in want]
                               and sorted(os.listdir(D["gt"])) == [w + ".png" for w in want])
        chk["png_sizes_640x480"] = all(p["render_size"] == p["gt_size"] == [tl.INTR["w"], tl.INTR["h"]] for p in per_view)
        chk["gt_bytes_equal_source_manifest"] = all(p["gt_sha256_equals_manifest"] for p in per_view)
        chk["cache_equals_source_png"] = all(p["cache_equals_source_png"] for p in per_view)
        chk["depth_alpha_saved"] = (sorted(os.listdir(D["depth_m"])) == [w + ".npy" for w in want] and sorted(os.listdir(D["alpha"])) == [w + ".npy" for w in want]
                                    and all(p["depth_shape"] == p["alpha_shape"] == [tl.INTR["h"], tl.INTR["w"]] for p in per_view))
        rep["torch"] = {"max_memory_allocated_MiB": round(torch.cuda.max_memory_allocated() / 2 ** 20, 1),
                        "max_memory_reserved_MiB": round(torch.cuda.max_memory_reserved() / 2 ** 20, 1),
                        "note": "peaks reset after eval_setup (rendering loop only)"}
        missing = [k for k in REQUIRED if k not in chk]
        if missing:
            rep["errors"].append("checks not evaluated: %s" % missing)
        ok_all = not missing and all(chk[k] is True for k in REQUIRED)
    except Exception:
        rep["errors"].append(traceback.format_exc()[-4000:])
    rep["ok"] = ok_all
    rep["end_epoch"] = time.time()
    os.makedirs(os.path.dirname(os.path.abspath(a.report)), exist_ok=True)
    with open(a.report, "w") as f:
        json.dump(rep, f, indent=2)
    print(json.dumps({"ok": ok_all, "checks": chk, "errors": rep["errors"], "pose_transform": rep.get("pose_transform", {}).get("kind"),
                      "dataparser_scale": rep.get("dataparser_scale"), "distinct_intrinsics": rep.get("distinct_intrinsics"),
                      "model_state_after_load": rep.get("model_state_after_load")}, indent=2))
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
