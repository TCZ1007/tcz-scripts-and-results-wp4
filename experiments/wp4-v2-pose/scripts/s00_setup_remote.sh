#!/bin/bash
# s00: create the wp4v2 workspace on tool (root-disk code/records + /data links), record t0 and the
# before-state of round 1 (wp4/**) for the read-only check. Idempotent. No GPU.
set -euo pipefail
W=/home/ryan/ws/vamr/wp4v2; D=/data/vamr/wp4v2; R1=/home/ryan/ws/vamr/wp4
mkdir -p "$W"/{scripts,logs/env,logs/train,docs,code} "$D"/{data,outputs}
for x in data outputs; do
  if [ -L "$W/$x" ]; then :; elif [ -e "$W/$x" ]; then echo "ERROR: $W/$x exists and is not a link" >&2; exit 1;
  else ln -s "$D/$x" "$W/$x"; fi
done
E=$W/logs/env
[ -f "$E/s00_t0.txt" ] || date '+%F %T %z' > "$E/s00_t0.txt"
{ echo "# s00 workspace check $(date '+%F %T %Z')"; echo "## ls -la $W"; ls -la "$W"
  echo "## readlink"; for x in data outputs; do echo "$x -> $(readlink "$W/$x")"; done
  echo "## ls -la $D"; ls -la "$D"
  echo "## df"; df -h / /data | sed 1d; } > "$E/s00_workspace_ls.txt"
if [ ! -f "$E/s00_wp4_before.txt" ]; then
  { echo "# round-1 wp4/** state before s00 work, $(date '+%F %T %Z')"
    echo "files: $(find -H $R1/code $R1/scripts $R1/logs $R1/docs $R1/data $R1/outputs -type f 2>/dev/null | wc -l)"
    echo "newest mtime (top 5):"; find -H $R1 $R1/data $R1/outputs -type f -printf '%T+ %p\n' 2>/dev/null | sort | tail -5
    echo "sha256 of the bundle tarball + MANIFEST:"; sha256sum $R1/code/wp4_bundle_20261212.tar.gz $R1/code/wp4_bundle/MANIFEST.sha256
  } > "$E/s00_wp4_before.txt"
fi
cat "$E/s00_workspace_ls.txt"; cat "$E/s00_wp4_before.txt"
