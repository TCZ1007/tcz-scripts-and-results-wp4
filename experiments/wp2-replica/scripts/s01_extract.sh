#!/usr/bin/env bash
# s01 (runs on tool or va; identical file on both, workspace = parent of this script's folder): extract only room0, office0, cam_params.json and the two scenes' meshes (if present) from a verified
# Replica.zip into data/raw/, make them read-only, write a sha256 + size manifest.
#   bash scripts/s01_extract.sh <path to verified Replica.zip>
# Outputs: logs/data/s01_zip_list.txt (unzip -l), logs/data/s01_extract_selected.txt (entries chosen),
#          logs/data/s01_extract_manifest.txt ("sha256  bytes  path", sorted), logs/data/s01_extract.log
set -euo pipefail
WS=$(cd "$(dirname "$0")/.." && pwd); ZIP=$(readlink -f "$1"); cd "$WS"
L=logs/data; RAW=data/raw
echo "start $(date -Is) host $(hostname) ws $WS zip $ZIP ($(stat -c %s "$ZIP") B, sha256 file $(cat "$(dirname "$ZIP")/Replica.zip.sha256" | cut -c1-16)…)"
[ ! -e "$RAW" ] || [ -z "$(ls -A "$RAW")" ] || { echo "data/raw not empty, refusing"; exit 1; }
unzip -l "$ZIP" > $L/s01_zip_list.txt
# entry paths: column 4 onward of unzip -l body lines
awk 'NR>3 && $1 ~ /^[0-9]+$/ && NF>=4 {p=$4; for(i=5;i<=NF;i++) p=p" "$i; print p}' $L/s01_zip_list.txt > $L/s01_zip_paths.tmp
CP=$(grep -E '(^|/)cam_params\.json$' $L/s01_zip_paths.tmp)
[ "$(echo "$CP" | wc -l)" = 1 ] || { echo "cam_params.json: not exactly one entry: $CP"; exit 1; }
PFX=$(dirname "$CP"); [ "$PFX" = . ] && PFX="" || PFX="$PFX/"
echo "prefix '$PFX'"
grep -E "^${PFX}(room0|office0)/|^${PFX}cam_params\.json$|^${PFX}(room0|office0)_mesh[^/]*$" $L/s01_zip_paths.tmp > $L/s01_extract_selected.txt
echo "selected entries $(wc -l < $L/s01_extract_selected.txt) (files $(grep -vc '/$' $L/s01_extract_selected.txt))"
grep -E "^${PFX}[^/]+/$|^${PFX}[^/]+$" $L/s01_zip_paths.tmp | sed 's/^/  top-level: /' | head -40
rm -f $L/s01_zip_paths.tmp
mkdir -p "$RAW"
PAT=("${PFX}room0/*" "${PFX}office0/*" "${PFX}cam_params.json")
grep -qE "^${PFX}room0_mesh" $L/s01_extract_selected.txt && PAT+=("${PFX}room0_mesh*")
grep -qE "^${PFX}office0_mesh" $L/s01_extract_selected.txt && PAT+=("${PFX}office0_mesh*")
unzip -q -n "$ZIP" "${PAT[@]}" -d "$RAW"
NF=$(find "$RAW" -type f | wc -l); NS=$(grep -vc '/$' $L/s01_extract_selected.txt)
echo "extracted files $NF, selected file entries $NS"
[ "$NF" = "$NS" ] || { echo "COUNT MISMATCH"; exit 1; }
chmod -R a-w "$RAW"
( cd "$RAW" && find . -type f -print0 | sort -z | xargs -0 -P 16 -n 200 sha256sum ) | sort -k2 > $L/s01_extract_manifest.sha.tmp
( cd "$RAW" && find . -type f -printf '%s %p\n' ) | sort -k2 > $L/s01_extract_manifest.size.tmp
join -1 2 -2 2 <(sort -k2 $L/s01_extract_manifest.sha.tmp) <(sort -k2 $L/s01_extract_manifest.size.tmp) | awk '{print $2"  "$3"  "$1}' | sort -k3 > $L/s01_extract_manifest.txt
rm -f $L/s01_extract_manifest.*.tmp
echo "manifest lines $(wc -l < $L/s01_extract_manifest.txt), total bytes $(awk '{s+=$2} END{print s}' $L/s01_extract_manifest.txt)"
echo "writable files left: $(find "$RAW" -perm /222 | wc -l)"
du -sh "$RAW"
echo "done $(date -Is)"
