#!/bin/bash
# GT-leak test of B3 (post-hoc diagnostic, requested by the user 2026-12-21), with bundle e's environment (inside WSL).
# Temporary packages and outputs go to ~/wp4v4p/leaktest (recreated on every run).
set -uo pipefail
B="$HOME/wp4v4p/code/${1:-wp4v4p_bundle_20261220e}"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
cd "$WP4V4P" || exit 2
"$PY" "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/leak_test_b3.py"
