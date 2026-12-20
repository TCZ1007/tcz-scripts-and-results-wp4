#!/bin/bash
# s06t post-checks on tool (CPU only, after the test queue ended): model list / four cells / formal_log rows / snapshot diff
# / K2-K3 inputs (s06t_post_check.py), read-only dirs untouched since logs/env/s06t_marker, GPU idle, tmux gone.
# Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s06t_post.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
B=wp4v2_bundle_20261214e
cd "$W/code/$B/formal_v2" || exit 2
source env.sh || exit 2
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$REPO CUDA_VISIBLE_DEVICES=""
LOG=$W/logs/env/s06t_post.txt
{
echo "=== $(date '+%F %T %Z') s06t post-checks"
tmux has-session -t wp4v2_s06t 2>/dev/null && { echo "tmux wp4v2_s06t still running, not checking"; exit 1; }
echo "--- 0. queue log tail"; tail -4 "$(ls -t $W/logs/train/s06t_start_*.log | head -1)"
echo "--- 1-4. s06t_post_check.py -> outputs/checks/s06t_post.json"
python "$W/scripts/s06t_post_check.py"
echo "--- 5. decision files now"
sha256sum "$OUT/candidate.json" "$OUT/verdict.json" "$OUT/lambda.json" "$OUT/e1_checks.json" "$OUT/test/pre_test_hashes.json" "$OUT/test/pre_test_extra_hashes.json"
echo "--- 6. read-only check: files newer than logs/env/s06t_marker in round-1/WP2/va/env"
for d in /home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2 /data/vamr-va /home/ryan/miniforge3/envs/nerfstudio_wp2; do
  n=$(find -H "$d" -newer "$W/logs/env/s06t_marker" -type f 2>/dev/null | wc -l); echo "$d: $n"
done
echo "--- 7. bundles"
for b in wp4v2_bundle_20261214d wp4v2_bundle_20261214e wp4_bundle_r1; do
  (cd $W/code/$b && sha256sum -c --quiet MANIFEST.sha256 && echo "$b MANIFEST OK") || echo "$b MANIFEST FAILED"
done
echo "--- 8. OOM / Traceback in test logs: $(grep -il 'out of memory\|Traceback' $OUT/logs/test_*.log 2>/dev/null | wc -l)"
echo "--- 9. GPU"; nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader; echo "(end compute apps)"; echo "tmux: $(tmux ls 2>&1)"
df -h /data | tail -1; du -sh -L "$W/outputs" 2>/dev/null
echo "=== $(date '+%F %T %Z') end"
} 2>&1 | tee "$LOG"
