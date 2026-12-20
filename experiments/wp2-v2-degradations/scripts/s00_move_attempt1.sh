#!/usr/bin/env bash
# s00 (wp2-v2-degradations, 2026-12-02): move the old attempt's workspace aside and create the clean wp2v2 workspace.
# Usage (run once per host, via stdin because the new workspace does not exist yet):
#   ssh <host> bash -s -- <host_label> <vamr_root> < s00_move_attempt1.sh
# A copy of this file is stored afterwards in the new workspace scripts/ for the record.
# Steps: (1) refuse if anything is using the old folder (tmux, processes, cwd/open files) or if the target exists;
# (2) write a file list + sha256 of every regular file of the old folder; (3) mv <root>/wp2v2 -> <root>/wp2v2_attempt1_20261202
# (same file system, rename only; nothing deleted, nothing copied); (4) re-check every sha256 in the moved folder;
# (5) create the new workspace tree; (6) move the inventory + this log into <new>/logs/env/.
set -euo pipefail
HL=${1:?host label}; V=${2:?vamr root}
OLD="$V/wp2v2"; ATT="$V/wp2v2_attempt1_20261202"; NEW="$V/wp2v2"
TS=$(date +%Y%m%d_%H%M%S)
TMPD=$(mktemp -d); LOG="$TMPD/s00_move_attempt1_${HL}_${TS}.log"; INV="$TMPD/attempt1_inventory_${HL}.txt"
exec > >(tee "$LOG") 2>&1
echo "=== $(date -Is) s00_move_attempt1 host_label=$HL hostname=$(hostname) old=$OLD target=$ATT"

[[ -d "$OLD" ]] || { echo "FAIL: $OLD does not exist"; exit 2; }
[[ ! -e "$ATT" ]] || { echo "FAIL: target $ATT already exists"; exit 2; }

echo "--- usage checks"
echo "tmux: $(tmux ls 2>&1 || true)"
P=$(pgrep -af 'wp2v2' | grep -v -E "^($$|$PPID) " | grep -v 'pgrep' || true)
echo "pgrep -af wp2v2 (excluding this script): ${P:-<none>}"
[[ -z "$P" ]] || { echo "FAIL: processes mention wp2v2"; exit 3; }
USERS=""
for p in /proc/[0-9]*; do
  [[ -r "$p/cwd" ]] || continue
  c=$(readlink "$p/cwd" 2>/dev/null || true)
  [[ "$c" == "$OLD" || "$c" == "$OLD/"* ]] && USERS+="${p#/proc/}(cwd) "
  for f in "$p"/fd/*; do
    t=$(readlink "$f" 2>/dev/null || true)
    [[ "$t" == "$OLD/"* ]] && { USERS+="${p#/proc/}(fd) "; break; }
  done
done
echo "own processes with cwd/open files under $OLD: ${USERS:-<none>}"
[[ -z "$USERS" ]] || { echo "FAIL: folder in use"; exit 3; }

echo "--- inventory"
cd "$OLD"
NF=$(find . -type f | wc -l); ND=$(find . -mindepth 1 -type d | wc -l); NL=$(find . -type l | wc -l)
BYTES=$(find . -type f -printf '%s\n' | awk '{s+=$1} END {print s+0}')
{
  echo "# attempt-1 inventory of $HL:$OLD (moved to $ATT by s00, $(date -Is))"
  echo "# hostname=$(hostname) files=$NF dirs=$ND symlinks=$NL bytes=$BYTES"
  echo "# section 1: every entry: type mode size mtime path (find -printf '%y %m %s %TY-%Tm-%TdT%TH:%TM:%TS %P'), sorted by path"
  find . -mindepth 1 -printf '%y %m %s %TY-%Tm-%TdT%TH:%TM:%TS %P\n' | sort -k5
  echo "# section 2: sha256 of every regular file (sha256sum format, paths relative to the folder), sorted by path"
  find . -type f -print0 | sort -z | xargs -0 -r sha256sum
} > "$INV"
echo "files=$NF dirs=$ND symlinks=$NL bytes=$BYTES inventory_lines=$(wc -l < "$INV")"
cd /

echo "--- move"
mv -v -n "$OLD" "$ATT"
[[ -d "$ATT" && ! -e "$OLD" ]] || { echo "FAIL: move did not happen as expected"; exit 4; }

echo "--- re-check sha256 in the moved folder"
(cd "$ATT" && sed -n '/^# section 2/,$p' "$INV" | tail -n +2 | sha256sum -c --quiet) && echo "ATTEMPT1 SHA256 RECHECK OK ($NF files)"

echo "--- new workspace"
mkdir -p "$NEW"/{scripts,logs/env,logs/train,logs/data,data,outputs,docs}
find "$NEW" -type d | sort
cp "$INV" "$NEW/logs/env/"
echo "inventory -> $NEW/logs/env/$(basename "$INV") sha256 $(sha256sum "$NEW/logs/env/$(basename "$INV")" | cut -d' ' -f1)"
ls -la "$V"
echo "=== $(date -Is) DONE s00_move_attempt1 $HL"
sleep 1
cp "$LOG" "$NEW/logs/env/"
