#!/usr/bin/env bash
# WP2 v2 (S05-9, orchestrator O14; paths only, no training setting): node-local nerfstudio output tree for one run.
#   bash s04_11_ns_local.sh link    <run dir> <local dir>          <run dir>/ns -> <local dir> (both must not exist yet;
#                                                                   a failed link removes the directory it created)
#   bash s04_11_ns_local.sh restore <run dir> <local dir> <log>    the tree is copied (cp -a) into a sibling temp dir,
#                                                                   verified (diff -r --no-dereference), then the symlink is
#                                                                   replaced by an atomic rename; on any failure the temp
#                                                                   copy is removed and the symlink + local tree are kept
#                                                                   (exit 4); the local tree is removed only after success
#                                                                   (a failed removal is logged, exit 0: the run is complete)
# nerfstudio records the paths it was given (config.yml output_dir = <run dir>/ns; no resolve()), so every later stage and
# record sees the usual layout; the restore runs right after the train stage, before slim/eval/post read the tree.
set -uo pipefail
CMD="${1:?link|restore}"; RDIR="${2:?run dir}"; LOCAL="${3:?local dir}"
case "$CMD" in
  link)
    [[ ! -e "$LOCAL" && ! -L "$RDIR/ns" && ! -e "$RDIR/ns" ]] || { echo "local dir or $RDIR/ns exists" >&2; exit 2; }
    mkdir -p "$LOCAL" || exit 2
    if ! ln -s "$LOCAL" "$RDIR/ns"; then rmdir "$LOCAL"; exit 2; fi
    echo "local ns: $RDIR/ns -> $LOCAL" ;;
  restore)
    LOG="${4:?log}"
    [[ -L "$RDIR/ns" && "$(readlink "$RDIR/ns")" == "$LOCAL" && -d "$LOCAL" ]] || { echo "no local ns link at $RDIR/ns" >> "$LOG"; exit 2; }
    TMP="$RDIR/.ns_restore_tmp"
    rm -rf "$TMP"
    t0=$(date +%s.%N)
    if cp -a "$LOCAL" "$TMP" && diff -r --no-dereference "$LOCAL" "$TMP" >> "$LOG" 2>&1 && rm "$RDIR/ns" && mv -T "$TMP" "$RDIR/ns"; then
      echo "local ns restored into $RDIR/ns in $(echo "$(date +%s.%N) - $t0" | bc) s" >> "$LOG"
      rm -rf "$LOCAL"
      [[ ! -e "$LOCAL" ]] || echo "WARNING: local tree $LOCAL could not be removed (cleanup needed)" >> "$LOG"
      exit 0
    fi
    chmod -R u+rwx "$TMP" 2>/dev/null; rm -rf "$TMP"
    [[ ! -e "$TMP" ]] || echo "ERROR: temporary copy $TMP could not be removed (cleanup needed before a retry)" >> "$LOG"
    [[ -L "$RDIR/ns" ]] || ln -s "$LOCAL" "$RDIR/ns"       # the symlink stays (or is put back) so a retry is possible
    echo "ERROR: restoring the local ns tree failed; local tree kept at $LOCAL" >> "$LOG"
    exit 4 ;;
  *) echo "usage" >&2; exit 2 ;;
esac
