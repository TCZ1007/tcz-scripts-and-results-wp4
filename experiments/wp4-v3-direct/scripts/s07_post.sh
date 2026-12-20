#!/usr/bin/env bash
# s07: post-processing steps of s07_post.py (checks | tables | gpu)
#   bash s07_post.sh <step>        -> logs/env/s07_post_<step>.log
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
STEP=${1:?step}
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions
CMD="python $WS/scripts/s07_post.py $STEP"
{ echo "# s07 post $STEP $(date '+%Y-%m-%d %H:%M:%S %Z')"; $CMD; echo "exit $?"; } 2>&1 | tee $WS/logs/env/s07_post_${STEP}.log
