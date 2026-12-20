#!/usr/bin/env bash
# s04: build wp4v3_bundle_20261216c on tool = bundle b + the overlay uploaded to wp4v3/code/.s04_overlay_c/ (only files that
# do not exist in bundle b, plus CODE_VERSION.txt); MANIFEST + MANIFEST diff b -> c (must hold only additions + CODE_VERSION).
# Usage (on tool): bash s04_build_bundle_c.sh   -> logs/env/s04_build_bundle_c.txt, logs/env/s04_bundle_b_to_c_manifest_diff.txt
set -euo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216b
C=$WS/code/wp4v3_bundle_20261216c
OV=$WS/code/.s04_overlay_c
LOG=$WS/logs/env/s04_build_bundle_c.txt
DIFF=$WS/logs/env/s04_bundle_b_to_c_manifest_diff.txt
{
  echo "# s04 build wp4v3_bundle_20261216c  $(date '+%Y-%m-%d %H:%M:%S %Z')"
  [ -e "$C" ] && { echo "REFUSED: $C exists"; exit 3; }
  [ "$(sha256sum $B/MANIFEST.sha256 | cut -c1-64)" = 943064c5f3c739d192aa6a0f61b1b2e4913afee98064e13642b416f3aef46faa ] || { echo "bundle b MANIFEST sha differs"; exit 3; }
  (cd $B && sha256sum -c --quiet MANIFEST.sha256) && echo "bundle b sha256sum -c: OK ($(wc -l < $B/MANIFEST.sha256) files)"
  [ -z "$(find $OV -type l -o -name __pycache__)" ] || { echo "REFUSED: symlink or __pycache__ in the overlay"; exit 3; }
  for f in $(cd $OV && find . -type f | LC_ALL=C sort); do
    [ "$f" = ./CODE_VERSION.txt ] && continue
    [ -e "$B/$f" ] && { echo "REFUSED: overlay file $f exists in bundle b (only additions allowed)"; exit 3; }
  done
  [ -f $OV/CODE_VERSION.txt ] || { echo "REFUSED: no CODE_VERSION.txt in the overlay"; exit 3; }
  mkdir -p "$C"
  (cd $B && tar cf - --exclude=./MANIFEST.sha256 .) | (cd $C && tar xf -)
  (cd $OV && tar cf - .) | (cd $C && tar xf -)
  find "$C" -name __pycache__ -prune -exec rm -rf {} +
  (cd $C && find . -type f ! -name MANIFEST.sha256 | LC_ALL=C sort | xargs sha256sum > MANIFEST.sha256)
  (cd $C && sha256sum -c --quiet MANIFEST.sha256) && echo "wp4v3_bundle_20261216c sha256sum -c: OK ($(wc -l < $C/MANIFEST.sha256) files)"
  diff $B/MANIFEST.sha256 $C/MANIFEST.sha256 > $DIFF || true
  echo "MANIFEST diff b -> c ($DIFF):"; cat $DIFF
  REMOVED=$(LC_ALL=C comm -23 <(awk '{print $2}' $B/MANIFEST.sha256 | LC_ALL=C sort) <(awk '{print $2}' $C/MANIFEST.sha256 | LC_ALL=C sort) | wc -l)
  ADDED=$(LC_ALL=C comm -13 <(awk '{print $2}' $B/MANIFEST.sha256 | LC_ALL=C sort) <(awk '{print $2}' $C/MANIFEST.sha256 | LC_ALL=C sort) | wc -l)
  CHANGED=$(join -j 2 <(sort -k2 $B/MANIFEST.sha256) <(sort -k2 $C/MANIFEST.sha256) | awk '$2 != $3 {print $1}' | LC_ALL=C sort | tr '\n' ' ')
  echo "removed files: $REMOVED; added files: $ADDED; changed files: $CHANGED"
  [ "$REMOVED" = 0 ] && [ "$CHANGED" = "./CODE_VERSION.txt " ] && echo "diff = additions + CODE_VERSION.txt only: OK" || { echo "diff NOT limited to additions + CODE_VERSION.txt"; exit 4; }
  sha256sum $C/MANIFEST.sha256
  rm -rf "$OV"
} 2>&1 | tee $LOG
