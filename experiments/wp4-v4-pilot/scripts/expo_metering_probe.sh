#!/bin/bash
# Run the exposure metering probe (FROZEN_RULES section 13) on the 8 pilot k3 models, bundle e's environment (WSL).
#   bash expo_metering_probe.sh [bundle name]
set -uo pipefail
B="$HOME/wp4v4p/code/${1:-wp4v4p_bundle_20261220e}"
set +u
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$OUT"
cd "$WP4V4P" || exit 2
"$PY" "$D/expo_metering_probe.py" --pkg-root "$PKG" --wp2-data "$WP2_DATA" --out "$OUT/formal/expo_probe_k3" \
  "$R/fr1/runs/fr1_clean_k3_frozen" "$R/fr1/runs/fr1_exposure_1p27ev_k3_frozen" \
  "$R/fr3/runs/fr3_clean_k3_frozen" "$R/fr3/runs/fr3_exposure_1p19ev_k3_frozen" \
  "$R/fr1/runs/fr1_clean_k3_plain" "$R/fr1/runs/fr1_exposure_1p27ev_k3_plain" \
  "$R/fr3/runs/fr3_clean_k3_plain" "$R/fr3/runs/fr3_exposure_1p19ev_k3_plain"
