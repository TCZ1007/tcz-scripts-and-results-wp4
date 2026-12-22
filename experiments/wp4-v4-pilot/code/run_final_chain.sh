#!/bin/bash
# Unattended continuation of phase 1 (FROZEN_RULES_v4_pose.md 23.8, 23.9), inside WSL:
#   bash run_final_chain.sh cpu <bundle>    after prep 1a ends: prep 1b, then 1c, then 1d (each with run_final_prep.sh)
#   bash run_final_chain.sh gpu <bundle>    after the 1a queue ends: score 1a on validation (official + P) and write the
#                                           interim tables; compare the k4 / k5 Frozen P with outputs/expo_probe/;
#                                           then the GPU queue of 1b, 1c, 1d
# Run from a copy (the launcher copies the code folder), so the repository can change meanwhile.
set -uo pipefail
WHAT=${1:?cpu|gpu}
B=${2:?bundle name}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
F="$HOME/wp4v4p/outputs/final_v23"
REPO="/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot"
log() { echo "$(date -Is) $*"; }
if [ "$WHAT" = cpu ]; then
  # optional 3rd argument: the sub-phases to prep (default "1b 1c 1d"); PREP_MODES_1B limits 1b's solve modes
  SUBS=${3:-1b 1c 1d}
  while pgrep -f "run_final_prep.sh .* 1a" > /dev/null; do sleep 120; done
  log "prep 1a has ended"
  for sub in $SUBS; do
    pm=""; [ "$sub" = 1b ] && pm="${PREP_MODES_1B:-}"
    log "prep $sub ${pm:+(modes $pm)}"
    PREP_MODES="$pm" bash "$HERE/run_final_prep.sh" "$B" "$sub" > "$F/prep_$sub.log" 2>&1 || { log "prep $sub STOPPED (see prep_$sub.log)"; exit 1; }
  done
  log "prep $SUBS DONE"
elif [ "$WHAT" = gpu ]; then
  while pgrep -f "final_v23.py train --subs 1a" > /dev/null; do sleep 120; done
  log "queue 1a has ended"
  bash "$HERE/score_v23.sh" "$B" score --subs 1a > "$F/score_1a.log" 2>&1 || log "scoring 1a failed (see score_1a.log)"
  bash "$HERE/score_v23.sh" "$B" table > "$F/table_1a.log" 2>&1 || log "table failed (see table_1a.log)"
  mkdir -p "$REPO/outputs/final_v23" && cp "$F"/tables/final_v23.* "$REPO/outputs/final_v23/" && log "tables copied to the repository"
  python3 - "$REPO/outputs/expo_probe" "$F/expoP" > "$F/p_repro_frozen_k45.txt" 2>&1 <<'PY'
import glob, json, os, sys
ref, new = sys.argv[1], sys.argv[2]
n = bad = 0
for k in (4, 5):
    for f in sorted(glob.glob(os.path.join(ref, "k%d" % k, "fr*_k%d_frozen.json" % k))):
        p = os.path.join(new, os.path.basename(f))
        if not os.path.exists(p):
            print("missing", os.path.basename(f)); bad += 1; n += 1; continue
        a, b = json.load(open(f)), json.load(open(p))
        same = a["val"] == b["val"] and a["C"] == b["C"] and all(
            a["per_view"][v]["gain_P"] == b["per_view"][v]["gain_P"] and a["per_view"][v]["P"] == b["per_view"][v]["P"]
            for v in a["per_view"])
        n += 1; bad += not same
        print("%-40s bitwise %s" % (os.path.basename(f), same))
print("P reproduced bitwise: %d / %d" % (n - bad, n))
PY
  log "$(tail -1 "$F/p_repro_frozen_k45.txt")"
  log "queue 1b,1c,1d"
  bash "$HERE/final_v23.sh" "$B" train --subs 1b,1c,1d > "$F/queue_1bcd.log" 2>&1
  log "queue 1b,1c,1d ended"
elif [ "$WHAT" = gpu-resume ]; then
  # replaces a gpu chain whose 1a scoring is still running (23.16: the queue needs a newer bundle): wait for that scoring,
  # start the CPU prep of the sub-phases in CPU_SUBS (nice 19), interim tables and P check, the queue of QUEUE_SUBS, then
  # the phase-1 scoring, TTO and tables (what ttowait did)
  QUEUE_SUBS=${3:-1b,1c,1d}
  CPU_SUBS=${4:-1b 1d}
  while pgrep -f "score_v23.sh .* score --subs 1a" > /dev/null; do sleep 60; done
  log "scoring 1a has ended"
  if [ "$CPU_SUBS" != "-" ]; then                         # "-": the CPU prep is already running elsewhere
    nice -n 19 bash "$HERE/run_final_chain.sh" cpu "$B" "$CPU_SUBS" > "$F/chain_cpu4.log" 2>&1 &
    sleep 5
    log "cpu chain started for $CPU_SUBS (chain_cpu4.log)"
  fi
  bash "$HERE/score_v23.sh" "$B" table > "$F/table_1a.log" 2>&1 || log "table failed (see table_1a.log)"
  mkdir -p "$REPO/outputs/final_v23" && cp "$F"/tables/final_v23.* "$REPO/outputs/final_v23/" && log "tables copied to the repository"
  python3 - "$REPO/outputs/expo_probe" "$F/expoP" > "$F/p_repro_frozen_k45.txt" 2>&1 <<'PY'
import glob, json, os, sys
ref, new = sys.argv[1], sys.argv[2]
n = bad = 0
for k in (4, 5):
    for f in sorted(glob.glob(os.path.join(ref, "k%d" % k, "fr*_k%d_frozen.json" % k))):
        p = os.path.join(new, os.path.basename(f))
        if not os.path.exists(p):
            print("missing", os.path.basename(f)); bad += 1; n += 1; continue
        a, b = json.load(open(f)), json.load(open(p))
        same = a["val"] == b["val"] and a["C"] == b["C"] and all(
            a["per_view"][v]["gain_P"] == b["per_view"][v]["gain_P"] and a["per_view"][v]["P"] == b["per_view"][v]["P"]
            for v in a["per_view"])
        n += 1; bad += not same
        print("%-40s bitwise %s" % (os.path.basename(f), same))
print("P reproduced bitwise: %d / %d" % (n - bad, n))
PY
  log "$(tail -1 "$F/p_repro_frozen_k45.txt")"
  log "queue $QUEUE_SUBS"
  bash "$HERE/final_v23.sh" "$B" train --subs "$QUEUE_SUBS" > "$F/queue_1bcd.log" 2>&1
  log "queue $QUEUE_SUBS ended"
  bash "$HERE/score_v23.sh" "$B" score --subs "1a,$QUEUE_SUBS" > "$F/score_1bcd.log" 2>&1 || log "phase-1 scoring failed"
  bash "$HERE/score_v23.sh" "$B" tto > "$F/tto.log" 2>&1 || log "TTO failed"
  bash "$HERE/score_v23.sh" "$B" table > "$F/table_phase1.log" 2>&1 || log "phase-1 table failed"
  cp "$F"/tables/final_v23.* "$REPO/outputs/final_v23/" && log "phase-1 scoring, TTO and tables done; tables copied"
fi
