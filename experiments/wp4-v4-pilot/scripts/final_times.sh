#!/bin/bash
# Wall times on an idle machine (WSL):   bash final_times.sh <bundle name> cpu|gpu|show [--name run1] [--try]     see final_times.py
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: final_times.sh <bundle name> cpu|gpu|show [options]}"; shift
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
set +u; source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate r3dgs-sfw || exit 2
set -u; source "$B/formal_v4p/env.sh"; export TORCH_EXTENSIONS_DIR="$WP4V4P/.torch_extensions"
cd "$WP4V4P" || exit 1
PYTHONDONTWRITEBYTECODE=1 "$PY" "$HERE/final_times.py" "$@"
