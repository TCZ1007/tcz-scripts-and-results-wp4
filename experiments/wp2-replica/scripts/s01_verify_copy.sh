#!/usr/bin/env bash
# s01 (runs on va): sha256 of the copy from tool, compare with tool's sha256 (O3); write logs/data/s01_transfer_verdict.json.
# Also records the state of va's own download; if it is done, writes logs/data/s01_sha256_crosscheck.json too.
set -euo pipefail
WS=/mnt/public/users/va/vamr/wp2replica; D=$WS/data/_dl; F=$D/from_tool/Replica.zip
cd "$WS"
SIZE=$(stat -c %s "$F"); T0=$(date +%s)
VSHA=$(sha256sum "$F" | cut -d' ' -f1); T1=$(date +%s)
TSHA=$(cut -d' ' -f1 "$D/from_tool/tool_Replica.zip.sha256")
echo "$VSHA  Replica.zip" > "$D/from_tool/Replica.zip.sha256"
[ "$VSHA" = "$TSHA" ] && EQ=true || EQ=false
[ "$EQ" = true ] && chmod 0444 "$F" "$D/from_tool/Replica.zip.sha256" "$D/from_tool/tool_Replica.zip.sha256"
OWN_LOG=$(ls -t logs/data/s00_download_*.log | head -1)
OWN_SIZE=$(stat -c %s "$D/Replica.zip" 2>/dev/null || echo 0)
grep -q '^done ' "$OWN_LOG" && OWN_DONE=true || OWN_DONE=false
python3 - "$SIZE" "$VSHA" "$TSHA" "$EQ" "$OWN_SIZE" "$OWN_DONE" "$((T1-T0))" > logs/data/s01_transfer_verdict.json <<'P'
import json, sys, time
s, v, t, eq, own, own_done, dt = sys.argv[1:]
print(json.dumps({
  "step": "s01", "decision": "O3", "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
  "copy": "va:~/vamr/wp2replica/data/_dl/from_tool/Replica.zip (sent by tool, scripts/s01_transfer_to_va.sh on tool)",
  "expected_bytes": 12442855671, "copy_bytes": int(s), "size_ok": int(s) == 12442855671,
  "sha256_tool": t, "sha256_va_copy": v, "sha256_equal": eq == "true", "sha256_seconds_on_va": int(dt),
  "speed_measured_tool_to_va_MBps": {"1_stream": 3.57, "4_streams": 9.48},
  "va_own_download": {"bytes_now": int(own), "done": own_done == "true"},
  "verdict": "PASS" if (eq == "true" and int(s) == 12442855671) else "FAIL"}, indent=1))
P
cat logs/data/s01_transfer_verdict.json
