#!/usr/bin/env bash
# s03 (plan revision V1): build wp4v3_bundle_20261216b on tool = bundle a + the 3 changed files uploaded to
# wp4v3/code/.s03_overlay_b/ (exp1_explicit.py, test_v3_map_transform.py, CODE_VERSION.txt); MANIFEST diff a -> b.
# Usage (on tool): bash s03_build_bundle_b.sh   -> logs/env/s03_build_bundle_b.txt, logs/env/s03_bundle_a_to_b_manifest_diff.txt
set -euo pipefail
WS=/home/ryan/ws/vamr/wp4v3
A=$WS/code/wp4v3_bundle_20261216a
B=$WS/code/wp4v3_bundle_20261216b
OV=$WS/code/.s03_overlay_b
LOG=$WS/logs/env/s03_build_bundle_b.txt
DIFF=$WS/logs/env/s03_bundle_a_to_b_manifest_diff.txt
ALLOWED="./CODE_VERSION.txt ./Towards_Robuster_3DGS/robust3dgs/v3/exp1_explicit.py ./Towards_Robuster_3DGS/tests/test_v3_map_transform.py"
{
  echo "# s03 build wp4v3_bundle_20261216b  $(date '+%Y-%m-%d %H:%M:%S %Z')"
  [ -e "$B" ] && { echo "REFUSED: $B exists"; exit 3; }
  [ "$(sha256sum $A/MANIFEST.sha256 | cut -c1-64)" = a255c940682fad931fc3be724828c990a8f35ecc19c3131e3b0f3768c54134bc ] || { echo "bundle a MANIFEST sha differs"; exit 3; }
  (cd $A && sha256sum -c --quiet MANIFEST.sha256) && echo "bundle a sha256sum -c: OK ($(wc -l < $A/MANIFEST.sha256) files)"
  for f in $(cd $OV && find . -type f | LC_ALL=C sort); do
    case " $ALLOWED " in *" $f "*) ;; *) echo "REFUSED: overlay file $f not in the allowed list"; exit 3;; esac
  done
  mkdir -p "$B"
  (cd $A && tar cf - --exclude=./MANIFEST.sha256 .) | (cd $B && tar xf -)
  (cd $OV && tar cf - .) | (cd $B && tar xf -)
  find "$B" -name __pycache__ -prune -exec rm -rf {} +
  (cd $B && find . -type f ! -name MANIFEST.sha256 | LC_ALL=C sort | xargs sha256sum > MANIFEST.sha256)
  (cd $B && sha256sum -c --quiet MANIFEST.sha256) && echo "wp4v3_bundle_20261216b sha256sum -c: OK ($(wc -l < $B/MANIFEST.sha256) files)"
  diff $A/MANIFEST.sha256 $B/MANIFEST.sha256 > $DIFF || true
  echo "MANIFEST diff a -> b ($DIFF):"; cat $DIFF
  CH=$(diff <(awk '{print $2}' $A/MANIFEST.sha256) <(awk '{print $2}' $B/MANIFEST.sha256) | wc -l)
  echo "file-list differences (added/removed names): $CH"
  CHANGED=$(join -j 2 <(sort -k2 $A/MANIFEST.sha256) <(sort -k2 $B/MANIFEST.sha256) | awk '$2 != $3 {print $1}' | LC_ALL=C sort | tr '\n' ' ')
  echo "changed files: $CHANGED"
  [ "$CH" = 0 ] && [ "$CHANGED" = "$ALLOWED " ] && echo "diff contains exactly the allowed files: OK" || { echo "diff NOT limited to the allowed files"; exit 4; }
  sha256sum $B/MANIFEST.sha256
  rm -rf "$OV"
} 2>&1 | tee $LOG
