#!/usr/bin/env bash
# s09 dry run BEFORE the lock, reads no test data: (a) the 280-job list and every input path of the commands exist;
# (b) the lock's file collection (counts only, nothing written to test_lock.json); (c) the s09 table copies, switched
# back to val by sed (SPLIT/SUB/dirs only), reproduce the val tables: outputs/test/dryrun_val/, compared with
# s09_dryrun_compare.py.  Run on tool:  bash s09_dryrun_val.sh  -> logs/env/s09_dryrun_val.log
set -uo pipefail
WS=/home/ryan/ws/vamr/wp4v3
B=$WS/code/wp4v3_bundle_20261216d
O=/data/vamr/wp4v3/outputs
D=$O/test/dryrun_val
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS:$WS/scripts
export TORCH_EXTENSIONS_DIR=$WS/.torch_extensions
cd $WS/scripts
{
echo "# s09 dry run (val, no test data) $(date '+%Y-%m-%d %H:%M:%S %Z')"
[ -e $O/test/test_lock.json ] && { echo "lock exists: dry run refused"; exit 1; }
rm -rf $D; mkdir -p $D/scripts $D/s06 $D/s07 $D/s07b
python - <<'PY'
import sys
from pathlib import Path
from s09_common import jobs, n_branch_scorings
J = jobs()
miss = []
for j in J:
    for i, a in enumerate(j["cmd"]):
        if j["cmd"][i - 1] in ("--run-dir", "--out-root", "--est-dir", "--pkg-root", "--wp2-scene-dir", "--wp2-root") and not Path(a).exists():
            miss.append((j["group"], j["run_id"], j["cmd"][i - 1], a))
    if Path(j["out_dir"]).exists():
        miss.append((j["group"], j["run_id"], "out_dir exists", j["out_dir"]))
print("jobs", len(J), "by group", {g: sum(x["group"] == g for x in J) for g in ("exp1", "r0", "s06", "o12", "s07")},
      "branch scorings", sum(n_branch_scorings(j) for j in J), "problems", len(miss), miss[:5])
from s09_lock import collect
c = collect()
import os
print("lock collection:", {k: len(v) for k, v in c["sections"].items()}, "cost.json", len(c["cost_json"]),
      "missing", [p for v in c["sections"].values() for p in v if not os.path.isfile(p)][:5])
PY
# val-mode copies
sed -e 's/^SPLIT, SUB = "test", "sealed_v3"/SPLIT, SUB = "val", "eval_v3"/' -e 's#OUT = EXP1.parent / "test" / "tables" / "exp1"#OUT = Path("'$D'/exp1")#' s09_s03_tables.py > $D/scripts/v_s03.py
sed -e 's/^SPLIT, SUB = "test", "sealed_v3"/SPLIT, SUB = "val", "eval_v3"/' -e 's#^S6 = OUT / "test" / "s06".*#S6 = Path("'$D'/s06")#' s09_s06_post.py > $D/scripts/v_s06.py
sed -e 's/^SPLIT, SUB = "test", "sealed_v3"/SPLIT, SUB = "val", "eval_v3"/' -e 's#^S7 = OUT / "test" / "s07".*#S7 = Path("'$D'/s07")#' s09_s07_post.py > $D/scripts/v_s07.py
sed -e 's/^SPLIT, SUB = "test", "sealed_v3"/SPLIT, SUB = "val", "eval_v3"/' -e 's#^S7B = OUT / "test" / "s07b".*#S7B = Path("'$D'/s07b")#' s09_s07b_tables.py > $D/scripts/v_s07b.py
for f in $D/scripts/*.py; do grep -c '"val", "eval_v3"' $f | sed "s#^#$(basename $f) split lines: #"; done
ln -s $O/s06/pairs $D/s06/pairs; ln -s $O/s07/pairs $D/s07/pairs; ln -s $O/s07b/fr1 $D/s07b/fr1; ln -s $O/s07b/fr3 $D/s07b/fr3
python $D/scripts/v_s03.py && python $D/scripts/v_s06.py tables && python $D/scripts/v_s07.py tables && python $D/scripts/v_s07b.py tables \
  && python $D/scripts/v_s07b.py spot && echo "val-mode tables: exit 0"
python s09_dryrun_compare.py
echo "# end $(date '+%Y-%m-%d %H:%M:%S %Z')"
} 2>&1 | tee $WS/logs/env/s09_dryrun_val.log
