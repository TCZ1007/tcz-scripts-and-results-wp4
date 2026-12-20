#!/usr/bin/env bash
# s09 queue: test scoring once (EXPERIMENT_PLAN §4 s09, DECISIONS S4, O12). Run on tool in tmux:
#   tmux new -d -s s09 "bash /home/ryan/ws/vamr/wp4v3/scripts/s09_queue.sh"
# Stages: bundle d MANIFEST -> read-only snapshot (before) -> lock write (before any test image is read) -> lock verify
#   (start) -> 280 GPU scoring jobs under strace, one at a time, one retry each -> access summary -> test depth pairs (CPU)
#   -> test tables (s09 copies of s03_tables / s06_post / s07_post / s07b_tables; split only) + s07b spot -> summary
#   (val-vs-test, spot checks) -> coverage / S5 checks -> lock verify (end) -> MANIFEST -> read-only snapshot (after) + diff.
# Resume: FROM=score|post bash s09_queue.sh (lock kept; scored jobs are skipped).
# Status: outputs/test/queue.status (last line S09_DONE / S09_FAIL <stage> / S09_BLOCKED <why>).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
T=/data/vamr/wp4v3/outputs/test
ST=$T/queue.status
mkdir -p $T $WS/logs/env $WS/logs/train
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS:$WS/scripts
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions   # O6 / s05 finding 3
cd $WS/scripts
st() { echo "$* $(date '+%Y-%m-%d %H:%M:%S %Z')" | tee -a $ST; }
fail() { st "S09_FAIL $1"; exit 1; }
FROM=${FROM:-lock}
case $FROM in lock) N=0;; score) N=1;; post) N=2;; *) fail "bad FROM=$FROM";; esac
{
st "QUEUE_START from $FROM pid $$ host $(hostname)"
M=$(sha256sum $B/MANIFEST.sha256 | cut -c1-64)
{ echo "# s09 bundle check $(date '+%Y-%m-%d %H:%M:%S %Z')  MANIFEST $M"
  (cd $B && sha256sum -c --quiet MANIFEST.sha256 && echo "$(basename $B) sha256sum -c: OK ($(wc -l < MANIFEST.sha256) files)")
} 2>&1 | tee $WS/logs/env/s09_manifest_start_$FROM.txt
grep -q "sha256sum -c: OK" $WS/logs/env/s09_manifest_start_$FROM.txt || fail manifest
[ "$M" = 35f48c51c2704e76f7031e6e08d2f0c9fca92914c0c2a861c70d9a4c2c6a8f49 ] || fail manifest_sha
st "MANIFEST_OK $M"
if [ $N -le 0 ]; then
  [ -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)" ] || fail "gpu_busy_at_start"
  [ "$(tmux ls 2>/dev/null | grep -v '^s09:' | wc -l)" = 0 ] || fail "other_tmux_at_start"
  bash s09_readonly.sh before > /dev/null || fail readonly_before
  st "READONLY_BEFORE written"
  CUDA_VISIBLE_DEVICES="" python s09_lock.py write 2>&1 | tee $WS/logs/env/s09_lock_write.log
  [ ${PIPESTATUS[0]} -eq 0 ] || fail lock_write
  CUDA_VISIBLE_DEVICES="" python s09_lock.py verify start 2>&1 | tee $WS/logs/env/s09_lock_verify_start.log
  [ ${PIPESTATUS[0]} -eq 0 ] || fail lock_verify_start
fi
if [ $N -le 1 ]; then
  python s09_gpu.py score 2>&1 | tee -a $WS/logs/train/s09_score.log
  RC=${PIPESTATUS[0]}
  [ $RC -eq 9 ] || [ $RC -eq 8 ] && { st "S09_BLOCKED gpu stage exit $RC"; exit 2; }
  [ $RC -eq 0 ] || st "SCORE_INCOMPLETE exit $RC (failures listed in outputs/test/s09_score.json); post-processing continues"
  CUDA_VISIBLE_DEVICES="" python s09_gpu.py access 2>&1 | tee $WS/logs/env/s09_access.log
fi
CUDA_VISIBLE_DEVICES="" python s09_pairs.py 2>&1 | tee $WS/logs/env/s09_pairs.log
[ ${PIPESTATUS[0]} -eq 0 ] || st "PAIRS_INCOMPLETE"
for s in "s09_s03_tables.py" "s09_s06_post.py tables" "s09_s07_post.py tables" "s09_s07b_tables.py tables" "s09_s07b_tables.py spot"; do
  n=$(echo $s | tr ' .' '__')
  CUDA_VISIBLE_DEVICES="" python $s 2>&1 | tee $WS/logs/env/s09_tables_$n.log
  [ ${PIPESTATUS[0]} -eq 0 ] || fail "tables $s"
done
st "TABLES_DONE"
CUDA_VISIBLE_DEVICES="" python s09_summary.py 2>&1 | tee $WS/logs/env/s09_summary.log
[ ${PIPESTATUS[0]} -eq 0 ] || st "SUMMARY_FAIL (spot)"
CUDA_VISIBLE_DEVICES="" python s09_checks.py 2>&1 | tee $WS/logs/env/s09_checks.log
[ ${PIPESTATUS[0]} -eq 0 ] || st "CHECKS_FAIL"
CUDA_VISIBLE_DEVICES="" python s09_lock.py verify end 2>&1 | tee $WS/logs/env/s09_lock_verify_end.log
[ ${PIPESTATUS[0]} -eq 0 ] || st "LOCK_VERIFY_END_FAIL"
{ echo "# s09 bundle check end $(date '+%Y-%m-%d %H:%M:%S %Z')  MANIFEST $(sha256sum $B/MANIFEST.sha256 | cut -c1-64)"
  (cd $B && sha256sum -c --quiet MANIFEST.sha256 && echo "$(basename $B) sha256sum -c: OK ($(wc -l < MANIFEST.sha256) files)")
} 2>&1 | tee $WS/logs/env/s09_manifest_end.txt
bash s09_readonly.sh after > /dev/null
strip() { awk '/^## (GPU compute processes|tmux)/{skip=1;next} /^## /{skip=0} !skip' "$1" | grep -v '^# read-only'; }
diff <(strip $WS/logs/env/s09_readonly_before.txt) <(strip $WS/logs/env/s09_readonly_after.txt) > $WS/logs/env/s09_readonly_diff.txt
st "READONLY diff lines $(wc -l < $WS/logs/env/s09_readonly_diff.txt)"
st "S09_DONE"
} 2>&1 | tee -a $WS/logs/train/s09_queue.log
