#!/bin/bash
# Rule 23.22: download the nine new TUM sequences, each into its own new folder (CPU and network only).
#   bash threshold_new_scenes_download.sh        (WSL)
ROOT=~/wp4v4p/thr_new; mkdir -p $ROOT/dl
export ROOT
printf '%s\n' "3 cabinet" "3 structure_texture_near" "1 plant" "1 room" "1 teddy" "3 teddy" "2 dishes" "2 desk" "2 xyz" |
  xargs -P 3 -L 1 bash -c 'f=$0; n=$1; d=fr${f}_$n; t=$ROOT/dl/$d; mkdir -p $t
    if [ -s $t/a.sha256 ]; then echo "$(date +%T) have $d"; exit; fi
    curl -sS -L --fail --retry 5 --retry-delay 5 -C - -o $t/a.tgz https://cvg.cit.tum.de/rgbd/dataset/freiburg$f/rgbd_dataset_freiburg${f}_$n.tgz || { echo "$(date +%T) FAILED $d"; exit; }
    (cd $t && sha256sum a.tgz > a.sha256); echo "$(date +%T) done $d $(stat -c %s $t/a.tgz) bytes"'
echo "$(date +%T) download finished"
