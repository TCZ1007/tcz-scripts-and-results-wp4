#!/bin/bash
# WP4 v2 on tool (one GPU), one command per orchestration step.  Run it inside tmux:
#     UNTIL=s03 bash start.sh    checks -> plan -> workspace -> s03 pre-runs (cache, 14 smokes + K1/K2/K3, lambda run +
#                                calibration, RS re-score, R0) -> stop.  Then: freeze lambda (calib_lambda freeze), record it
#                                in DECISIONS.md, inspect the 20 match images.
#     UNTIL=s04 bash start.sh    ... minimal 8 -> stop (user gate)
#     UNTIL=s05 bash start.sh    (needs $OUT/gate_s04_approved.json, written after the user gate) ... rest of screening
#                                + E1 re-scores -> e1_checks.json, R0b, candidate.json -> stop
#     UNTIL=s06 bash start.sh    ... confirmation (only with a candidate) -> verdict.json -> stop
#     UNTIL=test bash start.sh   ... final test scoring of every model, once
# Interrupted?  The same command again skips finished rows.  Everything printed is also in $OUT/start.log.
# Last line: "=== <time> DONE: ..." (exit 0) or "=== <time> STOPPED: FAIL: ..." (exit != 0).  DRY=1 prints the counts only.
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE" || { echo "FAIL: cd $HERE"; exit 2; }
source env.sh || { echo "FAIL: env.sh"; exit 2; }
mkdir -p "$OUT" && touch "$OUT/start.log" || { echo "FAIL: cannot write $OUT/start.log"; exit 2; }
if [ "$WP4V2_START_LOGGED" != "$PPID" ]; then
  WP4V2_START_LOGGED=$$ bash "$0" "$@" 2>&1 | tee -a "$OUT/start.log"
  rc=("${PIPESTATUS[@]}")
  if (( rc[1] != 0 )); then
    echo "=== $(date '+%m-%d %H:%M') STOPPED: FAIL: writing $OUT/start.log failed (tee exit ${rc[1]}, start.sh exit ${rc[0]})"
    (( rc[0] != 0 )) && exit "${rc[0]}"; exit 1
  fi
  exit "${rc[0]}"
fi
say()  { echo; echo "=== $(date '+%m-%d %H:%M') $*"; }
stop() { say "STOPPED: FAIL: $1"; exit "${2:-1}"; }
[[ "${UNTIL:-}" =~ ^(s03|s04|s05|s06|test)$ ]] || stop "UNTIL must be one of s03 s04 s05 s06 test, not: '${UNTIL:-}'" 2
[ $# -eq 0 ] || stop "start.sh takes no arguments" 2
GPU=${GPUS%% *}
export CUDA_VISIBLE_DEVICES=$GPU
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || stop "conda environment $CONDA_ENV"
[ "$CUDA_VISIBLE_DEVICES" = "$GPU" ] || stop "the env changed CUDA_VISIBLE_DEVICES"
export TORCH_EXTENSIONS_DIR="$OUT/.torch_extensions/gpu$GPU" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS OPENBLAS_NUM_THREADS=$THREADS
say "start.sh UNTIL=$UNTIL OUT=$OUT"
if [ -n "$DRY" ]; then python wp4v2_queue.py dry-run --until "$UNTIL" || stop "dry-run counts differ from the tracker" 3; say "DONE: dry run"; exit 0; fi
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv
nvidia-smi --query-compute-apps=pid,used_memory --format=csv
say "1. checks"
python wp4v2_queue.py preflight --gpu "$GPU" || stop "preflight failed, see the FAIL lines above"
python wp4v2_queue.py plan || stop "the plan could not be written"
python wp4v2_queue.py prepare || stop "conditions could not be prepared"
say "2. queue up to $UNTIL (the first GPU run compiles gsplat: about 10 minutes without output)"
python wp4v2_queue.py run --until "$UNTIL" --gpu "$GPU"; rc=$?
python wp4v2_queue.py status
(( rc == 0 )) || stop "queue stopped (exit $rc), see the FAIL line above and $OUT/formal_log.tsv" "$rc"
say "DONE: $UNTIL (UNTIL=$UNTIL)"
