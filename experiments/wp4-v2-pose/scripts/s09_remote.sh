#!/bin/bash
# s09 on tool (CPU only, no GPU; read-only on outputs/, data/, code/): marker, figure/doc hashes, write check.
# Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s09_remote.sh marker|hashes|writecheck|fullcheck
set -u
W=/home/ryan/ws/vamr/wp4v2
case "${1:-}" in
marker)
  # marker = s09 start time (CET)
  touch -d "2026-12-15 23:44:43" "$W/logs/env/s09_marker"; ls -l --time-style=full-iso "$W/logs/env/s09_marker" ;;
hashes)
  cd "$W/docs" || exit 2
  { find figures -maxdepth 1 -type f -name '*.png' | sort | xargs sha256sum; sha256sum results.md; } | tee "$W/logs/env/s09_doc_sha256.txt" ;;
writecheck)
  M="$W/logs/env/s09_marker"
  [ -f "$M" ] || { echo "no marker"; exit 2; }
  {
  echo "=== $(date '+%F %T %Z') s09 write check (files newer than $(stat -c %y "$M"))"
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
  } 2>&1 | tee "$W/logs/env/s09_writecheck.txt" ;;
fullcheck)
  # whole-study read-only check: files newer than s00's t0 (2026-12-14 19:55:55 CET, before any WP4 v2 write) in the
  # protected areas; closes the gaps between the per-step checks (s01, s02, s04, hand-over intervals)
  T0=$(cat "$W/logs/env/s00_t0.txt")
  {
  echo "=== $(date '+%F %T %Z') s09 full-period write check: files newer than s00 t0 = $T0"
  for d in /home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2 /data/vamr-va "$HOME/miniforge3/envs/nerfstudio_wp2" /home/ryan/ws/vamr/nerfstudio/nerfstudio; do
    n=$(find -H "$d" -newermt "$T0" -type f 2>/dev/null | wc -l)
    echo "$d: $n files newer"
    find -H "$d" -newermt "$T0" -type f 2>/dev/null | head -5
  done
  echo "--- newest file mtime per area (top 1):"
  for d in /home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2 /data/vamr-va "$HOME/miniforge3/envs/nerfstudio_wp2"; do
    echo "$d: $(find -H "$d" -type f -printf '%T+ %p\n' 2>/dev/null | sort | tail -1)"
  done
  } 2>&1 | tee "$W/logs/env/s09_fullcheck.txt" ;;
*) echo "usage: $0 marker|hashes|writecheck|fullcheck"; exit 2 ;;
esac
