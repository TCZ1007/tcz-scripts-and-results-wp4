#!/usr/bin/env bash
# s06: GPU queue of the main experiment 3a (EXPERIMENT_PLAN §4 s06; DECISIONS N10, K7, S5), one job at a time.
#   tmux new -d -s s06gpu "bash /home/ryan/ws/vamr/wp4v3/scripts/s06_queue.sh"
# Order: minimal 6 (train) -> their val scoring -> N10 (s06_post.py n10; fail = stop) -> other 66 + 12 optional (train)
#   -> val scoring of the 78 (U; nf and robust_nf also S) -> 84 depth pairs (CPU) -> QUEUE_DONE.
# Restartable: a delivered run with run_meta ok is skipped; a run folder without delivery (interrupted) is moved to
#   outputs/s06_set_aside/; a scored run (val_summary checks_pass) is not scored again.
# Failure: one retry with the identical config (failed attempt moved to outputs/s06_set_aside/, K11(f)); a second
#   failure stops the queue (RUN_FAIL).  Budget: stop before a job if s06 GPU wall + 600 s would pass the 32.0 h ceiling
#   minus the 1.01 h of s03 + s05 (S7).
# Loops read the lists on fd 3 so that no job can consume them through stdin.
# Status lines: outputs/s06/gpu_queue.status; logs: logs/train/s06_<job>.log (tee).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
PKG=$WS/data/pkg
OUT=$WS/outputs
S6=/data/vamr/wp4v3/outputs/s06
ASIDE=/data/vamr/wp4v3/outputs/s06_set_aside
ST=$S6/gpu_queue.status
W2=/home/ryan/ws/vamr/wp2v2/data
declare -A SD=([fr1]=fr1_desk [fr3]=fr3_long_office_household)
mkdir -p $S6 $ASIDE $S6/pairs/fr1 $S6/pairs/fr3
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions   # O6 / s05 finding 3
T0=$(date +%s)
LIMIT=$(( (3200 - 101) * 36 ))   # (32.00 h - 1.01 h) in s
st() { echo "$* $(date '+%Y-%m-%d %H:%M:%S')" >> $ST; }
budget() { local el=$(( $(date +%s) - T0 )); [ $(( el + 600 )) -gt $LIMIT ] && { st "STOP_BUDGET elapsed $el s"; exit 2; }; return 0; }
delivered_ok() {  # run dir
  [ -f "$1/delivery.json" ] && python -c "import json,sys; sys.exit(0 if json.load(open('$1/run_meta.json')).get('ok') else 1)" 2>/dev/null
}
scored_ok() {
  [ -f "$1/eval_v3/val_summary.json" ] && python -c "import json,sys; sys.exit(0 if json.load(open('$1/eval_v3/val_summary.json')).get('checks_pass') else 1)" 2>/dev/null
}
aside() {  # run dir, reason
  local d=$ASIDE/$(basename $1).$2_$(date +%Y%m%d_%H%M%S)
  mv "$1" "$d" && st "SET_ASIDE $(basename $1) -> $d"
}
train_once() {  # scene pkg k method rid attempt
  local scene=$1 pkg=$2 k=$3 m=$4 rid=$5 att=$6
  local t=$(date +%s)
  st "START train $rid attempt $att"
  python -m robust3dgs.v3.train_v3 --pkg-root $PKG --scene $scene --pkg $pkg --k $k --method $m --out $OUT \
    --wp2-scene-dir $W2/${SD[$scene]} 2>&1 | tee $WS/logs/train/s06_train_${rid}_a${att}.log
  local rc=${PIPESTATUS[0]}
  st "END train $rid attempt $att exit $rc wall $(( $(date +%s) - t )) s"
  return $rc
}
train() {  # scene pkg k method rid
  local rdir=$OUT/$1/runs/$5
  if delivered_ok $rdir; then st "SKIP train $5 (delivered ok)"; return 0; fi
  [ -d $rdir ] && aside $rdir interrupted
  budget
  train_once "$@" 1 && delivered_ok $rdir && return 0
  st "RETRY train $5 (K11 f)"
  [ -d $rdir ] && aside $rdir failed_a1
  # train_v3 itself moves a non-delivered folder aside as <rid>.attempt_<ts>; keep those out of runs/ too
  for d in $OUT/$1/runs/$5.attempt_*; do [ -d "$d" ] && mv "$d" $ASIDE/ && st "SET_ASIDE $(basename $d)"; done
  budget
  train_once "$@" 2 && delivered_ok $rdir && return 0
  st "RUN_FAIL train $5 after retry"
  exit 3
}
score() {  # scene rid branches
  local rdir=$OUT/$1/runs/$2
  if scored_ok $rdir; then st "SKIP score $2 (scored ok)"; return 0; fi
  local a
  for a in 1 2; do
    budget
    local t=$(date +%s)
    st "START score $2 attempt $a"
    python -m robust3dgs.v3.score_v3 run --run-dir $rdir --pkg-root $PKG --wp2-scene-dir $W2/${SD[$1]} \
      --split val --branches $3 2>&1 | tee $WS/logs/train/s06_score_${2}_a${a}.log
    local rc=${PIPESTATUS[0]}
    st "END score $2 attempt $a exit $rc wall $(( $(date +%s) - t )) s"
    [ $rc -eq 0 ] && scored_ok $rdir && return 0
    [ $a -eq 1 ] && st "RETRY score $2 (K11 f)"
  done
  st "RUN_FAIL score $2 after retry"
  exit 4
}
branches() { case $1 in nf|robust_nf) echo U,S;; *) echo U;; esac; }
{
  st "QUEUE_START bundle MANIFEST $(sha256sum $B/MANIFEST.sha256 | cut -c1-16) pid $$"
  (cd $B && sha256sum -c --quiet MANIFEST.sha256) || { st "QUEUE_FAIL bundle MANIFEST check"; exit 5; }
  nvidia-smi --query-compute-apps=pid,process_name --format=csv
  python $WS/scripts/s06_runs.py list > $S6/runlist.tsv || { st "QUEUE_FAIL runlist"; exit 5; }
  python $WS/scripts/s06_runs.py pairs > $S6/pairs.tsv || { st "QUEUE_FAIL pairs"; exit 5; }
  # 1. minimal 6: train, score, N10
  while IFS=$'\t' read -r seq ph scene pkg k m rid ck <&3; do
    [ "$ph" = min6 ] && train $scene $pkg $k $m $rid
  done 3< $S6/runlist.tsv
  while IFS=$'\t' read -r seq ph scene pkg k m rid ck <&3; do
    [ "$ph" = min6 ] && score $scene $rid $(branches $m)
  done 3< $S6/runlist.tsv
  CUDA_VISIBLE_DEVICES="" python $WS/scripts/s06_post.py n10 2>&1 | tee $WS/logs/env/s06_post_n10.log
  if [ ${PIPESTATUS[0]} -ne 0 ]; then st "N10_FAIL (see outputs/s06/n10.json); queue stopped"; exit 6; fi
  st "N10_PASS"
  # 2. other 66 + 12 optional (training), 3. val scoring of the 78
  while IFS=$'\t' read -r seq ph scene pkg k m rid ck <&3; do
    [ "$ph" != min6 ] && train $scene $pkg $k $m $rid
  done 3< $S6/runlist.tsv
  st "TRAIN_DONE"
  while IFS=$'\t' read -r seq ph scene pkg k m rid ck <&3; do
    [ "$ph" != min6 ] && score $scene $rid $(branches $m)
  done 3< $S6/runlist.tsv
  st "SCORE_DONE"
  # 4. depth pairs on common support (S2), CPU; A = subtrahend, B = minuend (mae_b_minus_a = minuend - subtrahend)
  while IFS=$'\t' read -r scene ck k mi su cmp <&3; do
    o=$S6/pairs/$scene/${mi}__minus__${su}.json
    [ -f $o ] && continue
    CUDA_VISIBLE_DEVICES="" python -m robust3dgs.v3.score_v3 pair --run-a $OUT/$scene/runs/$su --run-b $OUT/$scene/runs/$mi \
      --split val --out $o >> $WS/logs/train/s06_pairs.log 2>&1 || { st "PAIR_FAIL $mi $su"; exit 7; }
  done 3< $S6/pairs.tsv
  st "PAIRS_DONE $(ls $S6/pairs/fr1 $S6/pairs/fr3 | grep -c json)"
  nvidia-smi --query-compute-apps=pid,process_name --format=csv
  st "QUEUE_DONE wall $(( $(date +%s) - T0 )) s"
} 2>&1 | tee -a $WS/logs/train/s06_queue.log
