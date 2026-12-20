#!/usr/bin/env bash
# s09: state of the read-only trees (same list and method as s07b_readonly.sh), bundle MANIFESTs, nerfstudio git, GPU, tmux.
# The val outputs and every locked input of wp4v3 are checked by sha256 through the lock (s09_lock.py verify), not here.
# Usage (on tool):  bash s09_readonly.sh before|after   -> logs/env/s09_readonly_<tag>.txt
set -uo pipefail
TAG=${1:?before|after}
WS=/home/ryan/ws/vamr/wp4v3
OUT=$WS/logs/env/s09_readonly_$TAG.txt
{
  echo "# read-only inputs $TAG s09 work, $(date '+%Y-%m-%d %H:%M:%S %Z')"
  for d in /home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp4v2 /data/vamr/wp4v2 /home/ryan/ws/vamr/wp2v2 \
           /data/vamr/wp2v2 /home/ryan/ws/vamr/wp1 /data/vamr/wp1 /home/ryan/ws/vamr/wp2 /data/vamr/wp2 /data/vamr-va \
           /home/ryan/miniforge3/envs/nerfstudio_wp2 /home/ryan/ws/vamr/nerfstudio/nerfstudio; do
    n=$(find "$d" 2>/dev/null | wc -l)
    m=$(find "$d" -printf '%TY-%Tm-%Td+%TT\n' 2>/dev/null | sort | tail -1)
    echo "$d: entries $n; newest mtime $m"
  done
  echo "## wp4v2 bundle d MANIFEST"
  B=/home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214d
  sha256sum $B/MANIFEST.sha256
  (cd $B && sha256sum -c --quiet MANIFEST.sha256 && echo "bundle d sha256sum -c: OK ($(wc -l < MANIFEST.sha256) files)") \
    || echo "bundle d sha256sum -c: FAILED"
  echo "## wp4v3 bundle d MANIFEST"
  B3=$WS/code/wp4v3_bundle_20261216d
  sha256sum $B3/MANIFEST.sha256
  (cd $B3 && sha256sum -c --quiet MANIFEST.sha256 && echo "wp4v3 bundle d sha256sum -c: OK ($(wc -l < MANIFEST.sha256) files)") \
    || echo "wp4v3 bundle d sha256sum -c: FAILED"
  echo "## wp4v3 .torch_extensions / .torch_hub manifests"
  sha256sum $WS/TORCH_EXT_MANIFEST.json $WS/TORCH_HUB_MANIFEST.json
  echo "## nerfstudio git (no optional locks)"
  git --no-optional-locks -C /home/ryan/ws/vamr/nerfstudio/nerfstudio rev-parse HEAD
  echo "dirty files: $(git --no-optional-locks -C /home/ryan/ws/vamr/nerfstudio/nerfstudio status --porcelain | wc -l)"
  echo "## GPU compute processes"
  nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
  echo "## tmux"
  tmux ls 2>&1
} > "$OUT" 2>&1
cat "$OUT"
