#!/usr/bin/env bash
# s02: on-tool checks of bundle A with real historical data (CPU only): E6 on the 24 fixed models (sandboxed), N1 negative
# controls (a)-(g) + positive control, E4 (d) CPU part.  Test outputs under outputs/s02_tests/ (recreated each run).
# Usage (on tool): bash s02_run_checks.sh   -> logs/env/s02_{e6_fixed,negctl,e4d}.log
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216a
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
cd $WS/scripts
rm -rf $WS/outputs/s02_tests/{e6,negctl,e4d,sbx_try} $WS/outputs/s02_tests/s02_{e6_fixed,negctl,e4d}.json
mkdir -p $WS/outputs/s02_tests
M=$(sha256sum $B/MANIFEST.sha256 | cut -c1-64)
for t in e6_fixed negctl e4d; do
  { echo "# s02 $t  $(date '+%Y-%m-%d %H:%M:%S %Z')  bundle MANIFEST $M  CUDA_VISIBLE_DEVICES='$CUDA_VISIBLE_DEVICES'"
    python s02_$t.py; echo "exit $?"; } 2>&1 | tee $WS/logs/env/s02_$t.log
done
