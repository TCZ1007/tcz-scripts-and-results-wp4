#!/usr/bin/env bash
# wp2-replica s03 (O8 integrity check 1): on tool, `unzip -t` of the whole verified Replica.zip (CRC32 of all entries)
# + sha256 re-computation. Runs ON tool (pushed and started from the local machine). Output:
#   logs/data/s03_unzip_t.log, logs/data/s03_sha256_crosscheck.json
set -uo pipefail
WS=$(cd "$(dirname "$0")/.." && pwd); cd "$WS"
Z=data/_dl/Replica.zip; L=logs/data/s03_unzip_t.log; J=logs/data/s03_sha256_crosscheck.json
EXP=dc18265e213f8281444b768eed76f627bde8c3b925654934f84f78a87990a548
echo "start $(date -Is) host $(hostname) zip $Z $(stat -c %s $Z) B" > $L
unzip -t "$Z" >> $L 2>&1; RC=$?
echo "unzip -t exit $RC $(date -Is)" >> $L
SHA=$(sha256sum "$Z" | cut -d' ' -f1)
NOK=$(grep -c '  OK$' $L); NBAD=$(grep -cE 'testing: .* (bad|error)|CRC error' $L)
SUM=$(grep -E '^No errors detected|errors? detected' $L | tail -1)
python3 - "$J" "$SHA" "$EXP" "$RC" "$NOK" "$NBAD" "$SUM" "$(hostname)" <<'P'
import json, sys, time
j, sha, exp, rc, nok, nbad, summ, hn = sys.argv[1:]
d = {"host": hn, "zip": "data/_dl/Replica.zip", "sha256": sha, "expected": exp, "equal": sha == exp,
     "unzip_t_exit": int(rc), "unzip_t_n_ok": int(nok), "unzip_t_n_bad": int(nbad), "unzip_t_summary": summ,
     "unzip_t_ok": int(rc) == 0 and int(nbad) == 0 and summ.startswith("No errors detected"),
     "rule": "O8 integrity check 1 (tool copy is the data source; replaces the two-download cross-check)",
     "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
json.dump(d, open(j, "w"), indent=1)
print(json.dumps(d))
sys.exit(0 if d["equal"] and d["unzip_t_ok"] else 1)
P
PRC=$?
echo "done $(date -Is) verdict_exit $PRC" >> $L
exit $PRC   # C6: 0 iff sha256 = expected and unzip -t ok
