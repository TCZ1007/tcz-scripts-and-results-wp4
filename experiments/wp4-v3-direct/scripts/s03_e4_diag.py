"""s03 diagnostic of the failed E4 explicit check (no bundle change, no score used): why do query-transform and explicit
map-transform renders differ by more than the frozen per-pixel bounds while PSNR is 72-110 dB?

    python s03_e4_diag.py <run_id> [...]   -> outputs/exp1/checks/e4_diag/<run_id>.json

Per model (the 6 E4 models), on the same 5 val views as exp1_explicit:
  base      : A = A_R (the check itself, recomputed) with distributions instead of maxima;
  repeat    : the query render done twice (determinism of the renderer);
  identity  : A = I through the same map-transform code path (cast float64 -> float32 round trip);
  trans_only: A = (I, t of A_R): no rotation, so quaternions and SH are untouched; only the means move;
  tiny_trans: A = (I, (1e-6, 0, 0) m): float32 position round-off only;
  rot_only  : A = (R of A_R, 0).
For each: max |dRGB|, fraction of pixels with any channel > 1/255, p99.9 |dRGB|, PSNR, depth relative difference on
pixels with accumulation >= 0.5 in both (max, p99, p99.9, fraction > 1e-4), and the worst depth pixel's accumulation and
3x3 depth range in the map render (edge indicator).  Uses only bundle functions; renders like exp1_explicit."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from s03_common import CHECKS, WP2, inventory, model_dir, split_json, write_json


def stats(rgb_q, rgb_m, d_q, d_m, a_q, a_m):
    diff = np.abs(rgb_q - rgb_m)
    pix = diff.max(-1)
    mse = float((diff ** 2).mean())
    m = (a_q >= 0.5) & (a_m >= 0.5) & np.isfinite(d_q) & np.isfinite(d_m)
    rel = np.abs(d_q - d_m) / np.maximum(d_m, 1e-6)
    r = rel[m]
    out = {"rgb_max_abs_x255": float(pix.max() * 255), "frac_pix_gt_1_255": float((pix > 1 / 255).mean()),
           "n_pix_gt_1_255": int((pix > 1 / 255).sum()), "rgb_p999_x255": float(np.quantile(pix, 0.999) * 255),
           "psnr_db": float("inf") if mse == 0 else float(10 * np.log10(1 / mse)), "depth_pixels": int(m.sum())}
    if m.any():
        out.update({"depth_rel_max": float(r.max()), "depth_rel_p99": float(np.quantile(r, 0.99)),
                    "depth_rel_p999": float(np.quantile(r, 0.999)), "frac_depth_rel_gt_1e-4": float((r > 1e-4).mean()),
                    "n_depth_rel_gt_1e-4": int((r > 1e-4).sum())})
        relm = np.where(m, rel, -1)
        i, j = np.unravel_index(np.argmax(relm), relm.shape)
        win = d_m[max(i - 1, 0):i + 2, max(j - 1, 0):j + 2]
        out["worst_depth_pixel"] = {"ij": [int(i), int(j)], "acc_map": float(a_m[i, j]), "acc_query": float(a_q[i, j]),
                                    "depth_map_m": float(d_m[i, j]), "nbhd_depth_range_m": float(np.nanmax(win) - np.nanmin(win))}
        # pixels with low accumulation margin or depth edge vs the rest
        edge = np.zeros_like(m)
        dd = np.nan_to_num(d_m)
        g = np.zeros_like(dd)
        g[1:-1, 1:-1] = np.maximum.reduce([np.abs(dd[1:-1, 1:-1] - dd[:-2, 1:-1]), np.abs(dd[1:-1, 1:-1] - dd[2:, 1:-1]),
                                           np.abs(dd[1:-1, 1:-1] - dd[1:-1, :-2]), np.abs(dd[1:-1, 1:-1] - dd[1:-1, 2:])])
        edge = g > 0.02 * np.maximum(dd, 1e-6)
        bad = m & (rel > 1e-4)
        out["bad_depth_on_edge_or_acc_lt_0p9"] = float(((edge | (a_m < 0.9)) & bad).sum() / max(bad.sum(), 1))
        out["all_depth_on_edge_or_acc_lt_0p9"] = float(((edge | (a_m < 0.9)) & m).sum() / max(m.sum(), 1))
    return out


def main(run_ids) -> int:
    import torch

    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.v3 import exp1_explicit as EX
    from robust3dgs.v3 import exp1_score as SC
    from robust3dgs.v3 import map_transform as MT
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    inv = {r["run_id"]: r for r in inventory()}
    P.register_method_env()
    for rid in run_ids:
        r = inv[rid]
        t0 = time.time()
        a = SimpleNamespace(run_dir=Path(r["run_dir"]).resolve(), wp2_root=WP2.resolve(), out_root=model_dir(r).resolve(),
                            method="H", split="val", split_json=None)
        st = SC.prepare(a, t0)
        _, G, _ = SC.held_out(json.loads(split_json(r["scene"]).read_text()), "val")
        idx = EX.view_indices(len(st["names"]))
        os.chdir(str(a.wp2_root))
        config, pipeline, step = load_pipeline(E.find_config(a.run_dir), a.run_dir / "slim.ckpt", "val")
        model, dm = pipeline.model, pipeline.datamanager
        dpo = dm.dataparser.get_dataparser_outputs(split="val")
        dnames = [P.name_key(x) for x in dpo.image_filenames]
        cams, dev, s, T34 = dpo.cameras, torch.device("cuda"), st["s"], st["T34"]

        def rend(Sq, i):
            j = dnames.index(st["names"][i])
            cam = cams[j:j + 1].to(dev)
            cam.camera_to_worlds[0] = torch.from_numpy(Sq[i]).to(cam.camera_to_worlds.dtype).to(dev)
            with torch.no_grad():
                out = model.get_outputs_for_camera(camera=cam)
            f = lambda k: out[k].float().detach().cpu().numpy().astype(np.float64)
            return f("rgb"), f("depth")[..., 0] / s, f("accumulation")[..., 0]

        AR = st["A"]["R"]
        ctrls = {"base": AR, "identity": np.eye(4),
                 "trans_only": np.block([[np.eye(3), AR[:3, 3:]], [np.zeros((1, 3)), np.ones((1, 1))]]),
                 "tiny_trans": np.block([[np.eye(3), np.array([[1e-6], [0.0], [0.0]])], [np.zeros((1, 3)), np.ones((1, 1))]]),
                 "rot_only": np.block([[AR[:3, :3], np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]])}
        res = {"run_id": rid, "views": [st["names"][i] for i in idx], "A_R": AR.tolist(), "controls": {}}
        q0 = {i: rend(st["S_q"]["U"], i) for i in idx}
        q0b = {i: rend(st["S_q"]["U"], i) for i in idx}
        res["controls"]["repeat"] = [stats(q0[i][0], q0b[i][0], q0[i][1], q0b[i][1], q0[i][2], q0b[i][2]) for i in idx]
        for k, i in enumerate(idx):
            c = EX.compare(q0[i][0], q0b[i][0], q0[i][1], q0b[i][1], q0[i][2], q0b[i][2])
            res["controls"]["repeat"][k]["bundle_rule_pass"] = c["pass"]
            res["controls"]["repeat"][k]["frozen_max_rule_pass"] = c.get("pass_frozen_max_rule", c["pass"])
        for name, Ac in ctrls.items():
            Sq = P.metric_to_scene64(SC.query_poses(Ac, G), T34, s)
            q = {i: rend(Sq, i) for i in idx}
            orig = MT.apply_to_model(model, Ac, T34, s)
            try:
                mv = {i: rend(st["S_q"]["U"], i) for i in idx}
            finally:
                MT.restore_model(model, orig)
            res["controls"][name] = [stats(q[i][0], mv[i][0], q[i][1], mv[i][1], q[i][2], mv[i][2]) for i in idx]
            for k, i in enumerate(idx):                                 # the bundle's own E4 rule (V1 in bundle b)
                c = EX.compare(q[i][0], mv[i][0], q[i][1], mv[i][1], q[i][2], mv[i][2])
                res["controls"][name][k]["bundle_rule_pass"] = c["pass"]
                res["controls"][name][k]["frozen_max_rule_pass"] = c.get("pass_frozen_max_rule", c["pass"])
        # restored model renders the same as before (no state leak)
        q1 = {i: rend(st["S_q"]["U"], i) for i in idx}
        res["restore_bitwise"] = all(np.array_equal(q0[i][0], q1[i][0]) for i in idx)
        res["wall_s"] = round(time.time() - t0, 1)
        res["bundle"] = str(Path(EX.__file__).parents[3].name)
        write_json(CHECKS / os.environ.get("E4DIAG_SUB", "e4_diag") / ("%s.json" % rid), res)
        for name, v in res["controls"].items():
            print("%-32s %-10s rule %s/%d  rgbmax(x255) %s  frac>1/255 %s  depth rel max %s  frac>1e-4 %s  psnr %s" % (
                rid, name, sum(x["bundle_rule_pass"] for x in v), len(v), [round(x["rgb_max_abs_x255"], 2) for x in v], [round(x["frac_pix_gt_1_255"], 6) for x in v],
                ["%.1e" % x.get("depth_rel_max", float("nan")) for x in v],
                ["%.1e" % x.get("frac_depth_rel_gt_1e-4", float("nan")) for x in v], [round(x["psnr_db"], 1) for x in v]),
                flush=True)
        del pipeline, model
        torch.cuda.empty_cache()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
