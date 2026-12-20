#!/usr/bin/env bash
# Attempt 02: run the official install command verbatim (README "Local Setup").
# Usage: scripts/01a_official_attempt.sh <log_file>
set -uo pipefail
LOG="$(realpath -m "$1")"
REPO=/home/ryan/ws/vamr/3dgs/gaussian-splatting
source "$HOME/miniforge3/etc/profile.d/conda.sh"
cd "$REPO"
{
  echo "=== $(date -Is) official: conda env create --file environment.yml (cwd=$REPO, commit $(git rev-parse --short HEAD))"
  conda env create --file environment.yml
  rc=$?
  echo "=== $(date -Is) exit code: $rc"
} 2>&1 | tee "$LOG"
