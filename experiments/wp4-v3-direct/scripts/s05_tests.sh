#!/usr/bin/env bash
# s05: offline tests (CPU) of a v3 bundle (default d). Usage (on tool): [BUNDLE=<name>] [TAG=x] bash s05_tests.sh [pattern]
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/${BUNDLE:-wp4v3_bundle_20261216d}
PAT=${1:-test_v3_*.py}
LOG=$WS/logs/env/s05_tests${TAG:+_$TAG}.log
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TMPDIR=/data/vamr/wp4v3/outputs/s05/tmp/tests
mkdir -p "$TMPDIR"
{
  echo "# s05 offline tests  $(date '+%Y-%m-%d %H:%M:%S %Z')  bundle $(basename $B) MANIFEST $(sha256sum $B/MANIFEST.sha256 | cut -c1-64)"
  echo "# CUDA_VISIBLE_DEVICES='$CUDA_VISIBLE_DEVICES'  python $(python -c 'import sys;print(sys.version.split()[0])')  pattern $PAT"
  (cd $B && sha256sum -c --quiet MANIFEST.sha256 && echo "$(basename $B) sha256sum -c: OK")
  cd $B/Towards_Robuster_3DGS && python -m unittest discover -v -s tests -p "$PAT"
  echo "exit $?"
} 2>&1 | tee "$LOG"
