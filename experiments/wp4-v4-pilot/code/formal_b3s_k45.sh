#!/bin/bash
# B3s (FROZEN_RULES section 16, post-hoc), seeds k4 / k5: solves on all 32 cells, the section 16 checks, Y packages, then
# train b3s_plain on the 12 jitter cells WITHOUT scoring (code/score_k45.sh scores).  Stops at the first failure.  The
# driver runs from a copy next to the run outputs, its sha256 logged.
#   bash formal_b3s_k45.sh <bundle name> [stop file] [first step]       (inside WSL)
# SOLVE_JOBS solves at a time (CPU, default 8); GPU_JOBS trainings at a time (default 1: serial, comparable wall times).
set -uo pipefail
SOLVE_JOBS=${SOLVE_JOBS:-8}
GPU_JOBS=${GPU_JOBS:-1}
B="$HOME/wp4v4p/code/${1:?usage: formal_b3s_k45.sh <bundle name> [stop file] [first step]}"
STOP=${2:-}
FIRST=${3:-solves}
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/formal_b3s_k45.py"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"
finish() { [ -n "$STOP" ] && echo "$1 $(date -Is)" > "$STOP"; echo "=== $1"; }
mkdir -p "$OUT/formal/driver"
DRV="$OUT/formal/driver/formal_b3s_k45_$(sha256sum "$SRC" | cut -c1-12).py"
[ -f "$DRV" ] || { cp "$SRC" "$DRV" && chmod a-w "$DRV"; } || { finish "STOPPED: driver copy"; exit 1; }
echo "$(date -Is) bundle=$B driver=$DRV sha256=$(sha256sum "$DRV" | cut -d' ' -f1) first=$FIRST solve_jobs=$SOLVE_JOBS gpu_jobs=$GPU_JOBS" >> "$OUT/formal/commands.log"
cd "$WP4V4P" || { finish "STOPPED: cd"; exit 1; }
go=0
for step in solves cpucheck ypkgs train status; do
  [ "$step" = "$FIRST" ] && go=1
  [ $go -eq 1 ] || continue
  echo "--- $step $(date -Is)"
  case $step in
    solves) extra=(--jobs "$SOLVE_JOBS") ;;
    train)  extra=(--jobs "$GPU_JOBS") ;;
    *)      extra=() ;;
  esac
  "$PY" "$DRV" "$step" "${extra[@]}" || { finish "STOPPED: $step"; exit 1; }
done
finish "DONE"
