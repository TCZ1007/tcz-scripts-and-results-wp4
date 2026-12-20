#!/usr/bin/env bash
# M-data step 1 (EXPERIMENT_PLAN §4 步骤 1 / §12 item 1): download the TUM sequence, verify, extract, write
# DATA_MANIFEST.json, make everything read-only. Run it in tmux (1.5 GB):
#   tmux new-session -d -s dl "cd /home/ryan/ws/vamr/wp1 && scripts/05_get_tum.sh"
# Nothing is overwritten: refuses to run if data/tum/<seq> already exists. Resumable download (curl -C -).
# Written for this workspace (no file copied). Frozen values (URL, byte size) come from scripts/tum_lib.py (plan §3).
set -uo pipefail
WS=/home/ryan/ws/vamr/wp1
cd "$WS" || exit 2
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate nerfstudio_wp1 || { echo "conda activate failed"; exit 2; }
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
mkdir -p logs/data data/tum
LOG="logs/data/05_get_tum_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee "$LOG") 2>&1
die() { echo "ERROR: $*" >&2; exit 2; }
exec 9>"$WS/data/tum/.get_tum.lock"; flock -n 9 || die "another download is running"

read -r SEQ URL EXPECT < <(python - <<'PY'
import sys; sys.path.insert(0, "scripts")
import tum_lib as t
print(t.SEQ, t.TGZ_URL, t.TGZ_EXPECTED_BYTES)
PY
)
[[ -n "$SEQ" && -n "$URL" && -n "$EXPECT" ]] || die "could not read constants from tum_lib.py"
RAW="data/tum/$SEQ"; DL=data/tum/_dl; TGZ="$DL/$SEQ.tgz"; EXTR=data/tum/_extract
echo "=== $(date -Is) 05_get_tum seq=$SEQ expect=$EXPECT bytes url=$URL"
[[ ! -e "$RAW" ]] || die "$RAW already exists; refusing to overwrite"
[[ ! -e "$EXTR" ]] || die "$EXTR exists (earlier failed extraction): inspect and remove it by hand"
mkdir -p "$DL"

echo "--- HEAD (follows the redirect)"
HEAD_OUT=$(curl -sIL -m 60 "$URL") || die "HEAD failed"
echo "$HEAD_OUT" | grep -iE '^(HTTP|location|content-length)' || true
CL=$(echo "$HEAD_OUT" | grep -i '^content-length:' | tail -1 | tr -d '\r' | awk '{print $2}')
[[ "$CL" == "$EXPECT" ]] || die "Content-Length '$CL' != frozen $EXPECT (plan §3); stop and ask"

echo "--- download"
curl -fL --retry 5 --retry-delay 10 -C - -o "$TGZ" "$URL" || die "download failed"
SZ=$(stat -c %s "$TGZ"); echo "downloaded $SZ bytes"
[[ "$SZ" == "$EXPECT" ]] || die "size $SZ != $EXPECT"
gzip -t "$TGZ" || die "gzip -t failed"
tar -tzf "$TGZ" > "logs/data/05_tar_list.txt"; TARRC=$?
echo "tar -tzf exit=$TARRC entries=$(wc -l < logs/data/05_tar_list.txt)"
[[ $TARRC -eq 0 ]] || die "tar -tzf failed"
if grep -vE "^$SEQ/" logs/data/05_tar_list.txt | grep -q .; then die "tar contains members outside $SEQ/"; fi
if grep -qE '(^|/)\.\.(/|$)' logs/data/05_tar_list.txt; then die "tar contains '..' members"; fi

echo "--- extract into a new empty directory"
mkdir "$EXTR" || die "mkdir $EXTR"
tar -xzf "$TGZ" --no-same-owner -C "$EXTR" || die "extract failed"
[[ -d "$EXTR/$SEQ" ]] || die "$EXTR/$SEQ missing after extraction"
mv "$EXTR/$SEQ" "$RAW" || die "mv failed"
rmdir "$EXTR" || die "rmdir $EXTR"

echo "--- manifest (per-file sha256, tree digest, counts, docs evidence)"
python scripts/05_data_manifest.py --raw "$RAW" --tgz "$TGZ" --content-length "$CL" --tar-exit "$TARRC" \
  --out data/tum/DATA_MANIFEST.json || die "manifest failed"
chmod -R a-w "$RAW" "$DL"
chmod 444 data/tum/DATA_MANIFEST.json
echo "=== $(date -Is) DONE; log $LOG"
