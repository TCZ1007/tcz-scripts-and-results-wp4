#!/usr/bin/env bash
# WP2 v2 (S05-6, orchestrator O10): is this host's workspace drained? Used by s04_78_copy_code_to_va.sh before any code copy
# (on tool locally, on va via `ssh va bash -s <ws> < this file`, so the checker that runs is always tool's reviewed copy).
#   bash s04_79_drained_check.sh <workspace>         exit 0 = drained, 1 = not drained (reasons on stdout), 2 = usage
# Drained = no campaign driver / runner holds the host lock, no slot lock is held, no process of this user works in or
# on the workspace (cwd at/below it or its path in the command line) — and, where the campaign state lives (va), the campaign is stopped or ended and
# holds no claims. Read-only: locks are only tried (flock -n on a separate fd, released at once), nothing is written.
set -uo pipefail
WS="${1:?workspace}"
[[ -d "$WS/scripts" ]] || { echo "no workspace at $WS"; exit 2; }
cd "$WS" || exit 2
BAD=0
for lk in outputs/queue/.queue_tool.lock outputs/queue/.queue_va.lock .slot_tool_gpu0.lock .slot_va_gpu6.lock .slot_va_gpu7.lock; do
  [[ -e "$lk" ]] || continue
  if ! flock -n "$lk" true; then echo "NOT DRAINED: lock held: $lk"; BAD=1; fi
done
# every process of this user whose cwd is at/below the workspace or whose command line names it is a job of this workspace
# (no script-name whitelist); this check's own ancestors (the copy script, its ssh session, a test) are not
RWS=$(readlink -f "$WS")
ANC=" "; p=$$
while [[ -n "$p" && "$p" != 0 && "$p" != 1 ]]; do ANC+="$p "; p=$(awk '{print $4}' /proc/$p/stat 2>/dev/null); done
PROCS=""
for pid in $(pgrep -u "$(id -u)" . || true); do
  [[ "$ANC" == *" $pid "* ]] && continue
  cmd=$( { tr '\0' ' ' < /proc/$pid/cmdline; } 2>/dev/null ) || continue   # vanished processes are skipped
  cwd=$(readlink -f /proc/$pid/cwd 2>/dev/null || true)
  if [[ "$cwd" == "$RWS" || "$cwd" == "$RWS"/* || "$cmd" == *"$RWS"* ]]; then PROCS+="$pid $cmd"$'\n'; fi
done
if [[ -n "$PROCS" ]]; then echo "NOT DRAINED: script processes running:"; echo "$PROCS" | cut -c1-200; BAD=1; fi
if [[ -f outputs/campaign/state.json ]]; then
  python3 - outputs/campaign/state.json <<'PY' || BAD=1
import json, sys
s = json.load(open(sys.argv[1]))
bad = []
if not (s.get("stop") or s.get("ended")):
    bad.append("campaign neither stopped nor ended")
if s.get("claimed"):
    bad.append("claims held: %s" % sorted(s["claimed"]))
for b in bad:
    print("NOT DRAINED: " + b)
sys.exit(1 if bad else 0)
PY
fi
[[ $BAD -eq 0 ]] && echo "DRAINED $WS"
exit $BAD
