#!/usr/bin/env bash
# D2 option A (EXPERIMENT_PLAN §3): derived dataset dir with symlinks only, nothing copied, nothing
# written into the original data.
#   data/truck_ns/images   -> <truck>/images
#   data/truck_ns/images_2 -> <truck>/images     (so the colmap dataparser finds "downscaled" images
#                                                  and never asks to downscale; see plan §3)
#   data/truck_ns/sparse   -> <truck>/sparse
# Idempotent: creates missing links, verifies existing ones; fails if any link points elsewhere or if
# data/truck_ns contains anything besides these three links.
# Usage: bash scripts/05_make_truck_ns.sh
set -euo pipefail
WS=/home/ryan/ws/vamr/nerfstudio
TRUCK=/home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck
D="$WS/data/truck_ns"
LOG="$WS/logs/data/05_make_truck_ns.txt"
mkdir -p "$WS/logs/data"
exec > >(tee -a "$LOG") 2>&1
echo "=== $(date -Is) 05_make_truck_ns.sh"

[[ -d "$TRUCK/images" && -d "$TRUCK/sparse/0" ]] || { echo "ERROR: $TRUCK lacks images/ or sparse/0"; exit 1; }
[[ ! -L "$D" ]] || { echo "ERROR: $D itself must not be a symlink"; exit 1; }
[[ ! -e "$D" || -d "$D" ]] || { echo "ERROR: $D exists and is not a directory"; exit 1; }
mkdir -p -- "$D"
declare -A WANT=([images]="$TRUCK/images" [images_2]="$TRUCK/images" [sparse]="$TRUCK/sparse")

# nothing else may live in truck_ns (dotglob: hidden entries too)
shopt -s dotglob nullglob
for e in "$D"/*; do
  b=$(basename "$e")
  [[ -n "${WANT[$b]+x}" ]] || { echo "ERROR: unexpected entry $e"; exit 1; }
done
shopt -u dotglob nullglob

for name in images images_2 sparse; do
  p="$D/$name"; t="${WANT[$name]}"
  if [[ -L "$p" ]]; then
    cur=$(readlink "$p")
    [[ "$cur" == "$t" ]] || { echo "ERROR: $p -> $cur (expected $t)"; exit 1; }
    echo "ok      $p -> $cur"
  elif [[ -e "$p" ]]; then
    echo "ERROR: $p exists and is not a symlink"; exit 1
  else
    ln -s "$t" "$p"
    echo "created $p -> $t"
  fi
done
ls -la "$D"
echo "images: $(find -L "$D/images" -maxdepth 1 -type f | wc -l) files; images_2: $(find -L "$D/images_2" -maxdepth 1 -type f | wc -l) files"
echo "=== $(date -Is) DONE"
