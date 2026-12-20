#!/usr/bin/env bash
# s07b: state of the read-only trees (same list and method as s06_readonly.sh), plus the 72 s06 core run folders and the
# s06 output folder (listing of size + mtime + path of every entry, and its sha256), plus GPU / tmux state.
# Usage (on tool):  bash s07b_readonly.sh before|after          -> logs/env/s07b_readonly_<tag>.txt
#                   bash s07b_readonly.sh s07_<tag>             -> logs/env/s07b_readonly_s07_<tag>.txt (outputs/s07 only)
set -uo pipefail
TAG=${1:?before|after|s07_start|s07_end}
WS=/home/ryan/ws/vamr/wp4v3
O=/data/vamr/wp4v3/outputs
OUT=$WS/logs/env/s07b_readonly_$TAG.txt
lst() { find -H "$@" -printf '%s %T@ %p\n' 2>/dev/null | LC_ALL=C sort -k3; }
{
  echo "# read-only inputs $TAG s07b work, $(date '+%Y-%m-%d %H:%M:%S %Z')"
  if [[ $TAG == s07_* ]]; then
    echo "## outputs/s07 + s07 run folders (listing sha256, entries)"
    L=$(lst $O/s07 $O/exp2 $O/fr1/runs/*_cl $O/fr1/runs/*_cf $O/fr1/runs/*_ks $O/fr3/runs/*_cl $O/fr3/runs/*_cf $O/fr3/runs/*_ks)
    echo "$L" | sha256sum; echo "entries $(echo "$L" | wc -l)"
    exit 0
  fi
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
  echo "## nerfstudio git (no optional locks)"
  git --no-optional-locks -C /home/ryan/ws/vamr/nerfstudio/nerfstudio rev-parse HEAD
  echo "dirty files: $(git --no-optional-locks -C /home/ryan/ws/vamr/nerfstudio/nerfstudio status --porcelain | wc -l)"
  echo "## s06: 72 core run folders + outputs/s06 + g2.json (listing sha256, entries)"
  R=$(python3 $WS/scripts/s06_runs.py list | awk -F'\t' '$6=="frozen"||$6=="nf"||$6=="robust"{print "'$O'/"$3"/runs/"$7}')
  echo "core runs: $(echo "$R" | wc -l)"
  L=$(lst $R $O/s06 $O/g2.json); echo "$L" | sha256sum; echo "entries $(echo "$L" | wc -l)"
  echo "## s06 eval_v3 + delivery content sha256 (72 runs)"
  for r in $R; do sha256sum $r/eval_v3/* $r/delivery/* $r/slim.ckpt $r/v2rec/cameras/step-030000.npz; done | sha256sum
  echo "## wp4v3 data/pkg listing sha256"
  L=$(lst /data/vamr/wp4v3/data/pkg); echo "$L" | sha256sum; echo "entries $(echo "$L" | wc -l)"
  echo "## GPU compute processes"
  nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
  echo "## sealed / test outputs of wp4v3 (must be none)"
  find -H $WS -name 'sealed*' -o -name 'test_*' -path '*eval*' 2>/dev/null | head
  echo "(end of list)"
  echo "## tmux"
  tmux ls 2>&1
} > "$OUT" 2>&1
cat "$OUT"
