#!/usr/bin/env bash
# s03 (CPU only): build condition directories and run their offline checks (EXPERIMENT_PLAN §11 s03 row).
#   for each RUN: 10_make_condition.py --run RUN (builds, or EXISTS-OK if already built and passing)
#                 11_check_condition.py  -> logs/data/<RUN>/check_condition.json      (P01-P05, P07, P09, P10)
#                 12_check_dataparser_wp2.py (E0: --mode full = plan §3.3 table; others: --mode p06) -> logs/data/<RUN>/check_dataparser.json
# GPU: CUDA_VISIBLE_DEVICES is empty for every python call; nvidia-smi compute apps are logged before and after.
# Usage: bash scripts/71_make_check_conditions.sh E0 rot_1deg_d0 trn_4cm_d0
set -uo pipefail
WS=/home/ryan/ws/vamr/wp2
cd "$WS" || exit 2
TS=$(date +%Y%m%d_%H%M%S)
LOG=$WS/logs/data/71_make_check_${TS}.log
mkdir -p "$WS/logs/data"
exec > >(tee "$LOG") 2>&1
nvidia-smi > /dev/null || { echo "nvidia-smi failed: cannot prove that the GPU is idle; stop"; exit 2; }
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate nerfstudio_wp2 || exit 2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
echo "=== $(date -Is) runs: $*"
echo "=== nvidia-smi compute apps BEFORE: [$(nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader || echo NVIDIA-SMI-FAILED)]"
rc_all=0
for RUN in "$@"; do
  mkdir -p "logs/data/$RUN"
  echo "=== $(date -Is) $RUN: make"
  python scripts/10_make_condition.py --run "$RUN" </dev/null; rc=$?
  echo "=== $RUN make exit=$rc"
  [[ $rc -eq 0 ]] || { rc_all=1; continue; }
  python scripts/11_check_condition.py --run "$RUN" --out "logs/data/$RUN/check_condition.json" </dev/null; rc1=$?
  MODE=p06; [[ "$RUN" == E0 ]] && MODE=full
  python scripts/12_check_dataparser_wp2.py --run "$RUN" --mode $MODE --out "logs/data/$RUN/check_dataparser.json" </dev/null; rc2=$?
  echo "=== $(date -Is) $RUN: check_condition exit=$rc1 check_dataparser($MODE) exit=$rc2"
  [[ $rc1 -eq 0 && $rc2 -eq 0 ]] || rc_all=1
done
echo "=== nvidia-smi compute apps AFTER: [$(nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader || echo NVIDIA-SMI-FAILED)]"
echo "=== $(date -Is) 71 done exit=$rc_all"
exit $rc_all
