#!/usr/bin/env python
"""Read-only probe (Phase 3 review): compare E0's GT PNGs with a PIL decode of the original truck JPGs.
Writes one JSON line per env to stdout; run in each conda env. Nothing else is written."""
import json, sys
import numpy as np, PIL
from PIL import Image
T = "/home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/images/"
G = "/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/gt/%05d.png"
names = [l.strip() for l in open("/home/ryan/ws/vamr/3dgs/outputs/SPLIT_truck_llffhold8.txt") if l.strip()]
rows = []
for i, n in enumerate(names[:4]):
    im = Image.open(T + n)
    a = np.array(im).astype(int)
    g = Image.open(G % i)
    b = np.array(g.convert("RGB")).astype(int)
    d = np.abs(a - b)
    rows.append({"i": i, "name": n, "jpg_mode": im.mode, "png_mode": g.mode, "frac_px_diff": round(float((d.max(2) > 0).mean()), 4),
                 "frac_px_diff_gt1": round(float((d.max(2) > 1).mean()), 4), "mean_abs": round(float(d.mean()), 4),
                 "max_abs": int(d.max()), "mean_signed": [round(float(x), 3) for x in (a - b).reshape(-1, 3).mean(0)],
                 "jpg_info": {k: str(v)[:60] for k, v in im.info.items() if k != "exif"}})
print(json.dumps({"PIL": PIL.__version__, "rows": rows}))
