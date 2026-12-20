#!/usr/bin/env bash
# WP2 v2: copy tool's run RECORDS to the scoring hub va (EXPERIMENT_PLAN §6.5/§8.2/§11; s04, 2026-12-02). Run ON tool.
#   bash scripts/s04_72_push_results.sh [--with-opened-test]
# Copies outputs/<scene>/runs/** WITHOUT sealed/, slim.ckpt, nerfstudio checkpoints and the nerfstudio output tree
# (ns/), i.e. run_meta.json, status.json, checkpoints.json, eval/** (val metrics, eval record, poses, val views) plus
# logs/train/** and logs/data/cond_checks/tool/**. With --with-opened-test (only after test_opened.json exists on va) it
# also copies outputs/test_opened/* (refused unless va has test_opened.json). Never deletes or overwrites on va (tar
# --skip-old-files): a file that already exists with different bytes shows up as DIFFERENT in the verdict.
# Also copies outputs/queue/retry_va_*.json (tool OOM retries, plan §8.5) and outputs/failures_tool.csv; tool is the only
# writer of these names, so they are copied WITH overwrite (they grow during a step).
# Verdict: sha256 of every copied file on both hosts -> logs/env/push_<ts>.verdict (IDENTICAL n files | DIFFERENT).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; WS="$(dirname "$HERE")"; cd "$WS" || exit 2
[[ "$WS" == /home/ryan/ws/vamr/wp2v2 ]] || { echo "run on tool" >&2; exit 2; }
VAWS=/mnt/public/users/va/vamr/wp2v2
TS=$(date +%Y%m%d_%H%M%S); LIST="logs/env/push_${TS}.list"; mkdir -p logs/env
{
  for sc in fr1 fr3; do
    [[ -d "outputs/$sc/runs" ]] && find "outputs/$sc/runs" \( -name sealed -o -name ns \) -prune -o -type f ! -name '*.ckpt' -print
  done
  find logs/train -type f -print 2>/dev/null
  find logs/data/cond_checks/tool -type f -print 2>/dev/null
  if [[ "${1:-}" == --with-opened-test ]]; then
    ssh -o BatchMode=yes va "test -f $VAWS/outputs/test_opened.json" || { echo "test not opened on va" >&2; exit 2; }
    find outputs/test_opened -type f -print 2>/dev/null
  fi
} | grep -v '/sealed/' | LC_ALL=C sort > "$LIST"
N=$(wc -l < "$LIST"); echo "files to copy: $N"
# immutable records: existing files on va are never overwritten (--skip-old-files); the verdict shows any difference
tar -cf - -T "$LIST" | ssh -o BatchMode=yes va "cd $VAWS && tar --skip-old-files -xf -" || { echo "tar to va failed" >&2; exit 3; }
# files that tool alone writes and appends to (va never writes these names): copied with overwrite
MUT="logs/env/push_${TS}.mutable"
{ find outputs/queue -maxdepth 1 -type f -name 'retry_va_*.json' -print 2>/dev/null
  [[ -f outputs/failures_tool.csv ]] && echo outputs/failures_tool.csv; } | LC_ALL=C sort > "$MUT"
if [[ -s "$MUT" ]]; then
  tar -cf - -T "$MUT" | ssh -o BatchMode=yes va "cd $VAWS && tar -xf -" || { echo "tar (mutable) to va failed" >&2; exit 3; }
  cat "$MUT" >> "$LIST"; LC_ALL=C sort -o "$LIST" "$LIST"; N=$(wc -l < "$LIST")
fi
xargs -d '\n' sha256sum < "$LIST" | LC_ALL=C sort -k2 > "logs/env/push_${TS}.tool.sha256"
ssh -o BatchMode=yes va "cd $VAWS && xargs -d '\n' sha256sum" < "$LIST" | LC_ALL=C sort -k2 > "logs/env/push_${TS}.va.sha256"
if cmp -s "logs/env/push_${TS}.tool.sha256" "logs/env/push_${TS}.va.sha256"; then V="IDENTICAL $N files"; else V="DIFFERENT"; fi
echo "$V" | tee "logs/env/push_${TS}.verdict"
[[ "$V" == IDENTICAL* ]]
