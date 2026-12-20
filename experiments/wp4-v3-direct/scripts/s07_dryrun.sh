#!/usr/bin/env bash
# s07: CPU pre-check of the run list: train_v3 --dry-run for all 48 runs (method/package checks, N13 lineage, package
# scan; prints the command, trains nothing) -> logs/env/s07_dryrun.log
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
W2=/home/ryan/ws/vamr/wp2v2/data
declare -A SD=([fr1]=fr1_desk [fr3]=fr3_long_office_household)
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
{
  n=0; bad=0
  while IFS=$'\t' read -r seq ph scene pkg k m rid ck br <&3; do
    n=$((n+1))
    out=$(python -m robust3dgs.v3.train_v3 --pkg-root $WS/data/pkg --scene $scene --pkg $pkg --k $k --method $m \
          --out $WS/outputs --wp2-scene-dir $W2/${SD[$scene]} --dry-run 2>&1 </dev/null)
    rc=$?
    got=$(echo "$out" | grep -o -- "--experiment-name [^ ]*" | cut -d' ' -f2)
    if [ $rc -ne 0 ] || [ "$got" != "$rid" ]; then bad=$((bad+1)); echo "BAD $seq $rid rc=$rc got=$got: $out" | tail -3; else echo "ok $seq $rid"; fi
  done 3< <(python $WS/scripts/s07_runs.py list)
  echo "dry-run: $n runs, $bad bad"
} 2>&1 | tee $WS/logs/env/s07_dryrun.log
