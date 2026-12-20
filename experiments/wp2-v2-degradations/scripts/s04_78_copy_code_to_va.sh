#!/usr/bin/env bash
# WP2 v2: copy scripts/ byte-identically tool -> va and write a sha256 verdict (S02-19 gate, S03-10 direct route; s04,
# 2026-12-02; S05-6 deployment barrier, 2026-12-03). Run ON tool:  bash scripts/s04_78_copy_code_to_va.sh
# Every .py/.sh/.yml file under scripts/ (no __pycache__) is sent with tar over ssh; then the sha256 of every file is
# listed on both hosts (LC_ALL=C order) and compared -> logs/env/code_copy_<ts>.{list,tool.sha256,va.sha256,verdict}.
# Exit 0 iff IDENTICAL (same file set AND same bytes). Files on va that tool does not have make the verdict DIFFERENT
# (they appear in va's listing); nothing is deleted on va.
# S05-6 (orchestrator O10): code is copied only while both hosts are drained. On each host the copy holds the deployment
# barrier <ws>/.deploy.lock EXCLUSIVELY for the whole check/copy/list/record operation (campaign drivers, tool-watch and
# the prefetch helper hold it SHARED for their lifetime, so a copy and a running job exclude each other), runs
# s04_79_drained_check.sh (tool's reviewed copy, also on va) and refuses (exit 4) unless drained. va's extraction, listing
# and deployed record happen in ONE ssh session under va's barrier; logs/env/code_deployed.json (the list the drivers
# compare with before each claim) is written on a host only when its listing equals tool's.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; WS="$(dirname "$HERE")"; cd "$WS" || exit 2
[[ "$WS" == /home/ryan/ws/vamr/wp2v2 ]] || { echo "run on tool" >&2; exit 2; }
VAWS=/mnt/public/users/va/vamr/wp2v2
TS=$(date +%Y%m%d_%H%M%S); P="logs/env/code_copy_${TS}"; mkdir -p logs/env
exec 8>"$WS/.deploy.lock"
flock -n -x 8 || { echo "REFUSED: tool deployment barrier busy (a driver, tool-watch or another copy holds it)" >&2; exit 4; }
bash "$HERE/s04_79_drained_check.sh" "$WS" > "$P.drained_tool" 2>&1 || { cat "$P.drained_tool"; echo "REFUSED: tool not drained" >&2; exit 4; }
find scripts -type d -name __pycache__ -prune -o -type f \( -name '*.py' -o -name '*.sh' -o -name '*.yml' \) -print | LC_ALL=C sort > "$P.list"
# names are validated NUL-delimited (a newline inside a name cannot hide): printable ASCII without backslash only
NUNSAFE=$(find scripts -type d -name __pycache__ -prune -o -type f \( -name '*.py' -o -name '*.sh' -o -name '*.yml' \) -print0 | LC_ALL=C grep -zc '[^ -~]\|\\')
[[ "$NUNSAFE" == 0 ]] || { echo "REFUSED: $NUNSAFE unsafe file name(s) under scripts/ (non-printable/non-ASCII or backslash)" >&2; exit 4; }
xargs -d '\n' sha256sum < "$P.list" > "$P.tool.sha256"
LS=$(sha256sum < "$P.tool.sha256" | cut -d' ' -f1); N=$(wc -l < "$P.list")
SIDE=$(base64 -w0 <<'VASIDE'
set -uo pipefail
VAWS="$1"; TS="$2"; LS="$3"; N="$4"; CHK="$5"
cd "$VAWS" || exit 2
exec 8>.deploy.lock
flock -n -x 8 || { echo "REFUSED: va deployment barrier busy (a driver, tool-watch or the prefetch helper holds it)" >&2; exit 4; }
bash "$CHK" "$VAWS" > "logs/env/code_copy_${TS}.drained_va" 2>&1 || { cat "logs/env/code_copy_${TS}.drained_va" >&2; echo "REFUSED: va not drained" >&2; exit 4; }
tar -xf - || { echo "tar on va failed" >&2; exit 3; }
NU=$(find scripts -type d -name __pycache__ -prune -o -type f \( -name '*.py' -o -name '*.sh' -o -name '*.yml' \) -print0 | LC_ALL=C grep -zc '[^ -~]\|\\')
[[ "$NU" == 0 ]] || { echo "REFUSED: $NU unsafe file name(s) under va scripts/; no deployed record" >&2; exit 4; }
find scripts -type d -name __pycache__ -prune -o -type f \( -name '*.py' -o -name '*.sh' -o -name '*.yml' \) -print | LC_ALL=C sort | xargs -d '\n' sha256sum > "logs/env/code_copy_${TS}.va.sha256"
L=$(sha256sum < "logs/env/code_copy_${TS}.va.sha256" | cut -d' ' -f1)
if [[ "$L" == "$LS" ]]; then
  printf '{"list_sha256": "%s", "n_files": %s, "copy": "code_copy_%s", "time": "%s"}\n' "$LS" "$N" "$TS" "$(date -Is)" > logs/env/code_deployed.json
fi
cat "logs/env/code_copy_${TS}.va.sha256"
VASIDE
)
CHK=$(base64 -w0 < "$HERE/s04_79_drained_check.sh")
tar -cf - -T "$P.list" | ssh -o BatchMode=yes va "d=\$(mktemp -d) && echo $SIDE | base64 -d > \$d/side.sh && echo $CHK | base64 -d > \$d/chk.sh && bash \$d/side.sh $VAWS $TS $LS $N \$d/chk.sh; rc=\$?; rm -rf \$d; exit \$rc" \
  > "$P.va.sha256" 2> "$P.va_side.log"
RC=$?
cat "$P.va_side.log" >&2
[[ $RC -eq 0 ]] || { echo "va side failed (exit $RC); see $P.va_side.log" >&2; exit "$RC"; }
if cmp -s "$P.tool.sha256" "$P.va.sha256"; then V="IDENTICAL $N files (list sha256 $LS)"; else
  EXTRA=$(comm -13 <(cut -d' ' -f3- "$P.tool.sha256") <(cut -d' ' -f3- "$P.va.sha256") | tr '\n' ' ')
  V="DIFFERENT${EXTRA:+ (EXTRA_ON_VA: $EXTRA)}"; fi
echo "$V" | tee "$P.verdict"
if [[ "$V" == IDENTICAL* ]]; then
  printf '{"list_sha256": "%s", "n_files": %s, "copy": "code_copy_%s", "time": "%s"}\n' "$LS" "$N" "$TS" "$(date -Is)" > logs/env/code_deployed.json
fi
[[ "$V" == IDENTICAL* ]]
