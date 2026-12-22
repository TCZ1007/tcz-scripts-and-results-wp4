#!/bin/bash
# Scoring of the final experiment (FROZEN_RULES_v4_pose.md 23.6-23.8), validation only, inside WSL:
#   bash score_v23.sh <bundle name> score --subs 1a[,...]      (pauses the GPU queue between runs while it renders)
#   bash score_v23.sh <bundle name> table
#   bash score_v23.sh <bundle name> tto                         (literature protocol, 23.6; pauses the GPU queue)
# score_v23.py, final_v23.py, v23_spec.py and scripts/expo_metering_probe.py run from one copy next to the outputs
# (folder named by their joint sha256), logged in outputs/final_v23/commands.log.
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: score_v23.sh <bundle name> score|table [options]}"
shift
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROBE_SRC="$SRC/../scripts/expo_metering_probe.py"
TTO_SRC="$SRC/../scripts/tto_v23.py"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"     # host-side scoring: gsplat from the verified read-only copy
H=$(cat "$SRC/score_v23.py" "$SRC/final_v23.py" "$SRC/v23_spec.py" "$PROBE_SRC" "$TTO_SRC" | sha256sum | cut -c1-12)
DRV="$OUT/final_v23/driver/score_$H"
if [ ! -d "$DRV" ]; then
  mkdir -p "$DRV" && cp "$SRC/score_v23.py" "$SRC/final_v23.py" "$SRC/v23_spec.py" "$PROBE_SRC" "$TTO_SRC" "$DRV/" && chmod -R a-w "$DRV" || exit 1
fi
mkdir -p "$OUT/final_v23"
echo "$(date -Is) bundle=$B driver=$DRV args=$*" >> "$OUT/final_v23/commands.log"
cd "$WP4V4P" || exit 1
V23_SPEC_DIR="$DRV" V23_PROBE="$DRV/expo_metering_probe.py" V23_TTO="$DRV/tto_v23.py" "$PY" "$DRV/score_v23.py" "$@"
rc=$?
echo "=== score_v23 $* exit $rc $(date -Is)"
exit $rc
