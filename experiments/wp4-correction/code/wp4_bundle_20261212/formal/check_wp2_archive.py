#!/usr/bin/env python3
"""Read-only check, run on tool: are the WP2 v2 runs WP4 needs (data/wp2_needed_runs.tsv, read from stdin)
complete in the va archive /data/vamr-va/vamr/wp2v2 or in tool's own /home/ryan/ws/vamr/wp2v2?

For each run: take the accepted attempt and host from WP2's manifest.lock.json, then check in that host's copy:
slim.ckpt (sha256 == manifest slim_sha256 when recorded), exactly one ns/*/*/run/config.yml,
dataparser_transforms.json, run_meta.json, status.json, eval/val_metrics.json (sha256 == manifest),
eval/trajectory.csv, eval/poses.npz. Also checks the condition folder (training images) exists.
Never opens sealed/. Prints one line per problem and a JSON summary.
usage (tool): TSV=wp2_needed_runs.tsv python3 check_wp2_archive.py   (formal.py preflight runs it the same way)
Roots: env WP2_ARCHIVE / WP2 (defaults below).  Exit 0 only when the list has EXPECT_RUNS (120) rows, every run is ok
(both sha256 recorded and equal), no condition folder is missing and the manifest lock is the same on both; otherwise
exit 1 (and a line "CHECK FAILED").  Condition completeness (every image) is checked by formal.py prepare.
"""
import csv, glob, hashlib, io, json, os, sys

ARCH = os.environ.get("WP2_ARCHIVE") or "/data/vamr-va/vamr/wp2v2"
TOOL = os.environ.get("WP2") or "/home/ryan/ws/vamr/wp2v2"
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


tsv = os.environ.get("TSV") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "wp2_needed_runs.tsv")
rows = list(csv.DictReader(open(tsv), delimiter="\t"))
locks = {}
for root in (ARCH, TOOL):
    p = os.path.join(root, "outputs", "manifest.lock.json")
    locks[root] = {r["run_id"]: r for r in json.load(open(p))["runs"]} if os.path.exists(p) else None
assert locks[ARCH] is not None
man = locks[ARCH]

problems, summary = [], {"runs": len(rows), "ok": 0, "by_host": {}, "cond_missing": [], "bytes": 0}
for r in rows:
    rid, sc = r["run_id"], r["scene"]
    m = man.get(rid)
    if m is None or m.get("status") != "ok":
        problems.append("%s: not ok in manifest (%s)" % (rid, m and m.get("status")))
        continue
    host = m["host"]
    if host not in ("va", "tool"):
        problems.append("%s: unknown host %r in manifest" % (rid, host))
        continue
    root = ARCH if host == "va" else TOOL
    summary["by_host"][host] = summary["by_host"].get(host, 0) + 1
    a = os.path.join(root, "outputs", sc, "runs", rid, "a%d" % m["attempt"])
    bad = []
    need = ["slim.ckpt", "run_meta.json", "status.json", "eval/val_metrics.json",
            "eval/trajectory.csv", "eval/poses.npz"]
    for f in need:
        if not os.path.isfile(os.path.join(a, f)):
            bad.append("missing " + f)
    cfg = glob.glob(os.path.join(a, "ns/*/*/run/config.yml"))
    dpt = glob.glob(os.path.join(a, "ns/*/*/run/dataparser_transforms.json"))
    if len(cfg) != 1:
        bad.append("config.yml x%d" % len(cfg))
    if len(dpt) != 1:
        bad.append("dataparser_transforms x%d" % len(dpt))
    sp = os.path.join(a, "slim.ckpt")
    if os.path.isfile(sp):
        summary["bytes"] += os.path.getsize(sp)
        want = m.get("slim_sha256")
        if want and sha(sp) != want:
            bad.append("slim sha mismatch")
        elif not want:
            bad.append("no slim_sha256 in manifest (not hash-checked)")
    vp = os.path.join(a, "eval/val_metrics.json")
    if os.path.isfile(vp) and m.get("val_metrics_sha256") and sha(vp) != m["val_metrics_sha256"]:
        bad.append("val_metrics sha mismatch")
    elif not m.get("val_metrics_sha256"):
        bad.append("no val_metrics_sha256 in manifest (not hash-checked)")
    # condition folders: <cond>_k<k> when the level is random per repeat, <cond> when it is deterministic
    # (blur, drift); clean trains on the undistorted frames themselves
    base = rid.rsplit("_", 1)[0]
    names = [base, base.rsplit("_k", 1)[0]]
    where = None
    for root, tag in ((ARCH, "cond_in_archive"), (TOOL, "cond_tool_only")):
        for n in names:
            if os.path.isdir(os.path.join(root, "data", SCENE_DIR[sc], "conditions", n)):
                where = where or (tag, n)
    if where is None and r["kind"] == "clean" and os.path.isdir(os.path.join(ARCH, "data", SCENE_DIR[sc], "frames")):
        where = ("cond_in_archive", "frames")
    if where is None:
        summary["cond_missing"].append(base)
    else:
        summary.setdefault(where[0], set()).add(where[1])
    if bad:
        problems.append("%s (%s, a%d): %s" % (rid, host, m["attempt"], "; ".join(bad)))
    else:
        summary["ok"] += 1

summary["lock_same_on_both"] = locks[TOOL] is not None and \
    open(os.path.join(ARCH, "outputs/manifest.lock.json"), "rb").read() == \
    open(os.path.join(TOOL, "outputs/manifest.lock.json"), "rb").read()
summary["cond_missing"] = sorted(set(summary["cond_missing"]))
for k in ("cond_in_archive", "cond_tool_only"):
    summary[k] = len(summary.get(k, ()))
summary["GB_slim"] = round(summary["bytes"] / 1e9, 2)
for p in problems:
    print("PROBLEM", p)
print(json.dumps(summary, indent=1))
EXPECT = int(os.environ.get("EXPECT_RUNS", "120"))     # rows of wp2_needed_runs.tsv (实验计划.md §4: B0 72 + B1 48)
if len(rows) != EXPECT:
    print("PROBLEM the run list has %d rows, expected %d" % (len(rows), EXPECT))
if problems or len(rows) != EXPECT or summary["ok"] != len(rows) or summary["cond_missing"] or not summary["lock_same_on_both"]:
    print("CHECK FAILED")
    sys.exit(1)
