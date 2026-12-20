#!/usr/bin/env bash
# s04 (local): upload the bundle c overlay (code/wp4v3_bundle_20261216c, new files + CODE_VERSION.txt) to tool
# wp4v3/code/.s04_overlay_c and the s04 scripts to wp4v3/scripts, then build bundle c on tool (s04_build_bundle_c.sh).
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ssh tool 'test ! -e /home/ryan/ws/vamr/wp4v3/code/.s04_overlay_c && mkdir -p /home/ryan/ws/vamr/wp4v3/code/.s04_overlay_c' \
  || { echo "overlay folder exists on tool: inspect it first"; exit 3; }
(cd "$HERE/code/wp4v3_bundle_20261216c" && tar cf - --exclude=__pycache__ .) | ssh tool 'cd /home/ryan/ws/vamr/wp4v3/code/.s04_overlay_c && tar xf -'
scp -q "$HERE"/scripts/s04_*.sh "$HERE"/scripts/s04_*.py tool:/home/ryan/ws/vamr/wp4v3/scripts/
ssh tool 'bash /home/ryan/ws/vamr/wp4v3/scripts/s04_build_bundle_c.sh'
