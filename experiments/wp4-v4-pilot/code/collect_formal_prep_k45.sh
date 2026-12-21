#!/bin/bash
# Copy the k4/k5 preparation's small records (no checkpoints, no renders, no scores: nothing was scored) from WSL into
# the repo:
#   outputs/formal_prep_k45/{cpu_check_k45.json, formal_prep_log.tsv, commands.log}
#   outputs/formal_prep_k45/runs/<scene>/<run id>/{run_meta.json, cost.json, record_check.json, access_check.json}
#   outputs/formal_prep_k45/traj/<scene>/<traj>/{solve_record.json, cost.json, psolve_meta.json}
set -euo pipefail
R="$HOME/wp4v4p/outputs"
D="/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/outputs/formal_prep_k45"
mkdir -p "$D"
cp "$R/formal/cpu_check_k45.json" "$R/formal/formal_prep_log.tsv" "$R/formal/commands.log" "$D/"
for rd in "$R"/fr*/runs/*_k[45]_b3_plain/ "$R"/fr*/runs/*_k[45]_robust_plain/ "$R"/fr*/runs/*_k[45]_frozen/; do
  s=$(basename "$(dirname "$(dirname "$rd")")"); n=$(basename "$rd"); o="$D/runs/$s/$n"; mkdir -p "$o"
  cp "$rd/run_meta.json" "$rd/cost.json" "$rd/record_check.json" "$o/"
  cp "$rd/access/check.json" "$o/access_check.json"
done
for td in "$R"/fr*/traj/*_k[45]_b3/ "$R"/fr*/traj/*_k[45]_robust/; do
  s=$(basename "$(dirname "$(dirname "$td")")"); n=$(basename "$td"); o="$D/traj/$s/$n"; mkdir -p "$o"
  cp "$td/solve_record.json" "$td/cost.json" "$td/psolve_meta.json" "$o/"
done
du -sh "$D"; find "$D" -type f | wc -l
