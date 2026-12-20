#!/bin/bash
# s03: after a code fix, move the earlier attempt's s03 outputs aside (nothing deleted) so that every s03 row and check
# reruns on the new bundle (plan §4.1), then start the queue with s03_start.sh.
# Usage on tool: bash s03_restart.sh <attempt label, e.g. b> <new bundle name>
set -euo pipefail
LABEL=${1:?attempt label}; NEWB=${2:?bundle}
OUT=/data/vamr/wp4v2/outputs
tmux has-session -t wp4v2_s03 2>/dev/null && { echo "queue tmux session still running"; exit 1; }
A=$OUT/_s03_attempt_${LABEL}
[ -e "$A" ] && { echo "$A exists"; exit 1; }
mkdir "$A"
for x in smoke lambda match_cache prep logs formal_log.tsv plan.tsv _debug_c lambda.json; do
  [ -e "$OUT/$x" ] && mv "$OUT/$x" "$A/" && echo "moved $x -> $A/"
done
echo "$(date '+%F %T %Z') attempt $LABEL moved aside; restart with $NEWB" | tee "$A/MOVED.txt"
B=$NEWB bash /home/ryan/ws/vamr/wp4v2/scripts/s03_start.sh
