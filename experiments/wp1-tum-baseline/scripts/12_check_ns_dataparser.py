#!/usr/bin/env python
"""M0a (EXPERIMENT_PLAN §8 M0a, §12 item 5): run nerfstudio's nerfstudio-data dataparser with exactly the training CLI of
20_run_ns.sh and check split, cameras, depth unit, PLY and image pixels. CPU only, no training, nothing in nerfstudio modified.
Adapted (copied, then changed) from /home/ryan/ws/vamr/nerfstudio/scripts/10_check_ns_dataparser.py
(sha256 d489fb86be6eb40c20f4b03c7e7df70b587f55734c361fbd50225cb01ee6b136); that file is not touched.

Usage (nerfstudio_wp1 env, cwd = workspace root; stdin MUST be /dev/null so a prompt cannot be answered):
  mkdir -p logs/train/M0a_dataparser
  python scripts/12_check_ns_dataparser.py --out logs/train/M0a_dataparser </dev/null 2>&1 | tee logs/train/M0a_dataparser/check.log

Depth unit check (F3): for 3 test frames, DepthDatasetWP1 (the B1 dataset class, loaded from scripts/ns_wp1_plugin without
installing it) get_metadata()["depth_image"] / dataparser_scale must equal PNG/5000 on the in-range pixels (relative error
< 1e-5) and be 0 elsewhere. NEGATIVE CONTROL: the same check with --depth-unit-scale-factor 0.001 (nerfstudio's default) must
FAIL; if it passes the check has no discriminating power and M0a fails.
Outputs: <out>/dataparser.json, <out>/{train,test}_names.txt. Exit 0 iff all checks pass.
"""
import argparse
import io
import json
import os
import sys
import time
import traceback
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ns_wp1_plugin"))     # plugin source, NOT installed (plan §7: install after B0/B0b)
import collect_run as cr   # noqa: E402
import tum_lib as tl       # noqa: E402

RUN = "M0a_dataparser"
DP_ARGS = cr.DP_ARGS                                            # identical to 20_run_ns.sh (offline test checks this)
TRAIN_ARGS = ["splatfacto", "--vis", "tensorboard", "--output-dir", "outputs", "--experiment-name", RUN, "--timestamp", "run"]
UNIT_REL_TOL = 1e-5                                             # plan §8 M0a
UNIT_NEG_MIN_REL_ERR = 0.5                                      # negative control must be off by far more than this (expected 4.0 = 5x)
REQUIRED_CHECKS = {
    "no_prompt_text", "counts_equal_split_file", "test_names_equal_split_file_in_order", "train_names_equal_split_file_in_order",
    "val_equals_test", "all_cameras_640x480", "intrinsics_equal_plan", "no_distortion_perspective", "depth_unit_scale_factor_is_2e-4",
    "depth_files_match_conversion", "scale_same_for_all_splits", "ply_points_loaded_equal_file", "ply_colors_within_1_level",
    "image_tensors_equal_pil_decode_all_frames", "depth_unit_check_pass", "depth_unit_negative_control_detected",
    "preflight_clean", "nothing_written_pre_post_identical"}
PLY_COLOR_MAX_LEVEL_DIFF = 1                                    # plan §8 M0a: (colors*255).astype(uint8) truncation
PROMPT_PATTERNS = ("Would you like", "Confirm", "[y/n]", "(y/n)")


def build_dataparser(args):
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion
    config = tyro.cli(AnnotatedBaseConfigUnion, args=args)
    dm_cfg = config.pipeline.datamanager
    if dm_cfg.data is not None:                                  # = FullImageDatamanager.__init__
        dm_cfg.dataparser.data = Path(dm_cfg.data)
    return config, dm_cfg.dataparser, dm_cfg.dataparser.setup()


