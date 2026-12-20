#!/usr/bin/env bash
# s03 queue (run on tool inside tmux): read-only snapshot, bundle check, P-est 72 (CPU, sandboxed), E4 explicit (GPU),
# 72 scorings (GPU), E4(c)/(d) (GPU), G1 twice, tables (CPU), read-only snapshot.  Stops at the first failed stage.
# Resume after a stopped stage (outputs of earlier stages kept): FROM=explicit|score|e4d|g1 bash s03_queue.sh
# Status: logs/train/s03_queue.status (RUNNING / DONE / FAIL <stage> / BLOCKED_G1); progress: logs/train/s03_queue.log
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216b          # plan revision V1 (s03); estimator stage ran with bundle a
ST=$WS/logs/train/s03_queue.status
QL=$WS/logs/train/s03_queue.log
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS:$WS/scripts
cd $WS/scripts
mkdir -p $WS/logs/train
echo RUNNING > $ST
log() { echo "$(date '+%Y-%m-%d %H:%M:%S %Z')  $*" | tee -a $QL; }
fail() { log "FAIL $1"; echo "FAIL $1" > $ST; exit 1; }
log "s03 queue start (host $(hostname))"
bash s03_readonly.sh before > /dev/null || fail readonly_before
M=$(sha256sum $B/MANIFEST.sha256 | cut -c1-64)
{ echo "# s03 bundle check $(date '+%Y-%m-%d %H:%M:%S %Z')  MANIFEST $M"
  (cd $B && sha256sum -c --quiet MANIFEST.sha256 && echo "$(basename $B) sha256sum -c: OK ($(wc -l < MANIFEST.sha256) files)")
} 2>&1 | tee $WS/logs/env/s03_manifest${FROM:+_$FROM}.txt
grep -q "sha256sum -c: OK" $WS/logs/env/s03_manifest${FROM:+_$FROM}.txt || fail manifest
[ "$M" = 943064c5f3c739d192aa6a0f61b1b2e4913afee98064e13642b416f3aef46faa ] || fail manifest_sha
log "bundle MANIFEST $M OK"
FROM=${FROM:-estimate}
case $FROM in estimate) N=0;; explicit) N=1;; score) N=2;; e4d) N=3;; g1) N=4;; *) fail "bad FROM=$FROM";; esac
log "start at stage $FROM"
[ $N -le 0 ] && { CUDA_VISIBLE_DEVICES="" python s03_estimate.py 2>&1 | tee $WS/logs/env/s03_estimate.log; [ ${PIPESTATUS[0]} -eq 0 ] || fail estimate; }
[ $N -le 1 ] && { python s03_gpu.py explicit 2>&1 | tee $WS/logs/train/s03_explicit${FROM:+_$FROM}.log; [ ${PIPESTATUS[0]} -eq 0 ] || fail explicit; }
# report-only controls (repeat, identity, 1 um, trans/rot only) under the same bundle; not a gate
[ $N -le 1 ] && { E4DIAG_SUB=e4_diag_b python s03_e4_diag.py fr1_pose_rot_7p34deg_k1_H fr1_pose_trans_7p46cm_k1_H fr1_drift_yaw_0p165degpm_k1_H \
    fr3_pose_rot_4p44deg_k1_H fr3_pose_trans_12p6cm_k1_H fr3_drift_yaw_0p0981degpm_k1_H 2>&1 | tee $WS/logs/train/s03_e4_diag_b.log; \
    [ ${PIPESTATUS[0]} -eq 0 ] || log "e4 diag (report only) exit nonzero"; }
[ $N -le 2 ] && { python s03_gpu.py score 2>&1 | tee $WS/logs/train/s03_score.log; [ ${PIPESTATUS[0]} -eq 0 ] || fail score; }
[ $N -le 3 ] && { python s03_gpu.py e4d 2>&1 | tee $WS/logs/train/s03_e4d.log; [ ${PIPESTATUS[0]} -eq 0 ] || fail e4d; }
for n in g1 g1_rerun; do
  CUDA_VISIBLE_DEVICES="" python -m robust3dgs.v3.g1 --exp1-root $WS/outputs/exp1 --out $WS/outputs/exp1/$n.json 2>&1 | tee $WS/logs/env/s03_$n.log
  echo "exit ${PIPESTATUS[0]}" | tee -a $WS/logs/env/s03_$n.log
done
sha256sum $WS/outputs/exp1/g1.json $WS/outputs/exp1/g1_rerun.json | tee -a $QL
grep -q "^exit 0" $WS/logs/env/s03_g1.log || { log "G1 not decided"; G1BAD=1; }
CUDA_VISIBLE_DEVICES="" python s03_tables.py 2>&1 | tee $WS/logs/env/s03_tables.log; [ ${PIPESTATUS[0]} -eq 0 ] || fail tables
bash s03_readonly.sh after > /dev/null
diff <(grep -v '^# read-only' $WS/logs/env/s03_readonly_before.txt) <(grep -v '^# read-only' $WS/logs/env/s03_readonly_after.txt) > $WS/logs/env/s03_readonly_diff.txt
log "read-only diff lines: $(wc -l < $WS/logs/env/s03_readonly_diff.txt)"
if [ "${G1BAD:-0}" = 1 ]; then echo BLOCKED_G1 > $ST; log "queue end: BLOCKED_G1"; else echo DONE > $ST; log "queue end: DONE"; fi
