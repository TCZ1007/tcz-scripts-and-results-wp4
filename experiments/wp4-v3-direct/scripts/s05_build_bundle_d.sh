#!/usr/bin/env bash
# s05 (O9): build wp4v3_bundle_20261216d on tool = bundle c + the overlay in wp4v3/code/.s05_overlay_d/ (exactly
# robust3dgs/v3/pmap_inner.py (replaced), tests/test_v3_pmap_cwd.py (new), CODE_VERSION.txt (replaced));
# MANIFEST + MANIFEST diff c -> d (must hold exactly these three entries).
# Usage (on tool): bash s05_build_bundle_d.sh   -> logs/env/s05_build_bundle_d.txt, logs/env/s05_bundle_c_to_d_manifest_diff.txt
set -euo pipefail
WS=/home/ryan/ws/vamr/wp4v3
C=$WS/code/wp4v3_bundle_20261216c
D=$WS/code/wp4v3_bundle_20261216d
OV=$WS/code/.s05_overlay_d
LOG=$WS/logs/env/s05_build_bundle_d.txt
DIFF=$WS/logs/env/s05_bundle_c_to_d_manifest_diff.txt
WANT="./CODE_VERSION.txt ./Towards_Robuster_3DGS/robust3dgs/v3/pmap_inner.py ./Towards_Robuster_3DGS/tests/test_v3_pmap_cwd.py"
{
  echo "# s05 build wp4v3_bundle_20261216d  $(date '+%Y-%m-%d %H:%M:%S %Z')"
  [ -e "$D" ] && { echo "REFUSED: $D exists"; exit 3; }
  [ "$(sha256sum $C/MANIFEST.sha256 | cut -c1-64)" = 4bbedb8a641c5e8f62eea6bebb359ddf893f6446a955d040e86a10d8abfd341b ] || { echo "bundle c MANIFEST sha differs"; exit 3; }
  (cd $C && sha256sum -c --quiet MANIFEST.sha256) && echo "bundle c sha256sum -c: OK ($(wc -l < $C/MANIFEST.sha256) files)"
  [ -z "$(find $OV -type l -o -name __pycache__)" ] || { echo "REFUSED: symlink or __pycache__ in the overlay"; exit 3; }
  OVF=$(cd $OV && find . -type f | LC_ALL=C sort | tr '\n' ' ')
  [ "$OVF" = "$WANT " ] || { echo "REFUSED: overlay files '$OVF' != '$WANT '"; exit 3; }
  mkdir -p "$D"
  (cd $C && tar cf - --exclude=./MANIFEST.sha256 .) | (cd $D && tar xf -)
  chmod -R u+w "$D"
  (cd $OV && tar cf - .) | (cd $D && tar xf -)
  find "$D" -name __pycache__ -prune -exec rm -rf {} +
  (cd $D && find . -type f ! -name MANIFEST.sha256 | LC_ALL=C sort | xargs sha256sum > MANIFEST.sha256)
  (cd $D && sha256sum -c --quiet MANIFEST.sha256) && echo "wp4v3_bundle_20261216d sha256sum -c: OK ($(wc -l < $D/MANIFEST.sha256) files)"
  diff $C/MANIFEST.sha256 $D/MANIFEST.sha256 > $DIFF || true
  echo "MANIFEST diff c -> d ($DIFF):"; cat $DIFF
  REMOVED=$(LC_ALL=C comm -23 <(awk '{print $2}' $C/MANIFEST.sha256 | LC_ALL=C sort) <(awk '{print $2}' $D/MANIFEST.sha256 | LC_ALL=C sort) | tr '\n' ' ')
  ADDED=$(LC_ALL=C comm -13 <(awk '{print $2}' $C/MANIFEST.sha256 | LC_ALL=C sort) <(awk '{print $2}' $D/MANIFEST.sha256 | LC_ALL=C sort) | tr '\n' ' ')
  CHANGED=$(LC_ALL=C join -j 2 <(LC_ALL=C sort -k2 $C/MANIFEST.sha256) <(LC_ALL=C sort -k2 $D/MANIFEST.sha256) | awk '$2 != $3 {print $1}' | LC_ALL=C sort | tr '\n' ' ')
  echo "removed: [$REMOVED]; added: [$ADDED]; changed: [$CHANGED]"
  [ -z "$REMOVED" ] && [ "$ADDED" = "./Towards_Robuster_3DGS/tests/test_v3_pmap_cwd.py " ] && \
    [ "$CHANGED" = "./CODE_VERSION.txt ./Towards_Robuster_3DGS/robust3dgs/v3/pmap_inner.py " ] && echo "diff = the three allowed entries only: OK" \
    || { echo "diff NOT limited to the three allowed entries"; exit 4; }
  echo "check_access.py c vs d: $(sha256sum $C/Towards_Robuster_3DGS/robust3dgs/v3/check_access.py | cut -c1-16) $(sha256sum $D/Towards_Robuster_3DGS/robust3dgs/v3/check_access.py | cut -c1-16)"
  chmod -R a-w "$D"
  sha256sum $D/MANIFEST.sha256
  rm -rf "$OV"
} 2>&1 | tee $LOG
