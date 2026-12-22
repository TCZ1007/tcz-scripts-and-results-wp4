#!/bin/bash
# Copy a bundle's WP2 generator (wp2gen/) into the generator workspace ~/wp2_local/scripts_v4p, keeping the previous six
# files in ~/wp2_local/scripts_v4p_<tag>/ first.  Refuses while a generator or checker process is running.
#   bash sync_generator.sh <bundle name> <backup tag>       e.g. wp4v4p_bundle_20261222k bundle_j
set -euo pipefail
B="$HOME/wp4v4p/code/${1:?usage: sync_generator.sh <bundle name> <backup tag>}"
TAG=${2:?backup tag}
G="$HOME/wp2_local/scripts_v4p"
BK="$HOME/wp2_local/scripts_v4p_$TAG"
FILES="s03_60_make_condition.py s03_70_check_condition.py v2_cond.py v2_pert.py v2_common.py tum_lib.py"
if pgrep -f "scripts_v4p/s03_[67]0_" > /dev/null; then echo "refused: a generator / checker process is running" >&2; exit 1; fi
[ -e "$BK" ] && { echo "refused: $BK exists" >&2; exit 1; }
mkdir -p "$BK"
for f in $FILES; do cp -p "$G/$f" "$BK/$f"; done
for f in $FILES; do chmod u+w "$G/$f"; cp "$B/wp2gen/$f" "$G/$f"; done
for f in $FILES; do cmp -s "$G/$f" "$B/wp2gen/$f" || { echo "FAIL: $f" >&2; exit 1; }; done
echo "synced $G from $B (previous files in $BK)"
