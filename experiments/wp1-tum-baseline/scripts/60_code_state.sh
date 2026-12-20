#!/usr/bin/env bash
# Adapted (copied, then changed) from /home/ryan/ws/vamr/nerfstudio/scripts/60_code_state.sh (sha256 47deef1e8f436984bc55108106780020240c6ca69c87555fdbb44f523721a870); that file is not touched.
# Changes: gsplat JIT path/sha of the WP1 cache, env nerfstudio_wp1. Optional audit helper (plan §12 item 13).
# Read-only: state of third-party code used by nerfstudio-reproduce; prints exactly one final "RESULT: OK|FAIL" line
# and exits 1 on any deviation or operational error:
#  - nerfstudio clone not at v1.1.5 (6b60855), any tracked/untracked change, or git command failure
#  - imported nerfstudio package not the editable install of that clone (direct_url + module path)
#  - any RECORD sha256 mismatch/missing file, or any file in the gsplat package dir not listed in RECORD
#    (__pycache__ ignored); versions != nerfstudio 1.1.5 / gsplat 1.4.0
#  - gsplat JIT binary sha256 != the value recorded by every run (WP1 runs record it in run_meta.json snapshot_pre.gsplat_so)
# Limits: RECORD is the installer's own baseline (catches edits after install, not a tampered wheel); the JIT pin
# proves "same binary as in the runs", not "identical to a fresh build"; this shows the state when it is run.
# History: v1 printed only; v2 enforced; v3 (2026-11-19, round-2 audit) fail-fast + provenance + extra-file check.
set -uo pipefail
WS=/home/ryan/ws/vamr/nerfstudio   # the nerfstudio clone lives in the nerfstudio-reproduce workspace (read-only)
EXP_HEAD=6b60855003011b2ca23c2fe3f8e2ca6314c69924
EXP_SO=de28c07f6867b3ebd441a1b041a5cc7894a7aca3595160195ec9ca37c083f050   # WP1 JIT cache built in Phase 1 (03_verify_env.sh)
SO=/home/ryan/ws/vamr/wp1/.torch_extensions/gsplat_cuda/gsplat_cuda.so
fail=0
bail() { echo "ERROR: $*"; echo "RESULT: FAIL"; exit 1; }
echo "## date: $(date -Is)"
echo "## nerfstudio clone"
cd "$WS/nerfstudio" || bail "cd $WS/nerfstudio"
export GIT_OPTIONAL_LOCKS=0
head=$(git rev-parse HEAD) || bail "git rev-parse"
echo "HEAD $head (expected $EXP_HEAD)"; [[ "$head" == "$EXP_HEAD" ]] || fail=1
tag=$(git describe --tags --exact-match 2>&1) || fail=1; echo "tag $tag"; [[ "$tag" == "v1.1.5" ]] || fail=1
st=$(git status --porcelain --untracked-files=all) || bail "git status"
n=$(printf '%s' "$st" | grep -c . || true)
echo "porcelain (incl. untracked) lines: $n"; [[ -n "$st" ]] && printf '%s\n' "$st" | head -20
[[ "$n" -eq 0 ]] || fail=1
echo "## gsplat JIT binary"
[[ -f "$SO" ]] || bail "missing $SO"
so=$(sha256sum "$SO" | cut -d' ' -f1) || bail "sha256sum"
echo "$SO sha256 $so (expected, as recorded in all runs: $EXP_SO)"; [[ "$so" == "$EXP_SO" ]] || fail=1
source ~/miniforge3/etc/profile.d/conda.sh || bail "conda.sh"
conda activate nerfstudio_wp1 || bail "conda activate nerfstudio_wp1"
echo "## installed packages (env nerfstudio: $CONDA_PREFIX)"
WS="$WS" python - <<'PY' || fail=1
import importlib.metadata as md, base64, hashlib, json, os, sys
ok = True
for name in ("nerfstudio", "gsplat"):
    d = md.distribution(name)
    print(f"{name} {d.version} location={d.locate_file('')}")
    du = d.read_text("direct_url.json"); print("  direct_url.json:", du)
    listed, bad, checked = set(), 0, 0
    for f in d.files or []:
        p = os.path.realpath(d.locate_file(f)); listed.add(p)
        if not f.hash or f.hash.mode != "sha256": continue
        if not os.path.exists(p): bad += 1; print("  MISSING", f); continue
        h = base64.urlsafe_b64encode(hashlib.sha256(open(p, "rb").read()).digest()).rstrip(b"=").decode()
        checked += 1
        if h != f.hash.value: bad += 1; print("  HASH MISMATCH", f)
    print(f"  RECORD sha256 check: checked={checked} mismatched_or_missing={bad}")
    ok &= bad == 0 and checked > 0
    if name == "gsplat":
        import gsplat
        pkg = os.path.dirname(os.path.realpath(gsplat.__file__)); extra = []
        for root, dirs, files in os.walk(pkg):
            dirs[:] = [x for x in dirs if x != "__pycache__"]
            extra += [os.path.join(root, f) for f in files if os.path.realpath(os.path.join(root, f)) not in listed]
        print(f"  gsplat package dir {pkg}: extra_files_not_in_RECORD={len(extra)}"); [print("  EXTRA", e) for e in extra[:10]]
        ok &= not extra
    if name == "nerfstudio":
        import nerfstudio
        clone = os.path.join(os.environ["WS"], "nerfstudio")
        url_ok = json.loads(du or "{}").get("url") == "file://" + clone and json.loads(du or "{}").get("dir_info", {}).get("editable")
        mod_ok = os.path.realpath(nerfstudio.__file__).startswith(os.path.realpath(clone) + os.sep)
        print(f"  provenance: editable_url_is_clone={bool(url_ok)} imported_from_clone={mod_ok} ({nerfstudio.__file__})")
        ok &= bool(url_ok) and mod_ok
vers = md.version("nerfstudio") == "1.1.5" and md.version("gsplat") == "1.4.0"
print("versions as pinned:", vers); ok &= vers
sys.exit(0 if ok else 1)
PY
echo "RESULT: $([[ $fail -eq 0 ]] && echo OK || echo FAIL)"
exit $fail
