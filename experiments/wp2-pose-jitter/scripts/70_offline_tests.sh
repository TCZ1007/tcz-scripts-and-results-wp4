#!/usr/bin/env bash
# s03: run the WP2 offline test suite (scripts/tests/test_offline.py) on CPU, log to logs/tests/, record GPU compute apps
# before/after (EXPERIMENT_PLAN §11 s03 row: nothing may run on the GPU).
# Usage: bash scripts/70_offline_tests.sh [--keep]
set -uo pipefail
WS=/home/ryan/ws/vamr/wp2
cd "$WS" || exit 2
TS=$(date +%Y%m%d_%H%M%S)
mkdir -p logs/tests
LOG=logs/tests/70_offline_tests_${TS}.log
exec > >(tee "$LOG") 2>&1
nvidia-smi > /dev/null || { echo "nvidia-smi failed: cannot prove that the GPU is idle; stop"; exit 2; }
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate nerfstudio_wp2 || exit 2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
echo "=== $(date -Is) offline tests; nvidia-smi compute apps BEFORE: [$(nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader || echo NVIDIA-SMI-FAILED)]"
python scripts/tests/test_offline.py "$@" </dev/null; rc=$?
echo "=== $(date -Is) exit=$rc; nvidia-smi compute apps AFTER: [$(nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader || echo NVIDIA-SMI-FAILED)]"
exit $rc
