#!/usr/bin/env bash
# Run one nerfstudio experiment end to end with outer instrumentation only (EXPERIMENT_PLAN §4, §5, §11):
#   ns-train -> ns-eval -> 30_render_test_png.py -> official 3DGS metrics.py (x2) -> collect_run.py post
#   metrics:          outputs/RUN/unified          GT = copy of E0's GT PNGs (main table, plan R1)
#   metrics_gt_turbo: outputs/RUN/unified_gt_turbo GT = libjpeg-turbo decode = nerfstudio's input (sensitivity)
# Adapted (copied, then changed) from /home/ryan/ws/vamr/3dgs/scripts/20_run_3dgs.sh; that file is not touched.
#
# Usage:  scripts/20_run_ns.sh RUN METHOD [whitelisted ns-train args...]
#   METHOD: splatfacto | splatfacto-big
#   args:   --max-num-iterations N                 (M0 only)
#           --pipeline.model.camera-optimizer.mode off|SO3xR3   (N2)
#   e.g.    scripts/20_run_ns.sh M0_smoke splatfacto --max-num-iterations 1000
#           tmux new-session -d -s n0 "scripts/20_run_ns.sh N0_truck_default splatfacto"
# Always passes --vis tensorboard --output-dir outputs --experiment-name RUN --timestamp run and the D2-A
# dataparser args; everything else stays at nerfstudio's defaults. Every nerfstudio command runs from the
# workspace root (config.yml stores relative paths) with stdin </dev/null (images_2 -> original images:
# a downscale prompt must never be answerable).
set -uo pipefail

RUN="${1:?usage: $0 RUN METHOD [extra ns-train args...]}"; shift
METHOD="${1:?usage: $0 RUN METHOD [extra ns-train args...]}"; shift
EXTRA=("$@")
WS=/home/ryan/ws/vamr/nerfstudio
GS_WS=/home/ryan/ws/vamr/3dgs
GS_REPO="$GS_WS/gaussian-splatting"
OUT="outputs/$RUN"                    # relative to $WS (we cd there)
LOGD="logs/train/$RUN"
W="$OUT/_wrap"
SAMPLE_MS=500
DP_ARGS=(colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil)

die() { echo "ERROR: $*" >&2; exit 2; }
[[ "$RUN" =~ ^[A-Za-z0-9_.-]+$ ]] || die "bad run name"
[[ "$METHOD" == splatfacto || "$METHOD" == splatfacto-big ]] || die "METHOD must be splatfacto|splatfacto-big"
cd "$WS" || die "cd $WS"

# one GPU job at a time on this host: our lock + the 3dgs workspace lock. The 3dgs lock file must already
# exist (it does since E0); it is opened read-only so nothing under /home/ryan/ws/vamr/3dgs is written.
exec 9>"$WS/.gpu.lock"
flock -n 9 || die "another run holds $WS/.gpu.lock"
[[ -f "$GS_WS/.gpu.lock" ]] || die "$GS_WS/.gpu.lock missing; refusing to run without the shared GPU lock"
exec 8<"$GS_WS/.gpu.lock"
flock -n 8 || die "a 3dgs run holds $GS_WS/.gpu.lock"
mkdir "$OUT" || die "$OUT already exists; refusing to overwrite"
mkdir "$LOGD" || die "$LOGD already exists; refusing to overwrite"
mkdir "$W"
exec > >(tee "$LOGD/wrapper.log") 2>&1
echo "=== $(date -Is) run=$RUN method=$METHOD extra=[${EXTRA[*]:-}] cwd=$(pwd)"

source "$HOME/miniforge3/etc/profile.d/conda.sh"
# never write into the 3dgs workspace: no bytecode caches, no optional git index refresh
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0
conda activate nerfstudio || die "conda activate nerfstudio failed"
export PYTHONUNBUFFERED=1 COLUMNS=200     # timely tee output; wide rich console so log lines are not wrapped
PY=python

