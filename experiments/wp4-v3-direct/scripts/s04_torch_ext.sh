#!/usr/bin/env bash
# s04 (O6): copy of the existing gsplat JIT build wp2/.torch_extensions/gsplat_cuda to wp4v3/.torch_extensions/gsplat_cuda,
# verified file by file (sha256 against the original, which is only read); no recompile; manifest
# wp4v3/TORCH_EXT_MANIFEST.json {source, files_sha256, verified}; the copy is made read-only.
# Usage (on tool): bash s04_torch_ext.sh   -> logs/env/s04_torch_ext.txt
set -euo pipefail
WS=/home/ryan/ws/vamr/wp4v3
SRC=/home/ryan/ws/vamr/wp2/.torch_extensions
DST=$WS/.torch_extensions
LOG=$WS/logs/env/s04_torch_ext.txt
{
  echo "# s04 O6 torch extension copy  $(date '+%Y-%m-%d %H:%M:%S %Z')"
  [ -e "$DST" ] && { echo "REFUSED: $DST exists"; exit 3; }
  echo "## source listing (before)"; (cd $SRC && find . -printf '%M %s %TY-%Tm-%Td+%TT %p\n' | LC_ALL=C sort -k5)
  mkdir -p "$DST"
  cp -a "$SRC/gsplat_cuda" "$DST/gsplat_cuda"
  rm -f "$DST/gsplat_cuda/lock"
  source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
  python - "$SRC" "$DST" "$WS/TORCH_EXT_MANIFEST.json" <<'PY'
import hashlib, json, os, sys, time
src, dst, man = sys.argv[1:]
def files(root):
    out = {}
    for dp, dns, fns in os.walk(root):
        for f in sorted(fns):
            p = os.path.join(dp, f)
            if os.path.islink(p):
                raise SystemExit("symlink %s" % p)
            out[os.path.relpath(p, root)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out
s = {k: v for k, v in files(src).items() if k.startswith("gsplat_cuda/") and k != "gsplat_cuda/lock"}
d = files(dst)
ok = s == d and any(k.endswith(".so") for k in d)
doc = {"source": src + "/gsplat_cuda", "copy": dst + "/gsplat_cuda", "n_files": len(d), "files_sha256": d,
       "verified": ok, "rule": "O6: byte copy of the existing build, sha256 file by file equal to the source; no recompile",
       "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
with open(man, "w") as fh:
    json.dump(doc, fh, indent=1)
for k in sorted(d):
    print(d[k], k, "OK" if s.get(k) == d[k] else "DIFFERS")
print("files source %d copy %d, equal %s" % (len(s), len(d), ok))
sys.exit(0 if ok else 4)
PY
  find "$DST" -type f -exec chmod 0444 {} + ; find "$DST" -type d -exec chmod 0555 {} +
  chmod 0444 $WS/TORCH_EXT_MANIFEST.json
  sha256sum $WS/TORCH_EXT_MANIFEST.json
  echo "## source listing (after)"; (cd $SRC && find . -printf '%M %s %TY-%Tm-%Td+%TT %p\n' | LC_ALL=C sort -k5)
} 2>&1 | tee $LOG
