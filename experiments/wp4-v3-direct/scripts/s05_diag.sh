#!/usr/bin/env bash
# s05 DIAGNOSTIC (bundle c P-map access-check defect, not formal smokes): the failed formal frozen smoke is moved into
# outputs/s05/diag/bundle_c_smoke/; the nf, robust, cl smokes run there (300 steps) to exercise training, exports, record
# and lock checks and delivery; the scorer is then exercised on COPIES whose run_meta.json "ok" is set true by this
# script (marked DIAG_NOTE.txt; never results).  Run in tmux: tmux new -d -s s05diag "bash .../s05_diag.sh"
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216c
PKG=$WS/data/pkg
W2=/home/ryan/ws/vamr/wp2v2/data/fr1_desk
DG=/data/vamr/wp4v3/outputs/s05/diag/bundle_c_smoke
ST=/data/vamr/wp4v3/outputs/s05/diag/diag.status
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
mkdir -p $DG/fr1/runs $DG/scorecopies
{
  echo "# s05 diag $(date '+%Y-%m-%d %H:%M:%S %Z')"
  F=/data/vamr/wp4v3/outputs/fr1/runs/fr1_clean_k3_frozen_smoke
  [ -d $F ] && mv $F $DG/fr1/runs/ && echo "moved $F -> $DG/fr1/runs/"
  for jm in "fr1_clean frozen_skip" "fr1_clean nf" "fr1_clean_k3_robust robust" "fr1_clean cl"; do
    set -- $jm; [ "$2" = frozen_skip ] && continue
    python -m robust3dgs.v3.train_v3 --pkg-root $PKG --scene fr1 --pkg $1 --k 3 --method $2 --out $DG \
      --wp2-scene-dir $W2 --max-iters 300 --run-suffix _smoke 2>&1 | tee $WS/logs/train/s05_diag_train_$2.log
    echo "END diag train $2 exit ${PIPESTATUS[0]} $(date '+%H:%M:%S')" >> $ST
  done
  for m in frozen nf robust cl; do
    src=$DG/fr1/runs/fr1_clean_k3_${m}_smoke; dst=$DG/scorecopies/fr1_clean_k3_${m}_smoke
    [ -d $dst ] || cp -a $src $dst
    chmod -R u+w $dst
    echo "DIAGNOSTIC COPY: run_meta.json ok/access_check_pass set true by s05_diag.sh to exercise score_v3 after the bundle-c access-check defect (no-op chdir). Not a result." > $dst/DIAG_NOTE.txt
    python3 -c "import json,sys;p='$dst/run_meta.json';d=json.load(open(p));d['diag_original']={k:d.get(k) for k in ('ok','access_check_pass','exit')};d['ok']=True;d['access_check_pass']=True;json.dump(d,open(p,'w'),indent=1)"
    python -m robust3dgs.v3.score_v3 run --run-dir $dst --pkg-root $PKG --wp2-scene-dir $W2 --split val --branches U,S,P00 \
      2>&1 | tee $WS/logs/train/s05_diag_score_$m.log
    echo "END diag score $m exit ${PIPESTATUS[0]} $(date '+%H:%M:%S')" >> $ST
  done
  for m in nf robust cl; do
    python -m robust3dgs.v3.score_v3 pair --run-a $DG/scorecopies/fr1_clean_k3_frozen_smoke --run-b $DG/scorecopies/fr1_clean_k3_${m}_smoke \
      --split val --out $DG/pair_frozen__${m}.json 2>&1 | tee -a $WS/logs/train/s05_diag_pairs.log
    echo "END diag pair $m exit ${PIPESTATUS[0]} $(date '+%H:%M:%S')" >> $ST
  done
  echo "DIAG_DONE $(date '+%H:%M:%S')" >> $ST
} 2>&1 | tee -a $WS/logs/train/s05_diag.log
