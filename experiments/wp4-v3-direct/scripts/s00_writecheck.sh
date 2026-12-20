#!/bin/bash
# s00 (WP4 v3): after-state check of the read-only inputs (compare with s00_readonly_before.txt): entries newer than t0
# (expected 0), entry counts and newest mtime again; what s00 wrote in wp4v3; GPU state. Writes only logs/env/s00_writecheck.txt
W=/home/ryan/ws/vamr/wp4v3; E=$W/logs/env; O=$E/s00_writecheck.txt; T0=$(cat $E/s00_t0.txt)
RO=(/home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp4v2 /data/vamr/wp4v2 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2
    /home/ryan/ws/vamr/wp1 /data/vamr/wp1 /home/ryan/ws/vamr/wp2 /data/vamr/wp2 /data/vamr-va
    $HOME/miniforge3/envs/nerfstudio_wp2 /home/ryan/ws/vamr/nerfstudio/nerfstudio)
{ echo "# s00 write check $(date '+%F %T %Z'); t0 = $T0"
  echo "## entries newer than t0 (find -P <dir> -newermt t0; expected 0)"
  for d in "${RO[@]}"; do echo "$d: $(find -P $d -newermt "$T0" 2>/dev/null | wc -l) newer than t0"; done
  echo "## after-state (compare line by line with s00_readonly_before.txt)"
  for d in "${RO[@]}"; do
    echo "$d: entries $(find -P $d 2>/dev/null | wc -l); newest mtime $(find -P $d -printf '%T+\n' 2>/dev/null | sort | tail -1)"
  done
  sha256sum /home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214d/MANIFEST.sha256
  echo "## written by s00 in wp4v3 (incl. /data/vamr/wp4v3)"; find -H $W $W/data $W/outputs -newermt "$T0" -type f | sort
  echo "## GPU / tmux"; echo "compute processes: $(nvidia-smi --query-compute-apps=pid --format=csv,noheader | wc -l)"
  nvidia-smi --query-gpu=memory.used --format=csv,noheader; echo "tmux: $(tmux ls 2>&1)"
} > $O 2>&1; cat $O
