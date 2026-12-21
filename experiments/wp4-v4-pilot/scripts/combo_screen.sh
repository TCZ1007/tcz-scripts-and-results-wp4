#!/bin/bash
# CPU screen of FROZEN_RULES section 19 with bundle h's environment (inside WSL).
set -uo pipefail
B="$HOME/wp4v4p/code/${1:-wp4v4p_bundle_20261221h}"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$HERE/../outputs/combo_screen"
cd "$WP4V4P" || exit 2
"$PY" "$HERE/combo_screen.py" --out "$HERE/../outputs/combo_screen/combo_screen.json" --md "$HERE/../outputs/combo_screen/combo_screen.md"