# ---- preflight + metadata (git/env/GPU/data identity, whitelist) ----------------------------
$PY scripts/collect_run.py pre --run "$RUN" --method "$METHOD" --out "$OUT" --logdir "$LOGD" --sample-ms "$SAMPLE_MS" \
  --extra-json "$($PY -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "${EXTRA[@]}")" </dev/null \
  || die "preflight failed (see above)"

# ---- nvidia-smi sampler (whole-device used memory). Timestamps from nvidia-smi's own `timestamp` field;
# stdbuf -oL because nvidia-smi block-buffers into files/pipes (3dgs M0_smoke gotcha).
echo "timestamp,memory_used_MiB,util_gpu_pct" > "$LOGD/vram.csv"
setsid stdbuf -oL nvidia-smi -i 0 --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader,nounits \
  -lms "$SAMPLE_MS" >> "$LOGD/vram.csv" 8<&- 9>&- </dev/null &   # sampler must not inherit the lock fds
SAMPLER_PGID=$!
stop_sampler() {
  [[ -n "${SAMPLER_PGID:-}" ]] || return 0
  kill -TERM -- "-$SAMPLER_PGID" 2>/dev/null; wait "$SAMPLER_PGID" 2>/dev/null
  SAMPLER_PGID=""
}
trap stop_sampler EXIT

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
  echo "=== $(date -Is) stage $name exit=$rc tee=$tc wall=$($PY -c "print(round($t1-$t0,1))")s"
  [[ $rc -eq 0 && $tc -eq 0 ]] && return 0 || return $(( rc != 0 ? rc : 1 ))
}
run_metrics() {   # run_metrics DIR — official 3DGS metrics.py, unchanged, in its own env; called only, never edited
  ( conda activate gaussian_splatting && cd "$GS_REPO" && python -B metrics.py -m "$WS/$1" )
}

TRAIN_CMD=(ns-train "$METHOD" --vis tensorboard --output-dir outputs --experiment-name "$RUN" --timestamp run
           "${EXTRA[@]}" "${DP_ARGS[@]}")
CFG="$OUT/splatfacto/run/config.yml"      # method_name is "splatfacto" for both presets (collect_run checks)

sleep 3   # idle samples before training
overall=0
if run_stage train $PY scripts/ns_runpy.py --stats "$W/train_torch_mem.json" -- "${TRAIN_CMD[@]}"; then
  if [[ ! -f "$CFG" ]]; then
    echo "config.yml not found at $CFG"; overall=3
  elif run_stage ns_eval $PY scripts/ns_runpy.py --stats "$W/ns_eval_torch_mem.json" -- \
         ns-eval --load-config "$CFG" --output-path "$LOGD/ns_eval.json"; then
    if run_stage render $PY scripts/30_render_test_png.py --config "$CFG" --out "$OUT/unified" --out-turbo "$OUT/unified_gt_turbo" \
         --report "$LOGD/render_export.json" --names-out "$LOGD/names.txt"; then
      run_stage metrics run_metrics "$OUT/unified" || overall=$?
      run_stage metrics_gt_turbo run_metrics "$OUT/unified_gt_turbo" || { rc=$?; [[ $overall -ne 0 ]] || overall=$rc; }
    else overall=$?; echo "render export failed or an assertion failed: metrics.py NOT run (plan §5.2)"; fi
  else overall=$?; fi
else
  overall=$?
  echo "train failed (exit $overall); skipping eval/render/metrics (collector still records the failure)"
fi
sleep 3
stop_sampler

# ---- collect + validate (exit 0 only if every check passes) ---------------------------------
$PY scripts/collect_run.py post --run "$RUN" --method "$METHOD" --out "$OUT" --logdir "$LOGD" --pipeline-exit "$overall" </dev/null
crc=$?
echo "=== $(date -Is) DONE run=$RUN pipeline_exit=$overall collect_exit=$crc"
[[ $overall -eq 0 && $crc -eq 0 ]] && exit 0 || exit 1
