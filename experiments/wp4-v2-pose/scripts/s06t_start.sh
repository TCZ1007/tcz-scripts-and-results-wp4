#!/bin/bash
# s06t final test scoring on tool (plan §4.7, R9, T217): P2 (MANIFEST check of bundle e) -> GPU idle -> extra pre-test
# hashes (lambda.json, e1_checks.json, k23_inputs.json, model list; the queue itself records candidate.json, verdict.json and
# the model list in outputs/test/pre_test_hashes.json) -> queue UNTIL=test in tmux "wp4v2_s06t".
# Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s06t_start.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
B=wp4v2_bundle_20261214e
O=$W/outputs
LOG=$W/logs/env/s06t_manifest.txt
export PYTHONDONTWRITEBYTECODE=1
{
  echo "=== $(date "+%F %T %Z") s06t P2 MANIFEST check"
  echo "--- $B  MANIFEST sha256: $(sha256sum "$W/code/$B/MANIFEST.sha256" | cut -c1-64)"
  ( cd "$W/code/$B" && sha256sum -c --quiet MANIFEST.sha256 ) && echo "RESULT $B OK" || echo "RESULT $B FAILED"
  ( cd "$W/code" && sha256sum -c $B.tar.gz.sha256 )
  echo "--- test already started: $([ -e "$O/test/pre_test_hashes.json" ] && echo YES || echo no)"
  nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader
} 2>&1 | tee -a "$LOG"
tail -8 "$LOG" | grep -q "RESULT $B OK" || { echo "P2 FAILED, not starting"; exit 1; }
[ -e "$O/test/pre_test_hashes.json" ] && { echo "pre_test_hashes.json exists: the test was started before, not starting"; exit 1; }
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader | grep -q . && { echo "GPU busy, not starting"; exit 1; }
tmux has-session -t wp4v2_s06t 2>/dev/null && { echo "tmux session wp4v2_s06t exists, not starting"; exit 1; }
mkdir -p "$O/test"
python3 - "$O" <<'PY'
import hashlib, json, os, sys, time
O = sys.argv[1]
h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
files = ["candidate.json", "verdict.json", "lambda.json", "e1_checks.json", "checks/k23_inputs.json", "plan.tsv",
         "checks/s06t_expected_models.json", "checks/s06t_pre_snapshot.json"]
d = {"time": time.strftime("%F %T"), "note": "written by scripts/s06t_start.sh before the queue starts the test segment",
     "sha256": {f: h(os.path.join(O, f)) for f in files}}
json.dump(d, open(os.path.join(O, "test", "pre_test_extra_hashes.json"), "w"), indent=1)
print(json.dumps(d, indent=1))
PY
TL=$W/logs/train/s06t_start_$(date +%Y%m%d_%H%M%S).log
tmux new-session -d -s wp4v2_s06t \
  "bash -c 'cd $W/code/$B/formal_v2 && UNTIL=test bash start.sh 2>&1 | tee $TL; echo EXIT=\${PIPESTATUS[0]} | tee -a $TL'"
sleep 2
echo "started tmux wp4v2_s06t, log $TL"
tmux ls
