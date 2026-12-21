#!/bin/bash
# Post-hoc trajectory diagnostic with bundle i's environment (inside WSL): jitter only / drift only / both on each input kind.
set -uo pipefail
B="$HOME/wp4v4p/code/${1:-wp4v4p_bundle_20261221i}"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$HERE/../outputs/drift_only_diag"
cd "$WP4V4P" || exit 2
"$PY" "$HERE/drift_only_diag.py" --out "$HERE/../outputs/drift_only_diag/drift_only_diag.json" --md "$HERE/../outputs/drift_only_diag/drift_only_diag.md"
