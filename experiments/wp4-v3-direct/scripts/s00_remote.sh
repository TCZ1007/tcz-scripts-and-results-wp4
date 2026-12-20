#!/bin/bash
# s00 (WP4 v3): run the read-only checks on tool. No GPU (CUDA hidden). Logs to wp4v3/logs/env/.
#   1. WP4_V3/offset_check_20261216.py (copy in wp4v3/scripts/, run as its header says: python - < file) -> s00_offset_check.txt
#   2. s00_inventory.py -> data/exp1_inventory.tsv etc., log s00_inventory.log
#   3. env/code identity: nerfstudio commit + dirty count, bundle d MANIFEST check -> s00_env_facts.txt
set -euo pipefail
W=/home/ryan/ws/vamr/wp4v3; E=$W/logs/env
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
source ~/miniforge3/etc/profile.d/conda.sh; conda activate nerfstudio_wp2
{ echo "# offset_check_20261216.py (sha256 $(sha256sum $W/scripts/offset_check_20261216.py | cut -c1-64)), $(date '+%F %T %Z')"
  python - < $W/scripts/offset_check_20261216.py; } > $E/s00_offset_check.txt 2>&1
cat $E/s00_offset_check.txt
python -I $W/scripts/s00_inventory.py 2>&1 | tee $E/s00_inventory.log
{ echo "# s00 env facts $(date '+%F %T %Z')"
  echo "nerfstudio HEAD: $(git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio rev-parse HEAD), dirty files: $(git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio status --porcelain | wc -l)"
  python -c "import nerfstudio, gsplat, torch, cv2, numpy; print('gsplat', gsplat.__version__, '| torch', torch.__version__, '| opencv', cv2.__version__, '| numpy', numpy.__version__)"
  python -c "import scipy; print('scipy', scipy.__version__)" 2>&1 || true
  echo "## bundle d MANIFEST check"; cd /home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214d && sha256sum MANIFEST.sha256 && sha256sum -c --quiet MANIFEST.sha256 && echo "MANIFEST OK ($(wc -l < MANIFEST.sha256) files)"
  echo "## wp2v2 generator scripts (sha256)"; cd /home/ryan/ws/vamr/wp2v2/scripts && sha256sum v2_common.py v2_pert.py v2_cond.py tum_lib.py s03_20_norm.py s03_60_make_condition.py s03_70_check_condition.py s03_10_prepare_scene.py
  echo "## norm.json (scale) and split counts"
  for s in fr1_desk fr3_long_office_household; do python - "$s" <<'PY'
import json, sys
d = "/home/ryan/ws/vamr/wp2v2/data/" + sys.argv[1]
n = json.load(open(d + "/norm.json")); sp = json.load(open(d + "/split.json"))
c = {k: sum(f["split"] == k for f in sp["frames"]) for k in ("train", "val", "test")}
print(sys.argv[1], "scale", n["scale_repr"], "| inputs:", n["inputs"], "| split", c, "| intrinsics", sp.get("intrinsics"))
PY
  done
  echo "## GPU (must show no process of s00)"; nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader | wc -l
} > $E/s00_env_facts.txt 2>&1
cat $E/s00_env_facts.txt
