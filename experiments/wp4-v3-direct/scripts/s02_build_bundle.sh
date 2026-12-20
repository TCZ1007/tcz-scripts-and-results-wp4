#!/usr/bin/env bash
# s02: build the v3 bundle A on tool from bundle d (read-only) + the uploaded overlay of new files (additions only).
# Usage (on tool): bash s02_build_bundle.sh   (overlay uploaded to wp4v3/code/.s02_overlay/ beforehand; removed after)
set -euo pipefail
WS=/home/ryan/ws/vamr/wp4v3
D=/home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214d
NAME=wp4v3_bundle_20261216a
B=$WS/code/$NAME
OV=$WS/code/.s02_overlay
LOG=$WS/logs/env/s02_build_bundle.txt
{
  echo "# s02 build $NAME  $(date '+%Y-%m-%d %H:%M:%S %Z')"
  (cd $D && sha256sum -c --quiet MANIFEST.sha256) && echo "bundle d sha256sum -c: OK ($(wc -l < $D/MANIFEST.sha256) files)"
  # refuse an overlay that would replace a v2 file (only CODE_VERSION.txt is replaced)
  for f in $(cd $OV && find . -type f | LC_ALL=C sort); do
    if [ "$f" != ./CODE_VERSION.txt ] && grep -q "  $f\$" $D/MANIFEST.sha256; then echo "REFUSED: overlay replaces v2 file $f"; exit 3; fi
  done
  rm -rf "$B"                                  # s02 only: the bundle is rebuilt from scratch until it is final
  mkdir -p "$B"
  (cd $D && tar cf - --exclude=./MANIFEST.sha256 --exclude=./CODE_VERSION.txt .) | (cd $B && tar xf -)
  (cd $B && grep -v '  ./CODE_VERSION.txt$' $D/MANIFEST.sha256 | sha256sum -c --quiet) \
    && echo "copied v2 files byte-identical to bundle d: $(grep -vc '  ./CODE_VERSION.txt$' $D/MANIFEST.sha256)"
  (cd $OV && tar cf - .) | (cd $B && tar xf -)
  find "$B" -name __pycache__ -prune -exec rm -rf {} +
  (cd $B && find . -type f ! -name MANIFEST.sha256 | LC_ALL=C sort | xargs sha256sum > MANIFEST.sha256)
  (cd $B && sha256sum -c --quiet MANIFEST.sha256) && echo "$NAME sha256sum -c: OK ($(wc -l < $B/MANIFEST.sha256) files)"
  echo "new files (not in bundle d):"; (cd $B && awk '{print $2}' MANIFEST.sha256 | while read f; do grep -q "  $f\$" $D/MANIFEST.sha256 || echo "  $f"; done)
  sha256sum $B/MANIFEST.sha256
  rm -rf "$OV"
} 2>&1 | tee $LOG
