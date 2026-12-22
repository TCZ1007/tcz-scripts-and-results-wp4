#!/bin/bash
# Unattended continuation of the final experiment (FROZEN_RULES_v4_pose.md 23.8, 23.9, 23.16-23.18), started
# 2026-12-22 night, inside WSL, next to the resume chain (run_final_chain.sh gpu-resume, whose queue trains 1b, 1c, 1d);
# run from a copy (the launcher copies the code folder):
#   bash run_final_orchestrator.sh <bundle name>
# 1. 1b, configuration by configuration: as soon as a configuration's 24 runs are trained, score them on validation
#    (official + P; the scorer pauses the GPU queue while it renders), write the tables, copy them into the repository.
# 2. After the first three configurations: the CPU prep of phases 2, 3 and 4 (nice 19).  No scoring while a prep runs
#    (the P probe slows down by tens of times next to multi-threaded solves); configurations finished meanwhile are
#    scored after it.
# 3. When the resume chain has ended (phase-1 scoring, TTO, tables): the no-amplification follow-up list from the table
#    (23.18) and its prep in the background; then the queues of phase 2 (+ follow-up), 3 and 4, each scored when it ends.
#    Every queue also lists the earlier sub-phases, so a row left untrained by an operational failure is picked up first.
# The test set is not scored here (once, at the very end, by hand).
set -uo pipefail
B=${1:?usage: run_final_orchestrator.sh <bundle name>}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
F="$HOME/wp4v4p/outputs/final_v23"
REPO="/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot"
ALL="1a,1b,1c,1d,2,2x,3,4"
log() { echo "$(date -Is) $*"; }

queue_alive() { pgrep -f "final_v23.py train" > /dev/null; }
prep_busy() { pgrep -f "run_final_prep.sh" > /dev/null || pgrep -f "final_v23.py prep" > /dev/null; }
done_n() {          # trained runs of configuration $1 in 1b (row state "done" in the driver's plan)
  bash "$HERE/final_v23.sh" "$B" plan --subs 1b 2>/dev/null | awk -v c="$1" '$5 == c && $6 == "done"' | wc -l
}
wait_block() {      # until the configuration's 24 runs are trained, or the queue is gone
  local n
  while true; do
    n=$(done_n "$1")
    [ "$n" -ge 24 ] && { log "block $1: 24 / 24 trained"; return 0; }
    queue_alive || { log "block $1: $n / 24 trained and no queue is running; going on"; return 1; }
    sleep 600
  done
}
score() {           # $1 sub-phases, $2 tag [, "tto"]: official + P (+ TTO), then the tables, copied into the repository
  while prep_busy || pgrep -f "score_v23.py" > /dev/null; do sleep 300; done
  log "scoring $1 ($2)"
  bash "$HERE/score_v23.sh" "$B" score --subs "$1" > "$F/score_$2.log" 2>&1 || log "scoring $2 failed (see score_$2.log)"
  if [ "${3:-}" = tto ]; then      # TTO belongs to 1d (23.9): the resume chain runs it after phase 1; later only leftovers
    bash "$HERE/score_v23.sh" "$B" tto > "$F/tto_$2.log" 2>&1 || log "TTO $2 failed (see tto_$2.log)"
  fi
  bash "$HERE/score_v23.sh" "$B" table > "$F/table_$2.log" 2>&1 || log "table $2 failed (see table_$2.log)"
  mkdir -p "$REPO/outputs/final_v23" && cp "$F"/tables/final_v23.* "$REPO/outputs/final_v23/" && log "tables copied ($2)"
}

# ---- 1. the first three configurations of 1b
log "orchestrator started (bundle $B, code $HERE)"
for cfg in nf nf_depth_e nf_depth; do
  wait_block "$cfg"
  score 1b "1b_$cfg"
done

# ---- 2. prep of phases 2, 3 and 4 (CPU, nice 19), then the configurations finished meanwhile
log "prep 2 3 4 (chain_cpu5.log)"
nice -n 19 bash "$HERE/run_final_chain.sh" cpu "$B" "2 3 4" > "$F/chain_cpu5.log" 2>&1
log "prep 2 3 4 ended: $(tail -1 "$F/chain_cpu5.log")"
for cfg in frozen_depth nf_e robust; do
  wait_block "$cfg"
  score 1b "1b_$cfg"
done
for cfg in nfL_depth_e nfS_depth_e nfD_depth_e; do
  wait_block "$cfg"
done
score 1b "1b_schedules"

# ---- 3. after the resume chain (queue 1b, 1c, 1d; phase-1 scoring, TTO, tables)
while pgrep -f "run_final_chain.sh gpu-resume" > /dev/null; do sleep 600; done
log "resume chain ended: $(tail -1 "$F/chain_gpu3.log")"
if bash "$HERE/final_v23.sh" "$B" noamp --table "$F/tables/final_v23.json" > "$F/noamp.log" 2>&1; then
  n=$(bash "$HERE/final_v23.sh" "$B" plan --subs 2x 2>/dev/null | awk '$1 == "2x"' | wc -l)
  log "no-amplification follow-up (23.18): $n rows (noamp.log)"
  if [ "$n" -gt 0 ]; then
    nice -n 19 bash "$HERE/run_final_chain.sh" cpu "$B" "2xchk 2x" > "$F/chain_cpu6.log" 2>&1 &
    sleep 30
    log "follow-up prep started in the background (chain_cpu6.log)"
  fi
else
  log "no-amplification follow-up NOT decided (see noamp.log); phase 2 runs without it"
fi
prev="1b,1c,1d"
for sub in 2,2x 3 4; do
  log "queue $prev,$sub"
  bash "$HERE/final_v23.sh" "$B" train --subs "$prev,$sub" > "$F/queue_${sub/,/_}.log" 2>&1
  log "queue $prev,$sub ended: $(tail -2 "$F/queue_${sub/,/_}.log" | head -1)"
  score "$ALL" "phase${sub/,/_}" tto
  prev="$prev,$sub"
done
log "phases 2, 3 and 4 trained and scored; the test set is scored once, by hand"
