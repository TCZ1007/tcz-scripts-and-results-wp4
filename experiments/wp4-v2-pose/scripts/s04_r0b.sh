#!/bin/bash
# s04 R0b (plan §4.2; report only): v2 H (T019 Rotation L5, T023 Translation L5, fr1 k0) vs round-1 H of the same cell,
# re-scored by the v2 scorer.  Run on tool AFTER the s04 queue has finished (one GPU job at a time; ~10 s per scoring).
# The round-1 re-scores go to outputs/s04_r0b/<run>/eval_v2 (NOT the s05 E1 path e1/..., so no s05 row is touched);
# the same scorer and arguments as the queue's s05 rows T063/T065 (row_cmds 'rescore').  Checks -> outputs/checks/s04_R0b_<T>.json.
# Also: read-only check (no file newer than the s04 marker under wp4/, wp2v2/, va archive, env).
# Usage on tool:  B=wp4v2_bundle_20261214d bash /home/ryan/ws/vamr/wp4v2/scripts/s04_r0b.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
B=${B:?bundle name}
cd "$W/code/$B/formal_v2" || exit 2
source env.sh || exit 2
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || exit 2
export CUDA_VISIBLE_DEVICES=${GPUS%% *} PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=$REPO
export TORCH_EXTENSIONS_DIR="$OUT/.torch_extensions/gpu$CUDA_VISIBLE_DEVICES" OMP_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS
LOG=$W/logs/env/s04_r0b.txt
R1=/home/ryan/ws/vamr/wp4/outputs/fr1/runs
mkdir -p "$OUT/checks" "$OUT/s04_r0b"
{
echo "=== $(date '+%F %T %Z') s04 R0b (bundle $B, MANIFEST $(sha256sum "$W/code/$B/MANIFEST.sha256" | cut -c1-64))"
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader | grep -q . && { echo "GPU busy, not starting"; exit 1; }
tmux has-session -t wp4v2_s04 2>/dev/null && pgrep -f "wp4v2_queue.py run" >/dev/null && { echo "queue still running, not starting"; exit 1; }
rc_all=0
for pair in T019:fr1_pose_rot_7p34deg_k0 T023:fr1_pose_trans_7p46cm_k0; do
  T=${pair%%:*}; C=${pair#*:}
  SRC=$R1/${C}_so3hi_exp_linear
  DST=$OUT/s04_r0b/${C}_so3hi_exp_linear/eval_v2
  echo "--- $T $C: score round-1 H $SRC -> $DST"
  t0=$(date +%s)
  python -m robust3dgs.v2.score --wp2-root "$WS" --run-dir "$SRC" --out-dir "$DST" --ref-metrics "$SRC/eval/val_metrics.json" \
    > "$OUT/s04_r0b/${C}_score.log" 2>&1; rc=$?
  echo "score exit $rc ($(( $(date +%s) - t0 )) s); checks_pass: $(python -c "import json;print(json.load(open('$DST/val_summary.json'))['checks_pass'])" 2>&1)"
  tail -3 "$OUT/s04_r0b/${C}_score.log"
  python -m robust3dgs.v2.checks r0 --new "$OUT/fr1/runs/${C}_H/eval_v2" --ref "$DST" --json "$OUT/checks/s04_R0b_$T.json" | tail -1
done
echo "--- per-run record check (plan §6) -> outputs/checks/s04_records.json"
B=$B python "$W/scripts/s04_records.py"
echo "--- read-only check: files newer than logs/env/s02_marker (start of GPU work) in round-1/WP2/va/env"
for d in /home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2 /data/vamr-va /home/ryan/miniforge3/envs/nerfstudio_wp2; do
  n=$(find -H "$d" -newer "$W/logs/env/s02_marker" -type f 2>/dev/null | wc -l); echo "$d: $n"
done
echo "--- formal_log s04 rows"; awk -F'\t' '$2=="s04"' "$OUT/formal_log.tsv"
echo "--- gate_s04_approved.json present: $([ -e "$OUT/gate_s04_approved.json" ] && echo YES || echo no)"
echo "--- s05 rows in formal_log: $(awk -F'\t' '$2=="s05"' "$OUT/formal_log.tsv" | wc -l)"
} 2>&1 | tee -a "$LOG"
