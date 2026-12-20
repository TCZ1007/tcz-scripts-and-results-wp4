#!/usr/bin/env bash
# s02 (local): upload the overlay of new bundle files + s02 scripts to tool and build the bundle there.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ssh tool 'rm -rf /home/ryan/ws/vamr/wp4v3/code/.s02_overlay && mkdir -p /home/ryan/ws/vamr/wp4v3/code/.s02_overlay'
(cd "$HERE/code/wp4v3_bundle_20261216a" && tar cf - --exclude=__pycache__ .) | ssh tool 'cd /home/ryan/ws/vamr/wp4v3/code/.s02_overlay && tar xf -'
scp -q "$HERE"/scripts/s02_*.sh "$HERE"/scripts/s02_*.py tool:/home/ryan/ws/vamr/wp4v3/scripts/ 2>/dev/null || true
ssh tool 'bash /home/ryan/ws/vamr/wp4v3/scripts/s02_build_bundle.sh'
