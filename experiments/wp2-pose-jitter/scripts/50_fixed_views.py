#!/usr/bin/env python
"""Fixed-test-view export for the artifact grid (EXPERIMENT_PLAN §9, frozen; §13 item 6). Written for this workspace. CPU only:
uses the files the unified export already wrote (no rendering, no GPU).

For V-mid (test index 7, rgb/1341848000.426772.png), V-near (12, rgb/1341848014.234751.png), V-far (1, rgb/1341847983.570684.png):
  <out>/fixed_views/<tag>_render.png        byte copy of unified/test/ours_<step>/renders/<i>.png
  <out>/fixed_views/<tag>_depth_err.png     |d_pred - d_gt| in metres, fixed colour scale 0-0.5 m (viridis, > 0.5 saturates),
                                            invalid pixels (GT invalid, out of range, alpha < 0.5, non-finite) grey (128,128,128)
  <out>/fixed_views/<tag>_depth_err.npy     float32 |d_pred - d_gt| (metres), NaN at invalid pixels
  <logdir>/fixed_views.json                 per view: name, index, sha256 of the files, unified PSNR/SSIM/LPIPS (per_view.json),
                                            depth L1 and valid fraction (depth_metrics.json per_frame), recomputed L1 cross-check
GT depth = source TUM PNG / 5000 (WP1 raw, read-only), validity = tum_lib.depth_valid_masks (same as 40_depth_metrics.py).
Usage (cwd = /home/ryan/ws/vamr/wp2, stdin </dev/null):
  python scripts/50_fixed_views.py --export outputs/<run>/unified --render-report logs/train/<run>/render_export.json \
      --depth-report logs/train/<run>/depth_metrics.json --out outputs/<run>/fixed_views --report logs/train/<run>/fixed_views.json
"""
import argparse
import json
import os
import shutil
import sys
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import tum_lib as tl  # noqa: E402

VIEWS = (("V-mid", 7, "rgb/1341848000.426772.png"), ("V-near", 12, "rgb/1341848014.234751.png"),
         ("V-far", 1, "rgb/1341847983.570684.png"))                          # plan §9
ERR_MAX_M = 0.5
GREY = (128, 128, 128)
L1_CROSSCHECK_TOL = 1e-6


def colorize(err, valid):
    """err [H,W] metres, valid bool -> uint8 [H,W,3]: viridis on clip(err/0.5, 0, 1), grey where invalid"""
    from matplotlib import cm
    x = np.clip(np.where(valid, err, 0.0) / ERR_MAX_M, 0.0, 1.0)
    rgb = (cm.get_cmap("viridis")(x)[..., :3] * 255.0 + 0.5).astype(np.uint8)
    rgb[~valid] = GREY
    return rgb


def export_view(i, name, base, gt_depth_path, out_dir, tag):
    import cv2
    from PIL import Image
    pred = np.load(os.path.join(base, "depth_m", "%05d.npy" % i)).astype(np.float64)
    alpha = np.load(os.path.join(base, "alpha", "%05d.npy" % i)).astype(np.float64)
    gt = cv2.imread(gt_depth_path, cv2.IMREAD_ANYDEPTH)
    if gt is None or gt.dtype != np.uint16:
        raise RuntimeError("bad GT depth " + gt_depth_path)
    gt_m = gt.astype(np.float64) / tl.DEPTH_PNG_PER_METRE
    valid = tl.depth_valid_masks(gt_m, alpha, pred)["valid"]
    err = np.abs(pred - gt_m)
    err_out = np.where(valid, err, np.nan).astype(np.float32)
    src_png = os.path.join(base, "renders", "%05d.png" % i)
    files = {"render": os.path.join(out_dir, tag + "_render.png"), "depth_err_png": os.path.join(out_dir, tag + "_depth_err.png"),
             "depth_err_npy": os.path.join(out_dir, tag + "_depth_err.npy")}
    shutil.copyfile(src_png, files["render"])
    Image.fromarray(colorize(err, valid)).save(files["depth_err_png"])
    np.save(files["depth_err_npy"], err_out)
    return {"files": {k: os.path.relpath(v) for k, v in files.items()},
            "sha256": {k: tl.sha256_file(v) for k, v in files.items()},
            "render_sha256_equals_source": tl.sha256_file(files["render"]) == tl.sha256_file(src_png),
            "recomputed_L1_m": float(err[valid].mean()) if valid.any() else float("nan"),
            "recomputed_valid_frac": float(valid.mean())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", required=True)
    ap.add_argument("--render-report", required=True)
    ap.add_argument("--depth-report", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--raw", default=None, help="TUM raw dir (default: WP1 raw via collect_run); offline tests only")
    ap.add_argument("--depth-map-json", default=None, help="offline tests only: {rgb_path: depth_path}")
    a = ap.parse_args()
    rep = {"date": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "views": [], "errors": [], "colour_scale_m": [0.0, ERR_MAX_M],
           "invalid_colour": GREY, "definition": "plan §9: |d_pred - d_gt|, invalid = GT invalid / out of range / alpha < 0.5 / non-finite"}
    ok = False
    try:
        if a.raw is None:
            import collect_run as cr
            raw = cr.RAW
            depth_of = {f["rgb_path"]: f["depth_path"] for f in json.load(open(cr.CONVERT_MANIFEST))["selected_frames"]}
        else:
            raw, depth_of = a.raw, json.load(open(a.depth_map_json))
        rex = json.load(open(a.render_report))
        dm = json.load(open(a.depth_report))
        method = rex["method_dir"]
        base = os.path.join(a.export, "test", method)
        names = open(os.path.join(a.export, "names.txt")).read().split()
        pv = json.load(open(os.path.join(a.export, "per_view.json")))[method]
        per_frame = {f["i"]: f for f in dm["per_frame"]}
        os.makedirs(a.out)                                   # refuse to overwrite
        good = True
        for tag, i, want in VIEWS:
            v = {"tag": tag, "index": i, "expected_name": want, "name": names[i] if i < len(names) else None}
            v["name_ok"] = v["name"] == want
            if v["name_ok"]:
                v.update(export_view(i, want, base, os.path.join(raw, depth_of[want]), a.out, tag))
                key = "%05d.png" % i
                v["unified"] = {k: pv[k][key] for k in ("PSNR", "SSIM", "LPIPS")}
                f = per_frame.get(i) or {}
                v["depth_L1_m"], v["valid_frac"] = f.get("L1"), f.get("frac_valid")
                v["depth_metrics_name_ok"] = f.get("name") == want
                l1 = v["recomputed_L1_m"]
                v["L1_crosscheck_ok"] = (f.get("all_invalid") is True and not np.isfinite(l1)) or \
                    (f.get("L1") is not None and np.isfinite(l1) and abs(l1 - f["L1"]) <= L1_CROSSCHECK_TOL)
                good &= v["render_sha256_equals_source"] and v["depth_metrics_name_ok"] and v["L1_crosscheck_ok"]
            else:
                good = False
            rep["views"].append(v)
        ok = bool(good)
    except Exception:
        rep["errors"].append(traceback.format_exc()[-3000:])
    rep["ok"] = ok and not rep["errors"]
    os.makedirs(os.path.dirname(os.path.abspath(a.report)), exist_ok=True)
    with open(a.report, "w") as f:
        json.dump(rep, f, indent=1)
    print(json.dumps({"ok": rep["ok"], "views": [(v["tag"], v.get("name_ok"), v.get("unified"), v.get("depth_L1_m")) for v in rep["views"]],
                      "errors": rep["errors"]}, indent=1))
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
