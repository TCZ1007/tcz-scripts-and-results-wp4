#!/usr/bin/env python
"""Read-only follow-up to 06_gt_decode_probe.py: JPEG decode differences over ALL truck images.
Run once per env (nerfstudio, gaussian_splatting); prints one JSON object to stdout, writes nothing.
  - per-image sha256 of the decoded RGB array (all 251 images: training inputs + test views)
  - for the 32 test views: diff of this env's decode vs E0's GT PNG (pixel fraction, mean/max |diff|)
  - JPEG chroma subsampling (PIL JpegImagePlugin.get_sampling: 0=4:4:4, 1=4:2:2, 2=4:2:0)
Usage: python scripts/07_decode_diff_all.py </dev/null"""
import hashlib
import json
import os
import numpy as np
import PIL
from PIL import Image, JpegImagePlugin, features

T = "/home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/images/"
G = "/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/gt/%05d.png"
test = [l.strip() for l in open("/home/ryan/ws/vamr/3dgs/outputs/SPLIT_truck_llffhold8.txt") if l.strip()]
out = {"PIL": PIL.__version__, "libjpeg_turbo": features.check_feature("libjpeg_turbo"),
       "jpg_version": features.version("jpg"), "hashes": {}, "sampling": {}, "test_vs_e0_gt": []}
for n in sorted(os.listdir(T)):
    im = Image.open(T + n)
    out["sampling"][str(JpegImagePlugin.get_sampling(im))] = out["sampling"].get(str(JpegImagePlugin.get_sampling(im)), 0) + 1
    a = np.array(im)
    out["hashes"][n] = hashlib.sha256(a.tobytes()).hexdigest()
    if n in test:
        b = np.array(Image.open(G % test.index(n)).convert("RGB"))
        d = np.abs(a.astype(int) - b.astype(int))
        out["test_vs_e0_gt"].append({"i": test.index(n), "name": n, "frac_px_diff": round(float((d.max(2) > 0).mean()), 4),
                                     "mean_abs": round(float(d.mean()), 4), "max_abs": int(d.max()),
                                     "mean_abs_per_channel": [round(float(x), 4) for x in d.reshape(-1, 3).mean(0)]})
print(json.dumps(out))
