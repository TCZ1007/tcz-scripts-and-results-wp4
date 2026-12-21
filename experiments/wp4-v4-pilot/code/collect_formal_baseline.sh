#!/bin/bash
# Copy the formal baseline's small run records (no checkpoints, no renders, no scores: nothing was scored) from WSL
# into the repo, apart from the pilot's records in outputs/gpu_pilot:
#   outputs/formal_baseline/formal_baseline_log.tsv
#   outputs/formal_baseline/runs/<scene>/<run id>/{run_meta.json, cost.json, record_check.json, access_check.json}
set -euo pipefail
R="$HOME/wp4v4p/outputs"
D="/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/outputs/formal_baseline"
mkdir -p "$D"
cp "$R/pilot/formal_baseline_log.tsv" "$D/"
for rd in "$R"/fr*/runs/*_k[45]_plain/; do
  s=$(basename "$(dirname "$(dirname "$rd")")"); n=$(basename "$rd"); o="$D/runs/$s/$n"; mkdir -p "$o"
  cp "$rd/run_meta.json" "$rd/cost.json" "$rd/record_check.json" "$o/"
  cp "$rd/access/check.json" "$o/access_check.json"
done
du -sh "$D"; find "$D" -type f | wc -l
