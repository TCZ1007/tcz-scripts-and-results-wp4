#!/bin/bash
# Final experiment (FROZEN_RULES_v4_pose.md section 23), inside WSL:
#   bash final_v23.sh <bundle name> prep  --sub 1a [--seeds 4,5,6] [--jobs 8]
#   bash final_v23.sh <bundle name> train --subs 1a[,1c,...] [--seeds 4,5,6]
#   bash final_v23.sh <bundle name> plan  --subs 1a  |  status
# The driver and the condition list run from a copy next to the outputs (folder named by their joint sha256), logged in
# outputs/final_v23/commands.log.  Pause the GPU queue between runs: touch ~/wp4v4p/outputs/final_v23/PAUSE.
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: final_v23.sh <bundle name> <command> [options]}"
shift
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"
H=$(cat "$SRC/final_v23.py" "$SRC/v23_spec.py" | sha256sum | cut -c1-12)
DRV="$OUT/final_v23/driver/$H"
if [ ! -d "$DRV" ]; then
  mkdir -p "$DRV" && cp "$SRC/final_v23.py" "$SRC/v23_spec.py" "$DRV/" && chmod -R a-w "$DRV" || exit 1
fi
echo "$(date -Is) bundle=$B driver=$DRV args=$*" >> "$OUT/final_v23/commands.log"
cd "$WP4V4P" || exit 1
V23_SPEC_DIR="$DRV" "$PY" "$DRV/final_v23.py" "$@"
rc=$?
echo "=== final_v23 $* exit $rc $(date -Is)"
exit $rc
