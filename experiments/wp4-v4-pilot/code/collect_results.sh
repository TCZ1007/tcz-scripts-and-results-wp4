#!/bin/bash
# Copy the GPU pilot's small result files (no checkpoints, no renders) from WSL into the repo:
#   outputs/gpu_pilot/{decision_*.json,.md, cpu_check.json, repro_check.json, pilot_log.tsv, commands.log}
#   outputs/gpu_pilot/runs/<scene>/<run id>/{run_meta.json, cost.json, val_summary*.json}
#   outputs/gpu_pilot/traj/<scene>/<traj>/{solve_record.json, cost.json, psolve_meta.json}
set -euo pipefail
R="$HOME/wp4v4p/outputs"
D="/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/outputs/gpu_pilot"
mkdir -p "$D"
cp "$R"/pilot/decision_*.json "$R"/pilot/decision_*.md "$R"/pilot/cpu_check.json "$R"/pilot/repro_check.json \
   "$R"/pilot/pilot_log.tsv "$R"/pilot/commands.log "$D/"
for rd in "$R"/fr*/runs/*_k3_*/; do   # pilot runs only (all k3); the formal baseline has its own script
  s=$(basename "$(dirname "$(dirname "$rd")")"); n=$(basename "$rd"); o="$D/runs/$s/$n"; mkdir -p "$o"
  cp "$rd/run_meta.json" "$rd/cost.json" "$o/" 2>/dev/null || true
  cp "$rd"/eval_v3/val_summary*.json "$o/" 2>/dev/null || true
done
for td in "$R"/fr*/traj/*_k3_*/; do
  s=$(basename "$(dirname "$(dirname "$td")")"); n=$(basename "$td"); o="$D/traj/$s/$n"; mkdir -p "$o"
  cp "$td/solve_record.json" "$td/cost.json" "$td/psolve_meta.json" "$o/" 2>/dev/null || true
done
du -sh "$D"; find "$D" -type f | wc -l
