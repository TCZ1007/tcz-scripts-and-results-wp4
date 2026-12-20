#!/usr/bin/env bash
# WP2 v2: train + evaluate one run on one GPU slot (EXPERIMENT_PLAN §3, §5, §6.8, §8; s04, 2026-12-02).
#   bash scripts/s04_10_run.sh <run_id> <slot> <attempt>      slot = tool_gpu0 | va_gpu6 | va_gpu7
# Adapted from the audited pilot wrapper wp2/scripts/20_run_ns.sh (stage table, nvidia-smi sampler, in-process ns-train with
# torch memory stats); changes: slot-based GPU selection (CUDA_VISIBLE_DEVICES set BEFORE conda activate; va GPU 6/7 only),
# per-slot JIT cache (TORCH_EXTENSIONS_DIR set after activate, plan §3.5), sampler on the PHYSICAL GPU index, no ns-eval /
# official metrics.py (plan §3.3, §6.8): our evaluator loads slim.ckpt and writes val + sealed test.
# Stages: pre (CPU checks, run_meta) -> train (ns-train via v2_runpy.py) -> slim -> eval (s04_30_evaluate.py) -> drop-full
#         -> post (checks, status.json). Paths derive from this file's location (same bytes on tool and va).
# Exit 0 iff the run passed every check; the failure category is in <run dir>/status.json.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WS="$(dirname "$HERE")"
RUN="${1:?run id}"; SLOT="${2:?slot}"; ATT="${3:?attempt}"
die() { echo "ERROR: $*" >&2; exit 2; }
[[ $# -eq 3 ]] || die "usage: $0 RUN SLOT ATTEMPT"
[[ "$RUN" =~ ^[A-Za-z0-9_.]+$ ]] || die "bad run id"
[[ "$ATT" =~ ^[1-9][0-9]*$ ]] || die "bad attempt"
case "$SLOT" in
  tool_gpu0) PHYS=0; SLOT_HOST=tool ;;
  va_gpu6) PHYS=6; SLOT_HOST=va ;;
  va_gpu7) PHYS=7; SLOT_HOST=va ;;
  *) die "unknown slot $SLOT" ;;
esac
case "$WS" in                                   # host from the workspace path (v2_runs.HOSTS), checked BEFORE any env/GPU use
  /home/ryan/ws/vamr/wp2v2) HOST=tool ;;
  /mnt/public/users/va/vamr/wp2v2) HOST=va ;;
  *) die "unknown workspace $WS" ;;
esac
[[ "$SLOT_HOST" == "$HOST" ]] || die "slot $SLOT belongs to $SLOT_HOST, this host is $HOST"
cd "$WS" || die "cd $WS"

# GPU selection BEFORE activating the env (va guard keeps 6 / 7; CLAUDE.md)
export CUDA_VISIBLE_DEVICES=$PHYS
source "$HOME/miniforge3/etc/profile.d/conda.sh" || die "conda.sh"
conda activate nerfstudio_wp2 || die "conda activate nerfstudio_wp2"
[[ "${CUDA_VISIBLE_DEVICES:-}" == "$PHYS" ]] || die "CUDA_VISIBLE_DEVICES changed by the env guard: '${CUDA_VISIBLE_DEVICES:-}'"
export TORCH_EXTENSIONS_DIR="$WS/.torch_extensions/$SLOT"          # plan §3.5 per-slot JIT cache (env var of this process only)
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GIT_OPTIONAL_LOCKS=0 COLUMNS=200
# S05-9 (orchestrator O14, environment only — no training setting): CPU thread pools of this run, set by the driver's
# per-slot policy through V2_THREAD_LIMIT (empty = library defaults); recorded in run_meta.json env by the pre stage
if [[ -n "${V2_THREAD_LIMIT:-}" ]]; then
  [[ "$V2_THREAD_LIMIT" =~ ^[1-9][0-9]*$ ]] || die "bad V2_THREAD_LIMIT '$V2_THREAD_LIMIT'"
  export OMP_NUM_THREADS=$V2_THREAD_LIMIT MKL_NUM_THREADS=$V2_THREAD_LIMIT OPENBLAS_NUM_THREADS=$V2_THREAD_LIMIT
else
  unset OMP_NUM_THREADS MKL_NUM_THREADS OPENBLAS_NUM_THREADS
fi
PY=python

# one job per slot (+ on tool: the other sub-experiments' GPU locks, opened read-only, pilot practice)
exec 9>"$WS/.slot_${SLOT}.lock"
flock -n 9 || die "slot $SLOT busy ($WS/.slot_${SLOT}.lock)"
if [[ "$SLOT" == tool_gpu0 ]]; then
  VAMR="$(dirname "$WS")"; fd=20
  for L in wp1/.gpu.lock wp2/.gpu.lock nerfstudio/.gpu.lock 3dgs/.gpu.lock; do
    [[ -f "$VAMR/$L" ]] || die "$VAMR/$L missing"
    eval "exec $fd<\"$VAMR/$L\""; flock -n $fd || die "another sub-experiment holds $VAMR/$L"; fd=$((fd+1))
  done
fi

