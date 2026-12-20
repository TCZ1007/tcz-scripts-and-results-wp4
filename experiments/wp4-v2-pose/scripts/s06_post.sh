#!/bin/bash
# s06 post-checks on tool (CPU only, after the s06 queue): record check of the 72 confirmation trainings, formal_log counts,
# reproducibility of verdict.json (confirm script run again into checks/, cmp), candidate.json / e1_checks.json unchanged,
# OOM scan, T002-T005 K2/K3 inputs unchanged, reproduction report (s06_repro.sh), read-only dirs untouched since
# logs/env/s06_marker, no test scoring, GPU idle.
# Usage on tool:  B=wp4v2_bundle_20261214e bash /home/ryan/ws/vamr/wp4v2/scripts/s06_post.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
B=${B:?bundle name}
cd "$W/code/$B/formal_v2" || exit 2
source env.sh || exit 2
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$REPO CUDA_VISIBLE_DEVICES=""
LOG=$W/logs/env/s06_post.txt
{
echo "=== $(date '+%F %T %Z') s06 post-checks (queue bundle $B, MANIFEST $(sha256sum "$W/code/$B/MANIFEST.sha256" | cut -c1-64); REPO $REPO)"
tmux has-session -t wp4v2_s06 2>/dev/null && { echo "tmux wp4v2_s06 still running, not checking"; exit 1; }
echo "--- 1. record check (plan §6) -> outputs/checks/s06_records.json (runs must name bundle d = REPO)"
B=$(basename "$(dirname "$REPO")") python "$W/scripts/s06_records.py" | tail -76
echo "--- 2. formal_log s06 rows since the bundle-e start (09:05): rows, ok, distinct ids, ids with > 1 row"
awk -F'\t' '$2=="s06" && $1>"2026-12-15 09:05"{n++; if($4=="ok")k++; c[$3]++} END{m=0; for(i in c){d++; if(c[i]>1){m++; print "multi:", i, c[i]}} print "rows", n, "ok", k, "distinct", d, "multi", m}' "$OUT/formal_log.tsv"
awk -F'\t' '$2=="s06" && $4!="ok"' "$OUT/formal_log.tsv" | cut -c1-160
echo "--- 3. verdict rerun (same script, same inputs) vs verdict.json"
for i in 1 2; do
  python -m robust3dgs.v2.confirm --out-root "$OUT" --candidate "$OUT/candidate.json" --cache-index "$OUT/match_cache/index.json" --out "$OUT/checks/s06_verdict_rerun$i.json"
done
sha256sum "$OUT/verdict.json" "$OUT/checks/s06_verdict_rerun1.json" "$OUT/checks/s06_verdict_rerun2.json"
for i in 1 2; do cmp "$OUT/verdict.json" "$OUT/checks/s06_verdict_rerun$i.json" && echo "RERUN$i IDENTICAL" || echo "RERUN$i DIFFERS"; done
echo "--- 4. candidate.json / e1_checks.json unchanged since s05 (f667c7e9..., 079be15e...)"
sha256sum "$OUT/candidate.json" "$OUT/e1_checks.json"
echo "--- 5. OOM text in any s06 train.log / log"
grep -il 'out of memory' "$OUT"/fr1/runs/*_k[12]_*/train.log "$OUT"/fr3/runs/*/train.log "$OUT"/logs/s06_*.log 2>/dev/null | head; echo "(end OOM list)"
echo "--- 6. K2/K3 input files (T002-T005) vs checks/k23_inputs.json"
python - "$OUT" <<'PY'
import hashlib, json, os, sys
out = sys.argv[1]; d = json.load(open(os.path.join(out, "checks", "k23_inputs.json")))
bad = [p for p, h in d.items() if hashlib.sha256(open(os.path.join(out, p), "rb").read()).hexdigest() != h]
print("k23 inputs: %d files, %d changed %s" % (len(d), len(bad), bad[:3]))
PY
echo "--- 7. reproduction report (v2 fixed/H k1 vs WP2 fixed / round-1 H k1 re-scores; report only)"
bash "$W/scripts/s06_repro.sh"
echo "--- 7b. common-region depth for every cell -> outputs/checks/s06_common_depth.json"
python "$W/scripts/s06_depth.py" | tail -3
echo "--- 8. read-only check: files newer than logs/env/s06_marker in round-1/WP2/va/env"
for d in /home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2 /data/vamr-va /home/ryan/miniforge3/envs/nerfstudio_wp2; do
  n=$(find -H "$d" -newer "$W/logs/env/s06_marker" -type f 2>/dev/null | wc -l); echo "$d: $n"
done
echo "--- 9. no test scoring: test rows $(awk -F'\t' '$2=="test"' "$OUT/formal_log.tsv" | wc -l), test dir $([ -e "$OUT/test" ] && echo EXISTS || echo absent)"
echo "--- 10. GPU"; nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader; echo "(end compute apps)"
df -h /data | tail -1; du -sh -L "$W/outputs" 2>/dev/null
} 2>&1 | tee -a "$LOG"
