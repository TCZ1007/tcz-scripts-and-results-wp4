#!/bin/bash
# s06t pre-checks on tool (CPU only, before the single test scoring): sanity after the power cut (GPU, driver, /data,
# bundle MANIFESTs), GPU idle / no tmux, no earlier test scoring, read-only marker, hashes of the val decisions
# (candidate, verdict, lambda, e1_checks, k23 inputs) and a sha256 snapshot of every file under outputs/ (files > 64 MB:
# size + mtime only), then the queue's dry-run up to test.  Writes nothing outside logs/env/ and outputs/checks/.
# Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s06t_pre.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
B=wp4v2_bundle_20261214e
LOG=$W/logs/env/s06t_pre.txt
cd "$W/code/$B/formal_v2" || exit 2
source env.sh || exit 2
{
echo "=== $(date '+%F %T %Z') s06t pre-checks on $(hostname), uptime: $(uptime -p)"
echo "--- 1. GPU / driver"; nvidia-smi --query-gpu=index,name,driver_version,memory.used,utilization.gpu --format=csv,noheader
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader; echo "(end compute apps)"; echo "tmux: $(tmux ls 2>&1)"
echo "--- 2. /data"; findmnt -no SOURCE,TARGET,OPTIONS /data; df -h /data | tail -1; readlink -f $W/outputs $W/data
touch "$W/outputs/.s06t_writecheck" && rm "$W/outputs/.s06t_writecheck" && echo "outputs writable"
echo "--- 3. bundles"
for b in wp4v2_bundle_20261214d wp4v2_bundle_20261214e wp4_bundle_r1; do
  (cd $W/code/$b && sha256sum -c --quiet MANIFEST.sha256 && echo "$b MANIFEST OK $(sha256sum MANIFEST.sha256 | cut -c1-64)") || echo "$b MANIFEST FAILED"
done
echo "REPO=$REPO"
echo "--- 4. no earlier test scoring: test rows $(awk -F'\t' '$2=="test"' "$OUT/formal_log.tsv" | wc -l), test dir $([ -e "$OUT/test" ] && echo EXISTS || echo absent), sealed_v2 dirs $(find -H "$OUT" -type d -name sealed_v2 2>/dev/null | wc -l)"
echo "--- 5. decision files"
sha256sum "$OUT/candidate.json" "$OUT/verdict.json" "$OUT/lambda.json" "$OUT/e1_checks.json" "$OUT/checks/k23_inputs.json" "$OUT/plan.tsv"
touch "$W/logs/env/s06t_marker"; echo "marker: $(stat -c '%y' "$W/logs/env/s06t_marker")"
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$REPO CUDA_VISIBLE_DEVICES=""
echo "--- 6. snapshot of outputs/ -> outputs/checks/s06t_pre_snapshot.json"
python "$W/scripts/s06t_snapshot.py" "$OUT" "$OUT/checks/s06t_pre_snapshot.json"
sha256sum "$OUT/checks/s06t_pre_snapshot.json"
echo "--- 7. dry-run up to test"
python wp4v2_queue.py dry-run --until test; echo "dry-run exit $?"
echo "=== $(date '+%F %T %Z') end s06t pre-checks"
} 2>&1 | tee "$LOG"
