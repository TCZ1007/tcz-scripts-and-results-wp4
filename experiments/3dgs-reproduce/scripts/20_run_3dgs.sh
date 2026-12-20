#!/usr/bin/env bash
# Run one official-3DGS experiment end to end: train.py -> render.py -> metrics.py, unchanged,
# with outer instrumentation only (nvidia-smi sampling, torch peak memory via gs_runpy.py,
# stage timing, run metadata, post-run collection/validation by collect_run.py).
#
# Usage:  scripts/20_run_3dgs.sh RUN_NAME [extra train.py args...]
#   e.g.  scripts/20_run_3dgs.sh M0_smoke --iterations 1000
#         scripts/20_run_3dgs.sh E0_truck_default
# Always passes: -s <truck> -m outputs/RUN_NAME --eval. Extra args go to train.py only and may not
# override -s/-m/--eval. Launch long runs in tmux:
#   tmux new-session -d -s e0 "scripts/20_run_3dgs.sh E0_truck_default"
set -uo pipefail

RUN="${1:?usage: $0 RUN_NAME [extra train.py args...]}"; shift
EXTRA=("$@")
WS=/home/ryan/ws/vamr/3dgs
REPO="$WS/gaussian-splatting"
DATA="$WS/data/tandt_db/tandt/truck"
MANIFEST="$WS/data/tandt_db/DATA_MANIFEST.json"
SPLIT_REF="$WS/outputs/SPLIT_truck_llffhold8.txt"
OUT="$WS/outputs/$RUN"
LOGD="$WS/logs/train/$RUN"
W="$OUT/_wrap"                       # wrapper-owned files inside the model dir
SAMPLE_MS=500
PY="python"

die() { echo "ERROR: $*" >&2; exit 2; }
[[ "$RUN" =~ ^[A-Za-z0-9_.-]+$ ]] || die "bad run name"
# extra train.py args are whitelisted + parsed by `collect_run.py pre` (see ALLOWED_EXTRA there)

# one GPU job at a time on this host
exec 9>"$WS/.gpu.lock"
flock -n 9 || die "another run holds $WS/.gpu.lock"
mkdir "$OUT" || die "$OUT already exists; refusing to overwrite"
mkdir "$LOGD" || die "$LOGD already exists; refusing to overwrite"
mkdir "$W"
exec > >(tee "$LOGD/wrapper.log") 2>&1
echo "=== $(date -Is) run=$RUN extra=[${EXTRA[*]:-}]"

source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate gaussian_splatting || die "conda activate failed"

apps=$(nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader)
[[ -z "$apps" ]] || die "GPU busy: $apps"

# ---- preflight + metadata (git/env/data identity, JSON-safe) ---------------------------------
$PY "$WS/scripts/collect_run.py" pre --run "$RUN" --out "$OUT" --logdir "$LOGD" --data "$DATA" \
  --manifest "$MANIFEST" --sample-ms "$SAMPLE_MS" \
  --extra-json "$($PY -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "${EXTRA[@]}")" || die "preflight failed (see above)"

# ---- nvidia-smi sampler (whole-device used memory). Timestamps come from nvidia-smi's own `timestamp`
# field (taken at sample time, local time); stdbuf -oL because nvidia-smi block-buffers into files/pipes
# (M0_smoke attempt 1: all samples were flushed at the end and an awk-added clock was useless).
echo "timestamp,memory_used_MiB,util_gpu_pct" > "$LOGD/vram.csv"
setsid stdbuf -oL nvidia-smi -i 0 --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader,nounits \
  -lms "$SAMPLE_MS" >> "$LOGD/vram.csv" &
SAMPLER_PGID=$!
stop_sampler() {
  [[ -n "${SAMPLER_PGID:-}" ]] || return 0
  kill -TERM -- "-$SAMPLER_PGID" 2>/dev/null; wait "$SAMPLER_PGID" 2>/dev/null
  SAMPLER_PGID=""
}
trap stop_sampler EXIT

echo -e "stage\tstart_epoch\tend_epoch\texit_code\ttee_exit" > "$LOGD/stages.tsv"
run_stage() {   # run_stage NAME script.py args...
  local name=$1; shift
  local t0 t1 rc tc ps
  t0=$(date +%s.%N)
  echo "=== $(date -Is) stage $name: python $*"
  $PY "$WS/scripts/gs_runpy.py" --stats "$W/${name}_torch_mem.json" -- "$@" 2>&1 | tee "$LOGD/$name.log"
  ps=("${PIPESTATUS[@]}"); rc=${ps[0]}; tc=${ps[1]}
  t1=$(date +%s.%N)
  echo -e "$name\t$t0\t$t1\t$rc\t$tc" >> "$LOGD/stages.tsv"
  echo "=== $(date -Is) stage $name exit=$rc tee=$tc wall=$($PY -c "print(round($t1-$t0,1))")s"
  [[ $rc -eq 0 && $tc -eq 0 ]] && return 0 || return $(( rc != 0 ? rc : 1 ))
}

sleep 3   # idle samples before training
overall=0
if run_stage train train.py -s "$DATA" -m "$OUT" --eval "${EXTRA[@]}"; then
  if run_stage render render.py -m "$OUT"; then
    run_stage metrics metrics.py -m "$OUT" || overall=$?
  else overall=$?; fi
else
  overall=$?
  echo "train failed (exit $overall); skipping render/metrics (collector still records the failure)"
fi
sleep 3
stop_sampler

# ---- collect + validate (exit 0 only if every required field is present and valid) ----------
$PY "$WS/scripts/collect_run.py" post --run "$RUN" --out "$OUT" --logdir "$LOGD" --data "$DATA" \
  --manifest "$MANIFEST" --split-ref "$SPLIT_REF" --pipeline-exit "$overall"
crc=$?
echo "=== $(date -Is) DONE run=$RUN pipeline_exit=$overall collect_exit=$crc"
[[ $overall -eq 0 && $crc -eq 0 ]] && exit 0 || exit 1
