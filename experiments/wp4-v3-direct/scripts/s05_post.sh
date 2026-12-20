#!/usr/bin/env bash
# s05: post-processing steps of s05_post.py (smoke | r0 | gpu) -> logs/env/s05_post_<step>.log
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d   # O9: bundle d (s05 rerun)
STEP=${1:?step}
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions
{ echo "# s05 post $STEP $(date '+%Y-%m-%d %H:%M:%S %Z')"; python $WS/scripts/s05_post.py "$STEP"; echo "exit $?"; } 2>&1 | tee $WS/logs/env/s05_post_${STEP}.log
