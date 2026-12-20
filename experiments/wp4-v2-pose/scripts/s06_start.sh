#!/bin/bash
# s06 cross-scene confirmation on tool: P2 (MANIFEST check of the current bundle) -> GPU idle -> queue UNTIL=s06 in tmux "wp4v2_s06".
# Usage on tool:  B=wp4v2_bundle_20261214d bash /home/ryan/ws/vamr/wp4v2/scripts/s06_start.sh
# The queue skips finished rows (s03-s05), re-runs the s03 gate, needs candidate.json, then the s06 rows
# (T117/T119 k2 folders via make_k2.py, T118/T120 match caches, 72 trainings fixed/H/HE) and the s06 gate (verdict.json).
set -u
W=/home/ryan/ws/vamr/wp4v2
B=${B:?bundle name}
LOG=$W/logs/env/s06_manifest.txt
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$W/logs/env" "$W/logs/train"
{
  echo "=== $(date "+%F %T %Z") s06 P2 MANIFEST check (PYTHONDONTWRITEBYTECODE=$PYTHONDONTWRITEBYTECODE)"
  echo "--- $B  MANIFEST sha256: $(sha256sum "$W/code/$B/MANIFEST.sha256" | cut -c1-64)"
  ( cd "$W/code/$B" && sha256sum -c --quiet MANIFEST.sha256 ) && echo "RESULT $B OK" || echo "RESULT $B FAILED"
  echo "files: $(wc -l < "$W/code/$B/MANIFEST.sha256")"
  echo "--- tarball"; ( cd "$W/code" && sha256sum -c $B.tar.gz.sha256 )
  echo "--- __pycache__ dirs in the bundles: $(find "$W/code" -name __pycache__ | wc -l)"
  echo "--- gate_s04_approved.json present: $([ -e "$W/outputs/gate_s04_approved.json" ] && echo YES || echo no)"
  echo "--- candidate.json sha256: $(sha256sum "$W/outputs/candidate.json" | cut -c1-64)"
  echo "--- k2 folders already present: $(ls -d $W/outputs/vamr/wp2v2/data/*/conditions/*_k2 2>/dev/null | wc -l)"
  echo "--- T002-T005 K2/K3 inputs: see queue gate (acceptance file, sha256 bound)"
  echo "--- lambda.json: $(python3 -c "import json;d=json.load(open('$W/outputs/lambda.json'));print(d.get('lambda'), d.get('frozen'))" 2>&1)"
  nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader
} 2>&1 | tee -a "$LOG"
tail -12 "$LOG" | grep -q "RESULT $B OK" || { echo "P2 FAILED, not starting"; exit 1; }
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader | grep -q . && { echo "GPU busy, not starting"; exit 1; }
tmux has-session -t wp4v2_s06 2>/dev/null && { echo "tmux session wp4v2_s06 exists, not starting"; exit 1; }
TL=$W/logs/train/s06_start_$(date +%Y%m%d_%H%M%S).log
tmux new-session -d -s wp4v2_s06 \
  "bash -c 'cd $W/code/$B/formal_v2 && UNTIL=s06 bash start.sh 2>&1 | tee $TL; echo EXIT=\${PIPESTATUS[0]} | tee -a $TL'"
sleep 2
echo "started tmux wp4v2_s06, log $TL"
tmux ls
