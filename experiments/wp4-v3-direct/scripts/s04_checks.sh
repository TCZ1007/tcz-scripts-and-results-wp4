#!/usr/bin/env bash
# s04: real-data checks (CPU) of a v3 bundle: s04_checks.py <step> -> logs/env/s04_checks_<step>[_TAG].log
# Usage (on tool): BUNDLE_DIR=<bundle> [SCRATCH=<dir>] [TAG=x] bash s04_checks.sh <step|all>
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=${BUNDLE_DIR:-$WS/code/wp4v3_bundle_20261216c}
STEP=${1:?step}
SCR=${SCRATCH:-/data/vamr/wp4v3/outputs/s04_scratch}
LOG=$WS/logs/env/s04_checks_${STEP}${TAG:+_$TAG}.log
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TMPDIR=$SCR/tmp
mkdir -p "$TMPDIR"
{
  echo "# s04 checks $STEP  $(date '+%Y-%m-%d %H:%M:%S %Z')  bundle $B  scratch $SCR"
  [ -f $B/MANIFEST.sha256 ] && echo "bundle MANIFEST $(sha256sum $B/MANIFEST.sha256 | cut -c1-64)"
  python $WS/scripts/s04_checks.py "$STEP" --scratch "$SCR"
  echo "exit $?"
} 2>&1 | tee "$LOG"
