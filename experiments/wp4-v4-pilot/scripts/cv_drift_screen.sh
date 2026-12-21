#!/bin/bash
# CPU screen of FROZEN_RULES section 22 with bundle i's environment (inside WSL).
set -uo pipefail
B="$HOME/wp4v4p/code/${1:-wp4v4p_bundle_20261221i}"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$HERE/../outputs/cv_drift_screen"
cd "$WP4V4P" || exit 2
"$PY" "$HERE/cv_drift_screen.py" --out "$HERE/../outputs/cv_drift_screen/cv_drift_screen.json" --md "$HERE/../outputs/cv_drift_screen/cv_drift_screen.md"
