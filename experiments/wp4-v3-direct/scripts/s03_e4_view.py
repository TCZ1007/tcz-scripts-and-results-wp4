"""s03 localisation of the one view that fails E4 under revision V1 (report only, no score used, bundle unchanged):
where are the pixels with |dRGB| > 1/255, are they one connected blob, and do they also appear for the trans_only /
1 um controls of the same view?

    python s03_e4_view.py <run_id> <val index>  -> outputs/exp1/checks/e4_view/<run_id>_v<index>.{json,png}"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from s03_common import CHECKS, WP2, inventory, model_dir, split_json, write_json


def blobs(mask):
    from scipy import ndimage

    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    sizes = sorted((int(x) for x in np.bincount(lab.ravel())[1:]), reverse=True) if n else []
    return n, sizes[:10]


def main(rid, vi) -> int:
    import torch
    from PIL import Image

    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.v3 import exp1_explicit as EX
    from robust3dgs.v3 import exp1_score as SC
    from robust3dgs.v3 import map_transform as MT
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    r = {x["run_id"]: x for x in inventory()}[rid]
    P.register_method_env()
    a = SimpleNamespace(run_dir=Path(r["run_dir"]).resolve(), wp2_root=WP2.resolve(), out_root=model_dir(r).resolve(),
                        method="H", split="val", split_json=None)
    st = SC.prepare(a, time.time())
    _, G, _ = SC.held_out(json.loads(split_json(r["scene"]).read_text()), "val")
    os.chdir(str(a.wp2_root))
    _, pipeline, _ = load_pipeline(E.find_config(a.run_dir), a.run_dir / "slim.ckpt", "val")
    model, dm = pipeline.model, pipeline.datamanager
    dpo = dm.dataparser.get_dataparser_outputs(split="val")
    dnames = [P.name_key(x) for x in dpo.image_filenames]
    cams, dev, s, T34 = dpo.cameras, torch.device("cuda"), st["s"], st["T34"]
    j = dnames.index(st["names"][vi])

    def rend(q):
        cam = cams[j:j + 1].to(dev)
        cam.camera_to_worlds[0] = torch.from_numpy(q).to(cam.camera_to_worlds.dtype).to(dev)
        with torch.no_grad():
            out = model.get_outputs_for_camera(camera=cam)
        return {k: out[k].float().cpu().numpy().astype(np.float64) for k in ("rgb", "depth", "accumulation")}

    AR = st["A"]["R"]
    I4 = np.eye(4)
    ctrls = {"base": AR, "trans_only": np.block([[np.eye(3), AR[:3, 3:]], [np.zeros((1, 3)), np.ones((1, 1))]]),
             "tiny_trans": np.block([[np.eye(3), np.array([[1e-6], [0.0], [0.0]])], [np.zeros((1, 3)), np.ones((1, 1))]]),
             "rot_only": np.block([[AR[:3, :3], np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]])}
    res = {"run_id": rid, "val_index": vi, "view": st["names"][vi], "controls": {}}
    masks = {}
    for name, Ac in ctrls.items():
        q = P.metric_to_scene64(SC.query_poses(Ac, G), T34, s)[vi]
        rq = rend(q)
        orig = MT.apply_to_model(model, Ac, T34, s)
        try:
            rm = rend(st["S_q"]["U"][vi])
        finally:
            MT.restore_model(model, orig)
        pix = np.abs(rq["rgb"] - rm["rgb"]).max(-1)
        m = pix > 1 / 255
        masks[name] = m
        n, sizes = blobs(m)
        ys, xs = np.nonzero(m)
        c = EX.compare(rq["rgb"], rm["rgb"], rq["depth"][..., 0] / s, rm["depth"][..., 0] / s, rq["accumulation"][..., 0],
                       rm["accumulation"][..., 0])
        res["controls"][name] = {"n_pix_gt_1_255": int(m.sum()), "frac": float(m.mean()), "n_blobs": n, "largest_blobs": sizes,
                                 "bbox_yx": [int(ys.min()), int(xs.min()), int(ys.max()), int(xs.max())] if m.any() else None,
                                 "acc_map_median_on_mask": float(np.median(rm["accumulation"][..., 0][m])) if m.any() else None,
                                 "pix_p999_x255": float(np.quantile(pix, 0.999) * 255), "rule_V1_pass": c["pass"],
                                 "psnr_db": c["psnr_db"]}
        if name == "base":                                         # render of the map (left) and the mask in red (right)
            vis = (rm["rgb"] * 255).clip(0, 255).astype(np.uint8)
            over = vis.copy()
            over[m] = [255, 0, 0]
            (CHECKS / "e4_view").mkdir(parents=True, exist_ok=True)
            Image.fromarray(np.concatenate([vis, over], 1)).save(CHECKS / "e4_view" / ("%s_v%d.png" % (rid, vi)))
    res["overlap_base_trans_only"] = int((masks["base"] & masks["trans_only"]).sum())
    write_json(CHECKS / "e4_view" / ("%s_v%d.json" % (rid, vi)), res)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
