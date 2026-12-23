#!/bin/bash
# Rule 23.24 runner (WSL, CPU and network only, lowest priority).  The rule must be committed before this is started.
#   bash threshold_heldout_run.sh fetch      nine archives, each into its own new folder, then frames, images, depth, reference poses
#   bash threshold_heldout_run.sh run        measurements and decisions; starts a sequence as soon as it has been fetched
#   bash threshold_heldout_run.sh summary    <json>
source "$(dirname "$0")/envr.sh"
export THR_CV5=~/wp4v4p/thr_new/cv5   # OpenCV 5.1.0, see rule 23.22
export CUDA_VISIBLE_DEVICES="" ROOT=~/wp4v4p/thr_heldout HERE=$(cd "$(dirname "$0")"; pwd) OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export T="nice -n 19 $PY -I $HERE/threshold_heldout_test.py $WP4V4P_BUNDLE"
SEQ="fr2_rpy 26 7
fr2_coke 24 4
fr3_nostructure_texture_near_withloop 35 4
fr1_360 14 4
fr1_desk2 15 4
fr2_flowerbouquet 25 4
fr3_structure_texture_far 36 4
fr3_large_cabinet 34 4
fr1_floor 16 4"                       # name, scene id (seeds the random streams only), processes
fetch() {
  n=$1; f=${n:2:1}; s=rgbd_dataset_freiburg${f}_${n#fr?_}; a=$ROOT/dl/$n; d=$ROOT/seq/$n; [ -e $d/ready ] && return
  mkdir -p $a
  if [ ! -s $a/a.sha256 ]; then
    curl -sS -L --fail --retry 5 --retry-delay 5 -C - -o $a/a.tgz https://cvg.cit.tum.de/rgbd/dataset/freiburg$f/$s.tgz || { echo "$(date +%T) FAILED download $n"; return; }
    (cd $a && sha256sum a.tgz > a.sha256); echo "$(date +%T) downloaded $n $(stat -c %s $a/a.tgz) bytes"
  fi
  rm -rf $d $a/raw; mkdir -p $d $a/raw
  X="nice -n 19 tar -xzf $a/a.tgz -C $a/raw --no-same-owner --no-same-permissions"
  { $X $s/rgb.txt $s/depth.txt $s/groundtruth.txt && $T list $a/raw/$s $d && $X -T $d/members.txt && $T prep $a/raw/$s $d fr$f && rm -rf $a/raw && touch $d/ready; } > $ROOT/seq_$n.log 2>&1 || touch $d/unusable
  echo "$(date +%T) $n: $(grep -v '^ *$' $ROOT/seq_$n.log | tail -1 | cut -c1-150)"
}
run() {
  d=$ROOT/seq/$1; [ -s $d/decide.jsonl ] && return
  until [ -e $d/ready ] || [ -e $d/unusable ]; do sleep 2; done; [ -e $d/unusable ] && { echo "$(date +%T) $1 not usable"; return; }
  rm -rf $d/gap $d/loop_matches.npz $d/edges_k*.npz; $T run $d $1 $2 $3 >> $ROOT/seq_$1.log 2>&1; echo "$(date +%T) $1: $(tail -2 $ROOT/seq_$1.log | tr '\n' ' ' | cut -c1-220)"
}
export -f fetch run
mkdir -p $ROOT/dl $ROOT/seq
case "$1" in
  fetch) echo "$SEQ" | xargs -P 3 -L 1 bash -c 'fetch $0' ;;
  run) echo "$SEQ" | xargs -P 3 -L 1 bash -c 'run $0 $1 $2' ;;
  summary) $T summary $ROOT/seq "$2" $(echo "$SEQ" | cut -d' ' -f1 | sort | while read n; do [ -s $ROOT/seq/$n/decide.jsonl ] && echo $n; done) ;;
esac
echo "$(date +%T) $1 finished"
