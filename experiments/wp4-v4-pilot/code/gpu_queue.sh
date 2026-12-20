#!/bin/bash
# Round-4 pilot GPU queue (FROZEN_RULES_v4_pose.md 9.4-9.6), inside WSL:   bash gpu_queue.sh <bundle name> [stop file]
# P1 -> decide P1 (fixes E*) -> P2 -> decide P2 -> P3a -> decide P3a -> P3b only if P3a keeps Clean -> decide P3b.
# Each run is trained once in the P-map sandbox and scored on val (N + extra scores); the first failure stops the queue.
# The optional stop file (e.g. on /mnt/f) is written at the end, so a Windows keep-awake helper can end with the queue.
set -uo pipefail
B=${1:?usage: gpu_queue.sh <bundle name> [stop file]}
STOP=${2:-}
RP="$(dirname "$0")/run_pilot.sh"
finish() { [ -n "$STOP" ] && echo "$1 $(date -Is)" > "$STOP"; echo "=== queue $1"; }
step() { bash "$RP" "$B" "$@" || { finish "STOPPED at: $*"; exit 1; }; }
step run P1;  step decide P1
step run P2;  step decide P2
step run P3a; step decide P3a
if python3 -c "import json,os,sys; sys.exit(0 if json.load(open(os.path.expanduser('~/wp4v4p/outputs/pilot/decision_P3a.json')))['run_P3b'] else 1)"; then
  step run P3b; step decide P3b
else
  echo "P3b not run: E1 did not keep Clean (9.6)"
fi
finish "DONE"
