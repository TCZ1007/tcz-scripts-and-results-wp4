#!/usr/bin/env bash
# s00 download, version 2 (s01, decision S01-1, 2026-12-05): same as s00_download_replica.sh plus a stall guard.
# v1 hung on tool at 7,621,459,968 B (01:14:33 CET, current speed 0 for > 8 min, curl alive, no error) because curl had no
# low-speed limit. v2: each curl attempt aborts if < 50,000 B/s for 120 s (--speed-limit/--speed-time, curl error 28);
# an outer loop (max 60 attempts, 15 s apart) resumes the same file with -C - (no curl-internal --retry, so the resume
# offset is always re-read from the file). Size check, sha256, listing and 0444 exactly as in v1.
set -euo pipefail
WS=/mnt/public/users/va/vamr/wp2replica
DL=$WS/data/_dl
URL=https://cvg-data.inf.ethz.ch/nice-slam/data/Replica.zip
EXPECTED_BYTES=12442855671   # Content-Length seen 2026-12-05 (Last-Modified 2022-04-05 11:30:03 GMT)
mkdir -p "$DL"; cd "$DL"
echo "start v2 $(date -Is) host $(hostname) url $URL existing $(stat -c %s Replica.zip 2>/dev/null || echo 0) B"
for a in $(seq 1 60); do
  cur=$(stat -c %s Replica.zip 2>/dev/null || echo 0)
  [ "$cur" -lt "$EXPECTED_BYTES" ] || break
  echo "attempt $a $(date -Is) from $cur B"
  if curl -fL --speed-limit 50000 --speed-time 120 --connect-timeout 60 -C - -o Replica.zip "$URL"; then rc=0; else rc=$?; fi
  echo "attempt $a curl rc $rc $(date -Is) size $(stat -c %s Replica.zip)"
  [ "$rc" = 0 ] && break
  sleep 15
done
size=$(stat -c %s Replica.zip); echo "size $size expected $EXPECTED_BYTES"
[ "$size" = "$EXPECTED_BYTES" ] || { echo "SIZE MISMATCH"; exit 1; }
sha256sum Replica.zip | tee Replica.zip.sha256
unzip -l Replica.zip > Replica.zip.list
echo "entries $(wc -l < Replica.zip.list)"
chmod 0444 Replica.zip Replica.zip.sha256 Replica.zip.list
echo "done $(date -Is)"
