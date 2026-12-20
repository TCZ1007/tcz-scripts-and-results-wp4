#!/usr/bin/env bash
# Attempt 03: single fix for "libtorch_cpu.so: undefined symbol: iJIT_NotifyEvent"
# Change: pin mkl to 2024.0 (mkl>=2024.1 dropped iJIT_* symbols used by pytorch<=2.2 conda builds).
set -uo pipefail
LOG="$(realpath -m "$1")"
source "$HOME/miniforge3/etc/profile.d/conda.sh"
{
  echo "=== $(date -Is) conda install -n gaussian_splatting mkl=2024.0 -y"
  conda install -n gaussian_splatting -y "mkl=2024.0"
  echo "=== $(date -Is) install exit: $?"
  conda list -n gaussian_splatting | grep -E "^(mkl|pytorch|numpy|python) "
  conda run -n gaussian_splatting python -c "import torch; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'avail', torch.cuda.is_available(), torch.cuda.get_arch_list())"
  echo "=== $(date -Is) import exit: $?"
} 2>&1 | tee "$LOG"
