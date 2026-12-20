#!/usr/bin/env bash
# Re-run ONE CPU check without touching the (read-only) conversion outputs (plan §15 R1):
#   scripts/14_recheck.sh mdata   -> 11_check_tum_conversion.py --split A   (D01-D08; D04 record only)
#   scripts/14_recheck.sh m0a     -> 12_check_ns_dataparser.py              (M0a, R004; refuses if logs/train/M0a_dataparser exists)
# Log: logs/data/11_check_tum_conversion_<ts>.log  or  logs/train/M0a_dataparser/check.log ; last exit code in logs/data/14_last_exit_<what>.txt
set -uo pipefail
WS=/home/ryan/ws/vamr/wp1
WHAT="${1:?usage: $0 mdata|m0a}"
cd "$WS" || exit 2
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate nerfstudio_wp1 || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CUDA_VISIBLE_DEVICES=""
TS=$(date +%Y%m%d_%H%M%S)
case "$WHAT" in
  mdata)
    python scripts/11_check_tum_conversion.py --split A </dev/null 2>&1 | tee "logs/data/11_check_tum_conversion_$TS.log"; rc=${PIPESTATUS[0]} ;;
  m0a)
    mkdir logs/train/M0a_dataparser || { echo "logs/train/M0a_dataparser exists; refusing"; exit 2; }
    python scripts/12_check_ns_dataparser.py --out logs/train/M0a_dataparser </dev/null 2>&1 | tee logs/train/M0a_dataparser/check.log; rc=${PIPESTATUS[0]} ;;
  *) echo "usage: $0 mdata|m0a"; exit 2 ;;
esac
echo "EXIT=$rc" | tee "logs/data/14_last_exit_$WHAT.txt"
exit $rc
