#!/usr/bin/env bash
# s11 optional renders (tool, GPU, one job): tmux new -d -s s11r "bash /home/ryan/ws/vamr/wp4v3/scripts/s11_renders.sh"
# Precondition: no GPU compute process; bundle d MANIFEST verifies. Log: logs/train/s11_renders.log; status line at the end.
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
LOG=$WS/logs/train/s11_renders.log
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS:$WS/scripts
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions
cd $WS/scripts
{
  echo "# s11 renders start $(date '+%Y-%m-%d %H:%M:%S %Z') host $(hostname)"
  G=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | grep -c .)
  [ "$G" = 0 ] || { echo "S11R_BLOCKED gpu busy"; exit 2; }
  (cd $B && sha256sum -c --quiet MANIFEST.sha256 && echo "bundle d MANIFEST OK $(sha256sum MANIFEST.sha256 | cut -c1-64)") || { echo "S11R_FAIL manifest"; exit 1; }
  T0=$(date +%s)
  python s11_renders.py
  RC=$?
  echo "S11R_END rc=$RC gpu_wall_s=$(( $(date +%s) - T0 )) $(date '+%Y-%m-%d %H:%M:%S %Z')"
} 2>&1 | tee $LOG
