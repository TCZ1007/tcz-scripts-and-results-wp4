#!/bin/bash
# Rule 23.22 runner (WSL, CPU only, lowest priority).  Order: control must pass before "decide" is started.
#   bash threshold_new_scenes_run.sh control             desk and office again from the raw recordings, compared with the final experiment
#   bash threshold_new_scenes_run.sh match  [processes]  the nine new sequences: frames, gap matches, loop matches (3 threads each; no decision)
#   bash threshold_new_scenes_run.sh decide [processes]  9 sequences x 3 seeds, 1 thread each
source "$(dirname "$0")/envr.sh"
export THR_CV5=~/wp4v4p/thr_new/cv5   # pip install --no-deps --target $THR_CV5 opencv-python-headless==5.1.0.95
export CUDA_VISIBLE_DEVICES="" ROOT=~/wp4v4p/thr_new HERE=$(cd "$(dirname "$0")"; pwd)
export T="nice -n 19 $PY -I $HERE/threshold_new_scenes.py $WP4V4P_BUNDLE" OUT PKG
threads() { export OMP_NUM_THREADS=$1 OPENBLAS_NUM_THREADS=$1 MKL_NUM_THREADS=$1; }
SEQ="fr1_room fr1 11
fr2_desk fr2 21
fr3_teddy fr3 31
fr1_plant fr1 12
fr2_xyz fr2 22
fr3_cabinet fr3 32
fr1_teddy fr1 13
fr2_dishes fr2 23
fr3_structure_texture_near fr3 33"
control_match() {  # scene, scene id, step, raw folder
  d=$ROOT/ctl_$1; rm -rf $d; mkdir -p $d; $T list $4 $d $3 && $T prep $4 $d $1 && $T match $d ctl_$1 $2
}
control_seed() {   # scene, scene id, seed
  d=$ROOT/ctl_$1; [ -s $d/done_k$3 ] || { $T decide $d ctl_$1 $2 $3 && touch $d/done_k$3; }; $T control $d $PKG/$1/$1_clean/train $OUT/$1/traj/$1_clean_k${3}_e1s $3
}
new_match() {      # name, camera, scene id
  d=$ROOT/seq/$1; a=$ROOT/dl/$1; [ -s $d/loop_matches.npz ] && { echo "have $1"; return; }
  rm -rf $d $a/raw; mkdir -p $d $a/raw; f=${2#fr}; s=rgbd_dataset_freiburg${f}_${1#fr?_}
  X="nice -n 19 tar -xzf $a/a.tgz -C $a/raw --no-same-owner --no-same-permissions"
  $X $s/rgb.txt $s/depth.txt $s/groundtruth.txt && $T list $a/raw/$s $d && $X -T $d/members.txt && $T prep $a/raw/$s $d $2 && rm -rf $a/raw && $T match $d $1 $3
}
export -f control_seed new_match
case "$1" in
  control)
    threads 4; control_match fr1 1 2 ~/ext/raw/rgbd_dataset_freiburg1_desk > $ROOT/ctl_fr1.log 2>&1 &
    control_match fr3 3 10 ~/Towards_Robuster_3DGS/data/raw/tum/rgbd_dataset_freiburg3_long_office_household > $ROOT/ctl_fr3.log 2>&1 &
    wait; threads 1
    printf '%s\n' "fr1 1 4" "fr1 1 5" "fr1 1 6" "fr3 3 4" "fr3 3 5" "fr3 3 6" | xargs -P 6 -L 1 bash -c 'control_seed $0 $1 $2 2>&1 | tee $ROOT/ctl_$0_k$2.log' ;;
  match)
    threads 3; echo "$SEQ" | xargs -P ${2:-2} -L 1 bash -c 'new_match $0 $1 $2 > $ROOT/seq_$0.log 2>&1; echo "$(date +%T) $(tail -1 $ROOT/seq_$0.log)"' ;;
  decide)
    threads 1; echo "$SEQ" | while read n c i; do for k in 4 5 6; do echo "$n $i $k"; done; done |
      xargs -P ${2:-6} -L 1 bash -c 'd=$ROOT/seq/$0; [ -s $d/done_k$2 ] || { $T decide $d $0 $1 $2 > $ROOT/seq_$0_k$2.log 2>&1 && touch $d/done_k$2; }; echo "$(date +%T) $0 k$2: $(tail -1 $ROOT/seq_$0_k$2.log | cut -c1-60)"' ;;
esac
echo "$(date +%T) $1 finished"
