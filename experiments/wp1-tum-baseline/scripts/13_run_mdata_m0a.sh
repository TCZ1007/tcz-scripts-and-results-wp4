#!/usr/bin/env bash
# CPU stages of EXPERIMENT_PLAN §9: M-data (R001-R003: 10_tum_to_ns.py --split A, 11_check_tum_conversion.py) then
# M0a (R004: 12_check_ns_dataparser.py). Stops at the first failure. Logs: logs/data/, logs/train/M0a_dataparser/.
# Run: tmux new-session -d -s mdata "cd /home/ryan/ws/vamr/wp1 && scripts/13_run_mdata_m0a.sh"
set -uo pipefail
WS=/home/ryan/ws/vamr/wp1
cd "$WS" || exit 2
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate nerfstudio_wp1 || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CUDA_VISIBLE_DEVICES=""
TS=$(date +%Y%m%d_%H%M%S)
echo "=== $(date -Is) R001-R002 convert"
python scripts/10_tum_to_ns.py --split A </dev/null 2>&1 | tee "logs/data/10_tum_to_ns_A_$TS.log"; rc=${PIPESTATUS[0]}
[[ $rc -eq 0 ]] || { echo "STOP: 10_tum_to_ns.py exit $rc"; exit $rc; }
echo "=== $(date -Is) R003 checks D01-D08"
python scripts/11_check_tum_conversion.py --split A </dev/null 2>&1 | tee "logs/data/11_check_tum_conversion_$TS.log"; rc=${PIPESTATUS[0]}
[[ $rc -eq 0 ]] || { echo "STOP: D01-D08 not all pass (exit $rc)"; exit $rc; }
echo "=== $(date -Is) R004 M0a"
mkdir logs/train/M0a_dataparser || { echo "STOP: logs/train/M0a_dataparser exists"; exit 2; }
python scripts/12_check_ns_dataparser.py --out logs/train/M0a_dataparser </dev/null 2>&1 | tee logs/train/M0a_dataparser/check.log; rc=${PIPESTATUS[0]}
echo "=== $(date -Is) DONE M0a exit $rc"
exit $rc
