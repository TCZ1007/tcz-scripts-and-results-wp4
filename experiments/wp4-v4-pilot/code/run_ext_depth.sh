#!/bin/bash
# Rule 23.47 (ORB-SLAM3 maps with the depth loss), inside WSL, run from a copy of the code and scripts folders:
#   bash run_ext_depth.sh <bundle name>
# Six trainings on the Clean packages of `ext` (one map per scene and seed; the other conditions are rendered from it), seed by seed,
# each scored on validation.  The test split is not scored.
set -uo pipefail
B=${1:?usage: run_ext_depth.sh <bundle name>}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
F="$HOME/wp4v4p/outputs/final_v23"
log() { echo "$(date -Is) $*"; }
pgrep -f "run_final_prep.sh|final_v23.py (prep|train)|score_v23.py" > /dev/null && { log "STOP: another driver of WP4 is running"; exit 1; }
for k in 4 5 6; do
  free=$(df -BG --output=avail /mnt/f | tail -1 | tr -dc 0-9)
  [ "$free" -ge 40 ] || { log "STOP: F: has only $free GB free"; exit 1; }
  log "ext_depth k$k"
  bash "$HERE/final_v23.sh" "$B" train --stages ext_depth --seeds "$k" >> "$F/queue_ext_depth.log" 2>&1 || { log "STOP: the queue of k$k failed (queue_ext_depth.log)"; exit 1; }
  log "k$k: $(bash "$HERE/final_v23.sh" "$B" plan --stages ext_depth --seeds "$k" | grep -E '^\{')"
  bash "$HERE/score_v23.sh" "$B" score --subs 7 >> "$F/score_ext_depth.log" 2>&1 || { log "STOP: scoring after k$k failed (score_ext_depth.log)"; exit 1; }
done
log "ORB-SLAM3 with the depth loss done"
