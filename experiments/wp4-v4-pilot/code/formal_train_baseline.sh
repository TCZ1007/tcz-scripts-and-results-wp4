#!/bin/bash
# Preparation for the formal experiment, whose plan is NOT frozen yet (FROZEN_RULES section 11 is a draft):
# build the N packages of seeds k4 / k5 and TRAIN ONLY the baseline X (method plain = input poses as given, no exposure
# model) on the core conditions.  Nothing is scored here: no image-quality number exists until the plan is frozen.
#   bash formal_train_baseline.sh <bundle name> [stop file]          (inside WSL; serial GPU queue)
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: formal_train_baseline.sh <bundle name> [stop file]}"
STOP=${2:-}
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"
LOG="$OUT/pilot/formal_baseline_log.tsv"
finish() { [ -n "$STOP" ] && echo "$1 $(date -Is)" > "$STOP"; echo "=== $1"; }
sd() { [ "$1" = fr1 ] && echo "$WP2_DATA/fr1_desk" || echo "$WP2_DATA/fr3_long_office_household"; }
run() {   # scene, condition folder (relative to the scene dir), k
  local s=$1 rel=$2 k=$3 cell rid rd t0
  cell=$(basename "$rel")
  if [ ! -d "$PKG/$s/$cell" ]; then
    "$PY" -m robust3dgs.v3.package cell --scene "$s" --cond-dir "$(sd "$s")/$rel" --wp2-scene-dir "$(sd "$s")" \
      --pkg-root "$PKG" >> "$OUT/pilot/logs/formal_pkg_$cell.log" 2>&1 || { finish "STOPPED: package $cell"; exit 1; }
  fi
  "$PY" -m robust3dgs.v3.package verify --pkg "$PKG/$s/$cell" --wp2-scene-dir "$(sd "$s")" \
    >> "$OUT/pilot/logs/formal_verify_$cell.log" 2>&1 || { finish "STOPPED: package scan $cell"; exit 1; }
  rid=$("$PY" -c "from robust3dgs.v3 import train_v3 as T; from pathlib import Path; print(T.run_id(T.root_cell(Path('$PKG'), '$s', '$cell'), $k, 'plain'))")
  rd="$OUT/$s/runs/$rid"
  if [ -f "$rd/run_meta.json" ] && python3 -c "import json,sys; sys.exit(0 if json.load(open('$rd/run_meta.json')).get('ok') else 1)"; then
    echo "done already: $rid"; return 0
  fi
  [ -e "$rd" ] && { finish "STOPPED: $rd exists but is not a complete run"; exit 1; }
  t0=$(date +%s)
  "$PY" -m robust3dgs.v3.train_v3 --pkg-root "$PKG" --scene "$s" --pkg "$cell" --k "$k" --method plain --out "$OUT" \
    --wp2-scene-dir "$(sd "$s")" >> "$OUT/pilot/logs/formal_train_$rid.log" 2>&1
  local rc=$?
  sync
  printf "%s\t%s\t%s\t%s\n" "$(date -Is)" "$rid" "$rc" "$(( $(date +%s) - t0 ))" >> "$LOG"
  echo "train $rid exit $rc ($(( $(date +%s) - t0 )) s)"
  [ $rc -eq 0 ] || { finish "STOPPED: train $rid exit $rc"; exit 1; }
}
for k in 4 5; do
  for s in fr1 fr3; do
    if [ "$s" = fr1 ]; then rot=7p34deg; tr=7p46cm; ex=1p27ev; sc=1p62pct; yaw=conditions/fr1_drift_yaw_0p165degpm; bl=conditions/fr1_blur_0p032s
    else rot=4p44deg; tr=12p6cm; ex=1p19ev; sc=1p15pct; yaw=v4p/fr3_drift_yaw_0p0981degpm; bl=v4p/fr3_blur_0p0321s; fi
    run $s v4p/${s}_pose_rot_${rot}_k$k $k
    run $s v4p/${s}_pose_trans_${tr}_k$k $k
    run $s v4p/${s}_pose_rot_2deg__pose_trans_3cm_k$k $k
    run $s v4p/${s}_clean $k
    run $s v4p/${s}_exposure_${ex}_k$k $k
    run $s v4p/${s}_drift_scale_${sc} $k
    run $s $yaw $k
    run $s $bl $k
  done
done
finish "DONE"
