#!/bin/bash
# Resume the final experiment after the computer froze or lost power (first used 2026-12-23, freeze at about 21:11), inside WSL:
#   bash resume_after_crash.sh <orchestrator folder name in outputs/final_v23> <bundle name> [--go]
# ext4 keeps the names of files written in the last ~30 s before a freeze, but not their content (0 bytes).  The drivers would
# take an empty expoP file for a finished one, so these files are removed here and computed again by the normal scoring.
# Without --go it only lists.  Checks: nothing of the experiment is running; only files of 0 bytes are removed; the logs are
# copied before NUL bytes are taken out; the PAUSE file is removed only if the dead scorer wrote it.
# Start order: orchestrator first (it scores what is trained, the GPU is free), then the queue (waits for PAUSE), then the trim loop.
set -uo pipefail
ORCH=${1:?orchestrator folder}; B=${2:?bundle name}; GO=${3:-}
O=$HOME/wp4v4p/outputs; F=$O/final_v23; D=$F/$ORCH; K=$F/crash_$(date +%Y%m%dT%H%M%S)
[ -f "$D/code/final_v23.sh" ] && [ -d "$HOME/wp4v4p/code/$B" ] || { echo "no such orchestrator folder or bundle"; exit 1; }
pgrep -f "final_v23.py train|run_final_orchestrator|score_v23.py|robust3dgs.v3.train_v3" > /dev/null && { echo "the experiment is running; nothing done"; exit 1; }
mapfile -t EMPTY < <(find "$O"/fr*/runs/*/eval_v3 "$F"/expoP "$F"/tto "$F"/tables "$F"/cellcheck "$F"/pkg_verify -type f -size 0 2>/dev/null; \
                     find "$O"/fr*/runs -maxdepth 2 -type f -name "*.json" -size 0 2>/dev/null)
mapfile -t NUL < <(find "$F" -maxdepth 2 -type f \( -name "*.log" -o -name "*.tsv" \) -mtime -2 -print0 | xargs -0 grep -laP '\x00' 2>/dev/null)
echo "empty result files: ${#EMPTY[@]}"; printf '  %s\n' "${EMPTY[@]}"; echo "logs with NUL bytes: ${#NUL[@]}"; printf '  %s\n' "${NUL[@]}"
echo "PAUSE: $(cat "$F/PAUSE" 2>/dev/null || echo none)"
[ "$GO" = --go ] || exit 0
mkdir -p "$K"; printf '%s\n' "${EMPTY[@]}" > "$K/removed_empty_files.txt"
for f in "${EMPTY[@]}"; do [ -n "$f" ] && [ ! -s "$f" ] && rm -f -- "$f"; done
for f in "${NUL[@]}"; do [ -n "$f" ] && cp -p -- "$f" "$K/" && tr -d '\0' < "$K/$(basename "$f")" > "$f" && [ -n "$(tail -c 1 "$f")" ] && echo >> "$f"; done
grep -q "^score_v23" "$F/PAUSE" 2>/dev/null && rm -f "$F/PAUSE"
echo "$(date -Is) resumed after a freeze (removed ${#EMPTY[@]} empty files, list and logs in $(basename "$K"))" | tee -a "$F/orchestrator.log" >> "$F/queue_1bcd.log"
setsid nohup bash "$D/code/run_final_orchestrator.sh" "$B" >> "$F/orchestrator.log" 2>&1 < /dev/null &
for i in $(seq 1 25); do [ -e "$F/PAUSE" ] && break; sleep 1; done
grep -q "^QUEUE_INSIDE=1" "$D/code/run_final_orchestrator.sh" ||      # from version 7 on the orchestrator runs the queue itself
  setsid nohup bash "$D/code/final_v23.sh" "$B" train --subs 1a,1b,1c,1d >> "$F/queue_1bcd.log" 2>&1 < /dev/null &
pgrep -f trim_run_caches > /dev/null || setsid nohup python3 "$F/trim/trim_run_caches.py" --loop 30 >> "$F/trim/trim.log" 2>&1 < /dev/null &
sleep 8; echo "-- orchestrator"; tail -3 "$F/orchestrator.log"; echo "-- queue"; ls -t "$F"/queue_*.log | head -1 | xargs tail -2; echo "-- scoring"; ls -t "$F"/score_*.log | head -1 | xargs tail -2
pgrep -af "final_v23.py train|run_final_orchestrator|score_v23.py|trim_run" | cut -c1-110
