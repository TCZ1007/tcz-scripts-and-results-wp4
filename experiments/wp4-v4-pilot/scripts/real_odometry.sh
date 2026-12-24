#!/bin/bash
# Rule 23.29 runner (WSL, CPU only, lowest priority, the last cores).  The rule must be committed before this is started.
#   bash real_odometry.sh <file that sets the environment> [processes]
# Unpacks the stored archives (about 19 GB, removed at the end), measures the three fr2 recordings with the corrected depth, runs the odometry in
# pieces of 60 pairs, then decisions and table.  Finished steps are skipped when it is started again.
source "${1:?usage: real_odometry.sh <env file> [processes]}" wp4v4p_bundle_20261223s
set -uo pipefail
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 THR_CV5=~/wp4v4p/thr_new/cv5
N=${2:-8}; C=$(getconf _NPROCESSORS_ONLN); export ROOT=~/wp4v4p/odometry HERE=$(cd "$(dirname "$0")"; pwd) B=$HOME/wp4v4p/code/wp4v4p_bundle_20261223s PY N
export LOW="nice -n 19 taskset -c $((C - N))-$((C - 1))"; O3D=~/miniforge3/envs/wp2-replica-cpu/bin/python
mkdir -p "$ROOT/raw" "$ROOT/odo"
NAMES="fr2_desk fr2_xyz fr2_dishes fr2_rpy fr2_flowerbouquet fr2_coke fr3_teddy fr3_nostructure_texture_near_withloop fr1_teddy fr1_room fr1_floor fr3_cabinet fr1_plant
  fr3_structure_texture_near fr3_large_cabinet fr3_structure_texture_far fr1_360 fr1_desk2"
unpack() {
  n=$1; [ -s "$ROOT/odo/$n.npz" ] || [ -e "$ROOT/raw/$n/complete" ] && return
  a=~/wp4v4p/thr_new/dl/$n/a.tgz; [ -s "$a" ] || a=~/wp4v4p/thr_heldout/dl/$n/a.tgz
  rm -rf "$ROOT/raw/$n"; mkdir -p "$ROOT/raw/$n"
  $LOW tar -xzf "$a" -C "$ROOT/raw/$n" --no-same-owner --no-same-permissions && touch "$ROOT/raw/$n/complete" || echo "$(date +%T) FAILED unpacking $n"
}
export -f unpack
echo $NAMES | tr ' ' '\n' | xargs -P 4 -I{} bash -c 'unpack {}'; echo "$(date +%T) unpacked"
for n in fr2_desk fr2_xyz fr2_dishes; do [ -s "$ROOT/meas/$n/edges_k6.npz" ] || for c in "prep $ROOT $n" "edges $ROOT $n $N"; do
  $LOW "$PY" -I "$HERE/real_odometry.py" "$B" $c 2>&1 | grep -v '^ *$' | tail -1; done; done; echo "$(date +%T) measured"
$LOW "$O3D" -I "$HERE/real_odometry.py" "$B" odo "$ROOT" "$N" 2>&1 | grep -v '^ *$'
[ "$(ls "$ROOT"/odo/*.npz | wc -l)" = 20 ] || { echo "STOP: only $(ls "$ROOT"/odo/*.npz | wc -l) of 20 recordings have an odometry"; exit 1; }
rm -rf "$ROOT/raw"
$LOW "$PY" -I "$HERE/real_odometry.py" "$B" decide "$ROOT" "$N" || { echo "STOP: decide failed"; exit 1; }
$LOW "$PY" -I "$HERE/real_odometry.py" "$B" show "$ROOT" | tee "$ROOT/show.txt"
echo "$(date +%T) real_odometry finished"
