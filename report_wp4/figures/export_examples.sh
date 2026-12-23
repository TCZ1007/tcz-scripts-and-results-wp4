#!/bin/bash
# Writes ../data/renders: one validation view per scene, rendered from the finished maps of the four configurations at the
# reference pose of the view, with the predicted exposure, and the camera image next to them.  The view is the one whose PSNR
# values are closest to the medians of the four configurations.  Every rendering is scored again and must give the stored PSNR.
# Needs a GPU and the trained maps, which are not in this repository; the output is.  Last run on 2026-12-23, seed k6.
#
#     bash export_examples.sh [code bundle]
set -e
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source ~/miniforge3/etc/profile.d/conda.sh && conda activate r3dgs-sfw
source ~/wp4v4p/code/${1:-wp4v4p_bundle_20261223r}/formal_v4p/env.sh
export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"
cd $WP4V4P; "$PY" - "$HERE/../data/renders" <<'PY' 2>&1 | grep -vE "Warning|warn|overriding|^\s*$" | tail -14
import json, math, sys, os
import numpy as np, torch
from pathlib import Path
from PIL import Image
from robust3dgs.methods.model import linear_to_srgb, srgb_to_linear
from robust3dgs.v2.score import load_pipeline
from robust3dgs.v3 import package as PK, score_v3 as SC
from robust3dgs.wp2 import evaluate as E, protocol as P
O = Path(os.environ["OUT"]); EX = O / "final_v23/expoP"; D = Path(sys.argv[1]); D.mkdir(parents=True, exist_ok=True)
P.register_method_env(); index = []
for s, cond, lab in (("fr1", "fr1_pose_rot_7p34deg_k6", "rot5"), ("fr3", "fr3_pose_rot_4p44deg__pose_trans_12p6cm_k6", "mix5")):
    pv = {c: json.load(open(EX / ("%s_%s.json" % (cond, c))))["per_view"] for c in ("frozen", "nf", "ext", "e1s")}
    cf = list(pv); md = {c: np.median([pv[c][n]["P"]["psnr"] for n in pv[c]]) for c in cf}
    rank = sorted((sum(abs(pv[c][n]["P"]["psnr"] - md[c]) for c in cf), n) for n in pv["e1s"]); view = rank[0][1]      # the view closest to the four medians
    print(s, lab, "medians over the views:", {c: round(float(md[c]), 1) for c in cf}, "chosen", view, "distance %.1f dB" % rank[0][0])
    for c in ("frozen", "nf", "ext", "e1s"):
        rd = O / s / "runs" / ("%s_%s" % (cond, c)); dv = SC.verify_delivery(rd); assert dv["pass"]
        doc, z = SC.score_pkg(Path(os.environ["PKG"]), s, dv["meta"]["n_cell"]); T, sc = PK.load_norm_cell(dv["pkg"] / "norm_cell.json")
        i = [str(x) for x in z["names_val"]].index(view)
        _, pl, _ = load_pipeline(E.find_config(rd), rd / "slim.ckpt", "val")
        cam = SC.make_cameras(SC.scene_query(np.asarray(z["G_val"], float)[i:i + 1], T, sc), doc["intrinsics"]).to("cuda")
        with torch.no_grad(): rgb = linear_to_srgb(srgb_to_linear(pl.model.get_outputs_for_camera(camera=cam)["rgb"]) * math.exp(pv[c][view]["gain_P"])).clamp(0, 1).cpu().numpy()
        gt = np.array(Image.open(Path(doc["frames_dir"]) / view))[..., :3]
        psnr = -10 * math.log10(float(((rgb - gt / 255.0) ** 2).mean())); assert abs(psnr - pv[c][view]["P"]["psnr"]) < 0.02, (psnr, pv[c][view]["P"]["psnr"])
        f = "%s_%s_%s.jpg" % (s, lab, c); Image.fromarray((rgb * 255).round().astype("uint8")).save(D / f, quality=92)
        index.append({"scene": s, "cid": lab, "k": 6, "view": view, "config": c, "file": f, "psnr": pv[c][view]["P"]["psnr"]}); print(s, lab, view, c, "%.2f dB" % psnr)
        del pl; torch.cuda.empty_cache()
    Image.fromarray(gt).save(D / ("%s_%s_image.jpg" % (s, lab)), quality=92); index.append({"scene": s, "cid": lab, "k": 6, "view": view, "config": "image", "file": "%s_%s_image.jpg" % (s, lab), "psnr": None})
json.dump(index, open(D / "index.json", "w"), indent=1)
PY