def unit_check(dp_outputs_test, frame_idx, depth_of):
    """-> list of per-frame dicts with max relative error on in-range pixels and the out-of-range zero check"""
    import cv2
    import numpy as np
    from ns_wp1_plugin.depth_dataset import DepthDatasetWP1
    ds = DepthDatasetWP1(dp_outputs_test)
    scale = float(dp_outputs_test.dataparser_scale)
    out = []
    for i in frame_idx:
        d = ds.get_metadata({"image_idx": i})["depth_image"][..., 0].numpy().astype(np.float64)
        name = tl_rel(dp_outputs_test.image_filenames[i])
        png = cv2.imread(os.path.join(cr.RAW, depth_of[name]), cv2.IMREAD_ANYDEPTH).astype(np.float64)
        gt = png / tl.DEPTH_PNG_PER_METRE
        inr = (gt >= tl.DEPTH_MIN_M) & (gt <= tl.DEPTH_MAX_M)
        got_m = d / scale
        rel = np.abs(got_m[inr] - gt[inr]) / gt[inr]
        out.append({"i": i, "name": name, "depth_file": str(ds.depth_filenames[i]), "n_in_range": int(inr.sum()),
                    "max_rel_err_in_range": float(rel.max()) if rel.size else float("nan"),
                    "median_ratio_in_range": float(np.median(got_m[inr] / gt[inr])) if rel.size else float("nan"),
                    "out_of_range_all_zero": bool((d[~inr] == 0).all()), "n_zeroed_in_range": int((d[inr] == 0).sum())})
    return out


