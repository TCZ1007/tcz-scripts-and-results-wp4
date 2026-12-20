#!/usr/bin/env bash
# s00: download NICE-SLAM Replica.zip (resumable), check size, record sha256 + listing. No extraction here.
set -euo pipefail
WS=/mnt/public/users/va/vamr/wp2replica
DL=$WS/data/_dl
URL=https://cvg-data.inf.ethz.ch/nice-slam/data/Replica.zip
EXPECTED_BYTES=12442855671   # Content-Length seen 2026-12-05 (Last-Modified 2022-04-05 11:30:03 GMT)
mkdir -p "$DL"; cd "$DL"
echo "start $(date -Is) host $(hostname) url $URL"
curl -fL --retry 30 --retry-delay 15 --retry-all-errors -C - -o Replica.zip "$URL"
size=$(stat -c %s Replica.zip); echo "size $size expected $EXPECTED_BYTES"
[ "$size" = "$EXPECTED_BYTES" ] || { echo "SIZE MISMATCH"; exit 1; }
sha256sum Replica.zip | tee Replica.zip.sha256
unzip -l Replica.zip > Replica.zip.list
echo "entries $(wc -l < Replica.zip.list)"
chmod 0444 Replica.zip Replica.zip.sha256 Replica.zip.list
echo "done $(date -Is)"
