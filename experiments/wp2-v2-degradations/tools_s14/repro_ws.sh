#!/usr/bin/env bash
# WP2 v2 s14: set up a fresh, separate workspace for CPU reproduction checks (no GPU, no training, no sealed/).
#   bash tools_s14/repro_ws.sh <new workspace dir>      (run from anywhere; the source workspace = parent of tools_s14/)
# Creates <new>/scripts (byte copy of the frozen code set, sha256 list compared with logs/env/code_deployed.json),
# <new>/data/fr1_desk/ and <new>/data/fr3_long_office_household/ holding READ-ONLY symlinks to the frozen scene files
# (split, views, locks, norm, levels, frames, raw, clean condition), read-only links to the run records and locks under
# outputs/ (for re-scoring), and empty logs/ folders.
# New conditions built there go to <new>/data/<scene>/<group>/ (never into the source workspace).
# Refuses an existing target. Exit 0 = ready, 1 = code list differs from the deployed list.
set -euo pipefail
SRC="${V2_SRC_WS:-$(cd "$(dirname "$0")/.." && pwd)}"   # V2_SRC_WS only for a dry run of this helper
NEW=${1:?target directory}
[ -e "$NEW" ] && { echo "refused: $NEW exists"; exit 2; }
mkdir -p "$NEW"; NEW="$(cd "$NEW" && pwd)"
case "$NEW/" in "$SRC/scripts/"*|"$SRC/data/"*|"$SRC/outputs/"*) echo "refused: target inside a source folder"; exit 2;; esac
mkdir -p "$NEW/logs/data" "$NEW/logs/env" "$NEW/outputs"
cp -a "$SRC/scripts" "$NEW/scripts"
find "$NEW/scripts" -type d -name __pycache__ -prune -exec rm -rf {} +
( cd "$NEW" && find scripts -type d -name __pycache__ -prune -o -type f \( -name '*.py' -o -name '*.sh' -o -name '*.yml' \) -print \
    | LC_ALL=C sort | xargs -d '\n' sha256sum > logs/env/code_copy.sha256 )
L=$(sha256sum < "$NEW/logs/env/code_copy.sha256" | cut -d' ' -f1)
D=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['list_sha256'])" "$SRC/logs/env/code_deployed.json")
echo "code list sha256 copy=$L deployed=$D files=$(wc -l < "$NEW/logs/env/code_copy.sha256")"
for sc in fr1_desk fr3_long_office_household; do
  mkdir -p "$NEW/data/$sc/conditions"
  for f in split.json SPLIT_v2.txt views.json split.lock.json norm.json levels.json levels.lock.json undist.json \
           check_data.json RAW_CHECK.json frames raw; do
    [ -e "$SRC/data/$sc/$f" ] && ln -s "$SRC/data/$sc/$f" "$NEW/data/$sc/$f"
  done
  c=${sc%%_*}; ln -s "$SRC/data/$sc/conditions/${c}_clean" "$NEW/data/$sc/conditions/${c}_clean"
done
# read-only links to the frozen run records and locks (the report script reads them; it writes only
# outputs/<scene>/report_<split>/ of the NEW workspace). Never linked: sealed/ is inside the run folders but no script
# used here reads it; report_* and campaign/ are not linked.
for f in calibration rules.json val_frozen.json excluded_attempts.json queue manifest manifest.lock.json \
         test_opened.json test_opened; do
  [ -e "$SRC/outputs/$f" ] && ln -s "$SRC/outputs/$f" "$NEW/outputs/$f"
done
for s in fr1 fr3; do
  mkdir -p "$NEW/outputs/$s"
  for f in runs densify joint_axes.json; do
    [ -e "$SRC/outputs/$s/$f" ] && ln -s "$SRC/outputs/$s/$f" "$NEW/outputs/$s/$f"
  done
done
echo "source workspace: $SRC"; echo "new workspace:    $NEW"
[ "$L" = "$D" ] || { echo "CODE LIST DIFFERS"; exit 1; }
echo "READY"
