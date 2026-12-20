#!/usr/bin/env bash
# Reproducible environment setup for official 3DGS (graphdeco-inria @ 54c035f) on host `tool`
# (RTX 4060 Ti 16GB, sm_89, Ubuntu 22.04, GCC 11.4, no system CUDA SDK).
#
# Usage:  scripts/01_setup_env.sh [ENV_NAME]        (default: gaussian_splatting)
#         FORCE=1 scripts/01_setup_env.sh [ENV_NAME] (delete and rebuild ENV_NAME)
# Re-running is safe: an existing env is reused (conda step skipped), the pip phase and the
# validation are re-run. Everything is user-level (inside ~/miniforge3); nothing touches /usr.
set -euo pipefail

ENV_NAME="${1:-gaussian_splatting}"
WS=/home/ryan/ws/vamr/3dgs
REPO="$WS/gaussian-splatting"
ENV_YML="$WS/scripts/env/environment.tool.yml"
PIP_REQ="$WS/scripts/env/pip_official.txt"          # = `pip:` section of official environment.yml
PIP_EXTRA="$WS/scripts/env/pip_extra_d1.txt"        # D1(b): tensorboard so official train.py logs loss curves
EXPECTED_COMMIT=54c035f
LOG="$WS/logs/env/setup_${ENV_NAME}_$(date +%Y%m%d_%H%M%S).log"
mkdir -p "$WS/logs/env"
exec > >(tee "$LOG") 2>&1

echo "=== $(date -Is) 01_setup_env.sh ENV_NAME=$ENV_NAME FORCE=${FORCE:-0}"
source "$HOME/miniforge3/etc/profile.d/conda.sh"

# 0. Sanity: official repo at the expected commit, submodules present
commit=$(git -C "$REPO" rev-parse --short HEAD)
[[ "$commit" == "$EXPECTED_COMMIT" ]] || { echo "ERROR: repo at $commit, expected $EXPECTED_COMMIT"; exit 1; }
for s in diff-gaussian-rasterization simple-knn fused-ssim; do
  [[ -f "$REPO/submodules/$s/setup.py" ]] || { echo "ERROR: submodule $s missing (git submodule update --init --recursive)"; exit 1; }
done
git -C "$REPO" status --porcelain --untracked-files=no | grep . && { echo "ERROR: official repo has local modifications"; exit 1; } || true
echo "repo $REPO @ $commit, clean"

# 1. Conda phase (official conda deps + FIX-1 mkl pin + FIX-2 user-level nvcc 11.6)
if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  if [[ "${FORCE:-0}" == 1 ]]; then
    echo "=== removing existing env $ENV_NAME (FORCE=1)"; conda env remove -n "$ENV_NAME" -y
  else
    echo "=== env $ENV_NAME exists, skipping conda create (use FORCE=1 to rebuild)"
  fi
fi
if ! conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  echo "=== $(date -Is) conda env create -n $ENV_NAME -f $ENV_YML"
  conda env create -n "$ENV_NAME" -f "$ENV_YML"
fi
conda activate "$ENV_NAME"
echo "python: $(python --version 2>&1) @ $(which python)"
echo "nvcc:   $(which nvcc)"; nvcc --version | tail -1
python -c "import torch; assert torch.cuda.is_available(); print('torch', torch.__version__, 'cuda', torch.version.cuda)"

# 2. Pip phase: identical to what `conda env create` runs for the official `pip:` section
#    (cwd = repo root so the relative submodule paths resolve; same flags as conda).
echo "=== $(date -Is) pip phase (builds diff-gaussian-rasterization, simple-knn, fused-ssim)"
cd "$REPO"
# setuptools builds in-tree and silently reuses objects in submodules/*/build from earlier builds
# (observed: a "fresh" env compiled in 7 s instead of ~3 min). Remove these generated artifacts
# (not official code; untracked/ignored by git) so every run really compiles from source.
for s in diff-gaussian-rasterization simple-knn fused-ssim; do
  rm -rf "submodules/$s/build" "submodules/$s/"*.egg-info
done
python -m pip install -U -r "$PIP_REQ" --exists-action=b
# Phase 2 (D1=b, 2026-11-15): tensorboard 2.11.2 (last for py3.7) + six (torch 1.12 SummaryWriter needs it;
# without six, train.py silently sets TENSORBOARD_FOUND=False).
python -m pip install -r "$PIP_EXTRA"
cd "$WS"

# 3. Validation tier 1 (imports) + tier 2 (kernel witness)
echo "=== $(date -Is) tier 1: imports"
python - <<'PY'
import torch, torchvision, torchaudio, numpy, cv2, plyfile, tqdm, joblib
import diff_gaussian_rasterization, simple_knn._C, fused_ssim
from torch.utils.tensorboard import SummaryWriter
import tensorboard
print("IMPORT OK torch", torch.__version__, "tv", torchvision.__version__,
      "numpy", numpy.__version__, "cv2", cv2.__version__)
PY
echo "=== $(date -Is) tier 2: kernel witness"
python "$WS/scripts/02_kernel_witness.py" | tee /dev/stderr | grep -q "^WITNESS ALL OK$"
(cd "$REPO" && python train.py --help >/dev/null && python render.py --help >/dev/null && python metrics.py --help >/dev/null)
echo "official entrypoints: train.py / render.py / metrics.py --help OK"

# 4. Record exact versions (lock files)
conda list --explicit > "$WS/logs/env/lock_${ENV_NAME}_conda_explicit.txt"
python -m pip freeze  > "$WS/logs/env/lock_${ENV_NAME}_pip_freeze.txt"
echo "VERSIONS python=$(python -c 'import platform;print(platform.python_version())') torch=$(python -c 'import torch;print(torch.__version__)') torch_cuda=$(python -c 'import torch;print(torch.version.cuda)') nvcc=$(nvcc --version | grep -oP 'release \K[0-9.]+') gcc=$(gcc -dumpfullversion) driver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader)"
echo "=== $(date -Is) DONE env=$ENV_NAME log=$LOG"
