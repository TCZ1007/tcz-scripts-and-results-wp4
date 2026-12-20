#!/usr/bin/env bash
# Attempt 1: follow nerfstudio v1.1.5 docs/quickstart/installation.md ("From source", Linux,
# "Torch 2.1.2 with CUDA 11.8 (recommended)") VERBATIM, no preventive changes.
# Planned deviations only: (a) tiny-cuda-nn skipped (splatfacto does not need it; REQUIREMENTS §3);
# (b) repo already cloned at tag v1.1.5 instead of `git clone` of main; (c) `-y` added to the
# interactive `conda install` so it can run unattended in tmux.
# Usage: bash scripts/01a_official_attempt.sh [ENV_NAME]   (stops at the first failing step)
set -euo pipefail
ENV_NAME="${1:-nerfstudio}"
WS=/home/ryan/ws/vamr/nerfstudio
LOG="$WS/logs/env/01a_official_attempt_${ENV_NAME}_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee "$LOG") 2>&1
step() { echo; echo "=== $(date -Is) STEP $*"; }
source "$HOME/miniforge3/etc/profile.d/conda.sh"
if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then echo "ERROR: env $ENV_NAME exists"; exit 1; fi

step "1 conda create --name $ENV_NAME -y python=3.8"
conda create --name "$ENV_NAME" -y python=3.8
conda activate "$ENV_NAME"
step "2 python -m pip install --upgrade pip"
python -m pip install --upgrade pip
step "3 pip install torch==2.1.2+cu118 torchvision==0.16.2+cu118 --extra-index-url https://download.pytorch.org/whl/cu118"
pip install torch==2.1.2+cu118 torchvision==0.16.2+cu118 --extra-index-url https://download.pytorch.org/whl/cu118
step "4 conda install -c nvidia/label/cuda-11.8.0 cuda-toolkit (-y)"
conda install -y -c "nvidia/label/cuda-11.8.0" cuda-toolkit
step "5 tiny-cuda-nn: SKIPPED (planned deviation)"
step "6 cd nerfstudio (tag v1.1.5); pip install --upgrade pip setuptools"
cd "$WS/nerfstudio"
git describe --tags
pip install --upgrade pip setuptools
step "7 pip install -e ."
pip install -e .
step "DONE install steps; quick facts"
python -c "import torch;print('torch',torch.__version__,'cuda',torch.version.cuda,'avail',torch.cuda.is_available())"
which nvcc && nvcc --version | tail -2
pip show gsplat nerfstudio 2>/dev/null | grep -E '^(Name|Version|Location)'
git status --porcelain | head
echo "=== $(date -Is) END log=$LOG"
