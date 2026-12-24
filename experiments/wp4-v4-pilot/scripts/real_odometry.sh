#!/bin/bash
# Rule 23.29 runner (WSL, CPU only, lowest priority, the last eight cores).  The rule must be committed before this is started.
#   bash real_odometry.sh <file that sets the environment> [processes]
# Unpacks one stored archive per process, runs the odometry on it, removes the unpacked copy; then measurements of three fr2 recordings, decisions, table.
source "${1:?usage: real_odometry.sh <env file> [processes]}" wp4v4p_bundle_20261223s
set -uo pipefail
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 THR_CV5=~/wp4v4p/thr_new/cv5
export N=${2:-8} ROOT=~/wp4v4p/odometry HERE=$(cd "$(dirname "$0")"; pwd) B=$HOME/wp4v4p/code/wp4v4p_bundle_20261223s PY
export LOW="nice -n 19 taskset -c 16-23" O3D=~/miniforge3/envs/wp2-replica-cpu/bin/python
mkdir -p "$ROOT/raw" "$ROOT/odo"
one() {
  n=$1; [ -s "$ROOT/odo/$n.npz" ] && { [ "$n" != fr2_desk ] && [ "$n" != fr2_xyz ] && [ "$n" != fr2_dishes ] || [ -s "$ROOT/meas/$n/edges_k6.npz" ]; } && return
  a=~/wp4v4p/thr_new/dl/$n/a.tgz; [ -s "$a" ] || a=~/wp4v4p/thr_heldout/dl/$n/a.tgz
  if [ "$n" != desk ] && [ "$n" != office ]; then
    rm -rf "$ROOT/raw/$n"; mkdir -p "$ROOT/raw/$n"
    $LOW tar -xzf "$a" -C "$ROOT/raw/$n" --no-same-owner --no-same-permissions || { echo "$(date +%T) FAILED unpacking $n"; return 1; }
  fi
  case $n in fr2_desk|fr2_xyz|fr2_dishes) [ -s "$ROOT/meas/$n/edges_k6.npz" ] || for c in "prep $ROOT $n" "edges $ROOT $n 3"; do
    $LOW "$PY" -I "$HERE/real_odometry.py" "$B" $c 2>&1 | grep -v '^ *$' | tail -1; done ;; esac
  $LOW "$O3D" -I "$HERE/real_odometry.py" "$B" odo "$ROOT" $n 2>&1 | grep -v '^ *$' | tail -2
  [ -s "$ROOT/odo/$n.npz" ] && rm -rf "$ROOT/raw/$n"; echo "$(date +%T) $n done"
}
export -f one
# the longest first, so that the processes end at about the same time
echo fr2_xyz fr2_desk fr2_dishes fr2_rpy fr2_flowerbouquet fr2_coke office fr3_teddy fr3_nostructure_texture_near_withloop fr1_teddy fr1_room fr1_floor fr3_cabinet fr1_plant \
  fr3_structure_texture_near fr3_large_cabinet fr3_structure_texture_far fr1_360 fr1_desk2 desk | tr ' ' '\n' | xargs -P "$N" -I{} bash -c 'one {}'
[ "$(ls "$ROOT"/odo/*.npz | wc -l)" = 20 ] || { echo "STOP: only $(ls "$ROOT"/odo/*.npz | wc -l) of 20 recordings have an odometry"; exit 1; }
$LOW "$PY" -I "$HERE/real_odometry.py" "$B" decide "$ROOT" "$N" || { echo "STOP: decide failed"; exit 1; }
$LOW "$PY" -I "$HERE/real_odometry.py" "$B" show "$ROOT" | tee "$ROOT/show.txt"
echo "$(date +%T) real_odometry finished"