def tl_rel(p):
    q = Path(p)
    return q.parent.name + "/" + q.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cr.require_root_and_devnull()
    os.makedirs(a.out, exist_ok=True)
    rep = {"run": RUN, "argv": TRAIN_ARGS + DP_ARGS, "cwd": os.getcwd(), "start_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "checks": {}, "errors": []}
    chk = rep["checks"]
    man, cm = cr.read_json(cr.MANIFEST), cr.read_json(cr.CONVERT_MANIFEST)
    pre = cr.snapshot()
    rep["snapshot_pre_errors"] = cr.snapshot_errors(pre, man, cm)
    captured = io.StringIO()
    try:
        import numpy as np
        from PIL import Image
        from nerfstudio.data.datasets.base_dataset import InputDataset
        split_rows = [l.rstrip("\n").split("\t") for l in open(cr.SPLIT_FILE) if l.strip() and not l.startswith("#")]
        split_test = [r[2] for r in split_rows if r[0] == "test"]
        split_train = [r[2] for r in split_rows if r[0] == "train"]
        depth_of = {f["rgb_path"]: f["depth_path"] for f in cm["selected_frames"]}

        with redirect_stdout(captured), redirect_stderr(captured):     # config build + dataparser setup also captured
            config, dpc, dp = build_dataparser(TRAIN_ARGS + DP_ARGS)
        rep["dataparser_config"] = {"type": type(dpc).__name__, "data": str(dpc.data), "downscale_factor": dpc.downscale_factor,
                                    "depth_unit_scale_factor": dpc.depth_unit_scale_factor, "eval_mode": dpc.eval_mode,
                                    "load_3D_points": dpc.load_3D_points, "auto_scale_poses": dpc.auto_scale_poses,
                                    "orientation_method": dpc.orientation_method, "center_method": dpc.center_method}
        t0 = time.time()
        with redirect_stdout(captured), redirect_stderr(captured):     # a prompt on either stream is visible to the check
            out = {s: dp.get_dataparser_outputs(split=s) for s in ("train", "test", "val")}
        rep["dataparser_wall_s"] = round(time.time() - t0, 2)
        full_out = captured.getvalue()
        rep["dataparser_stdout"] = full_out[-5000:]                    # tail stored in the report; the check uses everything
        rep["dataparser_output_chars"] = len(full_out)
        names = {s: [tl_rel(f) for f in o.image_filenames] for s, o in out.items()}
        for s in ("train", "test"):
            with open(os.path.join(a.out, "%s_names.txt" % s), "w") as f:
                f.write("\n".join(names[s]) + "\n")
        rep["n_train"], rep["n_test"] = len(names["train"]), len(names["test"])
        chk["no_prompt_text"] = not any(p in full_out for p in PROMPT_PATTERNS)
        chk["counts_equal_split_file"] = rep["n_train"] == len(split_train) and rep["n_test"] == len(split_test)
        chk["test_names_equal_split_file_in_order"] = names["test"] == split_test
        chk["train_names_equal_split_file_in_order"] = names["train"] == split_train
        chk["val_equals_test"] = names["val"] == names["test"]
        cams = []
        for s in ("train", "test"):
            c = out[s].cameras
            for i in range(c.shape[0]):
                cams.append({"w": int(c.width[i]), "h": int(c.height[i]), "fx": float(c.fx[i]), "fy": float(c.fy[i]),
                             "cx": float(c.cx[i]), "cy": float(c.cy[i]), "type": int(c.camera_type[i]),
                             "dist0": bool(c.distortion_params is None or float(c.distortion_params[i].abs().max()) == 0.0)})
        chk["all_cameras_640x480"] = all(c["w"] == tl.INTR["w"] and c["h"] == tl.INTR["h"] for c in cams)
        # exact equality with the plan values as stored by nerfstudio (float32)
        chk["intrinsics_equal_plan"] = all(c[k] == float(np.float32(tl.INTR[k])) for c in cams for k in ("fx", "fy", "cx", "cy"))
        chk["no_distortion_perspective"] = all(c["dist0"] and c["type"] == 1 for c in cams)
        rep["distinct_intrinsics"] = sorted({(c["fx"], c["fy"], c["cx"], c["cy"]) for c in cams})
        md = out["train"].metadata
        chk["depth_unit_scale_factor_is_2e-4"] = md["depth_unit_scale_factor"] == tl.DEPTH_UNIT_SCALE_FACTOR
        dfn = {s: [str(p) for p in (out[s].metadata.get("depth_filenames") or [])] for s in ("train", "test")}
        chk["depth_files_match_conversion"] = all(
            len(dfn[s]) == len(names[s]) and all(Path(p).parent.name + "/" + Path(p).name == depth_of[n] for p, n in zip(dfn[s], names[s]))
            for s in ("train", "test"))
        scale = float(out["train"].dataparser_scale)
        rep["dataparser_scale"] = scale
        rep["dataparser_transform"] = out["train"].dataparser_transform.tolist()
        chk["scale_same_for_all_splits"] = all(float(out[s].dataparser_scale) == scale for s in out)
        # PLY as loaded by nerfstudio vs the file
        xyz_f, rgb_f = tl.read_ply(os.path.join(cr.NS_DIR, "init_points_A.ply"))
        pts, cols = md.get("points3D_xyz"), md.get("points3D_rgb")
        rep["ply"] = {"n_file": int(len(xyz_f)), "n_loaded": None if pts is None else int(pts.shape[0])}
        if pts is not None:
            Tm = out["train"].dataparser_transform.numpy().astype(np.float64)
            mine = (np.c_[xyz_f.astype(np.float64), np.ones(len(xyz_f))] @ Tm.T) * scale
            dc = np.abs(cols.numpy().astype(int) - rgb_f.astype(int))
            rep["ply"].update(max_color_level_diff=int(dc.max()), frac_color_values_differing=float((dc > 0).mean()),
                              max_xyz_err_vs_own_transform_scene_units=float(np.abs(mine - pts.numpy()).max()))
        chk["ply_points_loaded_equal_file"] = pts is not None and rep["ply"]["n_loaded"] == rep["ply"]["n_file"] > 0
        chk["ply_colors_within_1_level"] = pts is not None and rep["ply"]["max_color_level_diff"] <= PLY_COLOR_MAX_LEVEL_DIFF
        # image tensors == PIL decode of the source PNG (all train + test frames)
        bad = []
        for s in ("train", "test"):
            ds = InputDataset(out[s])
            for i, n in enumerate(names[s]):
                img = ds.get_image_uint8(i).numpy()
                src = np.array(Image.open(os.path.join(cr.RAW, n)))
                if not (img.dtype == np.uint8 and img.shape == src.shape and (img == src).all()):
                    bad.append(n)
        rep["n_image_mismatch"] = len(bad)
        chk["image_tensors_equal_pil_decode_all_frames"] = not bad
        # depth unit check + negative control (F3)
        nt = len(names["test"])
        idx = [0, nt // 2, nt - 1]
        pos = unit_check(out["test"], idx, depth_of)
        rep["unit_check"] = pos
        chk["depth_unit_check_pass"] = all(p["n_in_range"] > 0 and p["max_rel_err_in_range"] < UNIT_REL_TOL and p["out_of_range_all_zero"]
                                           and p["n_zeroed_in_range"] == 0 for p in pos)
        neg_args = [x if x != "0.0002" else "0.001" for x in DP_ARGS]
        assert neg_args != DP_ARGS
        cap_n = io.StringIO()
        with redirect_stdout(cap_n), redirect_stderr(cap_n):
            _, dpc_n, dp_n = build_dataparser(TRAIN_ARGS + neg_args)
            out_n = dp_n.get_dataparser_outputs(split="test")
        chk["no_prompt_text"] = chk["no_prompt_text"] and not any(p in cap_n.getvalue() for p in PROMPT_PATTERNS)
        neg = unit_check(out_n, idx, depth_of)
        rep["unit_check_negative_control_1e-3"] = {"depth_unit_scale_factor": dpc_n.depth_unit_scale_factor, "frames": neg}
        neg_fails = [not (p["max_rel_err_in_range"] < UNIT_REL_TOL and p["out_of_range_all_zero"] and p["n_zeroed_in_range"] == 0) for p in neg]
        chk["depth_unit_negative_control_detected"] = all(neg_fails) and all(
            (p["max_rel_err_in_range"] >= UNIT_NEG_MIN_REL_ERR or p["n_zeroed_in_range"] > 0) for p in neg)
    except SystemExit as e:
        rep["errors"].append("SystemExit(%r) — dataparser exited (prompt?)" % (e.code,))
        rep["dataparser_stdout"] = captured.getvalue()[-5000:]
    except Exception:
        rep["errors"].append(traceback.format_exc()[-4000:])
        rep["dataparser_stdout"] = captured.getvalue()[-5000:]

    post = cr.snapshot()
    rep["snapshot_pre"], rep["snapshot_post"] = pre, post
    rep["snapshot_post_errors"] = cr.snapshot_errors(post, man, cm)
    rep["snapshot_pre_post_diff"] = cr.snapshot_diff(pre, post)
    chk["preflight_clean"] = not rep["snapshot_pre_errors"]
    chk["nothing_written_pre_post_identical"] = not rep["snapshot_pre_post_diff"] and not rep["snapshot_post_errors"]
    rep["missing_checks"] = sorted(REQUIRED_CHECKS - set(chk))
    rep["unexpected_checks"] = sorted(set(chk) - REQUIRED_CHECKS)
    rep["ok"] = set(chk) == REQUIRED_CHECKS and all(v is True for v in chk.values()) and not rep["errors"]
    rep["end_iso"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    cr.write_json(os.path.join(a.out, "dataparser.json"), rep)
    sys.stdout.write(rep.get("dataparser_stdout", ""))
    print(json.dumps({"ok": rep["ok"], "checks": chk, "errors": rep["errors"], "n_train": rep.get("n_train"), "n_test": rep.get("n_test"),
                      "dataparser_scale": rep.get("dataparser_scale"), "ply": rep.get("ply"),
                      "unit_check": rep.get("unit_check"), "negative": rep.get("unit_check_negative_control_1e-3"),
                      "snapshot_pre_post_diff": rep["snapshot_pre_post_diff"]}, indent=2, default=str))
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
