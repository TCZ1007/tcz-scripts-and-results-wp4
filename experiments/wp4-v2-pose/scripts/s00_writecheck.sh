#!/bin/bash
# s00: after-state check. Files newer than s00's t0 in round 1 (wp4/**), WP2, the va archive and the env (expected: 0),
# what s00 wrote in wp4v2, and the GPU state.  Read-only except the log -> wp4v2/logs/env/s00_writecheck.txt
W=/home/ryan/ws/vamr/wp4v2; E=$W/logs/env; O=$E/s00_writecheck.txt; T0=$(cat $E/s00_t0.txt); R1=/home/ryan/ws/vamr/wp4
{ echo "# s00 write check $(date '+%F %T %Z'); t0 = $T0"
  for d in $R1 $R1/data $R1/outputs /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2 /data/vamr-va $HOME/miniforge3/envs/nerfstudio_wp2 /home/ryan/ws/vamr/nerfstudio/nerfstudio; do
    echo "$d: $(find -H $d -newermt "$T0" 2>/dev/null | wc -l) entries newer than t0"; done
  echo "## round-1 wp4/** after (compare with s00_wp4_before.txt)"
  echo "files: $(find -H $R1/code $R1/scripts $R1/logs $R1/docs $R1/data $R1/outputs -type f 2>/dev/null | wc -l)"
  echo "newest mtime (top 5):"; find -H $R1 $R1/data $R1/outputs -type f -printf '%T+ %p\n' 2>/dev/null | sort | tail -5
  sha256sum $R1/code/wp4_bundle_20261212.tar.gz $R1/code/wp4_bundle/MANIFEST.sha256
  echo "## written by s00 in wp4v2 (incl. /data/vamr/wp4v2)"; find -H $W $W/data $W/outputs -newermt "$T0" -type f | sort
  echo "## GPU / tmux"; echo "compute processes: $(nvidia-smi --query-compute-apps=pid --format=csv,noheader | wc -l)"
  nvidia-smi --query-gpu=memory.used --format=csv,noheader; echo "tmux: $(tmux ls 2>&1)"
} > $O 2>&1; cat $O
