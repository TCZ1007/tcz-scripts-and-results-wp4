#!/bin/bash
# Preparation for the formal experiment (its plan is NOT frozen yet; FROZEN_RULES section 11 is a draft): WP2 conditions
# of seeds k4 / k5 for the core conditions, plus Scale L4 for fr3.  Same generator, group and checks as make_conditions.sh.
#   bash make_conditions_formal.sh <bundle name>        (inside WSL)
set -uo pipefail
B="$HOME/wp4v4p/code/${1:?usage: make_conditions_formal.sh <bundle name>}"
WS="$HOME/wp2_local"
GEN="$WS/scripts_v4p"
PY="$HOME/miniforge3/envs/wp2-replica-cpu/bin/python"
REP="$HOME/wp4v4p/outputs/cond_checks"
mkdir -p "$REP"
[ -d "$GEN" ] || { echo "run make_conditions.sh first (generator copy missing)" >&2; exit 2; }
for f in s03_60_make_condition.py s03_70_check_condition.py v2_cond.py v2_pert.py v2_common.py tum_lib.py; do
  cmp -s "$GEN/$f" "$B/wp2gen/$f" || { echo "FAIL: $GEN/$f differs from the bundle's wp2gen copy" >&2; exit 2; }
done
sdir() { [ "$1" = fr1 ] && echo fr1_desk || echo fr3_long_office_household; }
made=()
make() {   # scene, name, args...
  local scene=$1 name=$2; shift 2
  if [ ! -d "$WS/data/$(sdir "$scene")/v4p/$name" ]; then
    echo "=== make $scene $name: $*"
    (cd "$WS" && "$PY" "$GEN/s03_60_make_condition.py" "$scene" "$@" --group v4p) || { echo "FAIL: make $name" >&2; exit 3; }
  fi
  made+=("$(sdir "$scene")/v4p/$name")
}
for k in 4 5; do
  make fr1 fr1_pose_rot_7p34deg_k$k                --comp pose_rot=7.34 --k $k
  make fr1 fr1_pose_trans_7p46cm_k$k               --comp pose_trans=7.46 --k $k
  make fr1 fr1_pose_rot_2deg__pose_trans_3cm_k$k   --comp pose_rot=2 --comp pose_trans=3 --k $k
  make fr1 fr1_exposure_1p27ev_k$k                 --comp exposure=1.27 --k $k
  make fr3 fr3_pose_rot_4p44deg_k$k                --comp pose_rot=4.44 --k $k
  make fr3 fr3_pose_trans_12p6cm_k$k               --comp pose_trans=12.6 --k $k
  make fr3 fr3_pose_rot_2deg__pose_trans_3cm_k$k   --comp pose_rot=2 --comp pose_trans=3 --k $k
  make fr3 fr3_exposure_1p19ev_k$k                 --comp exposure=1.19 --k $k
done
make fr1 fr1_drift_scale_1p62pct --comp drift_scale=1.62
make fr3 fr3_drift_scale_1p15pct --comp drift_scale=1.15
rc=0
for d in "${made[@]}"; do
  n=$(basename "$d")
  if [ -f "$REP/$n.json" ] && python3 -c "import json,sys; sys.exit(0 if json.load(open('$REP/$n.json')).get('ok') else 1)"; then
    echo "check PASS (earlier) $d"; continue
  fi
  if (cd "$WS" && "$PY" "$GEN/s03_70_check_condition.py" "$WS/data/$d" --out "$REP/$n.json" > "$REP/$n.log" 2>&1); then
    echo "check PASS $d"
  else
    echo "check FAIL $d (see $REP/$n.log)"; rc=1
  fi
done
exit $rc
