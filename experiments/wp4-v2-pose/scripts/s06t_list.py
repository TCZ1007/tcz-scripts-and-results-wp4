"""s06t: the model list the queue's run_test will score (same selection code path, read-only), plus segment status.
Run from bundle e's formal_v2 with env.sh sourced.  Writes outputs/checks/s06t_expected_models.json.
Usage: python /home/ryan/ws/vamr/wp4v2/scripts/s06t_list.py"""
import json, os, sys

sys.path.insert(0, os.getcwd())
import wp4v2_queue as Q  # noqa: E402

c = Q.Ctx()
rows = Q.load_rows(c)
res = Q.candidate(c)
print("candidate decision:", res.get("decision"), "| candidate:", (res.get("result") or res).get("candidate"),
      "| pairing_runs_needed:", res.get("pairing_runs_needed"))
models, missing = [], []
for r in rows:
    if r["action"] == "rescore":
        models.append({"id": r["id"], "segment": r["segment"], "kind": "rescore", "model": r["source"],
                       "out": os.path.join(c.out, os.path.dirname(r["out_dir"]), "sealed_v2")})
    elif r["action"] == "train" and r["segment"] != "test":
        m = Q.resolve_method(c, r)
        if m is None or (r["v2_method"] == "CAND-noE" and not (res or {}).get("pairing_runs_needed")):
            continue
        rd = Q.run_dir(c, r, m)
        if os.path.exists(os.path.join(rd, "slim.ckpt")):
            models.append({"id": r["id"], "segment": r["segment"], "kind": "train", "method": m, "model": rd,
                           "out": os.path.join(rd, "sealed_v2")})
        else:
            missing.append((r["id"], rd))
by = {}
for m in models:
    by[m["segment"]] = by.get(m["segment"], 0) + 1
print("models: %d  by segment: %s" % (len(models), by))
print("train rows without slim.ckpt (not scored by the queue): %d %s" % (len(missing), missing[:5]))
print("distinct model paths: %d, distinct out dirs: %d" % (len({m["model"] for m in models}), len({m["out"] for m in models})))
print("sources present: %d / %d" % (sum(os.path.exists(m["model"]) for m in models), len(models)))
print("out dirs already present: %d" % sum(os.path.exists(m["out"]) for m in models))
for seg in Q.SEGMENTS[:-1]:
    sr = Q.segment_rows(c, rows, seg)
    print("segment %-4s: %3d / %3d done" % (seg, sum(Q.row_done(c, r) for r in sr), len(sr)))
with open(os.path.join(c.out, "checks", "s06t_expected_models.json"), "w") as fh:
    json.dump({"n": len(models), "by_segment": by, "missing_train": missing, "models": models}, fh, indent=1)
