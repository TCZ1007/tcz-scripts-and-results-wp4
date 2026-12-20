#!/usr/bin/env bash
# s05 phase 1 (CPU): read-only state before, bundle c MANIFEST check, K12, generator workspace, 18 conditions, packages,
# match caches, the smoke dependency (fr1 Clean k3 robust solve + its Y package).  Run in tmux:
#   tmux new -d -s s05p1 "bash /home/ryan/ws/vamr/wp4v3/scripts/s05_phase1.sh"
# Status lines in outputs/s05/phase1.status (P1_DONE / P1_FAIL <step>).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216c
mkdir -p /data/vamr/wp4v3/outputs/s05
ST=/data/vamr/wp4v3/outputs/s05/phase1.status
LOG=$WS/logs/env/s05_phase1.log
{
  echo "# s05 phase 1 $(date '+%Y-%m-%d %H:%M:%S %Z')"
  bash $WS/scripts/s05_readonly.sh before > /dev/null
  echo "## bundle c MANIFEST"
  m=$(sha256sum $B/MANIFEST.sha256 | cut -c1-64); echo "MANIFEST.sha256 sha256 $m"
  [ "$m" = 4bbedb8a641c5e8f62eea6bebb359ddf893f6446a955d040e86a10d8abfd341b ] || { echo "P1_FAIL manifest_sha" >> $ST; exit 1; }
  (cd $B && sha256sum -c --quiet MANIFEST.sha256) && echo "bundle c sha256sum -c: OK ($(wc -l < $B/MANIFEST.sha256) files)" \
    || { echo "bundle c sha256sum -c: FAILED"; echo "P1_FAIL manifest_check" >> $ST; exit 1; }
  echo "OK manifest $(date '+%H:%M:%S')" >> $ST
  bash $WS/scripts/s05_data.sh k12 > /dev/null 2>&1
  r=$(tail -1 $WS/logs/env/s05_data_k12.log); echo "k12: $r"; [ "$r" = "exit 0" ] || { echo "P1_FAIL k12" >> $ST; exit 1; }
  echo "OK k12 $(date '+%H:%M:%S')" >> $ST
  GEN=$WS/data/gen_ws BUNDLE_DIR=$B bash $WS/scripts/s04_gen_ws.sh > $WS/logs/env/s05_gen_ws.txt 2>&1 \
    || { echo "P1_FAIL gen_ws" >> $ST; exit 1; }
  echo "OK gen_ws $(date '+%H:%M:%S')" >> $ST
  for st in "gen" "pkg --workers 4" "match" "solve --only smoke" "ypkg --only smoke"; do
    bash $WS/scripts/s05_data.sh $st > /dev/null 2>&1
    s=${st%% *}; case "$st" in *smoke*) s=${s}_smoke;; esac
    r=$(tail -1 $WS/logs/env/s05_data_${s}.log); echo "$st: $r"
    [ "$r" = "exit 0" ] || { echo "P1_FAIL $s $(date '+%H:%M:%S')" >> $ST; exit 1; }
    echo "OK $s $(date '+%H:%M:%S')" >> $ST
  done
  echo "P1_DONE $(date '+%H:%M:%S')" >> $ST
} 2>&1 | tee -a "$LOG"
