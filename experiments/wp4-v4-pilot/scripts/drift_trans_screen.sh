#!/bin/bash
# CPU screen of FROZEN_RULES section 18.2 / 18.3 (k3) with bundle g's environment (inside WSL).
set -uo pipefail
B="$HOME/wp4v4p/code/${1:-wp4v4p_bundle_20261221g}"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$WP4V4P" || exit 2
"$PY" "$HERE/drift_trans_screen.py" --out "$OUT/formal/drift_trans_screen" --md "$HERE/../outputs/drift_trans/drift_trans_screen.md"
