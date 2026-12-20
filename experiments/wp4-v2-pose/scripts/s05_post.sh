#!/bin/bash
# s05 post-checks on tool (CPU only, after the s05 queue): per-run record check (35 s05 trainings), reproducibility of
# candidate.json (selection script run again into checks/, sha256 compared) and of e1_checks.json, OOM scan, T002-T005
# K2/K3 input hashes unchanged, read-only dirs untouched, no s06 row / k2 condition folder, GPU idle.
# Usage on tool:  B=wp4v2_bundle_20261214d bash /home/ryan/ws/vamr/wp4v2/scripts/s05_post.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
B=${B:?bundle name}
cd "$W/code/$B/formal_v2" || exit 2
source env.sh || exit 2
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$REPO CUDA_VISIBLE_DEVICES=""
LOG=$W/logs/env/s05_post.txt
{
echo "=== $(date '+%F %T %Z') s05 post-checks (bundle $B, MANIFEST $(sha256sum "$W/code/$B/MANIFEST.sha256" | cut -c1-64))"
tmux has-session -t wp4v2_s05 2>/dev/null && { echo "tmux wp4v2_s05 still running, not checking"; exit 1; }
echo "--- 1. record check (plan §6) -> outputs/checks/s05_records.json"
B=$B python "$W/scripts/s05_records.py" | tail -40
echo "--- 2. formal_log s05: rows, ok, distinct ids, ids with > 1 attempt"
awk -F'\t' '$2=="s05"{n++; if($4=="ok")k++; c[$3]++} END{m=0; for(i in c){d++; if(c[i]>1){m++; print "retry:", i, c[i]}} print "rows", n, "ok", k, "distinct", d, "multi", m}' "$OUT/formal_log.tsv"
echo "--- 3. selection rerun (same script, same inputs) vs candidate.json"
for i in 1 2; do
  python -m robust3dgs.v2.selection --out-root "$OUT" --cache-index "$OUT/match_cache/index.json" --out "$OUT/checks/s05_candidate_rerun$i.json"
done
sha256sum "$OUT/candidate.json" "$OUT/checks/s05_candidate_rerun1.json" "$OUT/checks/s05_candidate_rerun2.json"
cmp "$OUT/candidate.json" "$OUT/checks/s05_candidate_rerun1.json" && echo "RERUN1 IDENTICAL" || echo "RERUN1 DIFFERS"
cmp "$OUT/candidate.json" "$OUT/checks/s05_candidate_rerun2.json" && echo "RERUN2 IDENTICAL" || echo "RERUN2 DIFFERS"
echo "--- 4. E1 checks rerun vs e1_checks.json"
python -m robust3dgs.v2.e1_checks --plan "$OUT/plan.tsv" --out-root "$OUT" --out "$OUT/checks/s05_e1_checks_rerun.json"; echo "exit $?"
cmp "$OUT/e1_checks.json" "$OUT/checks/s05_e1_checks_rerun.json" && echo "E1 RERUN IDENTICAL" || echo "E1 RERUN DIFFERS"
echo "--- 5. OOM text in any train.log / score log of s05"
grep -il 'out of memory' "$OUT"/fr1/runs/*/train.log "$OUT"/logs/*.log 2>/dev/null | head; echo "(end OOM list)"
echo "--- 6. K2/K3 input files (T002-T005) vs checks/k23_inputs.json"
python - "$OUT" <<'PY'
import hashlib, json, os, sys
out = sys.argv[1]; d = json.load(open(os.path.join(out, "checks", "k23_inputs.json")))
bad = [p for p, h in d.items() if hashlib.sha256(open(os.path.join(out, p), "rb").read()).hexdigest() != h]
print("k23 inputs: %d files, %d changed %s" % (len(d), len(bad), bad[:3]))
PY
echo "--- 7. read-only check: files newer than logs/env/s02_marker in round-1/WP2/va/env"
for d in /home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2 /data/vamr-va /home/ryan/miniforge3/envs/nerfstudio_wp2; do
  n=$(find -H "$d" -newer "$W/logs/env/s02_marker" -type f 2>/dev/null | wc -l); echo "$d: $n"
done
echo "--- 8. s06 not started: s06 rows in formal_log, k2 condition folders, verdict.json"
echo "s06 rows: $(awk -F'\t' '$2=="s06"' "$OUT/formal_log.tsv" | wc -l)"
echo "k2 folders: $(find -H "$W/data" "$OUT" -maxdepth 6 -type d -name '*_k2' 2>/dev/null | wc -l)"
echo "verdict.json: $([ -e "$OUT/verdict.json" ] && echo YES || echo no); sealed/test reads by s05: none scheduled (no test row run: $(awk -F'\t' '$2=="test"' "$OUT/formal_log.tsv" | wc -l))"
echo "--- 9. GPU"; nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader; echo "(end compute apps)"
df -h /data | tail -1; du -sh -L "$W/outputs" 2>/dev/null
} 2>&1 | tee -a "$LOG"
