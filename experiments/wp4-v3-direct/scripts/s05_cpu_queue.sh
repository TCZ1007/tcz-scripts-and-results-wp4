#!/usr/bin/env bash
# s05: CPU queue (pose graphs -> scorer-side trajectory metrics -> Y packages -> stats), run in tmux:
#   tmux new -d -s s05cpu "bash /home/ryan/ws/vamr/wp4v3/scripts/s05_cpu_queue.sh"
# Status lines in outputs/s05/cpu_queue.status (CPU_DONE / CPU_FAIL <step> at the end).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
ST=/data/vamr/wp4v3/outputs/s05/cpu_queue.status
LOG=$WS/logs/env/s05_cpu_queue.log
{
  echo "# s05 CPU queue $(date '+%Y-%m-%d %H:%M:%S %Z')"
  for st in "solve --workers 5" "traj --workers 4" "ypkg --workers 4" "stats"; do
    echo "START $st $(date '+%H:%M:%S')" >> $ST
    bash $WS/scripts/s05_data.sh $st > /dev/null 2>&1
    s=${st%% *}
    r=$(tail -1 $WS/logs/env/s05_data_${s}.log)
    echo "$st: $r"
    if [ "$r" != "exit 0" ]; then echo "CPU_FAIL $s $(date '+%H:%M:%S')" >> $ST; exit 1; fi
    echo "OK $s $(date '+%H:%M:%S')" >> $ST
  done
  echo "CPU_DONE $(date '+%H:%M:%S')" >> $ST
} 2>&1 | tee -a "$LOG"
