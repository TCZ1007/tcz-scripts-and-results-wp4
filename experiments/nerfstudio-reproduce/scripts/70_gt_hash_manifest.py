"""Audit evidence (2026-11-19): per-view sha256 manifest of every GT/render PNG used by the unified evaluation.
Reads only; writes logs/audit/gt_hash_manifest.{tsv,json}. Exit 1 if any expected equality fails.
Rows: one per (directory, kind, index). Checks:
  - main GT of N0/N0b/N2 (unified/.../gt) == E0's official GT (3dgs outputs/E0_truck_default/test/ours_30000/gt), byte for byte
  - E0_gt_sensitivity/e0_gt gt and renders == E0 official gt and renders
  - renders in unified_gt_turbo == renders in unified (same run); turbo GT identical across runs
  - names.txt of every directory == official SPLIT file (ordered), 32 lines
Usage (workspace root, any env with python3): python3 scripts/70_gt_hash_manifest.py"""
import hashlib, json, os, sys

WS = "/home/ryan/ws/vamr/nerfstudio"
E0 = "/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000"
SPLIT = "/home/ryan/ws/vamr/3dgs/outputs/SPLIT_truck_llffhold8.txt"
RUNS = ["N0_truck_default", "N0b_truck_rerun", "N2_truck_camopt"]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
split = [l.strip() for l in open(SPLIT) if l.strip()]
assert len(split) == 32, len(split)
dirs = {"E0_official": E0}
for k in ("e0_gt", "turbo_gt"):
    dirs[f"E0_gt_sensitivity/{k}"] = f"{WS}/outputs/E0_gt_sensitivity/{k}/test/ours_30000"
for r in RUNS:
    for k in ("unified", "unified_gt_turbo"):
        dirs[f"{r}/{k}"] = f"{WS}/outputs/{r}/{k}/test/ours_29999"
H, rows, fails = {}, [], []
for tag, d in dirs.items():
    for kind in ("gt", "renders"):
        files = sorted(os.listdir(os.path.join(d, kind)))
        if files != [f"{i:05d}.png" for i in range(32)]:
            fails.append(f"{tag}/{kind}: file set {files[:3]}... ({len(files)})"); continue
        for i, f in enumerate(files):
            h = sha(os.path.join(d, kind, f)); H[(tag, kind, i)] = h
            rows.append((tag, kind, f, split[i], h))
    nt = os.path.join(os.path.dirname(os.path.dirname(d)), "names.txt")
    if tag != "E0_official":
        names = [l.strip() for l in open(nt) if l.strip()] if os.path.exists(nt) else None
        if names != split: fails.append(f"{tag}: names.txt != SPLIT ({nt})")
def eq(a, b, label):
    bad = [i for i in range(32) if H.get(a + (i,)) != H.get(b + (i,))]
    ok = not bad
    if not ok: fails.append(f"{label}: differs at indices {bad}")
    return {"check": label, "equal_views": 32 - len(bad), "of": 32}
checks = []
for r in RUNS:
    checks.append(eq((f"{r}/unified", "gt"), ("E0_official", "gt"), f"{r} main GT == E0 official GT"))
    checks.append(eq((f"{r}/unified_gt_turbo", "renders"), (f"{r}/unified", "renders"), f"{r} renders identical in both eval dirs"))
    checks.append(eq((f"{r}/unified_gt_turbo", "gt"), ("E0_gt_sensitivity/turbo_gt", "gt"), f"{r} turbo GT == E0_gt_sensitivity turbo GT"))
checks.append(eq(("E0_gt_sensitivity/e0_gt", "gt"), ("E0_official", "gt"), "E0_gt_sensitivity e0_gt GT == E0 official GT"))
checks.append(eq(("E0_gt_sensitivity/e0_gt", "renders"), ("E0_official", "renders"), "E0_gt_sensitivity renders == E0 official renders"))
checks.append(eq(("E0_gt_sensitivity/turbo_gt", "renders"), ("E0_official", "renders"), "E0_gt_sensitivity turbo renders == E0 official renders"))
os.makedirs(f"{WS}/logs/audit", exist_ok=True)
with open(f"{WS}/logs/audit/gt_hash_manifest.tsv", "w") as f:
    f.write("dir\tkind\tpng\tview\tsha256\n")
    for r in rows: f.write("\t".join(r) + "\n")
out = {"split_file": SPLIT, "split_sha256": sha(SPLIT), "dirs": dirs, "checks": checks, "failures": fails,
       "all_ok": not fails, "n_rows": len(rows)}
json.dump(out, open(f"{WS}/logs/audit/gt_hash_manifest.json", "w"), indent=1)
for c in checks: print(f"{c['equal_views']:2d}/32  {c['check']}")
print("failures:", fails); print("all_ok:", not fails, "rows:", len(rows))
sys.exit(0 if not fails else 1)
