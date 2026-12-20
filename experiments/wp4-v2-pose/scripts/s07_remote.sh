#!/bin/bash
# s07 on tool (CPU only, read-only on outputs/): write marker, run s07_depth.py, write check.
# Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s07_remote.sh marker|depth|writecheck
set -u
W=/home/ryan/ws/vamr/wp4v2
case "${1:-}" in
marker)
  # marker = s07 start time (CET)
  touch -d "2026-12-15 21:32:43" "$W/logs/env/s07_marker"; ls -l --time-style=full-iso "$W/logs/env/s07_marker" ;;
depth)
  cd "$W/code/wp4v2_bundle_20261214e/formal_v2" || exit 2
  source env.sh || exit 2
  source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || exit 2
  export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$REPO CUDA_VISIBLE_DEVICES=""
  echo "REPO=$REPO"
  python "$W/scripts/s07_depth.py" 2>&1 | tee "$W/logs/env/s07_depth.txt" ;;
writecheck)
  M="$W/logs/env/s07_marker"
  [ -f "$M" ] || { echo "no marker"; exit 2; }
  {
  echo "=== $(date '+%F %T %Z') s07 write check (files newer than $(stat -c %y "$M"))"
  for d in "$W/outputs/" /data/vamr/wp4v2/data/ "$W/code/" /home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2 /data/vamr-va "$HOME/miniforge3/envs/nerfstudio_wp2"; do
    n=$(find -H "$d" -newer "$M" -type f 2>/dev/null | wc -l)
    echo "$d: $n files newer"
    find -H "$d" -newer "$M" -type f 2>/dev/null | head -5
  done
  echo "--- allowed areas (docs, scripts, logs):"
  for d in "$W/docs" "$W/scripts" "$W/logs"; do
    echo "$d:"; find "$d" -newer "$M" -type f 2>/dev/null | sed 's/^/  /'
  done
  echo "--- GPU:"; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader; nvidia-smi --query-compute-apps=pid --format=csv,noheader | wc -l
  } 2>&1 | tee "$W/logs/env/s07_writecheck.txt" ;;
*) echo "usage: $0 marker|depth|writecheck"; exit 2 ;;
esac
