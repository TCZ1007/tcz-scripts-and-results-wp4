#!/usr/bin/env bash
# s05 DIAGNOSTIC: host-side score_v3 with TORCH_EXTENSIONS_DIR = the v3 copy (O6); checks that wp2/.torch_extensions is not touched.
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
WS=/home/ryan/ws/vamr/wp4v3
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$WS/code/wp4v3_bundle_20261216c/Towards_Robuster_3DGS TORCH_EXTENSIONS_DIR=$WS/.torch_extensions
D=/data/vamr/wp4v3/outputs/s05/diag/bundle_c_smoke/scorecopies/fr1_clean_k3_frozen_smoke
{
stat -c "%y %n" /home/ryan/ws/vamr/wp2/.torch_extensions/gsplat_cuda $WS/.torch_extensions/gsplat_cuda
(cd $WS/.torch_extensions && find . -type f ! -name lock -exec sha256sum {} + | LC_ALL=C sort -k2 | sha256sum)
python -m robust3dgs.v3.score_v3 run --run-dir $D --pkg-root $WS/data/pkg --wp2-scene-dir /home/ryan/ws/vamr/wp2v2/data/fr1_desk --split val --branches U
echo "score exit $?"
stat -c "%y %n" /home/ryan/ws/vamr/wp2/.torch_extensions/gsplat_cuda $WS/.torch_extensions/gsplat_cuda
(cd $WS/.torch_extensions && find . -type f ! -name lock -exec sha256sum {} + | LC_ALL=C sort -k2 | sha256sum; ls -la gsplat_cuda | head -5)
} 2>&1 | tee $WS/logs/train/s05_diag_ext.log
