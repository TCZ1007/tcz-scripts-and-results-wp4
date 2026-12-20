#!/bin/bash
# s03 (fix), run on tool: offline tests of the v2 bundle on CPU (CUDA hidden) in env nerfstudio_wp2 (read only, nothing
# installed), queue dry-run counts vs the tracker, nvidia-smi before/after, read-only check of wp4/wp2v2/va archive/env.
#   bash s03_remote_tests.sh <marker file created before the s03 fix deploy>
set -uo pipefail
MARK=${1:?marker}
W=/home/ryan/ws/vamr/wp4v2
B=$W/code/${2:?bundle name}
LOG=$W/logs/env/s03_tests.txt
mkdir -p "$W/logs/env"
: > "$LOG"
exec > >(tee -a "$LOG") 2>&1
echo "=== $(date '+%F %T %Z') s03 offline tests (fixed bundle) on $(hostname)"
echo "--- nvidia-smi before"; nvidia-smi --query-gpu=index,name,memory.used,utilization.gpu --format=csv
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=8
export R1_REPO=$W/code/wp4_bundle_r1/Towards_Robuster_3DGS INVENTORY=$W/data/reuse_inventory.tsv
python -c "import sys, torch, cv2, numpy, scipy, nerfstudio; print('python', sys.version.split()[0], 'torch', torch.__version__, 'cuda available', torch.cuda.is_available(), 'cv2', cv2.__version__)"
(cd "$B" && sha256sum -c --quiet MANIFEST.sha256 && echo "v2 bundle MANIFEST OK")
(cd "$W/code/wp4_bundle_r1" && sha256sum -c --quiet MANIFEST.sha256 && echo "round-1 copy MANIFEST OK")
echo "--- unittest (tests/test_v2_*.py)"
cd "$B/Towards_Robuster_3DGS"
python -m unittest discover -s tests -p 'test_v2_*.py' -v; RC=$?
echo "unittest exit $RC"
echo "--- queue dry-run (counts vs tracker)"
cd "$B/formal_v2"
source env.sh
python wp4v2_queue.py dry-run --until test; DR=$?
echo "dry-run exit $DR"
echo "--- preflight (read-only; CUDA hidden, so no --gpu): the check that failed in the first s03 start"
python wp4v2_queue.py preflight; PF=$?
echo "preflight exit $PF"
python wp4v2_queue.py dry-run --until s06 -v > "$W/logs/env/s03_dryrun_commands.txt" 2>&1; echo "s03-s06 commands -> logs/env/s03_dryrun_commands.txt (exit $?)"
echo "--- read-only check: files changed after $MARK ($(stat -c %y "$MARK"))"
for d in /home/ryan/ws/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp4 /data/vamr/wp2v2 /data/vamr-va "$CONDA_PREFIX"; do
  n=$(find -H "$d" -newer "$MARK" \( -type f -o -type d \) 2>/dev/null | wc -l); echo "$d: $n changed"
done
echo "--- nvidia-smi after"; nvidia-smi --query-gpu=index,name,memory.used,utilization.gpu --format=csv
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
echo "=== $(date '+%F %T %Z') done: unittest exit $RC, dry-run exit $DR, preflight exit $PF"
exit $(( RC != 0 || DR != 0 || PF != 0 ))
