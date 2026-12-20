#!/usr/bin/env bash
# s05: CPU data steps of s05_data.py with bundle c (env nerfstudio_wp2, CUDA hidden) -> logs/env/s05_data_<step>[_only].log
# Usage (on tool): bash s05_data.sh <step> [--workers N] [--only smoke]
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216c
STEP=${1:?step}; shift
TAG=$STEP; case "$*" in *smoke*) TAG=${STEP}_smoke;; esac
LOG=$WS/logs/env/s05_data_${TAG}.log
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TMPDIR=/data/vamr/wp4v3/outputs/s05/tmp
mkdir -p "$TMPDIR"
{
  echo "# s05 data $STEP $*  $(date '+%Y-%m-%d %H:%M:%S %Z')  bundle $B"
  echo "bundle MANIFEST $(sha256sum $B/MANIFEST.sha256 | cut -c1-64)"
  python $WS/scripts/s05_data.py "$STEP" "$@"
  echo "exit $?"
} 2>&1 | tee "$LOG"
