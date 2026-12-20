#!/usr/bin/env bash
# wp2-replica s03 (DECISIONS S03-6): ON tool, redo tool's part of s03 with the FINAL reviewed scripts (byte-identical to va's).
#   bash scripts/s03_97_tool_final.sh prepare    1. earlier products moved aside (kept, never deleted): data/room0, data/office0,
#                                                   .det_ws -> data/_superseded_s03_<ts>/; logs/env/s03_trace, logs/data/tool,
#                                                   the determinism report and the previous OK marker -> logs/_superseded_s03_<ts>/
#                                                2. s03_10 prepare per scene; 3. s03_12 determinism (O8 check 3);
#                                                4. s03_96 traced R01-R04/R08/R09 (+ reports to logs/data/tool/)
#                                                5. only if 2-4 passed: marker logs/data/.s03_97_prepare_ok (sha256 of the
#                                                   determinism report and both tool check reports)
#   bash scripts/s03_97_tool_final.sh manifest <relay archive name>
#                                                s03_14 write (logs/data/s03_prepared_manifest_forge.json). Refused unless the
#                                                marker is present and still matches its files, and the O9 relay's receipt
#                                                logs/data/relay_receipts/<name>.receipt (written by s03_relay_tool_to_va_v2.sh
#                                                only after its IDENTICAL verdict) names this archive with verdict IDENTICAL and
#                                                0 writable files on va, and .relay_tmp/<name> is gone. Old manifest moved aside.
# Exit 0 iff every step exited 0 (set -e; every move checked). CPU only. C11 fixes (2026-12-05): -e, guarded moves,
# stale-report invalidation (marker first), success marker, relay receipt gate.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; WS="$(dirname "$HERE")"; cd "$WS"
case "$WS" in /home/ryan/ws/vamr/wp2replica) ;; *) echo "tool only" >&2; exit 2 ;; esac
TS=$(date +%Y%m%d_%H%M%S)
MARK=logs/data/.s03_97_prepare_ok
DET=logs/data/s03_prepare_determinism.json
REPS="logs/data/tool/check_data_tool_room0.json logs/data/tool/check_data_tool_office0.json"
aside() { local dest=$1; shift; local p; for p in "$@"; do
  if [ -e "$p" ]; then mv -n -- "$p" "$dest/$(echo "$p" | tr / _)"; [ ! -e "$p" ] || { echo "move failed: $p" >&2; exit 1; }; fi
done; }
case "${1:-}" in
  prepare)
    [ $# -eq 1 ] || { echo "usage: $0 prepare" >&2; exit 2; }
    SD="data/_superseded_s03_$TS"; SL="logs/_superseded_s03_$TS"; mkdir -p "$SD" "$SL"
    rm -f -- "$MARK.tmp"
    aside "$SL" "$MARK"                       # invalidate first, before any prepared state changes
    aside "$SD" data/room0 data/office0 .det_ws
    aside "$SL" logs/env/s03_trace logs/data/tool "$DET"
    echo "moved aside: $(ls -A "$SD" "$SL" | tr '\n' ' ')"
    for s in room0 office0; do
      bash scripts/run_cpu.sh s03_10_prepare_${s}_final scripts/s03_10_prepare_replica.py $s > /dev/null 2>&1 \
        || { echo "prepare $s failed" >&2; exit 1; }
    done
    bash scripts/s03_12_prepare_determinism.sh > logs/data/s03_12_determinism_final_$TS.log 2>&1 \
      || { echo "determinism failed (logs/data/s03_12_determinism_final_$TS.log)" >&2; exit 1; }
    bash scripts/s03_96_tool_trace.sh || { echo "tool trace/checks failed" >&2; exit 1; }
    sha256sum $DET $REPS > "$MARK.tmp"
    mv -- "$MARK.tmp" "$MARK"
    echo "tool final prepare OK" ;;
  manifest)
    [ $# -eq 2 ] || { echo "usage: $0 manifest <relay archive name>" >&2; exit 2; }
    [[ "$2" =~ ^relay_[0-9]{8}_[0-9]{6}\.tar$ ]] || { echo "bad archive name: $2" >&2; exit 2; }
    [ -f "$MARK" ] && sha256sum -c --quiet "$MARK" || { echo "REFUSED: no valid $MARK (prepare not passed)" >&2; exit 1; }
    RC="logs/data/relay_receipts/$2.receipt"
    [ -f "$RC" ] || { echo "REFUSED: no relay receipt $RC" >&2; exit 1; }
    NA=$(grep -c '^archive ' "$RC" || true); NS=$(grep -c '^sha256 ' "$RC" || true); NV=$(grep -c '^verdict ' "$RC" || true)
    RSHA=$(sed -nE 's/^sha256 ([0-9a-f]{64})$/\1/p' "$RC")
    VSHA=$(sed -nE 's/^verdict IDENTICAL [0-9]+ files, archive ([0-9a-f]{64}), writable on va: 0$/\1/p' "$RC")
    [ "$(sed -n 1p "$RC")" = "archive $2" ] && [ "$NA" = 1 ] && [ "$NS" = 1 ] && [ "$NV" = 1 ] && [ -n "$RSHA" ] \
      && [ "$RSHA" = "$VSHA" ] \
      || { echo "REFUSED: relay receipt $RC is not one IDENTICAL verdict for $2 with matching archive sha256" >&2; exit 1; }
    [ ! -e ".relay_tmp/$2" ] || { echo "REFUSED: relay archive $2 still on tool" >&2; exit 1; }
    SL="logs/_superseded_s03_$TS"; mkdir -p "$SL"
    aside "$SL" logs/data/s03_prepared_manifest_forge.json
    bash scripts/run_cpu.sh s03_14_manifest_tool_final scripts/s03_14_prepared_manifest.py write > /dev/null 2>&1 \
      || { echo "manifest write failed" >&2; exit 1; }
    sha256sum logs/data/s03_prepared_manifest_forge.json
    echo "tool final manifest OK" ;;
  *) echo "usage: $0 prepare | manifest <relay archive name>" >&2; exit 2 ;;
esac
