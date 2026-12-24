#!/bin/bash
# Unattended continuation of the final experiment (FROZEN_RULES_v4_pose.md 23.8, 23.9, 23.16-23.19, 23.27), inside WSL, run from
# a copy (the launcher copies the code folder):
#   bash run_final_orchestrator.sh <bundle name>
# Version 2 (2026-12-22 23:55): the GPU queue of 1b, 1c, 1d started by the resume chain keeps running; the resume chain's
# shell was stopped, and its steps after the queue (phase-1 scoring, TTO, tables) are done here, with the fixed P.
# 0. Rule 23.19: the probe must still reproduce outputs/expo_probe/ bitwise on the 8 k4, k5 Frozen runs (else STOP);
#    then the P records metered at the input poses move to expoP_v1_input_poses/ and are recomputed (with 1a, 1b).
#    Skipped when already done (v2 did it 2026-12-22 23:59).
# Version 3 (2026-12-23 00:15): the same steps; the copy carries score_v23.py with rule 23.20 (TTO also for Method A
# and the external pipeline).
# Version 4 (2026-12-23 09:00): after F: ran full at 08:30 (the WSL disk lives on F:), a disk guard: below 30 GB free
# on F: the queue pauses between trainings (PAUSE_DISK) and a line goes to the log; at 50 GB it resumes.  Restarting
# from the top is safe: steps already done are skipped or find nothing to do.
# Version 5 (2026-12-23 10:29): rule 23.21, the configurations with the depth loss are retrained with the right depth
# unit (bundle r); the voided runs were moved to attempts before the start.
# Version 6 (2026-12-23 evening): rule 23.25, Method B = e1h, the decision by left-out loops (bundle s).  The queue also
# lists 1a: its e1h rows are earlier runs (Frozen or e1s) unless a cell needs its own training.
# Version 7 (2026-12-24 10:00): rule 23.27, a new order of the trainings that are left: first what the main text of the report
# needs, then what only goes into the appendix.  The same rows as before, the same bundle, the same scoring.  The queue now runs
# inside this script, stage by stage (v23_spec.STAGES); after each stage its runs are scored on validation (official + P), the
# tables are written and copied into the repository.  Starting again from the top is safe: finished stages find nothing to do.
#   robust (rest) -> combined -> exposure; then the no-amplification decision (23.18) and its prep in the background
#   -> levels -> followup -> a_levels; then TTO -> ablation -> show -> a_variants -> schedules -> robust_plain
# The test set is not scored here (once, at the very end, by hand).
set -uo pipefail
B=${1:?usage: run_final_orchestrator.sh <bundle name>}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
F="$HOME/wp4v4p/outputs/final_v23"
REPO="/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot"
ALL="1a,1b,1c,1d,2,2x,3,4"
QUEUE_INSIDE=1                                # read by resume_after_crash.sh: no separate queue to start
log() { echo "$(date -Is) $*"; }

prep_busy() { pgrep -f "run_final_prep.sh" > /dev/null || pgrep -f "final_v23.py prep" > /dev/null; }
score() {           # $1 sub-phases, $2 tag: official + P, then the tables, copied into the repository
  while prep_busy || pgrep -f "score_v23.py" > /dev/null; do sleep 120; done
  log "scoring $1 ($2)"
  bash "$HERE/score_v23.sh" "$B" score --subs "$1" > "$F/score_$2.log" 2>&1 || log "scoring $2 failed (see score_$2.log)"
  tables "$2"
}
tables() {          # $1 tag
  bash "$HERE/score_v23.sh" "$B" table > "$F/table_$1.log" 2>&1 || log "table $1 failed (see table_$1.log)"
  mkdir -p "$REPO/outputs/final_v23" && cp "$F"/tables/final_v23.* "$REPO/outputs/final_v23/" && log "tables copied ($1)"
}
stage() {           # $1 stage of v23_spec.STAGES, $2 sub-phases to score
  log "stage $1"
  bash "$HERE/final_v23.sh" "$B" train --stages "$1" >> "$F/queue_$1.log" 2>&1
  local rc=$?
  log "stage $1 ended (exit $rc): $(tail -2 "$F/queue_$1.log" | head -1)"
  [ $rc -eq 0 ] || { log "STOP: the queue of stage $1 failed"; exit 1; }
  score "$2" "$1"
}

