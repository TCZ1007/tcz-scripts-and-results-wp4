#!/bin/bash
# s03 (fix), run on tool: extract the v2 bundle (verified tarball) into wp4v2/code/<bundle>, check its MANIFEST; byte copy of
# round 1's bundle into wp4v2/code/wp4_bundle_r1 from round 1's own verified tarball (wp4/** is only read).
set -euo pipefail
B=${1:?bundle name}
C=/home/ryan/ws/vamr/wp4v2/code
R1=/home/ryan/ws/vamr/wp4/code
LOG=/home/ryan/ws/vamr/wp4v2/logs/env/s03_install.txt
mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1
echo "=== $(date '+%F %T %Z') install $B"
cd "$C"
sha256sum -c "$B.tar.gz.sha256"
rm -rf "$C/$B.new" && mkdir "$C/$B.new"
tar -C "$C/$B.new" -xzf "$B.tar.gz"
rm -rf "$C/$B" && mv "$C/$B.new/$B" "$C/$B" && rmdir "$C/$B.new"
(cd "$C/$B" && sha256sum -c --quiet MANIFEST.sha256 && echo "v2 bundle MANIFEST OK ($(wc -l < MANIFEST.sha256) files)")
sha256sum "$C/$B/MANIFEST.sha256" "$C/$B/CODE_VERSION.txt"
if [ ! -d "$C/wp4_bundle_r1" ]; then
  (cd "$R1" && sha256sum -c wp4_bundle_20261212.tar.gz.sha256)
  T=$(mktemp -d -p "$C")
  tar -C "$T" -xzf "$R1/wp4_bundle_20261212.tar.gz"
  mv "$T/wp4_bundle" "$C/wp4_bundle_r1" && rmdir "$T"
  echo "round-1 bundle copied from $R1/wp4_bundle_20261212.tar.gz"
fi
(cd "$C/wp4_bundle_r1" && sha256sum -c --quiet MANIFEST.sha256 && echo "round-1 copy MANIFEST OK ($(wc -l < MANIFEST.sha256) files)")
sha256sum "$C/wp4_bundle_r1/MANIFEST.sha256" "$R1/wp4_bundle/MANIFEST.sha256"
(cd "$R1/wp4_bundle" && sha256sum -c --quiet MANIFEST.sha256 && echo "round-1 live bundle wp4/code/wp4_bundle = its MANIFEST (read only)")
