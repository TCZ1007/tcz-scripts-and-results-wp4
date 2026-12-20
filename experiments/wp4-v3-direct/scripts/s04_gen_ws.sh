#!/usr/bin/env bash
# s04 (DECISIONS K5): generator workspace for the bundle's copy of the WP2 v2 generator.
#   <GEN>/scripts -> <bundle>/wp2gen ; <GEN>/data/<scene_dir>/<entry> -> wp2v2/data/<scene_dir>/<entry> (every scene-level
#   entry except conditions/ and selftest_*) ; own <GEN>/data/<scene_dir>/conditions/ with <scene>_clean -> the WP2 clean
#   condition ; <dirname GEN>/wp1 -> /home/ryan/ws/vamr/wp1 (v2_common.raw_dir(fr3) = VAMR/wp1/..., VAMR = dirname(WS)).
# Usage (on tool): GEN=<dir> BUNDLE_DIR=<bundle> bash s04_gen_ws.sh   (refuses if GEN exists)
set -euo pipefail
GEN=${GEN:?}
B=${BUNDLE_DIR:?}
W=/home/ryan/ws/vamr/wp2v2/data
[ -e "$GEN" ] && { echo "REFUSED: $GEN exists"; exit 3; }
[ -d "$B/wp2gen" ] || { echo "no $B/wp2gen"; exit 3; }
mkdir -p "$GEN/data" "$GEN/logs"
ln -s "$B/wp2gen" "$GEN/scripts"
P=$(dirname "$GEN")
if [ -L "$P/wp1" ]; then [ "$(readlink "$P/wp1")" = /home/ryan/ws/vamr/wp1 ] || { echo "REFUSED: $P/wp1 points elsewhere"; exit 3; }
else [ -e "$P/wp1" ] && { echo "REFUSED: $P/wp1 exists"; exit 3; }; ln -s /home/ryan/ws/vamr/wp1 "$P/wp1"; fi
for sd in fr1_desk fr3_long_office_household; do
  mkdir -p "$GEN/data/$sd/conditions"
  for e in "$W/$sd"/*; do
    n=$(basename "$e")
    case "$n" in conditions|selftest_*) continue;; esac
    ln -s "$e" "$GEN/data/$sd/$n"
  done
done
ln -s "$W/fr1_desk/conditions/fr1_clean" "$GEN/data/fr1_desk/conditions/fr1_clean"
C3=$(readlink -f /home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2/data/fr3_long_office_household/conditions/fr3_clean)
ln -s "$C3" "$GEN/data/fr3_long_office_household/conditions/fr3_clean"
echo "# gen workspace $GEN  $(date '+%Y-%m-%d %H:%M:%S %Z')  bundle $(basename "$B")"
ls -la "$GEN" "$GEN/data/fr1_desk" "$GEN/data/fr3_long_office_household" "$GEN/data/fr1_desk/conditions" "$GEN/data/fr3_long_office_household/conditions" "$P/wp1"
