#!/usr/bin/env bash
# s05: state of the read-only trees + GPU/tmux state, before or after the s05 work (same method as s00).
# Usage (on tool):  bash s05_readonly.sh before|after   -> logs/env/s05_readonly_<tag>.txt
set -uo pipefail
TAG=${1:?before|after}
WS=/home/ryan/ws/vamr/wp4v3
OUT=$WS/logs/env/s05_readonly_$TAG.txt
{
  echo "# read-only inputs $TAG s05 work, $(date '+%Y-%m-%d %H:%M:%S %Z')"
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
  echo "## nerfstudio git (no optional locks)"
  git --no-optional-locks -C /home/ryan/ws/vamr/nerfstudio/nerfstudio rev-parse HEAD
  echo "dirty files: $(git --no-optional-locks -C /home/ryan/ws/vamr/nerfstudio/nerfstudio status --porcelain | wc -l)"
  echo "## wp2/.torch_extensions"; (cd /home/ryan/ws/vamr/wp2/.torch_extensions && find . -type f -printf "%s %TY-%Tm-%Td+%TT %p\n" | LC_ALL=C sort -k3; find . -type f ! -name lock -exec sha256sum {} + | LC_ALL=C sort -k2 | sha256sum)
  echo "## GPU compute processes"
  nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
  echo "## sealed / test outputs of wp4v3 (must be none)"
  find -H /home/ryan/ws/vamr/wp4v3 -name 'sealed*' -o -name 'test_*' -path '*eval_v3*' 2>/dev/null | head
  echo "(end of list)"
  echo "## tmux"
  tmux ls 2>&1
} > "$OUT" 2>&1
cat "$OUT"
