#!/usr/bin/env bash
# s05: GPU queue, one job at a time: 4 smokes (fr1 Clean k3: frozen, nf, robust, cl; 300 steps; train -> exports ->
# delivery -> score_v3 run (U,S,P00) -> score_v3 pair), then R0 (4 nf trainings k1, 30000 steps; val U + P00).
#   tmux new -d -s s05gpu "bash /home/ryan/ws/vamr/wp4v3/scripts/s05_gpu_queue.sh"
# Logs: logs/train/s05_<run>.log (tee), status lines in outputs/s05/gpu_queue.status (GPU_DONE / GPU_FAIL / GPU_STOP_TIME).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d   # O9: bundle d (s05 rerun)
PKG=$WS/data/pkg
OUT=$WS/outputs
ST=/data/vamr/wp4v3/outputs/s05/gpu_queue.status
W2=/home/ryan/ws/vamr/wp2v2/data
declare -A SD=([fr1]=fr1_desk [fr3]=fr3_long_office_household)
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions   # O6: host-side scoring uses the v3 copy (s05 finding: default touched wp2 lock dir mtime)
T0=$(date +%s)
LIMIT=7200
st() { echo "$* $(date '+%Y-%m-%d %H:%M:%S')" >> $ST; }
fail() { st "GPU_FAIL $*"; exit 1; }
timecheck() { [ $(( $(date +%s) - T0 )) -gt $LIMIT ] && { st "GPU_STOP_TIME after $(( $(date +%s) - T0 )) s"; exit 2; }; return 0; }
train() {  # scene pkg k method [max_iters suffix]
  local scene=$1 pkg=$2 k=$3 m=$4 mi=${5:-30000} sfx=${6:-}
  local extra=(); [ -n "$sfx" ] && extra=(--max-iters $mi --run-suffix $sfx)
  local tag="${pkg}_k${k}_${m}${sfx}"
  st "START train $tag"
  python -m robust3dgs.v3.train_v3 --pkg-root $PKG --scene $scene --pkg $pkg --k $k --method $m --out $OUT \
    --wp2-scene-dir $W2/${SD[$scene]} "${extra[@]}" 2>&1 | tee $WS/logs/train/s05_train_${tag}.log
  local rc=${PIPESTATUS[0]}
  st "END train $tag exit $rc"
  [ $rc -eq 0 ] || fail "train $tag exit $rc"
}
score() {  # scene run_id branches
  local scene=$1 rid=$2 br=$3
  st "START score $rid"
  python -m robust3dgs.v3.score_v3 run --run-dir $OUT/$scene/runs/$rid --pkg-root $PKG --wp2-scene-dir $W2/${SD[$scene]} \
    --split val --branches $br 2>&1 | tee $WS/logs/train/s05_score_${rid}.log
  local rc=${PIPESTATUS[0]}
  st "END score $rid exit $rc"
  [ $rc -eq 0 ] || fail "score $rid exit $rc"
}
pair() {  # scene runA runB
  local o=$OUT/s05/smoke_pairs/${2}__${3}.json; mkdir -p $(dirname $o)
  python -m robust3dgs.v3.score_v3 pair --run-a $OUT/$1/runs/$2 --run-b $OUT/$1/runs/$3 --split val --out $o \
    2>&1 | tee -a $WS/logs/train/s05_smoke_pairs.log
  local rc=${PIPESTATUS[0]}
  st "END pair $2 $3 exit $rc"
  [ $rc -eq 0 ] || fail "pair $2 $3 exit $rc"
}
{
  st "GPU_QUEUE_START bundle $(sha256sum $B/MANIFEST.sha256 | cut -c1-16)"
  nvidia-smi --query-compute-apps=pid,process_name --format=csv
  # smokes (fr1 Clean k3; robust from the Y package of fr1_clean k3)
  train fr1 fr1_clean 3 frozen 300 _smoke;          timecheck
  train fr1 fr1_clean 3 nf 300 _smoke;              timecheck
  train fr1 fr1_clean_k3_robust 3 robust 300 _smoke; timecheck
  train fr1 fr1_clean 3 cl 300 _smoke;              timecheck
  for m in frozen nf robust cl; do score fr1 fr1_clean_k3_${m}_smoke U,S,P00; done
  pair fr1 fr1_clean_k3_frozen_smoke fr1_clean_k3_nf_smoke
  pair fr1 fr1_clean_k3_frozen_smoke fr1_clean_k3_robust_smoke
  pair fr1 fr1_clean_k3_frozen_smoke fr1_clean_k3_cl_smoke
  st "SMOKES_DONE"
  # R0 (N9): nf, k1, 30000 steps
  train fr1 fr1_clean 1 nf 30000 _r0;                 score fr1 fr1_clean_k1_nf_r0 U,P00;                 timecheck
  train fr1 fr1_pose_trans_7p46cm_k1 1 nf 30000 _r0;  score fr1 fr1_pose_trans_7p46cm_k1_nf_r0 U,P00;   timecheck
  train fr3 fr3_clean 1 nf 30000 _r0;                 score fr3 fr3_clean_k1_nf_r0 U,P00;                 timecheck
  train fr3 fr3_pose_trans_12p6cm_k1 1 nf 30000 _r0;  score fr3 fr3_pose_trans_12p6cm_k1_nf_r0 U,P00
  nvidia-smi --query-compute-apps=pid,process_name --format=csv
  st "GPU_DONE wall $(( $(date +%s) - T0 )) s"
} 2>&1 | tee -a $WS/logs/train/s05_gpu_queue.log
