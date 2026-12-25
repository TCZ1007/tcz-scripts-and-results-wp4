#!/bin/bash
# GPU check of rule 23.32: trains and scores packages of real_errors_gpu.py between two runs of the queue, inside WSL:
#   bash real_errors_gpu.sh <bundle name> <package> ...      or   <bundle name> @<file with one package per line>   (lines may be added while it runs)
# The queue waits while its PAUSE file exists; the file is removed at the end, also after an error.  Nothing of the queue is changed.
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: real_errors_gpu.sh <bundle name> <package> ...}"
shift
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
G="$WP4V4P/realdrift/gpu" PAUSE="$OUT/final_v23/PAUSE"
export WP4V3_OUT_ROOTS="$G/out"
mkdir -p "$G/out" "$G/P" "$G/logs"
[ -e "$PAUSE" ] && { echo "the queue is already paused: $(cat "$PAUSE")"; exit 1; }
wp2() { case "$1" in fr1) echo "$WP2_DATA/fr1_desk";; *) echo "$WP2_DATA/fr3_long_office_household";; esac; }
trained() { "$PY" -c 'import json, sys; sys.exit(json.load(open(sys.argv[1])).get("ok") is not True)' "$1/run_meta.json" 2>/dev/null; }

echo "real_errors_gpu $(date -Is)" > "$PAUSE"
trap 'rm -f "$PAUSE"; echo "queue released $(date +%T)"' EXIT
trap 'exit 1' INT TERM
while pgrep -f robust3dgs.v3.train_v3 > /dev/null; do sleep 5; done
echo "queue waits, start $(date +%T)"
cd "$WP4V4P" || exit 1
case "${1:-}" in @*) LIST=${1#@};; *) LIST=$(mktemp); printf '%s\n' "$@" > "$LIST";; esac
i=0
while i=$((i + 1)); p=$(sed -n "${i}p" "$LIST"); [ -n "$p" ]; do
  s=${p%%_*} r="$G/out/${p%%_*}/runs/${p}_frozen"
  if ! trained "$r"; then
    t=$(date +%s)
    "$PY" -m robust3dgs.v3.train_v3 --pkg-root "$G/pkg" --scene "$s" --pkg "$p" --k 4 --method frozen --out "$G/out" --wp2-scene-dir "$(wp2 "$s")" > "$G/logs/train_$p.log" 2>&1
    echo "$(date +%T) $p trained, exit $?, $(($(date +%s) - t)) s"
  fi
  trained "$r" || { echo "$p: no finished run in $r"; continue; }
  if [ ! -s "$r/eval_v3/val_summary.json" ]; then
    "$PY" -m robust3dgs.v3.score_v3 run --run-dir "$r" --pkg-root "$G/pkg" --wp2-scene-dir "$(wp2 "$s")" --split val --extra-exposure > "$G/logs/score_$p.log" 2>&1 || echo "$p: scoring failed"
  fi
  if [ ! -s "$G/P/${p}_frozen.json" ]; then
    "$PY" "$SRC/expo_metering_probe.py" --pkg-root "$G/pkg" --wp2-data "$WP2_DATA" --out "$G/P" "$r" > "$G/logs/P_$p.log" 2>&1 || echo "$p: P failed"
  fi
done
echo "finished $(date +%T)"
