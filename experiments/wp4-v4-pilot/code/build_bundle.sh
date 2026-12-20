#!/bin/bash
# Assemble the pilot's code bundle inside WSL (section 9 of FROZEN_RULES_v4_pose.md):
#   round-3 bundle d, converted to LF (the Windows checkout has CRLF; bundle d's manifest was computed on LF files) and
#   checked against its own MANIFEST.sha256, plus the pilot overlay (experiments/wp4-v4-pilot/code/overlay), whose files
#   replace or add to bundle d's.  Writes MANIFEST.sha256 (all files) and CODE_VERSION.txt (base, overlay list, diff).
#
#   bash build_bundle.sh <bundle name>          e.g. wp4v4p_bundle_20261220a  ->  ~/wp4v4p/code/<bundle name>
#
# The finished bundle is made read-only.  An existing bundle of the same name is never overwritten.
set -euo pipefail
NAME=${1:?usage: build_bundle.sh <bundle name>}
REPO="/mnt/f/ETH/Vision Algorithm/scripts-and-results"
SRC="$REPO/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d"
OVL="$REPO/experiments/wp4-v4-pilot/code/overlay"
DEST="$HOME/wp4v4p/code/$NAME"

if [ -e "$DEST" ]; then echo "refused: $DEST exists" >&2; exit 1; fi
mkdir -p "$DEST"
cp -r "$SRC/." "$DEST/"
find "$DEST" -type f -exec sed -i 's/\r$//' {} +
if ! (cd "$DEST" && sha256sum -c --quiet MANIFEST.sha256); then
  echo "FAIL: the LF copy of bundle d does not match its MANIFEST.sha256" >&2; exit 1
fi
mv "$DEST/MANIFEST.sha256" "$DEST/MANIFEST_bundle_d.sha256"
mv "$DEST/CODE_VERSION.txt" "$DEST/CODE_VERSION_bundle_d.txt"

changed=(); added=()
if [ -d "$OVL" ]; then
  while IFS= read -r -d '' f; do
    rel="${f#"$OVL"/}"
    if [ -e "$DEST/$rel" ]; then changed+=("$rel"); else added+=("$rel"); fi
    mkdir -p "$DEST/$(dirname "$rel")"
    tr -d '\r' < "$f" > "$DEST/$rel"
  done < <(find "$OVL" -type f -print0 | sort -z)
fi

{
  echo "bundle: $NAME (WP4 round-4 pilot, built $(date '+%Y-%m-%d %H:%M %Z') in WSL by build_bundle.sh)"
  echo "based on: wp4v3_bundle_20261216d (round 3), LF copy checked against its MANIFEST.sha256 (kept as MANIFEST_bundle_d.sha256)"
  echo "overlay: experiments/wp4-v4-pilot/code/overlay (git $(cd "$REPO" && git rev-parse --short HEAD 2>/dev/null || echo unknown))"
  echo "changed against bundle d (${#changed[@]}):"; for r in "${changed[@]}"; do echo "  $r"; done
  echo "added (${#added[@]}):"; for r in "${added[@]}"; do echo "  $r"; done
  echo "env: conda r3dgs-sfw (local WSL); use: PYTHONPATH=<bundle>/Towards_Robuster_3DGS PYTHONDONTWRITEBYTECODE=1"
} > "$DEST/CODE_VERSION.txt"

(cd "$DEST" && find . -type f ! -name MANIFEST.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFEST.sha256)
chmod -R a-w "$DEST"
echo "built $DEST: ${#changed[@]} changed, ${#added[@]} added, $(wc -l < "$DEST/MANIFEST.sha256") files in MANIFEST.sha256"
