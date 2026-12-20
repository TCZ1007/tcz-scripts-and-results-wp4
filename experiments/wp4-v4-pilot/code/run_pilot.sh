#!/bin/bash
# Run one pilot driver command with the bundle's environment (inside WSL):
#   bash run_pilot.sh <bundle name> <pilot.py arguments...>      e.g.  bash run_pilot.sh wp4v4p_bundle_20261220a packages
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: run_pilot.sh <bundle name> <command...>}"
shift
# shellcheck source=/dev/null
source "$B/formal_v4p/env.sh"
mkdir -p "$WP4V4P/outputs/pilot" "$WP4V4P/probes"
echo "$(date -Is) $B $*" >> "$WP4V4P/outputs/pilot/commands.log"
cd "$WP4V4P" && exec "$PY" "$B/formal_v4p/pilot.py" "$@"
