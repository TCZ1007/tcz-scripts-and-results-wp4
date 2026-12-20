#!/usr/bin/env bash
# s07b queue (added analysis O12, report-only; run on tool in tmux):
#   tmux new -d -s s07b "bash /home/ryan/ws/vamr/wp4v3/scripts/s07b_queue.sh"
# Stages: bundle d MANIFEST check -> read-only snapshot (before) -> P-est 72 (CPU, sandboxed; may run while s07 trains)
#   -> WAIT until the s07 GPU queue has ended (no tmux s07gpu, outputs/s07/gpu_queue.status has QUEUE_DONE, no GPU compute
#   process; checked every 60 s, evidence in logs/env/s07b_s07_done.txt) -> E4 explicit spot (GPU) -> 72 scorings (GPU)
#   -> tables + spot check (CPU) -> read-only snapshot (after) + diffs.
# Resume after a stopped stage: FROM=explicit|score|tables bash s07b_queue.sh  (earlier outputs kept)
# Status: outputs/s07b/queue.status (one line per event; last line S07B_DONE / S07B_FAIL <stage> / S07B_BLOCKED <why>).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
S7B=/data/vamr/wp4v3/outputs/s07b
S07ST=/data/vamr/wp4v3/outputs/s07/gpu_queue.status
ST=$S7B/queue.status
mkdir -p $S7B $WS/logs/env $WS/logs/train
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS:$WS/scripts
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions   # O6 / s05 finding 3
cd $WS/scripts
st() { echo "$* $(date '+%Y-%m-%d %H:%M:%S %Z')" | tee -a $ST; }
fail() { st "S07B_FAIL $1"; exit 1; }
FROM=${FROM:-estimate}
case $FROM in estimate) N=0;; explicit) N=1;; score) N=2;; tables) N=3;; *) fail "bad FROM=$FROM";; esac
st "QUEUE_START from $FROM pid $$ host $(hostname)"
M=$(sha256sum $B/MANIFEST.sha256 | cut -c1-64)
{ echo "# s07b bundle check $(date '+%Y-%m-%d %H:%M:%S %Z')  MANIFEST $M"
  (cd $B && sha256sum -c --quiet MANIFEST.sha256 && echo "$(basename $B) sha256sum -c: OK ($(wc -l < MANIFEST.sha256) files)")
} 2>&1 | tee $WS/logs/env/s07b_manifest_$FROM.txt
grep -q "sha256sum -c: OK" $WS/logs/env/s07b_manifest_$FROM.txt || fail manifest
[ "$M" = 35f48c51c2704e76f7031e6e08d2f0c9fca92914c0c2a861c70d9a4c2c6a8f49 ] || fail manifest_sha
st "MANIFEST_OK $M"
if [ $N -le 0 ]; then
  bash s07b_readonly.sh before > /dev/null || fail readonly_before
  st "READONLY_BEFORE written"
  CUDA_VISIBLE_DEVICES="" python s07b_estimate.py 2>&1 | tee $WS/logs/env/s07b_estimate.log
  [ ${PIPESTATUS[0]} -eq 0 ] || fail estimate
  st "ESTIMATE_DONE 72/72"
fi
if [ $N -le 2 ]; then
  # GPU precondition: the s07 GPU queue must have ended
  W0=$(date +%s)
  while :; do
    T=$(tmux ls 2>/dev/null | grep -c '^s07gpu:')
    D=$(grep -c '^QUEUE_DONE' $S07ST 2>/dev/null)
    G=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | grep -c .)
    if [ "$T" = 0 ] && [ "$D" -ge 1 ] && [ "$G" = 0 ]; then break; fi
    if [ "$T" = 0 ] && [ "$D" = 0 ]; then st "S07B_BLOCKED s07gpu ended without QUEUE_DONE ($(tail -1 $S07ST))"; exit 2; fi
    [ $(( $(date +%s) - W0 )) -gt $(( 8 * 3600 )) ] && { st "S07B_BLOCKED s07 queue still running after 8 h"; exit 2; }
    sleep 60
  done
  { echo "# s07 GPU queue ended: evidence $(date '+%Y-%m-%d %H:%M:%S %Z')"
    echo "## tmux ls"; tmux ls 2>&1
    echo "## grep QUEUE_DONE $S07ST"; grep '^QUEUE_DONE' $S07ST; echo "## tail"; tail -3 $S07ST
    echo "## nvidia-smi compute apps"; nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
  } > $WS/logs/env/s07b_s07_done.txt 2>&1
  st "S07_QUEUE_ENDED (waited $(( $(date +%s) - W0 )) s; logs/env/s07b_s07_done.txt)"
  bash s07b_readonly.sh s07_start > /dev/null
fi
if [ $N -le 1 ]; then
  python s07b_gpu.py explicit 2>&1 | tee $WS/logs/train/s07b_explicit.log
  [ ${PIPESTATUS[0]} -eq 0 ] || fail explicit
  st "EXPLICIT_DONE $(python -c "import json;d=json.load(open('$S7B/s07b_explicit.json'));print('%d/%d views' % (d['n_views_pass'], d['n_views']))")"
fi
if [ $N -le 2 ]; then
  python s07b_gpu.py score 2>&1 | tee $WS/logs/train/s07b_score.log
  [ ${PIPESTATUS[0]} -eq 0 ] || fail score
  st "SCORE_DONE"
fi
CUDA_VISIBLE_DEVICES="" python s07b_tables.py tables 2>&1 | tee $WS/logs/env/s07b_tables.log
[ ${PIPESTATUS[0]} -eq 0 ] || fail tables
CUDA_VISIBLE_DEVICES="" python s07b_tables.py spot 2>&1 | tee $WS/logs/env/s07b_spot.log
[ ${PIPESTATUS[0]} -eq 0 ] || fail spot
st "TABLES_DONE"
bash s07b_readonly.sh after > /dev/null
bash s07b_readonly.sh s07_end > /dev/null
# GPU / tmux sections differ by design (s07 was running at "before"); they are compared by hand in the report
strip() { awk '/^## (GPU compute processes|tmux)/{skip=1;next} /^## /{skip=0} !skip' "$1" | grep -v '^# read-only'; }
diff <(strip $WS/logs/env/s07b_readonly_before.txt) <(strip $WS/logs/env/s07b_readonly_after.txt) > $WS/logs/env/s07b_readonly_diff.txt
diff <(grep -v '^# read-only' $WS/logs/env/s07b_readonly_s07_start.txt) <(grep -v '^# read-only' $WS/logs/env/s07b_readonly_s07_end.txt) \
  > $WS/logs/env/s07b_readonly_s07_diff.txt
st "READONLY diff lines: trees $(wc -l < $WS/logs/env/s07b_readonly_diff.txt), s07 $(wc -l < $WS/logs/env/s07b_readonly_s07_diff.txt)"
st "S07B_DONE"
