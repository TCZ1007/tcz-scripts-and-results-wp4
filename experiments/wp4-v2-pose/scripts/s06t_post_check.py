"""s06t post-check (CPU, read-only apart from its own JSON): after the single test scoring.
1. model list: pre_test_hashes.json models == s06t_expected_models.json (same order), decision hashes as before;
2. every model: test_summary.json checks_pass, test_metrics.json split 'test', four cells for every view, views == the
   scene's test split names (split.json); formal_log test rows: one per model, ok/FAILED counts;
3. before/after snapshot of outputs/: files changed / removed / added, classified;
4. K2/K3 input files (T002-T005) unchanged.
Writes outputs/checks/s06t_post.json.  Usage (env.sh sourced): python s06t_post_check.py"""
import csv, hashlib, json, os, subprocess, sys

OUT = os.environ["OUT"]
WS = os.environ["WS"]
SC = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
BRIEF = {"candidate.json": "f667c7e9121b9d2aa7730c22e33199af59dccdbc6eec9b6cc47ec6f24cd7a0bc",
         "verdict.json": "20cd1217ce9d86ce3a98ae0fa93e7ea2b49629e2d67df536a97d55042ddb815d"}
rd = lambda p: json.load(open(p))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
res, bad = {}, []

# 1. lists and decision hashes
exp = rd(os.path.join(OUT, "checks", "s06t_expected_models.json"))
pre = rd(os.path.join(OUT, "test", "pre_test_hashes.json"))
extra = rd(os.path.join(OUT, "test", "pre_test_extra_hashes.json"))
res["pre_test_hashes"] = {k: pre.get(k) for k in ("candidate.json", "verdict.json", "time")}
res["pre_test_hashes"]["n_models"] = len(pre["models"])
res["list_equal_expected"] = pre["models"] == [m["model"] for m in exp["models"]]
res["pre_hashes_equal_brief"] = all(pre.get(k) == v for k, v in BRIEF.items())
now = {f: sha(os.path.join(OUT, f)) for f in extra["sha256"] if not f.startswith("checks/s06t_")}
res["decision_files_now_vs_pre_extra"] = {f: (h == extra["sha256"][f]) for f, h in now.items()}
if not res["list_equal_expected"]:
    bad.append("model list differs from expected")
if not res["pre_hashes_equal_brief"]:
    bad.append("pre_test_hashes differ from the brief")
bad += ["%s changed" % f for f, ok in res["decision_files_now_vs_pre_extra"].items() if not ok]

# 2. per model
splits = {s: sorted(f["rgb"] for f in rd(os.path.join(WS, "data", L, "split.json"))["frames"] if f["split"] == "test")
          for s, L in SC.items()}
res["test_views_per_scene"] = {s: len(v) for s, v in splits.items()}
per = []
for m in exp["models"]:
    o = m["out"]
    base = m["model"].rstrip("/")
    scene = [s for s in SC if ("/%s/" % s) in base or ("/%s_" % s) in base or os.path.basename(base).startswith(s)
             or SC[s] in base]
    e = {"id": m["id"], "segment": m["segment"], "kind": m["kind"], "model": m["model"], "out": o,
         "scene": scene[0] if len(scene) == 1 else None}
    try:
        sm = rd(os.path.join(o, "test_summary.json"))
        mt = rd(os.path.join(o, "test_metrics.json"))
        views = mt["views"]
        e["checks_pass"] = bool(sm.get("checks_pass"))
        e["checks_failed"] = sm.get("checks_failed")
        e["split_test"] = mt.get("split") == "test"
        e["n_views"] = len(views)
        e["views_equal_split"] = e["scene"] is not None and sorted(views) == splits[e["scene"]]
        e["four_cells_all_views"] = all(set(mt["cells"][c]) == set(views) for c in ("P00", "P01", "P10", "P11"))
        e["ok"] = all(e[k] for k in ("checks_pass", "split_test", "views_equal_split", "four_cells_all_views"))
    except Exception as ex:
        e["ok"] = False
        e["error"] = repr(ex)
    per.append(e)
