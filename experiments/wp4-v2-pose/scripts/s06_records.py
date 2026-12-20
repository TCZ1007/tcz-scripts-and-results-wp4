#!/usr/bin/env python
"""s06 record check (plan §6, run on tool after the queue, CPU only): for each of the 72 s06 confirmation trainings T121-T215
(fixed, H, CAND = HE; no pairing rows), check that the per-run record is complete and consistent, and re-run the lr-log check
(plan §3.2 E2-4).  The s06 jobs import the v2 code from bundle d (env.sh REPO; bundle e differs only in make_k2.py, its
test and CODE_VERSION.txt), so their run_meta must name bundle d.  Adapted from s05_records.py.  Writes
outputs/checks/s06_records.json and prints one line per run.
Usage (env nerfstudio_wp2, PYTHONPATH = v2 bundle repo):  python s06_records.py"""
import csv, glob, hashlib, json, math, os, sys

OUT = "/home/ryan/ws/vamr/wp4v2/outputs"
BUNDLE = os.environ.get("B", "wp4v2_bundle_20261214d")
sys.path.insert(0, os.environ["REPO"])
from robust3dgs.v2 import checks as CK  # noqa: E402

CAND = json.load(open(os.path.join(OUT, "candidate.json")))["result"]["candidate"]
RUNS = []
for r in csv.DictReader(open(os.path.join(OUT, "plan.tsv")), delimiter="\t"):
    if r["segment"] == "s06" and r["action"] == "train" and r["v2_method"] != "CAND-noE":
        m = CAND if r["v2_method"] == "CAND" else r["v2_method"]
        RUNS.append((r["id"], "%s/runs/%s_k%s_%s" % (r["scene"], r["cond_base"], r["k"], m), int(r["curve"]),
                     int(m.endswith("E")), m, int(r["k"])))
assert len(RUNS) == 72, len(RUNS)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def tsv(p):
    with open(p) as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


lam = json.load(open(os.path.join(OUT, "lambda.json")))
cache_idx = json.load(open(os.path.join(OUT, "match_cache", "index.json")))
manifest_sha = sha("/home/ryan/ws/vamr/wp4v2/code/%s/MANIFEST.sha256" % BUNDLE)
log, attempts = {}, {}
for r in csv.reader(open(os.path.join(OUT, "formal_log.tsv")), delimiter="\t"):
    if len(r) > 3 and r[1] == "s06" and r[0] >= "2026-12-15 09:05":
        log[r[2]] = r
        attempts[r[2]] = attempts.get(r[2], 0) + 1
