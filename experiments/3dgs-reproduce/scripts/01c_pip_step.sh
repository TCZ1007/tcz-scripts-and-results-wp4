#!/usr/bin/env bash
# Re-run the pip phase exactly as `conda env create` runs it
# (python -m pip install -U -r <pip section of environment.yml> --exists-action=b, cwd = repo).
# Optional env vars passed through (e.g. CUDA_HOME) are printed for the log.
set -uo pipefail
LOG="$(realpath -m "$1")"
REPO=/home/ryan/ws/vamr/3dgs/gaussian-splatting
REQ=/home/ryan/ws/vamr/3dgs/scripts/env/pip_official.txt
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate gaussian_splatting
cd "$REPO"
{
  echo "=== $(date -Is) pip phase; CUDA_HOME=${CUDA_HOME:-<unset>} TORCH_CUDA_ARCH_LIST=${TORCH_CUDA_ARCH_LIST:-<unset>}"
  echo "which nvcc: $(which nvcc 2>&1)"; nvcc --version 2>&1 | tail -2
  python -m pip install -U -r "$REQ" --exists-action=b
  echo "=== $(date -Is) pip exit: $?"
} 2>&1 | tee "$LOG"
