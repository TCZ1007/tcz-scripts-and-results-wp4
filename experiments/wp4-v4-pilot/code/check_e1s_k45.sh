#!/bin/bash
# Solve and check the final mode e1s and the analysis arm e1qs on the 36 existing k4 / k5 cells (no training, no scoring).
#   bash check_e1s_k45.sh <bundle name> [done file]          (inside WSL)
set -uo pipefail
SOLVE_JOBS=${SOLVE_JOBS:-8}
B="$HOME/wp4v4p/code/${1:?usage: check_e1s_k45.sh <bundle name> [done file]}"
DONE=${2:-}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
finish() { [ -n "$DONE" ] && echo "$1 $(date -Is)" > "$DONE"; echo "=== $1"; }
echo "$(date -Is) check_e1s_k45 bundle=$B" >> "$OUT/formal/commands.log"
cd "$WP4V4P" || { finish "STOPPED: cd"; exit 1; }
"$PY" "$HERE/check_e1s_k45.py" solves --jobs "$SOLVE_JOBS" || { finish "STOPPED: solves"; exit 1; }
"$PY" "$HERE/check_e1s_k45.py" check || { finish "STOPPED: check"; exit 1; }
finish "DONE"
