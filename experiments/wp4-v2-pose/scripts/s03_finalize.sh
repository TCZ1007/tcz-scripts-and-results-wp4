#!/bin/bash
# s03 finish after plan revision V1 (bundle d): P2, K2/K3 input hashes + acceptance file, lambda freeze, dry s03 gate check
# (no row runs), read-only check.  Usage on tool: bash s03_finalize.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
B=wp4v2_bundle_20261214d
OUT=/data/vamr/wp4v2/outputs
LOG=$W/logs/env/s03_finalize.txt
exec > >(tee -a "$LOG") 2>&1
echo "=== $(date '+%F %T %Z') s03 finalize with $B"
export PYTHONDONTWRITEBYTECODE=1
echo "--- P2"
for b in $B wp4_bundle_r1; do
  ( cd "$W/code/$b" && sha256sum -c --quiet MANIFEST.sha256 ) && echo "RESULT $b OK ($(sha256sum "$W/code/$b/MANIFEST.sha256" | cut -c1-64), $(wc -l < "$W/code/$b/MANIFEST.sha256") files)" || { echo "RESULT $b FAILED"; exit 1; }
done
( cd "$W/code" && sha256sum -c $B.tar.gz.sha256 ) || exit 1
echo "--- P2 log"; echo "=== $(date '+%F %T %Z') P2 (bundle d): see s03_finalize.txt" >> $W/logs/env/s03_manifest.txt
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate nerfstudio_wp2
cd "$W/code/$B/formal_v2" && source env.sh
export CUDA_VISIBLE_DEVICES="" OUT
[ "$REPO" = "$W/code/$B/Towards_Robuster_3DGS" ] || { echo "REPO is $REPO"; exit 1; }
echo "--- K2/K3 inputs"
python wp4v2_queue.py k23-inputs > "$OUT/checks/k23_inputs.json" || exit 1
python -c "import json; d=json.load(open('$OUT/checks/k23_inputs.json')); print(len(d), 'files'); [print(' ', k[:110], v[:12]) for k, v in sorted(d.items())]"
echo "--- acceptance file"
python3 "$W/scripts/s03_write_k23_acceptance.py" "$OUT" "$OUT/checks/k23_inputs.json" || exit 1
echo "--- lambda freeze"
PYTHONPATH=$REPO python -m robust3dgs.v2.calib_lambda freeze --calib "$OUT/lambda/lambda_calib.json" --out "$OUT/lambda.json" || exit 1
cat "$OUT/lambda.json"; echo
echo "--- dry s03 gate check (what UNTIL=s04 runs before its first row; no row runs)"
python wp4v2_queue.py gate-check --segment s03; GC=$?
echo "gate-check exit $GC"
cat "$OUT/checks/K23_acceptance.json" 2>/dev/null; echo
python wp4v2_queue.py status
python wp4v2_queue.py dry-run --until s04 -v | sed -n '/segment s04/,$p' | head -20
echo "--- read-only check since the s02 marker"
for d in /home/ryan/ws/vamr/wp4 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp4 /data/vamr/wp2v2 /data/vamr-va "$CONDA_PREFIX"; do
  echo "$d: $(find -H "$d" -newer $W/logs/env/s02_marker \( -type f -o -type d \) 2>/dev/null | wc -l) changed"
done
ls "$OUT" | grep -E 'gate_|lambda.json'
echo "=== $(date '+%F %T %Z') finalize done, gate-check exit $GC"
