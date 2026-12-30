#!/bin/bash
# Rule 23.46 (Method A under drift), inside WSL, run from a copy of the code folder:
#   bash run_a_drift.sh <bundle name>
# Match caches of the drift conditions (CPU, seconds), then H + Depth + E, seed by seed (L + Depth + E was cancelled by the user
# on 2026-12-30); every seed is scored on validation as soon as it is trained.  The test split is not scored here (once, by hand, at the end).
set -uo pipefail
B=${1:?usage: run_a_drift.sh <bundle name>}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
F="$HOME/wp4v4p/outputs/final_v23"
REPO="/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot"
log() { echo "$(date -Is) $*"; }
pgrep -f "run_final_prep.sh|final_v23.py (prep|train)|score_v23.py" > /dev/null && { log "STOP: another driver of WP4 is running"; exit 1; }
bash "$HERE/final_v23.sh" "$B" prep --sub 6 --steps conds,pkgs,caches > "$F/prep_a_drift.log" 2>&1 || { log "STOP: the preparation failed (prep_a_drift.log)"; exit 1; }
for st in a_drift_H; do
  for k in 4 5 6; do
    free=$(df -BG --output=avail /mnt/f | tail -1 | tr -dc 0-9)
    [ "$free" -ge 40 ] || { log "STOP: F: has only $free GB free"; exit 1; }
    log "stage $st k$k"
    bash "$HERE/final_v23.sh" "$B" train --stages "$st" --seeds "$k" >> "$F/queue_$st.log" 2>&1 || { log "STOP: the queue of $st k$k failed (queue_$st.log)"; exit 1; }
    log "$st k$k: $(bash "$HERE/final_v23.sh" "$B" plan --stages "$st" --seeds "$k" | grep -E '^\{')"
    bash "$HERE/score_v23.sh" "$B" score --subs 6 >> "$F/score_a_drift.log" 2>&1 || { log "STOP: scoring after $st k$k failed (score_a_drift.log)"; exit 1; }
    bash "$HERE/score_v23.sh" "$B" table > "$F/table_a_drift.log" 2>&1 && cp "$F"/tables/final_v23.* "$REPO/outputs/final_v23/" && log "$st k$k scored, tables copied" || log "the table after $st k$k failed (table_a_drift.log)"
  done
done
log "Method A under drift done"
