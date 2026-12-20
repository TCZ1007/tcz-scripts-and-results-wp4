#!/usr/bin/env bash
# s04: all CPU real-data checks of a v3 bundle on a fresh scratch folder, in order (gen workspace, r8, gen, pkg, psolve,
# config, wrapper, negctl).  Run inside tmux on tool:
#   BUNDLE_DIR=<bundle> SCRATCH=<new dir> TAG=<tag> bash s04_run_all.sh   -> logs/env/s04_checks_<step>_<tag>.log + s04_run_all_<tag>.log
# Refuses an existing scratch folder (fresh state for every full run).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=${BUNDLE_DIR:?}
SCR=${SCRATCH:?}
TAG=${TAG:?}
[ -e "$SCR" ] && { echo "REFUSED: $SCR exists"; exit 3; }
mkdir -p "$SCR"
LOG=$WS/logs/env/s04_run_all_${TAG}.log
{
  echo "# s04 run_all  $(date '+%Y-%m-%d %H:%M:%S %Z')  bundle $B  scratch $SCR  tag $TAG"
  GEN=$SCR/gen_ws BUNDLE_DIR=$B bash $WS/scripts/s04_gen_ws.sh || { echo "gen_ws failed"; exit 3; }
  for st in r8 gen pkg psolve config wrapper negctl; do
    t0=$(date +%s)
    BUNDLE_DIR=$B SCRATCH=$SCR TAG=$TAG bash $WS/scripts/s04_checks.sh $st > /dev/null 2>&1
    echo "$st: $(tail -1 $WS/logs/env/s04_checks_${st}_${TAG}.log)  ($(( $(date +%s) - t0 )) s)"
  done
  echo "# done $(date '+%Y-%m-%d %H:%M:%S %Z')"
} 2>&1 | tee "$LOG"
