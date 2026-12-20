#!/usr/bin/env bash
# Install a user-level CUDA SDK (compiler + headers) INTO the conda env.
# Usage: scripts/01d_install_nvcc.sh <log> <nvidia_label> <pkg...>
set -uo pipefail
LOG="$(realpath -m "$1")"; LABEL="$2"; shift 2
source "$HOME/miniforge3/etc/profile.d/conda.sh"
{
  echo "=== $(date -Is) conda install -n gaussian_splatting -c $LABEL $* -y"
  conda install -n gaussian_splatting -y -c "$LABEL" "$@"
  echo "=== $(date -Is) install exit: $?"
  conda activate gaussian_splatting
  echo "which nvcc: $(which nvcc)"; nvcc --version | tail -2
  ls "$CONDA_PREFIX/include" | grep -E "^(cub|thrust|cuda_runtime.h|cooperative_groups)$" 
  conda list | grep -E "^(cuda-|cudatoolkit|mkl |pytorch )"
  python -c "import torch; print('torch import ok', torch.__version__, torch.cuda.is_available())"
} 2>&1 | tee "$LOG"
