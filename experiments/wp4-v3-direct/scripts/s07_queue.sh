#!/usr/bin/env bash
# s07: GPU queue of experiment 2 (CF / CL) + known-start Robust (EXPERIMENT_PLAN §4 s07, §5.4; DECISIONS N12-N15, K14).
#   tmux new -d -s s07gpu "bash /home/ryan/ws/vamr/wp4v3/scripts/s07_queue.sh"
# Order: k3 14 trainings -> their val scoring (cf U,S; cl U) -> N14 trigger (s07_trigger.py) + independent
#   recomputation (s07_trigger_check.py; disagreement = stop) -> TRIGGER_DONE -> if triggered: k4/k5 28 trainings + scoring
#   (frozen rule, no further release) -> robust_ks 6 trainings + scoring (U) -> depth pairs (CPU) -> QUEUE_DONE.
# Restartable: a delivered run with run_meta ok is skipped; a run folder without delivery (interrupted) is moved to
#   outputs/s07_set_aside/; a scored run (val_summary checks_pass) is not scored again; trigger.json is recomputed
#   (deterministic from the k3 files).
# Failure: one retry with the identical config (failed attempt moved to outputs/s07_set_aside/); a second failure stops
#   the queue (RUN_FAIL).  Budget: stop before a job if s07 GPU wall + 600 s would pass 32.0 h minus the 12.45 h used
#   by s03 + s05 + s06 (S7).
# Loops read the lists on fd 3 so that no job can consume them through stdin.
# Status lines: outputs/s07/gpu_queue.status; logs: logs/train/s07_<job>.log (tee).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
PKG=$WS/data/pkg
OUT=$WS/outputs
S7=/data/vamr/wp4v3/outputs/s07
ASIDE=/data/vamr/wp4v3/outputs/s07_set_aside
ST=$S7/gpu_queue.status
W2=/home/ryan/ws/vamr/wp2v2/data
declare -A SD=([fr1]=fr1_desk [fr3]=fr3_long_office_household)
mkdir -p $S7 $ASIDE $S7/pairs/fr1 $S7/pairs/fr3 $OUT/exp2
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions   # O6 / s05 finding 3
T0=$(date +%s)
LIMIT=$(( (3200 - 1245) * 36 ))   # (32.00 h - 12.45 h) in s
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
    --wp2-scene-dir $W2/${SD[$scene]} 2>&1 </dev/null | tee $WS/logs/train/s07_train_${rid}_a${att}.log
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
      --split val --branches $3 2>&1 </dev/null | tee $WS/logs/train/s07_score_${2}_a${a}.log
    local rc=${PIPESTATUS[0]}
    st "END score $2 attempt $a exit $rc wall $(( $(date +%s) - t )) s"
    [ $rc -eq 0 ] && scored_ok $rdir && return 0
    [ $a -eq 1 ] && st "RETRY score $2 (K11 f)"
  done
  st "RUN_FAIL score $2 after retry"
  exit 4
}
phase() {  # phase name: train all, then score all
  while IFS=$'\t' read -r seq ph scene pkg k m rid ck br <&3; do
    [ "$ph" = "$1" ] && train $scene $pkg $k $m $rid
  done 3< $S7/runlist.tsv
  st "TRAIN_DONE $1"
  while IFS=$'\t' read -r seq ph scene pkg k m rid ck br <&3; do
    [ "$ph" = "$1" ] && score $scene $rid $br
  done 3< $S7/runlist.tsv
  st "SCORE_DONE $1"
}
pairs() {  # pairs tsv; B - A
  while IFS=$'\t' read -r scene ck k ra ba rb bb cmp fn <&3; do
    o=$S7/pairs/$scene/$fn
    [ -f $o ] && continue
    CUDA_VISIBLE_DEVICES="" python -m robust3dgs.v3.score_v3 pair --run-a $OUT/$scene/runs/$ra --branch-a $ba \
      --run-b $OUT/$scene/runs/$rb --branch-b $bb --split val --out $o </dev/null >> $WS/logs/train/s07_pairs.log 2>&1 \
      || { st "PAIR_FAIL $rb $bb - $ra $ba"; exit 7; }
  done 3< $1
}
{
  st "QUEUE_START bundle MANIFEST $(sha256sum $B/MANIFEST.sha256 | cut -c1-16) pid $$"
  (cd $B && sha256sum -c --quiet MANIFEST.sha256) || { st "QUEUE_FAIL bundle MANIFEST check"; exit 5; }
  nvidia-smi --query-compute-apps=pid,process_name --format=csv
  python $WS/scripts/s07_runs.py list > $S7/runlist.tsv || { st "QUEUE_FAIL runlist"; exit 5; }
  # 1. k3 (14) + scoring
  phase k3
  # 2. N14 trigger, computed twice (CPU)
  CUDA_VISIBLE_DEVICES="" python $WS/scripts/s07_trigger.py 2>&1 | tee $WS/logs/env/s07_trigger.log
  [ ${PIPESTATUS[0]} -eq 0 ] || { st "TRIGGER_FAIL (input missing / not finite)"; exit 6; }
  CUDA_VISIBLE_DEVICES="" python $WS/scripts/s07_trigger_check.py 2>&1 | tee $WS/logs/env/s07_trigger_check.log
  [ ${PIPESTATUS[0]} -eq 0 ] || { st "TRIGGER_MISMATCH (see outputs/exp2/trigger_check.json)"; exit 6; }
  TRIG=$(python -c "import json; print(json.load(open('$OUT/exp2/trigger.json'))['trigger'])")
  st "TRIGGER_DONE trigger $TRIG (two computations agree)"
  # 3. k4/k5 (28) only if triggered
  if [ "$TRIG" = "True" ]; then
    phase k45
    KS="3 4 5"
  else
    st "K45_NOT_RUN (trigger false)"
    KS="3"
  fi
  # 4. known-start Robust (6) + scoring
  phase ks
  # 5. depth pairs on common support (S2), CPU; difference = B - A
  python $WS/scripts/s07_runs.py pairs $KS > $S7/pairs.tsv && python $WS/scripts/s07_runs.py pairs-ks >> $S7/pairs.tsv \
    || { st "QUEUE_FAIL pairs list"; exit 5; }
  pairs $S7/pairs.tsv
  st "PAIRS_DONE $(ls $S7/pairs/fr1 $S7/pairs/fr3 | grep -c json) of $(wc -l < $S7/pairs.tsv)"
  nvidia-smi --query-compute-apps=pid,process_name --format=csv
  st "QUEUE_DONE wall $(( $(date +%s) - T0 )) s"
} 2>&1 | tee -a $WS/logs/train/s07_queue.log
