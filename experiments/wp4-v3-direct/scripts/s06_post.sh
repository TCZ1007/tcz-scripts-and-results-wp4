#!/usr/bin/env bash
# s06: post-processing steps of s06_post.py (n10 | checks | tables | gpu) or s06_g2.py / s06_g2_check.py
#   bash s06_post.sh <step>        -> logs/env/s06_post_<step>.log
#   bash s06_post.sh g2 | g2check  -> logs/env/s06_post_g2*.log
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
STEP=${1:?step}
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions
case $STEP in
  g2) CMD="python $WS/scripts/s06_g2.py";;
  g2check) CMD="python $WS/scripts/s06_g2_check.py";;
  *) CMD="python $WS/scripts/s06_post.py $STEP";;
esac
{ echo "# s06 post $STEP $(date '+%Y-%m-%d %H:%M:%S %Z')"; $CMD; echo "exit $?"; } 2>&1 | tee $WS/logs/env/s06_post_${STEP}.log
