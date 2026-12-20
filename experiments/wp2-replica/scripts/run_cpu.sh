#!/usr/bin/env bash
# Run one WP2 v2 CPU step on any host (tool: zsh login shell, va: bash) with the GPU hidden, logged with tee.
#   bash scripts/run_cpu.sh <log-tag> <script.py> [args...]
# Log: logs/data/<log-tag>_<YYYYmmdd_HHMMSS>.log (command, host, start/end, exit code, nvidia-smi compute apps before/after:
# all GPUs on a 1-GPU host, physical GPUs 6 and 7 on a multi-GPU host). Exit code = the script's exit code.
# Paths derive from this file's location (same bytes on tool and va, S02-19). stdin is /dev/null.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WS="$(dirname "$HERE")"
cd "$WS" || exit 2
# S05-6 (O10): every CPU job holds the deployment barrier SHARED before python starts (a code copy, s04_78, needs it
# EXCLUSIVELY: a copy never overlaps a job, a job started during a copy waits until the copy is complete)
exec 9>"$WS/.deploy.lock"; flock -s 9 || exit 2
TAG=${1:?log tag}; shift
TS=$(date +%Y%m%d_%H%M%S)
mkdir -p logs/data
LOG="logs/data/${TAG}_${TS}.log"
gpu_apps() {
  if [ "$(nvidia-smi -L 2>/dev/null | wc -l)" -gt 1 ]; then
    nvidia-smi -i 6,7 --query-compute-apps=gpu_bus_id,pid,process_name,used_memory --format=csv,noheader 2>&1
  else
    nvidia-smi --query-compute-apps=gpu_bus_id,pid,process_name,used_memory --format=csv,noheader 2>&1
  fi
}
(
  export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
  source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate nerfstudio_wp2 || exit 2
  export CUDA_VISIBLE_DEVICES=""
  echo "=== $(date '+%Y-%m-%dT%H:%M:%S%z') START host=$(hostname) ws=$WS CUDA_VISIBLE_DEVICES='$CUDA_VISIBLE_DEVICES' python=$(command -v python)"
  echo "=== cmd: python $*"
  echo "=== GPU compute apps before: [$(gpu_apps | tr '\n' ';')]"
  python "$@" </dev/null
  rc=$?
  echo "=== GPU compute apps after: [$(gpu_apps | tr '\n' ';')]"
  echo "=== $(date '+%Y-%m-%dT%H:%M:%S%z') END exit=$rc"
  exit $rc
) 2>&1 | tee "$LOG"
rc=${PIPESTATUS[0]}
echo "log: $WS/$LOG (exit $rc)"
exit "$rc"