P=()
mapfile -t P < <($PY scripts/s04_20_collect.py paths --run "$RUN" --attempt "$ATT" </dev/null)
[[ ${#P[@]} -eq 2 && -n "${P[0]}" && -n "${P[1]}" ]] || die "could not resolve run/log dirs for $RUN"
RDIR="${P[0]}"; LOGD="${P[1]}"
[[ ! -e "$RDIR" && ! -e "$LOGD" ]] || die "$RDIR or $LOGD exists; refusing to overwrite (next attempt number?)"
mkdir -p "$RDIR" "$LOGD" || die "mkdir"
exec > >(tee "$LOGD/wrapper.log") 2>&1
echo "=== $(date -Is) run=$RUN slot=$SLOT attempt=$ATT host=$(hostname) ws=$WS CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES TORCH_EXTENSIONS_DIR=$TORCH_EXTENSIONS_DIR"

echo -e "stage\tstart_epoch\tend_epoch\texit_code\ttee_exit" > "$LOGD/stages.tsv"
run_stage() {   # run_stage NAME cmd args...   (stdin always /dev/null)
  local name=$1; shift
  local t0 t1 rc tc ps
  t0=$(date +%s.%N)
  echo "=== $(date -Is) stage $name: $*"
  "$@" </dev/null 2>&1 | tee "$LOGD/$name.log"
  ps=("${PIPESTATUS[@]}"); rc=${ps[0]}; tc=${ps[1]}
  t1=$(date +%s.%N)
  echo -e "$name\t$t0\t$t1\t$rc\t$tc" >> "$LOGD/stages.tsv"
  echo "=== $(date -Is) stage $name exit=$rc tee=$tc"
  [[ $rc -eq 0 && $tc -eq 0 ]] && return 0 || return $(( rc != 0 ? rc : 1 ))
}

overall=0
if ! run_stage pre $PY scripts/s04_20_collect.py pre --run "$RUN" --attempt "$ATT" --slot "$SLOT"; then
  overall=3
else
  TRAIN_CMD=(); SAMPLER=()
  mapfile -d '' TRAIN_CMD < "$LOGD/train_argv.nul"
  mapfile -d '' SAMPLER < <($PY scripts/s04_20_collect.py sampler-argv --slot "$SLOT" </dev/null)
  if [[ ${#TRAIN_CMD[@]} -gt 10 && "${TRAIN_CMD[0]}" == ns-train && ${#SAMPLER[@]} -gt 3 ]]; then

  echo "=== train argv: ${TRAIN_CMD[*]}"
  echo "=== sampler argv: ${SAMPLER[*]}"
  setsid stdbuf -oL "${SAMPLER[@]}" > "$LOGD/vram.csv" 9>&- 20<&- 21<&- 22<&- 23<&- </dev/null &   # no lock fds
  SAMPLER_PID=$!
  stop_sampler() { [[ -n "${SAMPLER_PID:-}" ]] && { kill -TERM -- "-$SAMPLER_PID" 2>/dev/null; wait "$SAMPLER_PID" 2>/dev/null; SAMPLER_PID=""; }; return 0; }
  trap stop_sampler EXIT
  sleep 2
  # S05-9 (O14, paths only): with V2_LOCAL_NS_DIR set, nerfstudio's output tree (TensorBoard events, checkpoints) is
  # written to a node-local directory through a symlink at <run dir>/ns and copied back (verified) right after the train
  # stage, before any later stage reads it (scripts/s04_11_ns_local.sh); recorded paths stay <run dir>/ns
  NSLOCAL=""
  if [[ -n "${V2_LOCAL_NS_DIR:-}" ]]; then
    NSLOCAL="$V2_LOCAL_NS_DIR/$RUN/a$ATT"
    bash scripts/s04_11_ns_local.sh link "$RDIR" "$NSLOCAL" > "$LOGD/ns_local.log" 2>&1 || { echo "ERROR: local ns link"; NSLOCAL=""; }
    [[ -n "$NSLOCAL" ]] || overall=3
  fi
  trc=1
  if [[ $overall -eq 0 ]]; then
    run_stage train $PY scripts/v2_runpy.py --stats "$LOGD/train_torch_mem.json" -- "${TRAIN_CMD[@]}"
    trc=$?
  fi
  if [[ -n "$NSLOCAL" ]]; then                  # restored whatever the train result (own stage row; failure = 'other')
    run_stage ns_restore bash scripts/s04_11_ns_local.sh restore "$RDIR" "$NSLOCAL" "$LOGD/ns_local.log" || trc=7
  fi
  if [[ $trc -eq 0 ]]; then
    if run_stage slim $PY scripts/s04_20_collect.py slim --run "$RUN" --attempt "$ATT"; then
      if run_stage eval $PY scripts/s04_30_evaluate.py --run "$RUN" --attempt "$ATT"; then
        run_stage drop_full $PY scripts/s04_20_collect.py drop-full --run "$RUN" --attempt "$ATT" || overall=6
      else overall=5; fi
    else overall=4; fi
  else [[ $overall -ne 0 ]] || overall=1; fi     # a refused local-ns link keeps its own code (3)
  sleep 2
  stop_sampler
  else
    echo "ERROR: train/sampler argv could not be read"; overall=3
  fi
fi
$PY scripts/s04_20_collect.py post --run "$RUN" --attempt "$ATT" --slot "$SLOT" --pipeline-exit "$overall" </dev/null
crc=$?
echo "=== $(date -Is) DONE run=$RUN attempt=$ATT pipeline_exit=$overall post_exit=$crc"
[[ $overall -eq 0 && $crc -eq 0 ]] && exit 0 || exit 1
