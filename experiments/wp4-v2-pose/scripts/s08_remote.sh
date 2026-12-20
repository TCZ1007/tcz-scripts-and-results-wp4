#!/bin/bash
# s08 on tool (CPU only, read-only on outputs/, data/, code/): marker, epipolar inputs, figure hashes, write check.
# Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s08_remote.sh marker|epi|depth|hashes|writecheck
# depth = the one GPU job of s08 (E3-14 depth panel): checks the GPU is idle, then runs s08_depth_view.py in tmux s08depth
set -u
W=/home/ryan/ws/vamr/wp4v2
case "${1:-}" in
marker)
  # marker = s08 start time (CET)
  touch -d "2026-12-15 22:22:06" "$W/logs/env/s08_marker"; ls -l --time-style=full-iso "$W/logs/env/s08_marker" ;;
epi)
  cd "$W/code/wp4v2_bundle_20261214e/formal_v2" || exit 2
  source env.sh || exit 2
  source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || exit 2
  export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$REPO CUDA_VISIBLE_DEVICES=""
  echo "REPO=$REPO"
  python "$W/scripts/s08_epi_inputs.py" 2>&1 | tee "$W/logs/env/s08_epi_inputs.txt" ;;
depth)
  n=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | wc -l)
  [ "$n" = "0" ] || { echo "GPU busy ($n processes)"; exit 3; }
  tmux has-session -t s08depth 2>/dev/null && { echo "tmux s08depth exists"; exit 3; }
  tmux new-session -d -s s08depth "bash $W/scripts/s08_remote.sh depth_run"
  echo "started tmux s08depth" ;;
depth_run)
  cd "$W/code/wp4v2_bundle_20261214e/formal_v2" || exit 2
  source env.sh || exit 2
  source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || exit 2
  export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$REPO CUDA_VISIBLE_DEVICES=$GPUS
  { echo "=== $(date '+%F %T %Z') s08 depth view, REPO=$REPO WS=$WS"; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader
    /usr/bin/time -v python "$W/scripts/s08_depth_view.py"; echo "exit $?"; echo "=== $(date '+%F %T %Z') done"; } 2>&1 | tee "$W/logs/env/s08_depth_view.txt" ;;
hashes)
  cd "$W/docs" || exit 2
  find figures -type f | sort | xargs sha256sum | tee "$W/logs/env/s08_figure_sha256.txt"
  sha256sum results.md | tee -a "$W/logs/env/s08_figure_sha256.txt" ;;
writecheck)
  M="$W/logs/env/s08_marker"
  [ -f "$M" ] || { echo "no marker"; exit 2; }
  {
  echo "=== $(date '+%F %T %Z') s08 write check (files newer than $(stat -c %y "$M"))"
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
  echo "--- tmux:"; tmux ls 2>&1
  } 2>&1 | tee "$W/logs/env/s08_writecheck.txt" ;;
*) echo "usage: $0 marker|epi|depth|hashes|writecheck"; exit 2 ;;
esac
