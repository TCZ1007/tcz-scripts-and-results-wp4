#!/bin/bash
# CPU side of one sub-phase of the final experiment (FROZEN_RULES_v4_pose.md 23.9), inside WSL:
#   bash run_final_prep.sh <bundle name> <sub-phase> [wait-for file]
#   PREP_MODES=robust bash run_final_prep.sh ...      only these solve modes in step 3 (default: all of the sub-phase)
# 1. conditions, N packages and caches of all seeds (no solve);  2. if a wait-for file is given, wait until it exists and
# starts with DONE (e.g. the e1s check's done file: its solves share the traj folders);  3. the full prep (solves,
# per-cell checks, Y packages).  outputs/final_v23/prep_running is kept while this runs, so the GPU queue waits for it.
set -uo pipefail
B=${1:?usage: run_final_prep.sh <bundle name> <sub-phase> [wait-for file]}
SUB=${2:?sub-phase}
WAITF=${3:-}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FIN="$HOME/wp4v4p/outputs/final_v23"
mkdir -p "$FIN"
hold() { echo "$SUB $1 $(date -Is) (run_final_prep.sh)" > "$FIN/prep_running"; }
hold "start"
bash "$HERE/final_v23.sh" "$B" prep --sub "$SUB" --steps conds,pkgs,caches || { rm -f "$FIN/prep_running"; echo "=== STOPPED (stage 1)"; exit 1; }
hold "waiting"
if [ -n "$WAITF" ]; then
  echo "waiting for $WAITF $(date -Is)"
  while [ ! -f "$WAITF" ]; do sleep 60; done
  if ! grep -q '^DONE' "$WAITF"; then rm -f "$FIN/prep_running"; echo "=== STOPPED: $WAITF says $(cat "$WAITF")"; exit 1; fi
  echo "wait-for file says DONE $(date -Is)"
fi
hold "solves"
bash "$HERE/final_v23.sh" "$B" prep --sub "$SUB" ${PREP_MODES:+--modes "$PREP_MODES"} || { rm -f "$FIN/prep_running"; echo "=== STOPPED (stage 2)"; exit 1; }
rm -f "$FIN/prep_running"
echo "=== prep $SUB DONE $(date -Is)"
