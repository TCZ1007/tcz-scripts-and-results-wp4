#!/usr/bin/env bash
# Recreates the main environment `r3dgs` (verified 2026-11-16 on WSL2 Ubuntu 26.04,
# RTX 5070 Ti Laptop / sm_120, driver CUDA 13.5).  No sudo needed: compiler and
# CUDA toolkit come from conda-forge.  Exact resolved versions are in
# r3dgs.conda-export.yml and r3dgs.pip-freeze.txt.
set -euo pipefail
ENV=${1:-r3dgs}
source "$(conda info --base)/etc/profile.d/conda.sh"
conda create -y -n "$ENV" -c conda-forge python=3.11 cuda-toolkit=12.9 gxx=14 gcc=14 ninja git libusb
conda activate "$ENV"
pip install torch==2.13.0 torchvision==0.28.0 --index-url https://download.pytorch.org/whl/cu129
printf 'torch==2.13.0+cu129\ntorchvision==0.28.0+cu129\n' > /tmp/r3dgs-constraints.txt
pip install nerfstudio==1.1.5 -c /tmp/r3dgs-constraints.txt --extra-index-url https://download.pytorch.org/whl/cu129
# Nerfstudio pins gsplat==1.4.0; we deliberately override with the latest release.
pip install gsplat==1.5.3 --no-deps
pip install pytest "pandas<3" "numpy==1.26.4"   # keep numpy 1.x: nerfstudio 1.1.5 deps require <2
# gsplat JIT-compiles its CUDA backend on first use; conda keeps CUDA headers in
# targets/x86_64-linux/include, which the compiler does not search by default.
P=$CONDA_PREFIX
conda env config vars set CUDA_HOME="$P" CPATH="$P/targets/x86_64-linux/include" LIBRARY_PATH="$P/lib" TORCH_CUDA_ARCH_LIST=12.0
conda deactivate && conda activate "$ENV"
pip install -e "$(dirname "$0")/.."
python -c "import torch,gsplat;print(torch.__version__, torch.cuda.get_device_name(0), gsplat.__version__)"
