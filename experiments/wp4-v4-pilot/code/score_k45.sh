#!/bin/bash
# Interim scoring of the k4/k5 runs (FROZEN_RULES section 11, frozen before any k4/k5 score), validation views only.
#   bash score_k45.sh <bundle name> [steps...]        default steps: score table          (inside WSL)
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: score_k45.sh <bundle name> [steps...]}"
shift
STEPS=("$@")
[ ${#STEPS[@]} -eq 0 ] && STEPS=(score table)
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/score_k45.py"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"     # host-side scoring: gsplat from the verified read-only copy
mkdir -p "$OUT/formal/driver"
DRV="$OUT/formal/driver/score_k45_$(sha256sum "$SRC" | cut -c1-12).py"
[ -f "$DRV" ] || { cp "$SRC" "$DRV" && chmod a-w "$DRV"; } || exit 1
echo "$(date -Is) bundle=$B driver=$DRV sha256=$(sha256sum "$DRV" | cut -d' ' -f1) steps=${STEPS[*]}" >> "$OUT/formal/commands.log"
cd "$WP4V4P" || exit 1
for step in "${STEPS[@]}"; do
  echo "--- $step $(date -Is)"
  "$PY" "$DRV" "$step" || { echo "=== STOPPED: $step"; exit 1; }
done
echo "=== DONE"
