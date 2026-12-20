#!/usr/bin/env python
# WP2 copy of /home/ryan/ws/vamr/wp1/scripts/40_depth_metrics.py (sha256 a6075291053907c0e4c4867b70f64ea6c79b15553405a17593482cc958acdb57); only this line 2 was added. WP1/WP2 differences come from the imported WP2 collect_run.py (WS=/home/ryan/ws/vamr/wp2, env nerfstudio_wp2, WP1 split/manifest/raw paths read-only); tests check the rest is byte-identical.
"""Depth metrics on TEST frames only (EXPERIMENT_PLAN §6.2, §12 item 9). Written for this workspace (no file copied).
GT is read from the source TUM depth PNG (cv2 IMREAD_ANYDEPTH / 5000 -> metres), NOT through nerfstudio's DepthDataset, so the
evaluation path is independent of the training path. Rendered depth: depth_m/*.npy exported by 30_render_test.py (already in
metres = scene value / dataparser scale; expected z-depth, not median depth).
Valid pixel = GT > 0 and 0.1 <= GT <= 5.0 m and alpha >= 0.5 and rendered value finite (constants in tum_lib.py, plan §3).
Metrics per frame (frame mean is the primary number) + pixel-pooled values; median GT / median rendered depth recorded next to
them; median_ratio_pooled = median(rendered) / median(GT) over all valid pixels of all test frames (C16 unit detector).
Usage: python scripts/40_depth_metrics.py --export outputs/<run>/unified --render-report logs/train/<run>/render_export.json \
           --out logs/train/<run>/depth_metrics.json            (cwd = workspace root, stdin </dev/null)
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect_run as cr   # noqa: E402
import tum_lib as tl       # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", required=True)
    ap.add_argument("--render-report", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cr.require_root_and_devnull()
    import cv2
    rex = json.load(open(a.render_report))
    method_dir = rex["method_dir"]
    base = os.path.join(a.export, "test", method_dir)
    names = open(os.path.join(a.export, "names.txt")).read().split()
    split_rows = [l.rstrip("\n").split("\t") for l in open(cr.SPLIT_FILE) if l.strip() and not l.startswith("#")]
    split_test = [r[2] for r in split_rows if r[0] == "test"]
    split_train = [r[2] for r in split_rows if r[0] == "train"]
    cm = json.load(open(cr.CONVERT_MANIFEST))
    depth_of = {f["rgb_path"]: f["depth_path"] for f in cm["selected_frames"]}
    depth_sha = {f["rgb_path"]: f["depth_sha256"] for f in cm["selected_frames"]}
    rep = {"export": a.export, "method_dir": method_dir, "date": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "constants": {"depth_min_m": tl.DEPTH_MIN_M, "depth_max_m": tl.DEPTH_MAX_M, "alpha_min": tl.ALPHA_MIN,
                         "depth_png_per_metre": tl.DEPTH_PNG_PER_METRE},
           "rendered_depth_kind": "expected z-depth sum(w z)/sum(w) (gsplat RGB+ED), metres", "per_frame": [], "errors": []}
    pv, pg = [], []
    ok_src = True
    for i, name in enumerate(names):
        dpath = os.path.join(cr.RAW, depth_of[name])
        ok_src &= tl.sha256_file(dpath) == depth_sha[name]
        gt = cv2.imread(dpath, cv2.IMREAD_ANYDEPTH)
        if gt is None or gt.dtype != np.uint16:
            rep["errors"].append("bad GT depth %s" % dpath)
            continue
        gt_m = gt.astype(np.float64) / tl.DEPTH_PNG_PER_METRE
        pred = np.load(os.path.join(base, "depth_m", "%05d.npy" % i)).astype(np.float64)
        alpha = np.load(os.path.join(base, "alpha", "%05d.npy" % i)).astype(np.float64)
        if pred.shape != gt_m.shape or alpha.shape != gt_m.shape:
            rep["errors"].append("shape mismatch frame %d: pred %s alpha %s gt %s" % (i, pred.shape, alpha.shape, gt_m.shape))
            continue
        m = tl.depth_frame_metrics(pred, gt_m, alpha)
        m.update(i=i, name=name, depth_file=depth_of[name])
        rep["per_frame"].append(m)
        v = tl.depth_valid_masks(gt_m, alpha, pred)["valid"]
        pv.append(pred[v])
        pg.append(gt_m[v])
    rep["aggregate"] = agg = tl.depth_aggregate(rep["per_frame"])
    allp = np.concatenate(pv) if pv else np.zeros(0)
    allg = np.concatenate(pg) if pg else np.zeros(0)
    rep["median_pred_pooled_m"] = float(np.median(allp)) if len(allp) else float("nan")
    rep["median_gt_pooled_m"] = float(np.median(allg)) if len(allg) else float("nan")
    rep["median_ratio_pooled"] = rep["median_pred_pooled_m"] / rep["median_gt_pooled_m"] if len(allg) else float("nan")
    rep["names_equal_split_test"] = names == split_test
    rep["names_disjoint_from_train"] = not set(names) & set(split_train)
    rep["gt_depth_sha256_equals_manifest"] = bool(ok_src)
    sc = rex.get("dataparser_scale")
    rep["dataparser_scale"] = sc
    rep["dataparser_scale_consistent"] = sc is not None and abs(float((rex.get("dataparser_transforms_json") or {}).get("scale", -1)) - sc) <= 1e-9 * sc
    rep["ok"] = (not rep["errors"] and len(rep["per_frame"]) == len(split_test) and rep["names_equal_split_test"]
                 and rep["names_disjoint_from_train"] and rep["gt_depth_sha256_equals_manifest"] and rep["dataparser_scale_consistent"])
    with open(a.out, "w") as f:
        json.dump(rep, f, indent=1)
    print(json.dumps({"ok": rep["ok"], "aggregate": agg, "median_ratio_pooled": rep["median_ratio_pooled"],
                      "median_gt_pooled_m": rep["median_gt_pooled_m"], "median_pred_pooled_m": rep["median_pred_pooled_m"],
                      "errors": rep["errors"]}, indent=1))
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
