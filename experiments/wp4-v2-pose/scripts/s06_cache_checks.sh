#!/bin/bash
# s06 match-cache checks (plan §4.5 item 2 = s03 P1 checks for the confirmation caches; DECISIONS E3-5, E3-6, D10).  CPU only.
# For every s06 training condition: its cache key (identity: conditions with equal RGB share a key), and for every key
# not checked in s03: counts from meta.json, frames without partner and the > 10 % rule, then the 20-pair inspection
# images (robust3dgs.v2.matches inspect) and two contact sheets per key for the visual check.
# Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s06_cache_checks.sh      -> outputs/checks/s06_cache_checks.json
set -u
W=/home/ryan/ws/vamr/wp4v2
O=$W/outputs
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=4
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2 || exit 2
export PYTHONPATH=$W/code/wp4v2_bundle_20261214d/Towards_Robuster_3DGS     # = env.sh default REPO (byte-identical in e)
mkdir -p "$O/checks/s06_cache"
python - "$O" <<'EOF'
import csv, json, os, subprocess, sys
import numpy as np
O = sys.argv[1]
cache = os.path.join(O, "match_cache")
idx = json.load(open(os.path.join(cache, "index.json")))
rows = list(csv.DictReader(open(os.path.join(O, "plan.tsv")), delimiter="\t"))
conds = sorted({(r["scene"], r["cond"]) for r in rows if r["segment"] == "s06" and r["action"] == "train"})
s03_key = json.load(open(os.path.join(O, "prep", "T001_identity.json")))
s03_keys = set(s03_key["conditions"].values())
ident = {}
for sc, c in conds:
    e = idx["conditions"].get(c)
    ident[c] = {"scene": sc, "key": e["key"] if e else None}
keys = sorted({v["key"] for v in ident.values() if v["key"]})
res = {"conditions": ident, "missing": [c for c, v in ident.items() if not v["key"]], "keys": {}}
for k in keys:
    members = sorted(c for c, v in ident.items() if v["key"] == k)
    meta = json.load(open(os.path.join(cache, k, "meta.json")))
    ent = {"conditions": members, "checked_in_s03": k in s03_keys,
           "first_condition": meta.get("first_condition"),
           "first_build_time_s": [idx["conditions"][c].get("first_build_time_s") for c in members],
           **{f: meta.get(f) for f in ("n_frames", "n_candidates", "n_kept", "kept_per_gap", "status_counts",
                                        "frames_without_partner", "frac_without_partner", "rule_10pct_triggered",
                                        "investigation", "build_time_s")}}
    if not ent["checked_in_s03"]:
        chk = os.path.join(cache, k, "inspect_check.json")
        if not os.path.exists(chk):
            p = subprocess.run([sys.executable, "-m", "robust3dgs.v2.matches", "inspect", "--cache-dir", cache, "--key", k],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            if p.returncode != 0:
                sys.exit("inspect failed for %s: %s" % (k, p.stdout[-800:]))
        items = json.load(open(chk))["items"]
        ent["inspection_items"] = len(items)
        ent["inspection_per_gap"] = {str(g): sum(1 for i in items if i["gap"] == g) for g in (1, 3, 10)}
        import cv2
        ims = []
        for it in items:
            im = cv2.imread(os.path.join(cache, k, "inspect", it["image"]))
            im = cv2.resize(im, (im.shape[1] * 2 // 3, im.shape[0] * 2 // 3), interpolation=cv2.INTER_AREA)
            cv2.putText(im, "%s g%d %d-%d inl %d" % (it["image"][5:9], it["gap"], it["i"], it["j"], it["n_inliers"]),
                        (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            ims.append(im)
        sheets = []
        for s in range(0, len(ims), 6):
            part = ims[s:s + 6]
            while len(part) < 6:
                part.append(np.zeros_like(ims[0]))
            sheet = np.concatenate([np.concatenate(part[r * 2:r * 2 + 2], axis=1) for r in range(3)], axis=0)
            fn = os.path.join(O, "checks", "s06_cache", "%s_sheet%d.jpg" % (k[:8], s // 6 + 1))
            cv2.imwrite(fn, sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
            sheets.append(fn)
        ent["sheets"] = sheets
    res["keys"][k] = ent
json.dump(res, open(os.path.join(O, "checks", "s06_cache_checks.json"), "w"), indent=1)
for k, e in res["keys"].items():
    print("%s s03=%s n=%s kept=%s nopartner=%s (%.1f %%) rule10=%s build=%ss conds=%s" % (
        k[:8], e["checked_in_s03"], e["n_frames"], e["n_kept"], e["frames_without_partner"],
        100 * (e["frac_without_partner"] or 0), e["rule_10pct_triggered"], e["build_time_s"], ",".join(e["conditions"])))
print("missing keys:", res["missing"])
EOF
