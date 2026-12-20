#!/bin/bash
# s00: read-only check that the round-1 bundle on tool equals its manifest, plus the local copy's tarball sha256
# (compared by hand in SOURCE_FACTS.md).  Writes wp4v2/logs/env/s00_bundle_check.txt.
set -uo pipefail
O=/home/ryan/ws/vamr/wp4v2/logs/env/s00_bundle_check.txt
{ date '+%F %T %Z'
  cd /home/ryan/ws/vamr/wp4/code/wp4_bundle || exit 1
  echo "## sha256sum -c MANIFEST.sha256 (wp4/code/wp4_bundle, read only)"
  sha256sum -c --quiet MANIFEST.sha256 && echo "MANIFEST OK ($(wc -l < MANIFEST.sha256) files)"
  sha256sum MANIFEST.sha256 CODE_VERSION.txt ../wp4_bundle_20261212.tar.gz
  echo "## nerfstudio (env nerfstudio_wp2, editable)"; git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio rev-parse HEAD
  echo "dirty files: $(git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio status --porcelain | wc -l)"
  ls -d ~/miniforge3/envs/nerfstudio_wp2/lib/python3.8/site-packages/gsplat-*.dist-info
  echo "## cv2 SIFT"; ~/miniforge3/envs/nerfstudio_wp2/bin/python -c "import cv2; print(cv2.__version__, hasattr(cv2, 'SIFT_create'))"
} > "$O" 2>&1; cat "$O"
