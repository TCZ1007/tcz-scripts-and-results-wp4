"""E4 explicit map-transform check (GPU; run in s03): render the original map at the query A_b^-1 . G and the map moved
by A_b (centres, orientations, SH rotation; map_transform.py) at G, on 5 val views.

    python -m robust3dgs.v3.exp1_explicit --wp2-root <ws> --run-dir <historical H run> --out-root <exp1 model folder>
        [--branch R]

Branch R (T if R fell back to T, E2).  Views: indices round(linspace(0, n_val - 1, 5)) of the val list (split.json order).
Pass per view (DECISIONS E4, JC10, plan revision V1 of s03): PSNR(render_query vs render_map) >= 60 dB, and the p99.9 of
the per-pixel |dRGB| (largest of the 3 channels) <= 1/255, and on the pixels with accumulation >= 0.5 in both renders and
finite depth in both (the frozen support mask) the p99.9 of |d_q - d_m| / max(d_m, 1e-6) <= 1e-4 (no such pixel -> fail).
p99.9 = numpy.quantile(x, 0.999) with numpy's default linear interpolation.  The per-pixel maxima of the frozen rule (before
V1) are still reported (rgb_max_abs, depth_rel_max, pass_frozen_max_rule) but no longer decide.  Reason for V1 (s03,
before any branch score): the float32 rasterizer flips isolated pixels by more than the frozen maxima even for a 1 um map
translation, while a repeated render and the identity transform are exact (s03_report.md).  Writes <out-root>/eval_v3/val_explicit_<branch>.json; exit 0 only if 5/5 views pass.
Before any rendering every input check of the scorer's prepare() (A files verified, E5 order, ckpt / export hashes, export
vs v2 cameras, norm scale, P00, E4c, ...) must pass, and the scene rotation block of M_s = S_T A S_T^-1 must be within
ROT_BLOCK_TOL of its SO(3) projection (means use M_s exactly, orientations / SH its projection; old T is float32);
otherwise the record lists the failed checks and the exit is 5.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_score as SC
from robust3dgs.v3 import map_transform as MT

RGB_TOL = 1.0 / 255.0
PSNR_MIN_DB = 60.0
DEPTH_REL_TOL = 1e-4
QUANTILE = 0.999                   # plan revision V1 (s03): the RGB and depth bounds apply to the p99.9, not the maximum
RULE = "V1: PSNR >= 60 dB, p99.9 per-pixel |dRGB| <= 1/255, p99.9 depth rel <= 1e-4 (frozen support mask)"
N_VIEWS = 5
ROT_BLOCK_TOL = 1e-6               # sanity bound (not a frozen value): float32 norm.json T; measured 2.7e-9 (fr1), 7.7e-10 (fr3)


def view_indices(n_val: int):
    return [int(x) for x in np.round(np.linspace(0, n_val - 1, N_VIEWS))]


def compare(rgb_q, rgb_m, d_q, d_m, a_q, a_m) -> dict:
    diff = np.abs(rgb_q - rgb_m)
    mse = float((diff ** 2).mean())
    psnr = float("inf") if mse == 0 else 10.0 * math.log10(1.0 / mse)
    m = (a_q >= 0.5) & (a_m >= 0.5) & np.isfinite(d_q) & np.isfinite(d_m)
    rel = float((np.abs(d_q[m] - d_m[m]) / np.maximum(d_m[m], 1e-6)).max()) if m.any() else float("nan")
    pix = diff.max(axis=-1)                                          # per-pixel |dRGB|: largest channel
    relv = np.abs(d_q[m] - d_m[m]) / np.maximum(d_m[m], 1e-6)
    out = {"rgb_max_abs": float(diff.max()), "psnr_db": psnr, "depth_pixels": int(m.sum()), "depth_rel_max": rel,
           "rgb_p999_abs": float(np.quantile(pix, QUANTILE)),
           "depth_rel_p999": float(np.quantile(relv, QUANTILE)) if m.any() else float("nan"),
           "n_pix": int(pix.size), "n_pix_rgb_gt_tol": int((pix > RGB_TOL).sum()),
           "n_depth_rel_gt_tol": int((relv > DEPTH_REL_TOL).sum())}
    out["pass_frozen_max_rule"] = bool(out["rgb_max_abs"] <= RGB_TOL and psnr >= PSNR_MIN_DB and m.any() and rel <= DEPTH_REL_TOL)
    out["pass"] = bool(psnr >= PSNR_MIN_DB and out["rgb_p999_abs"] <= RGB_TOL and m.any() and out["depth_rel_p999"] <= DEPTH_REL_TOL)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--wp2-root", required=True, type=Path)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--out-root", required=True, type=Path)
    ap.add_argument("--branch", default="R", choices=["R", "T"])
    a = ap.parse_args(argv)
    t0 = time.time()
    a.run_dir, a.wp2_root, a.out_root = a.run_dir.resolve(), a.wp2_root.resolve(), a.out_root.resolve()
    a.method, a.split, a.split_json = "H", "val", None
    import json
    meta = json.loads((a.run_dir / "run_meta.json").read_text())
    a.method = meta["method"]
    if a.method == "fixed":
        raise SystemExit("explicit check is for H models (E4)")
    out_dir = a.out_root / "eval_v3"
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        st = SC.prepare(a, t0)
    except (SC.OrderError, SC.SplitOverrideError) as e:             # E5 order etc.: record + exit 5, no render
        SC.write_json(out_dir / ("val_explicit_%s.json" % a.branch), {"run_id": a.run_dir.name, "branch": a.branch,
                                                                      "pass": False, "prep_checks_failed": [type(e).__name__],
                                                                      "error": str(e)})
        print("%s explicit: input check FAIL %s: %s" % (a.run_dir.name, type(e).__name__, e), file=sys.stderr)
        return 5
    b = "T" if (a.branch == "R" and st["rec"]["R_fallback_T"]) else a.branch
    failed = [k for k, v in st["rec"]["checks"].items() if not v["pass"]]
    tf0 = MT.scene_transform(st["A"][b], st["T34"], st["s"])
    if tf0["rot_block_dev_from_SO3"] > ROT_BLOCK_TOL:
        failed.append("scene_rot_block_dev_from_SO3")
    if failed:                                                       # gate: no render on failed inputs
        SC.write_json(out_dir / ("val_explicit_%s.json" % b), {"run_id": a.run_dir.name, "branch": b, "pass": False,
                                                               "prep_checks_failed": failed,
                                                               "rot_block_dev_from_SO3": tf0["rot_block_dev_from_SO3"]})
        print("%s explicit %s: input checks FAIL %s" % (a.run_dir.name, b, failed), file=sys.stderr)
        return 5
    idx = view_indices(len(st["names"]))
    if len(set(idx)) != N_VIEWS:
        raise SystemExit("fewer than %d distinct val views" % N_VIEWS)
    import torch

    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    P.register_method_env()
    os.chdir(str(a.wp2_root))
    config, pipeline, step = load_pipeline(E.find_config(a.run_dir), a.run_dir / "slim.ckpt", "val")
    model, dm = pipeline.model, pipeline.datamanager
    dpo = dm.dataparser.get_dataparser_outputs(split="val")
    dnames = [P.name_key(x) for x in dpo.image_filenames]
    cams = dpo.cameras
    dev = torch.device("cuda")
    s = st["s"]

    def rend(Sq, i):
        cam = cams[dnames.index(st["names"][i]):dnames.index(st["names"][i]) + 1].to(dev)
        cam.camera_to_worlds[0] = torch.from_numpy(Sq[i]).to(cam.camera_to_worlds.dtype).to(dev)
        with torch.no_grad():
            out = model.get_outputs_for_camera(camera=cam)
        f = lambda k: out[k].float().detach().cpu().numpy().astype(np.float64)
        return f("rgb"), f("depth")[..., 0] / s, f("accumulation")[..., 0]

    q = {i: rend(st["S_q"][b], i) for i in idx}
    tf = MT.scene_transform(st["A"][b], st["T34"], s)
    orig = MT.apply_to_model(model, st["A"][b], st["T34"], s)
    try:
        mv = {i: rend(st["S_q"]["U"], i) for i in idx}
    finally:
        MT.restore_model(model, orig)
    views = []
    for i in idx:
        c = compare(q[i][0], mv[i][0], q[i][1], mv[i][1], q[i][2], mv[i][2])
        c.update({"index": i, "view": st["names"][i]})
        views.append(c)
    doc = {"run_id": a.run_dir.name, "branch": b, "requested_branch": a.branch, "views": views,
           "tolerances": {"rgb_p999_abs": RGB_TOL, "psnr_min_db": PSNR_MIN_DB, "depth_rel_p999": DEPTH_REL_TOL,
                          "quantile": QUANTILE}, "rule": RULE,
           "n_pass_frozen_max_rule": sum(v["pass_frozen_max_rule"] for v in views),
           "scene_transform": {"R": tf["R"].tolist(), "t": tf["t"].tolist(), "rot_block_dev_from_SO3": tf["rot_block_dev_from_SO3"]},
           "n_pass": sum(v["pass"] for v in views), "pass": all(v["pass"] for v in views) and len(views) == N_VIEWS,
           "wall_s": round(time.time() - t0, 2), "prep_checks_failed": []}
    SC.write_json(out_dir / ("val_explicit_%s.json" % b), doc)
    print("%s explicit %s: %d/%d views pass" % (a.run_dir.name, b, doc["n_pass"], len(views)))
    return 0 if doc["pass"] else 5


if __name__ == "__main__":
    sys.exit(main())
