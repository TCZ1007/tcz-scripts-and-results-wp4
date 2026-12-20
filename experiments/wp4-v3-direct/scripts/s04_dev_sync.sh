#!/usr/bin/env bash
# s04 (local, development only): copy bundle b + the local bundle c overlay into tool wp4v3/outputs/s04_dev/tree
# (scratch tree for iterating tests; the official bundle c is built later by s04_build_bundle_c.sh from a fresh overlay).
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ssh tool 'set -e; D=/home/ryan/ws/vamr/wp4v3/outputs/s04_dev; rm -rf $D/tree; mkdir -p $D/tree;
  (cd /home/ryan/ws/vamr/wp4v3/code/wp4v3_bundle_20261216b && tar cf - --exclude=./MANIFEST.sha256 .) | (cd $D/tree && tar xf -)'
(cd "$HERE/code/wp4v3_bundle_20261216c" && tar cf - --exclude=__pycache__ .) | ssh tool 'cd /home/ryan/ws/vamr/wp4v3/outputs/s04_dev/tree && tar xf -'
scp -q "$HERE"/scripts/s04_*.sh "$HERE"/scripts/s04_*.py tool:/home/ryan/ws/vamr/wp4v3/scripts/ 2>/dev/null || true
echo "dev tree synced"
