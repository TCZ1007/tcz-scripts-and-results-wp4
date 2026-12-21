"""Computational cost of the round-4 methods (WP4 asks for effect AND cost), from the run and solve records in the repo.

Only runs made one at a time are used (the E1 k4/k5 solves and trainings ran in parallel and are excluded; E1's cost
comes from the serial pilot runs, seed k3).  Writes outputs/cost_summary.md.
    python scripts/cost_summary.py            (from experiments/wp4-v4-pilot)
"""
import glob
import json
import os
import statistics as st

O = "outputs"


def rj(p):
    return json.load(open(p))


def stat(v):
    v = [x for x in v if x is not None]
    if not v:
        return "-"
    return "%.1f [%.1f–%.1f] (n=%d)" % (st.median(v), min(v), max(v), len(v))


rows = []

# --- CPU: pose solves (one at a time)
def solves(pattern, key="solve_total_wall_s", filt=None):
    out = {"fr1": [], "fr3": []}
    for p in glob.glob(pattern):
        c = rj(p)
        if filt and not filt(p):
            continue
        s = "fr1" if "/fr1/" in p.replace("\\", "/") else "fr3"
        out[s].append(c.get(key))
    return out


def b3_jitter(p):
    rec = rj(os.path.join(os.path.dirname(p), "solve_record.json"))
    return rec["jitter_test"]["jitter"]


b3_j = solves(O + "/formal_prep_k45/traj/*/*_b3/cost.json", filt=b3_jitter)
b3_n = solves(O + "/formal_prep_k45/traj/*/*_b3/cost.json", filt=lambda p: not b3_jitter(p))
rob = solves(O + "/formal_prep_k45/traj/*/*_robust/cost.json")
e1 = solves(O + "/gpu_pilot/traj/*/*_k3_e1/cost.json")
e1_loopbuild = solves(O + "/gpu_pilot/traj/*/*_k3_e1/cost.json", key="loop_cache_first_build_s")
match_build = solves(O + "/formal_prep_k45/traj/*/*_b3/cost.json", key="match_cache_first_build_s")
for name, d in (("B3 solve, jitter found (B1 pose graph)", b3_j), ("B3 solve, no jitter (Y = X)", b3_n),
                ("Robust solve (round 3)", rob), ("E1 solve (pilot k3)", e1),
                ("E1 loop-match cache, first build (pilot k3)", e1_loopbuild),
                ("SIFT match cache, first build (shared by all methods)", match_build)):
    rows.append(("CPU", name, stat(d["fr1"]), stat(d["fr3"])))

# --- GPU: training (one at a time) and scoring
def runs(pattern, key):
    out = {"fr1": [], "fr3": []}
    for p in glob.glob(pattern):
        q = p.replace("\\", "/")
        s = "fr1" if ("/fr1/" in q or os.path.basename(os.path.dirname(q)).startswith("fr1_")) else "fr3"
        out[s].append(rj(p).get(key))
    return out


for name, pat in (("X (plain) training", O + "/formal_baseline/runs/*/*_k[45]_plain/cost.json"),
                  ("B3 / Robust training (Y packages)", O + "/formal_prep_k45/runs/*/*_k[45]_*_plain/cost.json"),
                  ("Frozen training (per-image gain)", O + "/formal_prep_k45/runs/*/*_k[45]_frozen/cost.json"),
                  ("E1 training (pilot k3)", O + "/gpu_pilot/runs/*/*_k3_e1_plain/cost.json")):
    t = runs(pat, "train_wall_s")
    m = runs(pat, "peak_gpu_mem_reserved_mb")
    rows.append(("GPU", name + " — wall s", stat(t["fr1"]), stat(t["fr3"])))
    rows.append(("GPU", name + " — peak reserved MB", stat(m["fr1"]), stat(m["fr3"])))
sc = runs(O + "/expo_diag/*_k3_*/val_cost.json", "scoring_wall_s")
rows.append(("GPU", "Scoring, val views (pilot k3)", stat(sc["fr1"]), stat(sc["fr3"])))

lines = ["# Computational cost (round 4; median [min–max], seconds unless stated)", "",
         "Only runs made one at a time (no parallel jobs). Machine: RTX 5070 Ti Laptop 12 GB, 24 logical CPUs (WSL).",
         "Training: 30,000 steps of splatfacto, cameras frozen; the solve runs once per trajectory before training.", "",
         "| | item | fr1 | fr3 |", "|---|---|---|---|"]
lines += ["| %s | %s | %s | %s |" % r for r in rows]
lines += ["", "B3 adds one CPU solve (about 30 s, of which the SIFT match cache is about 10 s and is shared) to a "
          "training of about 6–7 minutes; when no jitter is found the solve still runs but the map is the plain one."]
open(O + "/cost_summary.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