res = {"bundle": BUNDLE, "manifest_sha256": manifest_sha, "lambda_frozen": lam["lambda"], "runs": {}}
all_ok = True
for tid, run, curve, epi, meth, k in RUNS:
    rd = os.path.join(OUT, run)
    p = []
    try:
        m = json.load(open(os.path.join(rd, "run_meta.json")))
    except Exception as e:
        res["runs"][tid] = {"run": run, "ok": False, "problems": ["run_meta.json: %r" % e]}
        all_ok = False
        print("%s %-44s PROBLEM run_meta.json missing/unreadable" % (tid, run))
        continue
    if m.get("train_exit") != 0:
        p.append("train_exit %r" % m.get("train_exit"))
    if m.get("record_problems"):
        p.append("record_problems %s" % m["record_problems"])
    if m["code"].get("bundle") != BUNDLE or m["code"].get("MANIFEST.sha256") != manifest_sha:
        p.append("code %s" % m["code"])
    if int(m["max_iters"]) != 30000:
        p.append("max_iters %s" % m["max_iters"])
    if m["seeds"].get("machine") != k or m["seeds"].get("train_cameras_sampling") != k or (epi and m["seeds"].get("epipolar") != k):
        p.append("seeds %s" % m["seeds"])
    for k, v in m["inputs"].items():
        if v in (None, "") and k != "condition_input_hash":
            p.append("input hash %s missing" % k)
    for k in ("torch", "gsplat", "nerfstudio", "opencv", "nerfstudio_commit", "host", "gpu_driver"):
        if not m["versions"].get(k):
            p.append("version %s missing" % k)
    if not m.get("argv"):
        p.append("argv missing")
    cfg = glob.glob(os.path.join(rd, "ns", "**", "config.yml"), recursive=True)
    if not cfg:
        p.append("ns config.yml missing")
    e = m.get("epipolar")
    if epi:
        if not e:
            p.append("epipolar record missing")
        else:
            if e.get("lambda") != lam["lambda"]:
                p.append("lambda %r != frozen %r" % (e.get("lambda"), lam["lambda"]))
            if e.get("npz_sha256") != sha(e["npz"]):
                p.append("match cache sha256 differs from the file")
    elif e:
        p.append("non-E run has an epipolar record")
    # logs
    lr = CK.lrlog(rd)
    if lr["problems"]:
        p.append("lrlog: %s" % lr["problems"][:3])
    loss = tsv(os.path.join(rd, "v2rec", "loss_log.tsv"))
    nonfinite = sum(1 for r in loss for k, v in r.items() if k != "step" and v not in ("", None) and not math.isfinite(float(v)))
    if nonfinite or not loss:
        p.append("loss_log: %d rows, %d non-finite" % (len(loss), nonfinite))
    epi_rows = None
    if epi:
        epi_rows = tsv(os.path.join(rd, "v2rec", "epi_log.tsv"))
    cams = sorted(os.path.basename(f) for f in glob.glob(os.path.join(rd, "v2rec", "cameras", "step-*.npz")))
    if cams != ["step-%06d.npz" % n for n in (0, 3000, 9000, 18000, 30000)]:
        p.append("camera exports %s" % cams)
    snaps = sorted(os.path.basename(f) for f in glob.glob(os.path.join(rd, "v2rec", "snapshots", "step-*.ckpt")))
    if curve and snaps != ["step-%06d.ckpt" % n for n in (0, 3000, 9000, 18000)]:
        p.append("snapshots %s" % snaps)
    ev = os.path.join(rd, "eval_v2")
    for f in ("val_metrics.json", "val_record.json", "val_summary.json", "val_exp1_cameras.npz", "val_exp1_cameras.json",
              "val_depth_P00.npz"):
        if not os.path.exists(os.path.join(ev, f)):
            p.append("eval_v2/%s missing" % f)
    summ = json.load(open(os.path.join(ev, "val_summary.json")))
    if not summ.get("checks_pass"):
        p.append("eval_v2 checks failed %s" % summ.get("checks_failed"))
    snap_ok = None
    if curve:
        sd = [os.path.join(rd, "eval_v2_snap", "step-%06d" % n, "val_summary.json") for n in (0, 3000, 9000, 18000)]
        snap_ok = all(os.path.exists(f) and json.load(open(f)).get("checks_pass") for f in sd)
        if not snap_ok:
            p.append("snapshot scorings incomplete / checks failed")
    cost = json.load(open(os.path.join(rd, "cost.json")))
    oom = any("out of memory" in l.lower() for l in open(os.path.join(rd, "train.log"), errors="replace"))
    if oom:
        p.append("OOM text in train.log")
    if meth.startswith("DOF"):
        fs = json.load(open(os.path.join(rd, "v2rec", "final_state.json")))
        pg = [g for g in fs["groups"] if g.startswith("camera_opt")]
        want = ["camera_opt_rot"] if meth == "DOFrot" else ["camera_opt_trans"]
        if pg != want:
            p.append("DOF pose groups %s != %s" % (pg, want))
    lg = log.get(tid)
    if not lg or lg[3] != "ok":
        p.append("formal_log row %s" % lg)
    res["runs"][tid] = {"run": run, "ok": not p, "problems": p, "formal_log": lg, "attempts": attempts.get(tid), "lrlog_rows": lr["rows"],
                        "lrlog_strategy": lr["strategy"], "loss_rows": len(loss), "epi_rows": len(epi_rows) if epi_rows else None,
                        "camera_exports": cams, "snapshots": snaps, "snapshot_scorings_ok": snap_ok, "config_yml": cfg[:1],
                        "lambda": e.get("lambda") if e else None, "cache_npz_sha256": e.get("npz_sha256") if e else None,
                        "inputs": m["inputs"], "code": m["code"], "train_wall_s": cost.get("train_wall_s"),
                        "eval_wall_s": cost.get("eval_wall_s"), "peak_gpu_mem_reserved_mb": cost.get("peak_gpu_mem_reserved_mb")}
    all_ok &= not p
    print("%s %-44s %s %s" % (tid, run, "OK" if not p else "PROBLEM", "; ".join(p)))
res["all_ok"] = all_ok
json.dump(res, open(os.path.join(OUT, "checks", "s06_records.json"), "w"), indent=1, default=str)
print("ALL_OK" if all_ok else "SOME_PROBLEMS")
