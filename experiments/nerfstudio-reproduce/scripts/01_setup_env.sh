#!/usr/bin/env bash
# Reproducible setup of the nerfstudio v1.1.5 (+ gsplat 1.4.0) env on host `tool`
# (RTX 4060 Ti 16GB sm_89, Ubuntu 22.04, GCC 11.4, no system CUDA SDK).
# Follows the official docs/quickstart/installation.md ("From source", Torch 2.1.2 + CUDA 11.8)
# step by step. Differences from the official route (see docs/environment.md):
#   - repo cloned at tag v1.1.5 (doc clones main); tiny-cuda-nn not installed (splatfacto does not use it);
#   - `-y` on the conda install (unattended); `python -m pip` everywhere (same pip, explicit env).
#
# Usage:  scripts/01_setup_env.sh [ENV_NAME]          (default: nerfstudio)
#         FORCE=1 scripts/01_setup_env.sh [ENV_NAME]  (delete ENV_NAME and rebuild from scratch)
# Re-running without FORCE reuses the env: every install step is re-run (pip/conda no-ops when satisfied),
# then validation (scripts/03_verify_env.sh) and the lock files are refreshed.
# User-level only (inside ~/miniforge3); never touches /usr, drivers, or other envs.
# Optional env vars passed through to the validation: TORCH_EXTENSIONS_DIR (gsplat JIT cache), TORCH_HOME.
set -euo pipefail

ENV_NAME="${1:-nerfstudio}"
WS=/home/ryan/ws/vamr/nerfstudio
REPO="$WS/nerfstudio"
TAG=v1.1.5
TAG_COMMIT=6b60855003011b2ca23c2fe3f8e2ca6314c69924
LOG="$WS/logs/env/setup_${ENV_NAME}_$(date +%Y%m%d_%H%M%S).log"
mkdir -p "$WS/logs/env"
exec > >(tee "$LOG") 2>&1
step() { echo; echo "=== $(date -Is) $*"; }
step "01_setup_env.sh ENV_NAME=$ENV_NAME FORCE=${FORCE:-0} TORCH_EXTENSIONS_DIR=${TORCH_EXTENSIONS_DIR:-<unset>} TORCH_HOME=${TORCH_HOME:-<unset>}"
[[ "$ENV_NAME" == gaussian_splatting ]] && { echo "ERROR: refusing to touch env gaussian_splatting"; exit 1; }
source "$HOME/miniforge3/etc/profile.d/conda.sh"

# 0. Official repo at the pinned tag, unmodified
if [[ ! -d "$REPO/.git" ]]; then
  step "clone $TAG"
  git clone --branch "$TAG" --depth 1 https://github.com/nerfstudio-project/nerfstudio.git "$REPO"
fi
head=$(git -C "$REPO" rev-parse HEAD)
[[ "$head" == "$TAG_COMMIT" ]] || { echo "ERROR: $REPO at $head, expected $TAG $TAG_COMMIT"; exit 1; }
[[ -z "$(git -C "$REPO" status --porcelain)" ]] || { echo "ERROR: $REPO has local changes"; git -C "$REPO" status --short; exit 1; }
echo "repo $REPO @ $TAG ($head), clean"

# 1. Create environment (official: conda create --name nerfstudio -y python=3.8)
if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  if [[ "${FORCE:-0}" == 1 ]]; then
    step "removing existing env $ENV_NAME (FORCE=1)"; conda env remove -n "$ENV_NAME" -y
  else
    echo "env $ENV_NAME exists, reusing it (FORCE=1 rebuilds)"
  fi
fi
if ! conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  step "conda create --name $ENV_NAME -y python=3.8"
  conda create --name "$ENV_NAME" -y python=3.8
fi
conda activate "$ENV_NAME"
[[ "$CONDA_PREFIX" == "$HOME/miniforge3/envs/$ENV_NAME" ]] || { echo "ERROR: activation failed ($CONDA_PREFIX)"; exit 1; }
step "python -m pip install --upgrade pip"
python -m pip install --upgrade pip

# 2. PyTorch 2.1.2 + CUDA 11.8 (official "recommended" tab)
step "pip install torch==2.1.2+cu118 torchvision==0.16.2+cu118"
python -m pip install torch==2.1.2+cu118 torchvision==0.16.2+cu118 --extra-index-url https://download.pytorch.org/whl/cu118
step "conda install -c nvidia/label/cuda-11.8.0 cuda-toolkit"
conda install -y -c "nvidia/label/cuda-11.8.0" cuda-toolkit
echo "nvcc: $(which nvcc)"; nvcc --version | tail -2

# 3. tiny-cuda-nn: intentionally NOT installed (deviation D-1; splatfacto does not import it)

# 4. nerfstudio from source (official: pip install --upgrade pip setuptools; pip install -e .)
cd "$REPO"
step "pip install --upgrade pip setuptools"
python -m pip install --upgrade pip setuptools
step "pip install -e ."
python -m pip install -e .
step "pip check"
python -m pip check
cd "$WS"

# 5. Validation tier 1 (imports, ns-train --help, LPIPS weights) + tier 2 (gsplat kernel witness)
step "validation (scripts/03_verify_env.sh $ENV_NAME)"
bash "$WS/scripts/03_verify_env.sh" "$ENV_NAME"

# 6. Lock files (exact versions of this build)
conda list --explicit > "$WS/logs/env/lock_${ENV_NAME}_conda_explicit.txt"
python -m pip freeze --exclude-editable > "$WS/logs/env/lock_${ENV_NAME}_pip_freeze.txt"
echo "VERSIONS python=$(python -c 'import platform;print(platform.python_version())') torch=$(python -c 'import torch;print(torch.__version__)') torch_cuda=$(python -c 'import torch;print(torch.version.cuda)') nvcc=$(nvcc --version | grep -oP 'release \K[0-9.]+') gcc=$(gcc -dumpfullversion) nerfstudio=$(python -c 'import importlib.metadata as m;print(m.version("nerfstudio"))') gsplat=$(python -c 'import gsplat;print(gsplat.__version__)') driver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader)"
step "DONE env=$ENV_NAME log=$LOG"
