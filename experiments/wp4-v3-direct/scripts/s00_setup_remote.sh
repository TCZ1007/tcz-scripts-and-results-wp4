#!/bin/bash
# s00: create the wp4v3 workspace on tool (root-disk code/records + /data links, tool-layout/README.md), record t0 and
# the before-state of the read-only inputs (wp4, wp4v2, wp2v2, wp1, wp2, va archive, env, nerfstudio). Idempotent. No GPU.
set -euo pipefail
W=/home/ryan/ws/vamr/wp4v3; D=/data/vamr/wp4v3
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
RO=(/home/ryan/ws/vamr/wp4 /data/vamr/wp4 /home/ryan/ws/vamr/wp4v2 /data/vamr/wp4v2 /home/ryan/ws/vamr/wp2v2 /data/vamr/wp2v2
    /home/ryan/ws/vamr/wp1 /data/vamr/wp1 /home/ryan/ws/vamr/wp2 /data/vamr/wp2 /data/vamr-va
    $HOME/miniforge3/envs/nerfstudio_wp2 /home/ryan/ws/vamr/nerfstudio/nerfstudio)
if [ ! -f "$E/s00_readonly_before.txt" ]; then
  { echo "# read-only inputs before s00 work, $(date '+%F %T %Z'); t0 = $(cat $E/s00_t0.txt)"
    for d in "${RO[@]}"; do
      echo "$d: entries $(find -P $d 2>/dev/null | wc -l); newest mtime $(find -P $d -printf '%T+\n' 2>/dev/null | sort | tail -1)"
    done
    echo "## wp4v2 bundle d MANIFEST"; sha256sum /home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214d/MANIFEST.sha256
  } > "$E/s00_readonly_before.txt"
fi
cat "$E/s00_workspace_ls.txt"; cat "$E/s00_readonly_before.txt"
