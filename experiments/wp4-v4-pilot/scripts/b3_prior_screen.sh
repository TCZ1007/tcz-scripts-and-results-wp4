#!/bin/bash
# CPU screen of FROZEN_RULES sections 14 / 14.1 with bundle e's environment (inside WSL).  Writes the variant trajectories
# to $OUT/formal/b3_prior_screen and the tables to the repo's outputs/b3_prior_screen.
set -uo pipefail
B="$HOME/wp4v4p/code/${1:-wp4v4p_bundle_20261220e}"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$WP4V4P" || exit 2
"$PY" "$HERE/b3_prior_screen.py" --out "$OUT/formal/b3_prior_screen" --md "$HERE/../outputs/b3_prior_screen/b3_prior_screen.md"
