#!/usr/bin/env bash
# M-data (D001): download the official Tanks&Temples + DeepBlending COLMAP data (tandt_db.zip,
# link from the official README) and verify the truck scene. Official source only; no mirrors.
set -euo pipefail
WS=/home/ryan/ws/vamr/3dgs
URL="https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/datasets/input/tandt_db.zip"
DL="$WS/data/downloads"; OUT="$WS/data/tandt_db"
LOG="$WS/logs/data/get_tandt_db_$(date +%Y%m%d_%H%M%S).log"
mkdir -p "$DL" "$WS/logs/data"
exec > >(tee "$LOG") 2>&1
echo "=== $(date -Is) download $URL"
wget -c --progress=dot:giga -O "$DL/tandt_db.zip" "$URL"
sha=$(sha256sum "$DL/tandt_db.zip" | cut -d' ' -f1); size=$(stat -c %s "$DL/tandt_db.zip")
echo "zip sha256=$sha bytes=$size"
if [[ ! -d "$OUT/tandt/truck" ]]; then
  rm -rf "$OUT.partial"; mkdir -p "$OUT.partial"
  unzip -q "$DL/tandt_db.zip" -d "$OUT.partial"
  mv "$OUT.partial" "$OUT"
fi
T="$OUT/tandt/truck"
echo "contents of $OUT:"; find "$OUT" -maxdepth 3 -type d | sort
[[ -d "$T/images" && -d "$T/sparse/0" ]] || { echo "ERROR: $T lacks images/ or sparse/0"; exit 1; }
n_img=$(find "$T/images" -maxdepth 1 -type f | wc -l)
first=$(ls "$T/images" | sort | head -1)
python3 - "$T/images/$first" <<'PY'
import struct,sys
# image size without PIL (JPEG SOF / PNG IHDR)
p=sys.argv[1]; b=open(p,'rb').read()
if b[:8]==b'\x89PNG\r\n\x1a\n': w,h=struct.unpack('>II',b[16:24])
else:
    i=2
    while True:
        m=b[i+1]; L=struct.unpack('>H',b[i+2:i+4])[0]
        if m in (0xC0,0xC1,0xC2): h,w=struct.unpack('>HH',b[i+5:i+9]); break
        i+=2+L
print(f"first image {p.split('/')[-1]} size {w}x{h}")
PY
ls -la "$T/sparse/0"
if [[ -f "$OUT/DATA_MANIFEST.json" ]]; then   # manifest is immutable: verify, never regenerate
  python3 - "$OUT/DATA_MANIFEST.json" "$sha" "$T" "$WS/scripts" <<'PY'
import json, sys
m = json.load(open(sys.argv[1])); sys.path.insert(0, sys.argv[4])
from collect_run import data_digest_sorted
d = data_digest_sorted(sys.argv[3])[0]
ok = m["zip_sha256"] == sys.argv[2] and m["truck_files_digest_sha256"] == d
print("manifest verify:", "OK" if ok else "MISMATCH", d); sys.exit(0 if ok else 1)
PY
  echo "=== $(date -Is) DONE (verified existing manifest)"; exit 0
fi
# digest over sorted (relpath, sha256) of truck images/ + sparse/0/ (same function the run wrapper re-checks)
dig=$(python3 -c "import sys; sys.path.insert(0,'$WS/scripts'); from collect_run import data_digest_sorted as d; print(d('$T')[0])")
cat > "$OUT/DATA_MANIFEST.json" <<J
{"source_url": "$URL", "zip_sha256": "$sha", "zip_bytes": $size,
 "truck_path": "$T", "truck_n_images": $n_img, "truck_files_digest_sha256": "$dig", "date": "$(date -Is)"}
J
cat "$OUT/DATA_MANIFEST.json"
echo "=== $(date -Is) DONE"
