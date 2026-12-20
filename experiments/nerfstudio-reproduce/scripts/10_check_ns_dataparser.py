#!/usr/bin/env python
"""M0a (EXPERIMENT_PLAN §7 B0): run nerfstudio's colmap dataparser with exactly the training CLI and check
D2 option A, the split and the cameras. CPU only, no training, nothing in nerfstudio is modified.

Usage (nerfstudio env, cwd = workspace root; stdin MUST be /dev/null so a downscale prompt cannot be answered):
  mkdir -p logs/train/M0a_dataparser
  python scripts/10_check_ns_dataparser.py --out logs/train/M0a_dataparser </dev/null 2>&1 \
      | tee logs/train/M0a_dataparser/check.log

The TrainerConfig is built by tyro from the same argument list 20_run_ns.sh gives ns-train (minus nothing),
then the dataparser is set up the way FullImageDatamanager.__init__ does it (datamanager.data -> dataparser.data,
dataparser_config.setup()) and get_dataparser_outputs("train") / ("test") are called.
Pass criteria (plan): no interactive prompt and no file written (data digest, images/ + sparse/ stat digests,
truck_ns entries identical before/after); 219 train / 32 test; test names == SPLIT file line by line; every
camera 979x546 without distortion; every image file the dataparser points to has the camera's size.
Also writes the measured version of the plan §3 intrinsics table (nerfstudio vs official-3DGS-equivalent).
Outputs: <out>/dataparser.json, <out>/intrinsics_table.md, <out>/{train,test}_names.txt. Exit 0 iff all pass.
"""
import argparse
import io
import json
import os
import sys
import time
import traceback
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collect_run as cr   # noqa: E402  (snapshot/digest helpers; importing has no side effects)

RUN = "M0a_dataparser"
# identical to the dataparser part of the ns-train command in 20_run_ns.sh (keep in sync)
DP_ARGS = ["colmap", "--data", "data/truck_ns", "--colmap-path", "sparse/0",
           "--downscale-factor", "2", "--downscale-rounding-mode", "ceil"]
