#!/usr/bin/env bash
# Creates the conda environment of one external method.
#   envs/setup_external.sh splatfacto_w | dn_splatter | bad_gaussians
#
# Each environment is a clone of the main env `r3dgs` (PyTorch 2.13.0+cu129 and
# the CUDA 12.9 toolchain that work on the RTX 5070 Ti) with the Nerfstudio and
# gsplat versions that method needs.  The method's source is cloned into
# third_party/.  `robust3dgs` is NOT installed there: the runner puts it on
# PYTHONPATH.
#
# IMPORTANT: gsplat compiles its CUDA code on first use.  Each compile job needs
# about 3 GB of RAM; with gsplat's default of 10 parallel jobs a 16 GB WSL machine
# runs out of memory and WSL shuts down.  MAX_JOBS=2 is therefore set in every env.
set -euo pipefail
METHOD=${1:?usage: setup_external.sh splatfacto_w|dn_splatter|bad_gaussians}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
source "$(conda info --base)/etc/profile.d/conda.sh"
mkdir -p "$ROOT/third_party"

case "$METHOD" in
  splatfacto_w)  ENV=r3dgs-sfw; REPO=https://github.com/KevinXu02/splatfacto-w;  DIR=splatfacto-w;  COMMIT=119a3bf ;;
  dn_splatter)   ENV=r3dgs-dn;  REPO=https://github.com/maturk/dn-splatter;      DIR=dn-splatter;   COMMIT=97588b4 ;;
  bad_gaussians) ENV=r3dgs-bad; REPO=https://github.com/WU-CVGL/BAD-Gaussians;   DIR=BAD-Gaussians; COMMIT=bdd8b3e ;;
  *) echo "unknown method $METHOD"; exit 1 ;;
esac

[ -d "$ROOT/third_party/$DIR" ] || git clone "$REPO" "$ROOT/third_party/$DIR"
git -C "$ROOT/third_party/$DIR" checkout -q "$COMMIT" 2>/dev/null || echo "note: using the checked-out revision of $DIR"
conda env list | grep -q "^$ENV " || conda create -y -n "$ENV" --clone r3dgs
P=$(conda info --base)/envs/$ENV
conda env config vars set -n "$ENV" CUDA_HOME="$P" CPATH="$P/targets/x86_64-linux/include" LIBRARY_PATH="$P/lib" \
    TORCH_CUDA_ARCH_LIST=12.0 TORCH_EXTENSIONS_DIR="$P/torch_extensions" MAX_JOBS=2
conda activate "$ENV"
pip uninstall -y robust3dgs || true

case "$METHOD" in
  splatfacto_w)
    # written against gsplat <= 1.4 (one radius per Gaussian); 1.5 breaks its densification
    pip install --no-deps gsplat==1.4.0
    pip install --no-deps -e "$ROOT/third_party/$DIR" ;;
  dn_splatter)
    pip install --no-deps nerfstudio==1.1.3 gsplat==1.0.0 viser==0.1.27 geffnet natsort omnidata_tools
    pip install --no-deps -e "$ROOT/third_party/$DIR" ;;
  bad_gaussians)
    pip install --no-deps nerfstudio==1.0.3 gsplat==0.1.11 pypose
    pip install --no-deps -e "$ROOT/third_party/$DIR" ;;
esac
echo "environment $ENV ready; the first training run compiles gsplat (10 to 20 minutes with MAX_JOBS=2)"
