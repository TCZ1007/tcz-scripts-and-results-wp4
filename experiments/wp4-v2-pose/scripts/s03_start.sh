#!/bin/bash
# s03 pre-runs on tool: P2 (MANIFEST checks of both bundles) -> s03 queue in tmux session "wp4v2_s03".
# Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s03_start.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
LOG=$W/logs/env/s03_manifest.txt
export PYTHONDONTWRITEBYTECODE=1
B=${B:?bundle name}
mkdir -p "$W/logs/env" "$W/logs/train"
{
  echo "=== $(date '+%F %T %Z') P2 MANIFEST checks (PYTHONDONTWRITEBYTECODE=$PYTHONDONTWRITEBYTECODE)"
  for b in $B wp4_bundle_r1; do
    echo "--- $b  MANIFEST sha256: $(sha256sum "$W/code/$b/MANIFEST.sha256" | cut -c1-64)"
    ( cd "$W/code/$b" && sha256sum -c --quiet MANIFEST.sha256 ) && echo "RESULT $b OK" || echo "RESULT $b FAILED"
    echo "files: $(wc -l < "$W/code/$b/MANIFEST.sha256")"
  done
  echo "--- tarball"
  ( cd "$W/code" && sha256sum -c $B.tar.gz.sha256 )
  echo "--- __pycache__ dirs in the bundles: $(find "$W/code" -name __pycache__ | wc -l)"
} 2>&1 | tee -a "$LOG"
tail -12 "$LOG" | grep -q "RESULT $B OK" && tail -12 "$LOG" | grep -q "RESULT wp4_bundle_r1 OK" || { echo "P2 FAILED, not starting"; exit 1; }

nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader | grep -q . && { echo "GPU busy, not starting"; exit 1; }
tmux has-session -t wp4v2_s03 2>/dev/null && { echo "tmux session wp4v2_s03 exists, not starting"; exit 1; }
TL=$W/logs/train/s03_start_$(date +%Y%m%d_%H%M%S).log
tmux new-session -d -s wp4v2_s03 \
  "cd $W/code/$B/formal_v2 && UNTIL=s03 bash start.sh 2>&1 | tee $TL; echo EXIT=\${PIPESTATUS[0]} | tee -a $TL"
sleep 2
echo "started tmux wp4v2_s03, log $TL"
tmux ls
