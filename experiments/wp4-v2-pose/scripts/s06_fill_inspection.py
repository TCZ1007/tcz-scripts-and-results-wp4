#!/usr/bin/env python3
"""s06 (E3-6, plan §4.5 item 2): write the visual inspection of the 20 match images of each new confirmation cache into
its inspect_check.json (template kept as inspect_check.template.json).  Usage on tool:
    python3 s06_fill_inspection.py /home/ryan/ws/vamr/wp4v2/outputs/match_cache
Viewed as contact sheets (outputs/checks/s06_cache/<key8>_sheet*.jpg, 2/3 scale, 6 pairs each) and two images at full size."""
import glob
import json
import os
import shutil
import sys
import time

INSPECTOR = "s06 executor (Claude session), visual check of each side-by-side image, 2026-12-15 CET"
OK = "ok"
DEFAULT = {1: "consistent, near-parallel matches", 3: "consistent matches", 10: "consistent across a large view change"}
# key prefix -> {image: (result, reason)}; images not listed get (ok, DEFAULT[gap])
NOTES = {
    "78fa2b86": {  # fr3 clean-RGB set (clean, rot/trans k1/k2, scale, yaw)
        "pair_0207_g3_041_044.png": (OK, "consistent but sparse (60), desk and lamp"),
        "pair_0248_g3_098_101.png": (OK, "consistent but sparse (47) on desk objects"),
        "pair_0276_g3_128_131.png": (OK, "consistent, sparse (45); both images blurred"),
        "pair_0332_g10_149_159.png": (OK, "consistent but sparse (40); image i strongly blurred"),
        "pair_0336_g10_157_167.png": (OK, "consistent but sparse (39) on bottles and bag, large view change"),
        "pair_0335_g10_156_166.png": (OK, "consistent but sparse (42), large view change"),
    },
    "17ea6b40": {  # fr1 exposure k1
        "pair_0051_g1_116_117.png": (OK, "consistent, sparse (35); i over-exposed, j blurred"),
        "pair_0086_g1_177_178.png": (OK, "consistent; both images over-exposed and blurred"),
        "pair_0141_g3_052_055.png": (OK, "consistent, few (32); image i strongly motion-blurred"),
        "pair_0201_g3_134_137.png": (OK, "consistent, sparse (49); both blurred"),
        "pair_0208_g3_143_146.png": (OK, "consistent; both images strongly under-exposed"),
        "pair_0277_g10_081_091.png": (OK, "viewed at full size: matches on cables and power strip, consistent direction; large view change, j over-exposed and blurred"),
        "pair_0275_g10_078_088.png": (OK, "viewed at full size: consistent overall; two visibly crossing lines (single outliers among 52 drawn inliers)"),
    },
    "0cd54ed0": {  # fr1 exposure k2
        "pair_0050_g1_105_106.png": (OK, "consistent, sparse (50); i under-exposed and blurred"),
        "pair_0197_g3_115_118.png": (OK, "consistent, sparse (37); j strongly blurred"),
        "pair_0290_g10_138_148.png": (OK, "consistent, few (32); one long horizontal line at the bottom looks doubtful"),
        "pair_0288_g10_092_102.png": (OK, "consistent, sparse (37) on cables and book"),
    },
    "d480a511": {  # fr3 exposure k1
        "pair_0141_g1_160_161.png": (OK, "consistent, sparse (55); j strongly over-exposed"),
        "pair_0142_g1_161_162.png": (OK, "consistent, few (32); i strongly over-exposed"),
        "pair_0239_g3_101_104.png": (OK, "consistent, few (32); j under-exposed"),
        "pair_0323_g10_168_178.png": (OK, "consistent overall; a few lines towards the chair region look doubtful"),
        "pair_0312_g10_149_159.png": (OK, "consistent, sparse (33); image i blurred"),
        "pair_0315_g10_157_167.png": (OK, "consistent, sparse (35), large view change"),
        "pair_0314_g10_156_166.png": (OK, "consistent, sparse (33), large view change"),
    },
    "da8dc88d": {  # fr3 exposure k2
        "pair_0232_g3_097_100.png": (OK, "consistent, sparse (38)"),
        "pair_0309_g10_149_159.png": (OK, "consistent, sparse (41); image i blurred"),
        "pair_0312_g10_160_170.png": (OK, "consistent overall; two lines from the chair/floor region look doubtful"),
        "pair_0311_g10_157_167.png": (OK, "consistent, sparse (35), large view change"),
    },
}

root = sys.argv[1]
for pre, notes in NOTES.items():
    kdirs = glob.glob(os.path.join(root, pre + "*"))
    if len(kdirs) != 1:
        sys.exit("FAIL: key %s: %d folders" % (pre, len(kdirs)))
    p = os.path.join(kdirs[0], "inspect_check.json")
    tpl = os.path.join(kdirs[0], "inspect_check.template.json")
    if not os.path.exists(tpl):
        shutil.copy2(p, tpl)
    d = json.load(open(tpl))
    imgs = [it["image"] for it in d["items"]]
    extra = sorted(set(notes) - set(imgs))
    if extra or len(imgs) != 20:
        sys.exit("FAIL: %s: images %d, notes without image %s" % (pre, len(imgs), extra))
    for it in d["items"]:
        it["result"], it["reason"] = notes.get(it["image"], (OK, DEFAULT[it["gap"]]))
    n_ok = sum(it["result"] == OK for it in d["items"])
    d["summary"] = {"n_items": len(imgs), "ok": n_ok, "suspicious": len(imgs) - n_ok,
                    "per_gap": {g: sum(1 for it in d["items"] if str(it["gap"]) == g) for g in ("1", "3", "10")},
                    "inspector": INSPECTOR, "written": time.strftime("%F %T %z")}
    json.dump(d, open(p, "w"), indent=1)
    print("%s inspect_check.json: %d items, %d ok, %d suspicious; per gap %s" % (pre, len(imgs), n_ok, len(imgs) - n_ok,
                                                                               d["summary"]["per_gap"]))
