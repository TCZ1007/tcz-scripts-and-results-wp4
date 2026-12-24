#!/bin/bash
# The steps after the orchestrator has scored a stage ("tables copied (<stage>)" in orchestrator.log), inside WSL, a few minutes, CPU only:
#   bash scripts/after_scoring.sh <bundle name>
# 1. the results table again, with the scorer of this folder. The orchestrator runs an older copy of it, which calls the
#    combinations with exposure changes "amplified" as long as the maps without exposure gains are missing (stage "exposure").
# 2. the records of the new runs into the repository, and the check that computes the whole table again from these records
# 3. on the computer that holds the text of the report: its tables, figures and page, and the check of every number in the text
# It reads scores of the validation views only and trains nothing. It stops at the first step that fails.
set -uo pipefail
B="${1:?usage: after_scoring.sh <bundle name>}"
EXP="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REP="$EXP/../../report_wp4"
F="$HOME/wp4v4p/outputs/final_v23"
PY="$HOME/miniforge3/envs/r3dgs-sfw/bin/python"
export PYTHONDONTWRITEBYTECODE=1
step() { echo; echo "== $* ($(date +%T))"; }
stop() { echo "STOP: $*"; exit 1; }

pgrep -f "score_v23.py" > /dev/null && stop "a scoring is running, try again when it has ended"

step "results table"
bash "$EXP/code/score_v23.sh" "$B" table > "$F/table_after_scoring.log" 2>&1 || { tail -n 5 "$F/table_after_scoring.log"; stop "the table failed"; }
cp "$F"/tables/final_v23.json "$F"/tables/final_v23.md "$EXP/outputs/final_v23/" || stop "the table was not copied"
tail -n 2 "$F/table_after_scoring.log"

step "records"
nice "$PY" "$EXP/code/collect_final_v23.py" | tail -n 4
[ "${PIPESTATUS[0]}" = 0 ] || stop "collecting the records failed"
nice "$PY" "$EXP/code/checks/check_collected_v23.py" | tail -n 6
[ "${PIPESTATUS[0]}" = 0 ] || stop "the table does not follow from the records"

if [ -f "$REP/build_report.py" ]; then
  step "report"
  cd "$REP" || exit 1
  nice "$PY" build_report.py || stop "the report was not built"
  nice "$PY" check_numbers.py || echo "some numbers of the text differ from the scores (see above)"
fi
step "done"
