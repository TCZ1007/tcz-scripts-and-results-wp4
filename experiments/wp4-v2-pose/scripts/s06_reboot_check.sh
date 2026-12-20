#!/bin/bash
# s06 sanity check after the power cut (2026-12-15 ~19:55 CET): GPU, /data, bundles, lambda, k2 folders, caches, finished
# runs, the interrupted run.  Read-only.  Usage on tool: bash /home/ryan/ws/vamr/wp4v2/scripts/s06_reboot_check.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
O=$W/outputs
LOG=$W/logs/env/s06_reboot_check.txt
exec > >(tee "$LOG") 2>&1
echo "=== $(date '+%F %T %Z') s06 reboot check on $(hostname), uptime: $(uptime -p)"
echo "--- nvidia-smi"; nvidia-smi --query-gpu=index,name,driver_version,memory.used,utilization.gpu --format=csv,noheader
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader; echo "tmux: $(tmux ls 2>&1)"
echo "--- mounts"; findmnt -no SOURCE,TARGET,OPTIONS /data; df -h /data | tail -1; readlink -f $W/outputs $W/data
echo "--- bundles"
for b in wp4v2_bundle_20261214d wp4v2_bundle_20261214e wp4_bundle_r1; do
  (cd $W/code/$b && sha256sum -c --quiet MANIFEST.sha256 && echo "$b MANIFEST OK $(sha256sum MANIFEST.sha256 | cut -c1-16)") || echo "$b MANIFEST FAILED"
done
echo "--- lambda.json: $(sha256sum $O/lambda.json | cut -c1-16) $(python3 -c "import json;d=json.load(open('$O/lambda.json'));print(d['lambda'])")"
echo "--- candidate.json: $(sha256sum $O/candidate.json | cut -c1-64)"
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
export PYTHONDONTWRITEBYTECODE=1
python - "$O" <<'EOF'
import csv, glob, hashlib, json, os, sys
O = sys.argv[1]
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
def files(d):
    return {os.path.relpath(os.path.join(r, f), d): sha(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs}
bad = 0
print("--- k2 folders vs their scratch build (byte-identical at build time, manifest build keys aside)")
for sc, long in (("fr1", "fr1_desk"), ("fr3", "fr3_long_office_household")):
    rep = json.load(open(os.path.join(O, "prep", "k2_%s.json" % sc)))
    for name in rep["k2"]:
        a = os.path.join(rep["scratch"], "build_a", "ws", "data", long, "conditions", name)
        b = os.path.join(O, "vamr", "wp2v2", "data", long, "conditions", name)
        fa, fb = files(a), files(b)
        diff = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
        ok = diff in ([], ["CONDITION_MANIFEST.json"])
        if diff == ["CONDITION_MANIFEST.json"]:
            ma, mb = json.load(open(os.path.join(a, diff[0]))), json.load(open(os.path.join(b, diff[0])))
            ok = {k: v for k, v in ma.items() if k not in ("created", "wall_s")} == {k: v for k, v in mb.items() if k not in ("created", "wall_s")}
        bad += not ok
        print("%s %s: %d files, %s" % ("OK  " if ok else "BAD ", name, len(fb), "same as scratch build" if ok else diff))
print("--- match caches: matches.npz sha256 vs index.json")
idx = json.load(open(os.path.join(O, "match_cache", "index.json")))
seen = {}
for c, e in idx["conditions"].items():
    seen[e["npz"]] = e["npz_sha256"]
for npz, want in sorted(seen.items()):
    got = sha(npz)
    bad += got != want
    print("%s %s %s" % ("OK  " if got == want else "BAD ", os.path.basename(os.path.dirname(npz))[:8], got[:16]))
print("--- finished s06 trainings: formal_log ok rows, val_summary.json parses, checks_pass, slim.ckpt present")
rows = {r["id"]: r for r in csv.DictReader(open(os.path.join(O, "plan.tsv")), delimiter="\t")}
okids = [l.split("\t")[2] for l in open(os.path.join(O, "formal_log.tsv")) if "\ts06\t" in l and l.split("\t")[3] == "ok"
         and l.split("\t")[2] >= "T121"]
cand = json.load(open(os.path.join(O, "candidate.json")))["result"]["candidate"]
n = 0
for i in okids:
    r = rows[i]
    m = cand if r["v2_method"] == "CAND" else r["v2_method"]
    rd = os.path.join(O, r["scene"], "runs", "%s_k%s_%s" % (r["cond_base"], r["k"], m))
    try:
        s = json.load(open(os.path.join(rd, "eval_v2", "val_summary.json")))
        meta = json.load(open(os.path.join(rd, "run_meta.json")))
        good = bool(s.get("checks_pass")) and meta.get("train_exit") == 0 and os.path.exists(os.path.join(rd, "slim.ckpt")) \
            and s["P11"]["psnr"] == s["P11"]["psnr"]
    except Exception as e:
        good = False
        print("BAD  %s %s: %s" % (i, rd, e))
    n += good
    bad += not good
print("finished runs intact: %d / %d (ok rows T121+)" % (n, len(okids)))
print("--- interrupted run")
for d in sorted(glob.glob(os.path.join(O, "fr3", "runs", "fr3_exposure_1p19ev_k1_HE*"))):
    meta = os.path.join(d, "run_meta.json")
    ck = sorted(glob.glob(os.path.join(d, "**", "step-*.ckpt"), recursive=True))
    print(d, "| slim.ckpt", os.path.exists(os.path.join(d, "slim.ckpt")), "| train_exit",
          json.load(open(meta)).get("train_exit") if os.path.exists(meta) else None, "| last ckpt", os.path.basename(ck[-1]) if ck else None,
          "| eval_v2", os.path.exists(os.path.join(d, "eval_v2", "val_summary.json")))
print("RESULT", "PASS" if not bad else "FAIL (%d problems)" % bad)
EOF
