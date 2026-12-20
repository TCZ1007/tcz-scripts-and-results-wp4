#!/usr/bin/env bash
# s03: offline tests of the v3 bundle (default b) on tool, CPU only (CUDA_VISIBLE_DEVICES=""), env nerfstudio_wp2 read-only.
# Usage (on tool): bash s03_tests.sh [pattern]   -> logs/env/s03_tests.log (or s03_tests_<tag>.log with TAG=...); BUNDLE=<name> to test another bundle
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/${BUNDLE:-wp4v3_bundle_20261216b}
PAT=${1:-test_v3_*.py}
LOG=$WS/logs/env/s03_tests${TAG:+_$TAG}.log
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TMPDIR=$WS/outputs/exp1/checks/tests_tmp
mkdir -p "$TMPDIR"
{
  echo "# s03 offline tests  $(date '+%Y-%m-%d %H:%M:%S %Z')  bundle MANIFEST $(sha256sum $B/MANIFEST.sha256 | cut -c1-64)"
  echo "# CUDA_VISIBLE_DEVICES='$CUDA_VISIBLE_DEVICES'  python $(python -c 'import sys;print(sys.version.split()[0])')  pattern $PAT"
  (cd $B && sha256sum -c --quiet MANIFEST.sha256 && echo "$(basename $B) sha256sum -c: OK")
  cd $B/Towards_Robuster_3DGS && python -m unittest discover -v -s tests -p "$PAT"
  echo "exit $?"
} 2>&1 | tee "$LOG"
rmdir "$TMPDIR" 2>/dev/null || true
