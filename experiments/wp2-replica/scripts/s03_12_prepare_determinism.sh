#!/usr/bin/env bash
# wp2-replica s03 (DECISIONS O8 integrity check 3; S03-3): run s03_10_prepare_replica.py a SECOND time for both scenes in a
# throw-away workspace <ws>/.det_ws (byte-identical copy of scripts/, data/raw -> the same read-only extraction) and compare
# with the production products in <ws>/data/<scene>/: every file of frames/ and raw_tum/ byte for byte; split.json,
# views.json, prepare.json, split.lock.json after dropping created/host/scripts_sha256 and the sha256 of files that only
# differ by those fields. ON tool, after the production prepare. -> logs/data/s03_prepare_determinism.json; exit 0 iff equal.
set -uo pipefail
WS=$(cd "$(dirname "$0")/.." && pwd); cd "$WS" || exit 2
D="$WS/.det_ws"
[ ! -e "$D" ] || { echo "$D exists"; exit 2; }
mkdir -p "$D/data" "$D/logs/data" "$D/logs/env"
cp -a scripts "$D/scripts"; rm -rf "$D/scripts/__pycache__" "$D/scripts/tests/__pycache__"
ln -s "$WS/data/raw" "$D/data/raw"
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate nerfstudio_wp2 || exit 2
export CUDA_VISIBLE_DEVICES=""
for s in room0 office0; do python "$D/scripts/s03_10_prepare_replica.py" $s </dev/null || { echo "second prepare failed $s"; exit 1; }; done
python - "$WS" "$D" <<'P'
import hashlib, json, os, sys, time
ws, d = sys.argv[1:]
def sha(p):
    h = hashlib.sha256(); h.update(open(p, "rb").read()); return h.hexdigest()
DROP = {"created", "host", "scripts_sha256"}
def norm(o):
    if isinstance(o, dict):
        return {k: norm(v) for k, v in o.items() if k not in DROP and k != "split_lock_sha256"}
    if isinstance(o, list):
        return [norm(x) for x in o]
    return o
res = {"rule": "O8 check 3: second prepare run vs production, files byte-equal; JSON equal without created/host/"
               "scripts_sha256/split_lock_sha256; split.lock files compared for split.json-independent entries",
       "scenes": {}, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
ok_all = True
for s in ("room0", "office0"):
    A, B = os.path.join(ws, "data", s), os.path.join(d, "data", s)
    r = {}
    for sub in ("frames", "raw_tum"):
        la = sorted(os.path.relpath(os.path.join(dp, f), A) for dp, _, fs in os.walk(os.path.join(A, sub)) for f in fs)
        lb = sorted(os.path.relpath(os.path.join(dp, f), B) for dp, _, fs in os.walk(os.path.join(B, sub)) for f in fs)
        ma = [(p, sha(os.path.join(A, p))) for p in la]
        mb = [(p, sha(os.path.join(B, p))) for p in lb]
        r[sub] = {"n_files": len(la), "equal": ma == mb,
                  "manifest_sha256": hashlib.sha256(json.dumps(ma).encode()).hexdigest()}
    for f in ("split.json", "views.json", "prepare.json"):
        r[f] = norm(json.load(open(os.path.join(A, f)))) == norm(json.load(open(os.path.join(B, f))))
    r["SPLIT_v2.txt"] = sha(os.path.join(A, "SPLIT_v2.txt")) == sha(os.path.join(B, "SPLIT_v2.txt"))
    la_, lb_ = json.load(open(os.path.join(A, "split.lock.json"))), json.load(open(os.path.join(B, "split.lock.json")))
    r["split.lock.json"] = la_["files"].get("SPLIT_v2.txt") == lb_["files"].get("SPLIT_v2.txt")
    r["ok"] = all(v["equal"] if isinstance(v, dict) else v for v in r.values())
    ok_all = ok_all and r["ok"]
    res["scenes"][s] = r
res["ok"] = ok_all
json.dump(res, open(os.path.join(ws, "logs", "data", "s03_prepare_determinism.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
sys.exit(0 if ok_all else 1)
P
rc=$?
chmod -R u+w "$D"; rm -rf "$D"
exit $rc
