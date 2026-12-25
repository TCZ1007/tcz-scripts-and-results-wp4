#!/bin/bash
# Where the training queue stands (read only), inside WSL:  bash queue_state.sh
#   the last lines of the orchestrator and of the newest queue log, failed trainings, the GPU, free disk space, and for every stage the
#   rows by state: done, reuse (another run counts), ready (still to train), wait (input not checked yet, or held back in cellcheck_held/)
F=~/wp4v4p/outputs/final_v23; HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; cd "$F" || exit 1
date; tail -3 orchestrator.log; ls PAUSE* 2>/dev/null
Q=$(ls -t queue_*.log | head -1); echo "== $Q: $(grep -c ' exit 0 ' "$Q") ok, $(grep -c -E ' exit [1-9]' "$Q") failed"; tail -3 "$Q" | cut -c1-160
pgrep -f run_final_orchestrator > /dev/null && echo "orchestrator is running" || echo "NO ORCHESTRATOR (see resume_after_crash.sh)"
nvidia-smi --query-gpu=utilization.gpu,memory.used,temperature.gpu --format=csv,noheader; df -h /mnt/f | tail -1
B=$(ls -td ~/wp4v4p/code/wp4v4p_bundle_* | head -1); source ~/miniforge3/etc/profile.d/conda.sh; conda activate r3dgs-sfw; source "$B/formal_v4p/env.sh"
"${PY:-python}" "$HERE/queue_state.py" "$F/driver/$(ls -t driver | head -1)"
