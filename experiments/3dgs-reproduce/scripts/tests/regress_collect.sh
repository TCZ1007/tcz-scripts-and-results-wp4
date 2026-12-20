#!/usr/bin/env bash
# Regression test for a candidate collect_run.py: re-collect a finished run into a temp copy
# (big outputs symlinked, logs/_wrap copied) and report failed checks. Never writes to the original run.
# Usage: scripts/tests/regress_collect.sh CANDIDATE.py RUN
set -uo pipefail
CAND=$1; RUN=$2
WS=/home/ryan/ws/vamr/3dgs; E=$WS/outputs/$RUN; L=$WS/logs/train/$RUN
T=$(mktemp -d); mkdir -p "$T/out/_wrap" "$T/log"
before=$(cat "$L/run_meta.json" "$E/_wrap/run_meta.json" | sha256sum)
for x in "$E"/point_cloud "$E"/test "$E"/train "$E"/cameras.json "$E"/results.json "$E"/per_view.json "$E"/events.out.tfevents.*; do
  ln -s "$x" "$T/out/$(basename "$x")"
done
cp "$E"/_wrap/*.json "$T/out/_wrap/"
cp "$L"/{train,render,metrics,wrapper}.log "$L"/{stages.tsv,vram.csv} "$T/log/"
# cfg_args records the original model_path; rewrite it in the copy only so the path check targets the temp dir
sed "s#model_path='$E'#model_path='$T/out'#" "$E/cfg_args" > "$T/out/cfg_args"
source "$HOME/miniforge3/etc/profile.d/conda.sh"; conda activate gaussian_splatting
python "$CAND" post --run "${RUN}_regress" --out "$T/out" --logdir "$T/log" --data "$WS/data/tandt_db/tandt/truck" \
  --manifest "$WS/data/tandt_db/DATA_MANIFEST.json" --split-ref "$WS/outputs/SPLIT_truck_llffhold8.txt" \
  --pipeline-exit 0 > "$T/post.out"
echo "post exit=$?"
python - "$T/log/run_meta.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("checks:", len(d["checks"]), "failed:", [k for k, v in d["checks"].items() if not v],
      "errors:", list(d["collector_errors"]), "PSNR:", d["metrics"]["PSNR"])
PY
echo "--- eval_tb.csv"; cat "$T/log/eval_tb.csv"
after=$(cat "$L/run_meta.json" "$E/_wrap/run_meta.json" | sha256sum)
[[ "$before" == "$after" ]] && echo "original $RUN run_meta untouched" || echo "WARNING: original changed"
rm -rf "$T"