res["models_ok"] = sum(e["ok"] for e in per)
res["models"] = len(per)
bad += ["%s %s not ok" % (e["id"], e["out"]) for e in per if not e["ok"]]
rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(OUT, "formal_log.tsv")) if l.rstrip("\n").endswith("\ttest")]
res["formal_log_test_rows"] = {"rows": len(rows), "ok": sum(r[3] == "ok" for r in rows),
                               "failed": sum(r[3] != "ok" for r in rows), "distinct_ids": len({r[2] for r in rows}),
                               "first": rows[0][0] if rows else None, "last": rows[-1][0] if rows else None}
if res["formal_log_test_rows"]["ok"] != len(per) or res["formal_log_test_rows"]["rows"] != len(per):
    bad.append("formal_log test rows %s" % res["formal_log_test_rows"])

# 3. snapshot diff
post_snap = os.path.join(OUT, "checks", "s06t_post_snapshot.json")
subprocess.check_call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "s06t_snapshot.py"), OUT, post_snap])
a, b = rd(os.path.join(OUT, "checks", "s06t_pre_snapshot.json")), rd(post_snap)
fa, fb = a["files"], b["files"]
changed = sorted(k for k in fa if k in fb and fa[k] != fb[k])
removed = sorted(k for k in fa if k not in fb)
added = sorted(k for k in fb if k not in fa)
outs = [os.path.relpath(m["out"], os.path.realpath(OUT)) for m in exp["models"]]


def cls_added(k):
    if any(k.startswith(o + "/") for o in outs):
        return "sealed_v2 of a listed model"
    if k.startswith("test/"):
        return "test/"
    if k.startswith("logs/test_"):
        return "logs/test_*.log"
    if k.startswith("checks/s06t_"):
        return "checks/s06t_* (this step)"
    return "OTHER"


PRE_T = os.path.getmtime(os.path.join(OUT, "test", "pre_test_hashes.json"))   # written right before the first test score


def cls_changed(k):
    if k in ("formal_log.tsv", "start.log"):
        return k
    # the queue re-runs the s03-s06 gates at every start (K2/K3 acceptance file rewritten, checks.log appended); allowed
    # only if the file was last written before pre_test_hashes.json, i.e. before any test score (content checked locally)
    if k in ("checks/K23_acceptance.json", "logs/checks.log") and os.path.getmtime(os.path.join(OUT, k)) <= PRE_T:
        return "gate re-run at queue start, before the test segment"
    if k.endswith("/cost.json"):
        return "cost.json (eval_wall_s of the test scoring)"
    return "OTHER"


res["snapshot"] = {"pre_files": len(fa), "post_files": len(fb), "links_equal": a["links"] == b["links"],
                   "removed": removed, "changed": {}, "added": {}}
for k in changed:
    res["snapshot"]["changed"].setdefault(cls_changed(k), []).append(k)
for k in added:
    res["snapshot"]["added"].setdefault(cls_added(k), []).append(k)
summ = {"changed": {c: len(v) for c, v in res["snapshot"]["changed"].items()},
        "added": {c: len(v) for c, v in res["snapshot"]["added"].items()}, "removed": len(removed)}
res["snapshot_summary"] = summ
if removed or "OTHER" in res["snapshot"]["changed"] or "OTHER" in res["snapshot"]["added"] or not res["snapshot"]["links_equal"]:
    bad.append("unexpected file changes: %s" % summ)
# val result files (eval_v2*, val_*) must be unchanged
val_changed = [k for k in changed if "/eval_v2" in k or os.path.basename(k).startswith("val_")]
res["val_result_files"] = {"in_pre": sum(1 for k in fa if "/eval_v2" in k or os.path.basename(k).startswith("val_")),
                           "changed": val_changed}
bad += ["val file changed: %s" % k for k in val_changed]

# 4. K2/K3 inputs
d = rd(os.path.join(OUT, "checks", "k23_inputs.json"))
k23 = [p for p, h in d.items() if sha(os.path.join(OUT, p)) != h]
res["k23_inputs"] = {"files": len(d), "changed": k23}
bad += ["k23 input changed: %s" % p for p in k23]

res["per_model"] = per
res["problems"] = bad
res["RESULT"] = "PASS" if not bad else "FAIL"
json.dump(res, open(os.path.join(OUT, "checks", "s06t_post.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k not in ("per_model", "snapshot")}, indent=1))
print("cost.json changed:", len(res["snapshot"]["changed"].get("cost.json (eval_wall_s of the test scoring)", [])))