disk_guard() {      # F: hosts the WSL disk (F:\WSL\Ubuntu): pause the queue below 30 GB free, resume at 50 GB
  local free
  while true; do
    free=$(df -BG --output=avail /mnt/f 2>/dev/null | tail -1 | tr -dc 0-9)
    if [ -n "$free" ]; then
      if [ "$free" -lt 30 ] && [ ! -e "$F/PAUSE_DISK" ]; then
        echo "F: $free GB free $(date -Is)" > "$F/PAUSE_DISK"; log "DISK GUARD: F: has $free GB free; queue paused (PAUSE_DISK)"
      elif [ "$free" -ge 50 ] && [ -e "$F/PAUSE_DISK" ]; then
        rm -f "$F/PAUSE_DISK"; log "DISK GUARD: F: has $free GB free again; queue resumes"
      fi
    fi
    sleep 300
  done
}

# ---- 0. rule 23.19
log "orchestrator v7 started (bundle $B, code $HERE)"
disk_guard &
GUARD=$!
trap 'kill $GUARD 2>/dev/null' EXIT
log "disk guard running (F: free now $(df -BG --output=avail /mnt/f | tail -1 | tr -d ' '))"
if grep -q "P reproduced bitwise: 8 / 8" "$F/p_check_23_19.log" 2>/dev/null && [ -f "$F/expoP_v1_input_poses/MOVED.json" ]; then
  log "23.19 check, move and recompute already done (p_check_23_19.log, migrate_p.log, score_23_19_recompute.log)"
else
  bash "$HERE/score_v23.sh" "$B" p_check --ref "$REPO/outputs/expo_probe" > "$F/p_check_23_19.log" 2>&1 || {
    log "STOP: P re-check failed (p_check_23_19.log)"; exit 1; }
  log "23.19 P re-check: $(grep 'P reproduced' "$F/p_check_23_19.log")"
  bash "$HERE/score_v23.sh" "$B" migrate_p > "$F/migrate_p.log" 2>&1 || { log "STOP: migrate_p failed (migrate_p.log)"; exit 1; }
  log "$(grep '^23.19' "$F/migrate_p.log")"
  score 1a,1b "23_19_recompute"
fi

# ---- 1. main text: the rest of Robust (running since 07:26), the combined degradations, the exposure correction
stage robust 1a,1b
stage combined 1c
stage exposure 1c,2
if bash "$HERE/final_v23.sh" "$B" noamp --table "$F/tables/final_v23.json" > "$F/noamp.log" 2>&1; then
  n=$(bash "$HERE/final_v23.sh" "$B" plan --subs 2x 2>/dev/null | awk '$1 == "2x"' | wc -l)
  log "no-amplification follow-up (23.18): $n rows (noamp.log)"
  if [ "$n" -gt 0 ]; then
    nice -n 19 bash "$HERE/run_final_chain.sh" cpu "$B" "2xchk 2x" > "$F/chain_cpu6.log" 2>&1 &
    sleep 30
    log "follow-up prep started in the background (chain_cpu6.log)"
  fi
else
  log "no-amplification follow-up NOT decided (see noamp.log); going on without it"
fi

# ---- 2. main text: L3 and L4, the follow-up of the combinations, Method A at L3 and L4
stage levels 2
stage followup 2x
stage a_levels 4

# ---- 3. appendix only
while prep_busy || pgrep -f "score_v23.py" > /dev/null; do sleep 120; done
log "TTO (23.6, 23.20)"
bash "$HERE/score_v23.sh" "$B" tto > "$F/tto_v7.log" 2>&1 || log "TTO failed (see tto_v7.log)"
tables tto
stage ablation 1c,1d,2
stage show 3
stage a_variants 4
stage schedules 1a,1b
stage robust_plain 1c
score "$ALL" "all"
log "all stages trained and scored; the test set is scored once, by hand"
