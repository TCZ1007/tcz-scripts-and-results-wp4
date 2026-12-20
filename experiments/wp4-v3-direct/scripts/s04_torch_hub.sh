#!/usr/bin/env bash
# s04: read-only torch hub cache for P-map: copy of ~/.cache/torch/hub/checkpoints/alexnet-owt-7be5be79.pth (ImageNet
# AlexNet weights that torchmetrics' LPIPS - built inside splatfacto's model - loads at model construction; outside the
# sandbox it comes from the host's TORCH_HOME). sha256 must equal the source and start with the file name's hash prefix
# (torchvision's check_hash rule). Manifest wp4v3/TORCH_HUB_MANIFEST.json; copy made read-only.
# Usage (on tool): bash s04_torch_hub.sh -> logs/env/s04_torch_hub.txt
set -euo pipefail
WS=/home/ryan/ws/vamr/wp4v3
F=alexnet-owt-7be5be79.pth
SRC=$HOME/.cache/torch/hub/checkpoints/$F
DST=$WS/.torch_hub
LOG=$WS/logs/env/s04_torch_hub.txt
{
  echo "# s04 torch hub copy  $(date '+%Y-%m-%d %H:%M:%S %Z')"
  [ -e "$DST" ] && { echo "REFUSED: $DST exists"; exit 3; }
  ls -la --time-style=full-iso "$SRC"
  mkdir -p "$DST/hub/checkpoints"
  cp -p "$SRC" "$DST/hub/checkpoints/$F"
  S1=$(sha256sum "$SRC" | cut -c1-64); S2=$(sha256sum "$DST/hub/checkpoints/$F" | cut -c1-64)
  echo "source $S1"; echo "copy   $S2"
  [ "$S1" = "$S2" ] && [ "${S2:0:8}" = 7be5be79 ] || { echo "sha256 mismatch"; exit 4; }
  printf '{\n "source": "%s",\n "copy": "%s",\n "n_files": 1,\n "files_sha256": {"hub/checkpoints/%s": "%s"},\n "verified": true,\n "rule": "byte copy, sha256 equal to the source and to the torchvision file-name prefix 7be5be79; read by torchmetrics LPIPS (alexnet) at model construction",\n "created": "%s"\n}\n' \
    "$SRC" "$DST/hub/checkpoints/$F" "$F" "$S2" "$(date +%Y-%m-%dT%H:%M:%S%z)" > $WS/TORCH_HUB_MANIFEST.json
  find "$DST" -type f -exec chmod 0444 {} + ; find "$DST" -type d -exec chmod 0555 {} +
  chmod 0444 $WS/TORCH_HUB_MANIFEST.json
  cat $WS/TORCH_HUB_MANIFEST.json; sha256sum $WS/TORCH_HUB_MANIFEST.json
  ls -la --time-style=full-iso "$SRC"
} 2>&1 | tee $LOG
