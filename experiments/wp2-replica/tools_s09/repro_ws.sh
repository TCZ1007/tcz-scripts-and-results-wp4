#!/usr/bin/env bash
# wp2-replica s09: set up a fresh, separate workspace for CPU reproduction checks (no GPU, no training, no sealed/).
# Adapted from WP2 v2 tools_s14/repro_ws.sh (scene folders and products of wp2-replica).
#   bash tools_s09/repro_ws.sh <new workspace dir>      (run from anywhere; the source workspace = parent of tools_s09/)
# Creates <new>/scripts (byte copy of the deployed code set; sha256 list compared with the current deployment: the chain
# logs/env/code_deployed.json -> logs/env/s13_deploy_v2.json -> logs/env/s15b/deploy_t24.json, s16),
# <new>/data/room0/ and <new>/data/office0/ holding symbolic links to the frozen scene files (split, views, locks, prepare,
# norm, levels, check record, frames, raw_tum, clean condition; data/raw/Replica/<scene>/traj.txt and cam_params.json),
# links to the coarse run records (not the plan revision V2 runs, s16) and locks under outputs/ (for re-scoring), and empty logs/ folders. The links are read-only by convention only: never write through them.
# New conditions built there go to <new>/data/<scene>/<group>/ (never into the source workspace).
# Refuses an existing target. Exit 0 = ready, 1 = code list differs from the deployed list.
set -euo pipefail
SRC="${REPLICA_SRC_WS:-$(cd "$(dirname "$0")/.." && pwd)}"   # REPLICA_SRC_WS only for a dry run of this helper
NEW=${1:?target directory}
[ -e "$NEW" ] && { echo "refused: $NEW exists"; exit 2; }
mkdir -p "$NEW"; NEW="$(cd "$NEW" && pwd)"
case "$NEW/" in "$SRC/scripts/"*|"$SRC/data/"*|"$SRC/outputs/"*|"$SRC/logs/"*) echo "refused: target inside a source folder"; exit 2;; esac
mkdir -p "$NEW/logs/data" "$NEW/logs/env" "$NEW/outputs"
cp -a "$SRC/scripts" "$NEW/scripts"
find "$NEW/scripts" -type d -name __pycache__ -prune -exec rm -rf {} +
# same list rule as the code guard (scripts/s04_05_guard.sh): every file under scripts/, sorted, sha256sum lines
( cd "$NEW" && find scripts -type f -not -path '*/__pycache__/*' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum \
    > logs/env/code_copy.sha256 )
L=$(sha256sum < "$NEW/logs/env/code_copy.sha256" | cut -d' ' -f1)
# s16: the current deployment = the end of the recorded chain code_deployed.json (s05) -> s13_deploy_v2.json (plan
# revision V2 code) -> s15b/deploy_t24.json (test t24); each record's "before" must equal the previous record's list
D=$(python3 - "$SRC" <<'PY'
import json, os, sys
s = sys.argv[1]
j = lambda *p: json.load(open(os.path.join(s, *p)))
a = j('logs', 'env', 'code_deployed.json')['list_sha256']
v2 = j('logs', 'env', 's13_deploy_v2.json')
t24 = j('logs', 'env', 's15b', 'deploy_t24.json')
assert v2['list_sha256_before'] == a and t24['list_before'] == v2['list_sha256_after'], 'deployment chain broken'
print(t24['list_after'])
PY
)
echo "code list sha256 copy=$L deployed(current)=$D files=$(wc -l < "$NEW/logs/env/code_copy.sha256")"
for sc in room0 office0; do
  mkdir -p "$NEW/data/$sc/conditions"
  for f in split.json SPLIT_v2.txt views.json split.lock.json prepare.json norm.json levels.json levels.lock.json \
           check_data_va.json frames raw_tum; do
    [ -e "$SRC/data/$sc/$f" ] && ln -s "$SRC/data/$sc/$f" "$NEW/data/$sc/$f"
  done
  ln -s "$SRC/data/$sc/conditions/${sc}_clean" "$NEW/data/$sc/conditions/${sc}_clean"
  # s09 zero-context check: building a condition hashes the raw trajectory and the camera file (source metadata)
  mkdir -p "$NEW/data/raw/Replica/$sc"
  ln -s "$SRC/data/raw/Replica/$sc/traj.txt" "$NEW/data/raw/Replica/$sc/traj.txt"
done
ln -s "$SRC/data/raw/Replica/cam_params.json" "$NEW/data/raw/Replica/cam_params.json"
# links to the frozen run records and locks (the report script reads them; it writes only
# outputs/<scene>/report_<split>/ of the NEW workspace). sealed/ lies inside the run folders: never open it.
for f in calibration rules.json val_frozen.json excluded_attempts.json queue manifest manifest.lock.json \
         test_opened.json test_opened check_clean reference; do
  [ -e "$SRC/outputs/$f" ] && ln -s "$SRC/outputs/$f" "$NEW/outputs/$f"
done
# s16: only the coarse run folders are linked (every run folder except the plan revision V2 runs of
# outputs/queue/runlist_s14{,_ctl}.json): the coarse report script refuses while V2 runs of a scene exist (V2 §5)
python3 - "$SRC" > "$NEW/logs/env/v2_runs_not_linked.txt" <<'PY'
import json, os, sys
s = sys.argv[1]
for st in ('s14', 's14_ctl'):
    for r in json.load(open(os.path.join(s, 'outputs', 'queue', 'runlist_%s.json' % st)))['runs']:
        print(r['run_id'])
PY
for s in room0 office0; do
  mkdir -p "$NEW/outputs/$s/runs"
  for d in "$SRC/outputs/$s/runs"/*/; do
    r=$(basename "$d")
    grep -qxF "$r" "$NEW/logs/env/v2_runs_not_linked.txt" || ln -s "$SRC/outputs/$s/runs/$r" "$NEW/outputs/$s/runs/$r"
  done
done
echo "run folders linked: $(find "$NEW/outputs" -mindepth 3 -maxdepth 3 -type l | wc -l) (V2 runs not linked: $(wc -l < "$NEW/logs/env/v2_runs_not_linked.txt"))"
echo "source workspace: $SRC"; echo "new workspace:    $NEW"
[ "$L" = "$D" ] || { echo "CODE LIST DIFFERS"; exit 1; }
echo "READY"