TRAIN_ARGS = ["splatfacto", "--vis", "tensorboard", "--output-dir", "outputs", "--experiment-name", RUN,
              "--timestamp", "run"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cr.require_root_and_devnull()              # before any nerfstudio code runs
    os.makedirs(a.out, exist_ok=True)
    rep = {"run": RUN, "argv": TRAIN_ARGS + DP_ARGS, "cwd": os.getcwd(), "stdin_isatty": sys.stdin.isatty(),
           "start_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "checks": {}, "errors": []}
    chk = rep["checks"]
    chk["cwd_is_workspace_root"] = os.path.abspath(os.getcwd()) == cr.WS
    chk["stdin_is_devnull"] = cr.stdin_is_devnull()
    man = cr.read_json(cr.MANIFEST)
    pre = cr.snapshot()
    rep["snapshot_pre_errors"] = cr.snapshot_errors(pre, man)
    captured = io.StringIO()
    try:
        import tyro
        import torch
        from PIL import Image
        from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion
        from nerfstudio.data.utils.colmap_parsing_utils import read_cameras_binary

        config = tyro.cli(AnnotatedBaseConfigUnion, args=TRAIN_ARGS + DP_ARGS)
        dm_cfg = config.pipeline.datamanager
        if dm_cfg.data is not None:                       # = FullImageDatamanager.__init__
            dm_cfg.dataparser.data = Path(dm_cfg.data)
        dpc = dm_cfg.dataparser
        rep["dataparser_config"] = {
            "type": type(dpc).__name__, "data": str(dpc.data), "colmap_path": str(dpc.colmap_path),
            "images_path": str(dpc.images_path), "downscale_factor": dpc.downscale_factor,
            "downscale_rounding_mode": dpc.downscale_rounding_mode, "eval_mode": dpc.eval_mode,
            "eval_interval": dpc.eval_interval, "load_3D_points": dpc.load_3D_points,
            "auto_scale_poses": dpc.auto_scale_poses, "orientation_method": dpc.orientation_method,
            "center_method": dpc.center_method}
        dp = dpc.setup()
        t0 = time.time()
        # the dataparser prints via rich CONSOLE; capture stdout too so a prompt would be visible in the report
        with redirect_stdout(captured):
            out = {s: dp.get_dataparser_outputs(split=s) for s in ("train", "test")}
        rep["dataparser_wall_s"] = round(time.time() - t0, 2)
        rep["dataparser_stdout"] = captured.getvalue()[-5000:]
        rep["downscale_factor_used"] = int(dp._downscale_factor)

        names, cams = {}, {}
        for s, o in out.items():
            names[s] = [Path(f).name for f in o.image_filenames]
            rep["%s_image_dirs" % s] = sorted({str(Path(f).parent) for f in o.image_filenames})
            c = o.cameras
            cams[s] = [{"name": names[s][i], "width": int(c.width[i].item()), "height": int(c.height[i].item()),
                        "fx": float(c.fx[i].item()), "fy": float(c.fy[i].item()), "cx": float(c.cx[i].item()),
                        "cy": float(c.cy[i].item()),
                        "distortion_all_zero": bool(c.distortion_params is None or float(c.distortion_params[i].abs().max()) == 0.0),
                        "file_size": list(Image.open(o.image_filenames[i]).size)}
                       for i in range(c.shape[0])]
            with open(os.path.join(a.out, "%s_names.txt" % s), "w") as f:
                f.write("\n".join(names[s]) + "\n")
        rep["n_train"], rep["n_test"] = len(names["train"]), len(names["test"])
        rep["test_names"] = names["test"]
        rep["cameras"] = cams
        ref = [l.strip() for l in open(cr.SPLIT_REF) if l.strip()]
        chk["train_219_test_32"] = rep["n_train"] == cr.N_IMAGES - cr.N_TEST and rep["n_test"] == cr.N_TEST
        chk["test_names_equal_split_ref"] = names["test"] == ref
        chk["train_test_disjoint_cover_all"] = (not set(names["train"]) & set(names["test"]) and
                                                sorted(names["train"] + names["test"]) == sorted(os.listdir(cr.TRUCK + "/images")))
        chk["images_read_via_images_2"] = all(d.endswith("data/truck_ns/images_2") for s in out for d in rep["%s_image_dirs" % s])
        allc = cams["train"] + cams["test"]
        chk["all_cameras_979x546"] = all(c["width"] == cr.IMG_W and c["height"] == cr.IMG_H for c in allc)
        chk["file_size_equals_camera_size"] = all(c["file_size"] == [c["width"], c["height"]] for c in allc)
        chk["no_distortion"] = all(c["distortion_all_zero"] for c in allc)
        intr = sorted({(c["fx"], c["fy"], c["cx"], c["cy"]) for c in allc})
        rep["distinct_intrinsics"] = [list(x) for x in intr]
        chk["single_intrinsics_set"] = len(intr) == 1
        chk["no_prompt_text"] = not any(p in rep["dataparser_stdout"] for p in cr.PROMPT_PATTERNS)

        # measured version of plan §3 table
        cb = read_cameras_binary(Path(cr.TRUCK) / "sparse/0/cameras.bin")
        assert len(cb) == 1, "expected one COLMAP camera"
        c0 = next(iter(cb.values()))
        W0, H0 = int(c0.width), int(c0.height)
        fx0, fy0, cx0, cy0 = (float(x) for x in c0.params[:4])
        rep["colmap_camera"] = {"model": c0.model, "width": W0, "height": H0, "params": [float(x) for x in c0.params]}
        ns = dict(zip(("fx", "fy", "cx", "cy"), intr[0])) if intr else {}
        official = {"fx": fx0 * cr.IMG_W / W0, "fy": fy0 * cr.IMG_H / H0, "cx": cr.IMG_W / 2.0, "cy": cr.IMG_H / 2.0}
        rows = []
        for k in ("fx", "fy", "cx", "cy"):
            d = ns.get(k, float("nan")) - official[k]
            rel = ("%+.3f%%" % (100 * d / official[k])) if k in ("fx", "fy") else ("%+.3f px" % d)
            rows.append((k, ns.get(k), official[k], rel))
        rep["intrinsics_table"] = [{"param": r[0], "nerfstudio": r[1], "official_equiv": r[2], "diff": r[3]} for r in rows]
        with open(os.path.join(a.out, "intrinsics_table.md"), "w") as f:
            f.write("COLMAP camera %s %dx%d params %s; images %dx%d\n\n" % (c0.model, W0, H0, list(c0.params), cr.IMG_W, cr.IMG_H))
            f.write("| | nerfstudio (D2-A, measured) | official 3DGS equivalent at render time | diff |\n|---|---|---|---|\n")
            for k, v, o, rel in rows:
                f.write("| %s | %.4f | %.4f | %s |\n" % (k, v, o, rel))
            f.write("\nofficial equivalent: fx*979/%d, fy*546/%d (focal2fov with COLMAP size, rendered at image size); "
                    "principal point at the image centre (official projection matrix).\n" % (W0, H0))
    except SystemExit as e:                    # e.g. Confirm.ask hit EOF on stdin -> sys.exit(1)
        rep["errors"].append("SystemExit(%r) — dataparser exited (prompt?)" % (e.code,))
        rep["dataparser_stdout"] = captured.getvalue()[-5000:]
    except Exception:
        rep["errors"].append(traceback.format_exc()[-4000:])
        rep["dataparser_stdout"] = captured.getvalue()[-5000:]

    post = cr.snapshot()
    rep["snapshot_pre"], rep["snapshot_post"] = pre, post
    rep["snapshot_post_errors"] = cr.snapshot_errors(post, man)
    rep["snapshot_pre_post_diff"] = cr.snapshot_diff(pre, post)
    chk["preflight_clean"] = not rep["snapshot_pre_errors"]
    chk["nothing_written_pre_post_identical"] = not rep["snapshot_pre_post_diff"] and not rep["snapshot_post_errors"]
    rep["ok"] = all(chk.values()) and not rep["errors"] and len(chk) >= 13
    rep["end_iso"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    cr.write_json(os.path.join(a.out, "dataparser.json"), rep)
    sys.stdout.write(rep.get("dataparser_stdout", ""))
    print(json.dumps({"ok": rep["ok"], "checks": chk, "errors": rep["errors"], "n_train": rep.get("n_train"),
                      "n_test": rep.get("n_test"), "distinct_intrinsics": rep.get("distinct_intrinsics"),
                      "intrinsics_table": rep.get("intrinsics_table"),
                      "snapshot_pre_post_diff": rep["snapshot_pre_post_diff"]}, indent=2))
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
