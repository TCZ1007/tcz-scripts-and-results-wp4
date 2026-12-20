#!/bin/bash
# Run one pilot driver command with the bundle's environment (inside WSL):
#   bash run_pilot.sh <bundle name> <pilot.py arguments...>      e.g.  bash run_pilot.sh wp4v4p_bundle_20261220a packages
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: run_pilot.sh <bundle name> <command...>}"
shift
# host side as in round 3: the env activated (nvcc / CUDA_HOME for gsplat), gsplat from the verified read-only build copy
# (the sandboxed processes build their own environment and are not affected)
set +u                                   # conda's activation scripts read unset variables
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || { echo "conda activate failed" >&2; exit 2; }
set -u
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"
mkdir -p "$WP4V4P/outputs/pilot" "$WP4V4P/probes"
echo "$(date -Is) $B $*" >> "$WP4V4P/outputs/pilot/commands.log"
cd "$WP4V4P" && exec "$PY" "$B/formal_v4p/pilot.py" "$@"
