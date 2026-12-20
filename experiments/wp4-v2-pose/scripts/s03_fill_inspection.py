#!/usr/bin/env python3
"""s03 (E3-6): write the visual inspection result of the 20 match images into the cache's inspect_check.json.
Usage on tool: python3 s03_fill_inspection.py <inspect_check.json> [note]
The template written by matches.inspect is kept as inspect_check.template.json; every item must get a result."""
import json
import os
import shutil
import sys
import time

INSPECTOR = "s03 executor (Claude session), visual check of each side-by-side image, 2026-12-14 CET"
OK = "ok"
# image file -> (result, reason). Reason left empty when nothing stood out.
VERDICTS = {
    "pair_0016_g1_033_034.png": (OK, "dense, parallel, consistent matches"),
    "pair_0051_g1_100_101.png": (OK, "consistent matches on book, cables, chair leg"),
    "pair_0052_g1_101_102.png": (OK, "consistent matches on book, mouse pad, chair leg"),
    "pair_0058_g1_113_114.png": (OK, "consistent; both images moderately blurred"),
    "pair_0063_g1_119_120.png": (OK, "consistent but few matches; image i strongly motion-blurred (fast rotation)"),
    "pair_0098_g1_175_176.png": (OK, "consistent matches on keyboard, papers, floor"),
    "pair_0099_g1_176_177.png": (OK, "consistent overall; one visibly crossing line (single outlier among the drawn inliers)"),
    "pair_0115_g3_002_005.png": (OK, "consistent matches across rotation (monitor, book, lamp)"),
    "pair_0123_g3_012_015.png": (OK, "consistent; large view change, matches on desk objects"),
    "pair_0161_g3_051_054.png": (OK, "consistent but sparse; both images blurred"),
    "pair_0208_g3_106_109.png": (OK, "consistent (OpenCV book, mouse pad); image j strongly blurred"),
    "pair_0213_g3_111_114.png": (OK, "dense, consistent"),
    "pair_0232_g3_136_139.png": (OK, "dense, consistent"),
    "pair_0242_g3_147_150.png": (OK, "dense, consistent, incl. floor"),
    "pair_0320_g10_074_084.png": (OK, "consistent across a large view change (laptop, cables, mouse pad)"),
    "pair_0326_g10_081_091.png": (OK, "consistent; matches concentrated on cables and mouse pad (large baseline)"),
    "pair_0329_g10_092_102.png": (OK, "consistent (OpenCV book, mouse pad, cables); image i blurred"),
    "pair_0356_g10_188_198.png": (OK, "consistent; large view change"),
    "pair_0365_g10_197_207.png": (OK, "dense, consistent"),
    "pair_0367_g10_199_209.png": (OK, "dense, consistent"),
}

p = sys.argv[1]
d = json.load(open(p))
tpl = os.path.join(os.path.dirname(p), "inspect_check.template.json")
if not os.path.exists(tpl):
    shutil.copy2(p, tpl)
imgs = [it["image"] for it in d["items"]]
missing = sorted(set(imgs) - set(VERDICTS))
extra = sorted(set(VERDICTS) - set(imgs))
if missing or extra or len(imgs) != 20:
    sys.exit("FAIL: images %d, missing verdicts %s, verdicts without image %s" % (len(imgs), missing, extra))
for it in d["items"]:
    it["result"], it["reason"] = VERDICTS[it["image"]]
n_ok = sum(it["result"] == OK for it in d["items"])
d["summary"] = {"n_items": len(imgs), "ok": n_ok, "suspicious": len(imgs) - n_ok,
                "per_gap": {g: sum(1 for it in d["items"] if str(it["gap"]) == g) for g in ("1", "3", "10")},
                "inspector": INSPECTOR, "written": time.strftime("%F %T %z")}
if len(sys.argv) > 2:
    d["summary"]["note"] = sys.argv[2]
json.dump(d, open(p, "w"), indent=1)
print("inspect_check.json: %d items, %d ok, %d suspicious; per gap %s" % (len(imgs), n_ok, len(imgs) - n_ok,
                                                                          d["summary"]["per_gap"]))
