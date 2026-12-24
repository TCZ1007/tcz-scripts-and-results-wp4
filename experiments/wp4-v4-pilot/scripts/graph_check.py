#!/usr/bin/env python3
"""Rule 23.30 (post hoc, report only): the decision of Method B, loop closures that a correction has not used, applied to the standard pose graph.
Does it return accurate poses unchanged and still let the graph correct a real odometry?  Trajectories only, CPU, inputs and measurements of rule 23.29.

  python -I graph_check.py <bundle> run  <root of rule 23.29> <processes>     120 inputs: 20 recordings, seeds k4 to k6, accurate poses and odometry
  python -I graph_check.py <bundle> show <root of rule 23.29> [<jsonl>]       threshold from the ten recordings of the choice, counts by the written criteria

graph     neighbouring input poses as links (1 cm, 0.5 deg), all measurements (5 cm, 3 deg, Huber), first frame fixed; the solve of real_odometry.py
check     as the drift check of heldout_decide.gains: ten blocks of frames, the graph is solved without every measurement that touches the block, and the loop
          closures that touch it judge the result (median 6-D disagreement over the half that moves most)
The corrections see input poses and measurements only; the reference is used for the errors afterwards and, on ten recordings, for the threshold."""
import json
import math
import statistics as st
import sys
import time
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_odometry as RO  # noqa: E402
import numpy as np  # noqa: E402

BLOCKS, MAX_LOOPS, MIN_LOOPS, ITERS = 10, 1500, 10, 60
CHOICE = ("desk", "office", "fr1_plant", "fr1_room", "fr1_teddy", "fr2_desk", "fr2_xyz", "fr2_dishes", "fr3_structure_texture_near", "fr3_teddy")
OTHERS = ("fr2_rpy", "fr3_nostructure_texture_near_withloop", "fr1_360", "fr1_desk2", "fr2_flowerbouquet", "fr3_structure_texture_far", "fr1_floor")


def graph(F, X, terms):
    links = [(i, i + 1, F.inv(X[i + 1]) @ X[i], RO.SIG) for i in range(len(X) - 1)]
    return F.solve(X, terms + links, priors=(), fixed=(0,), max_iters=ITERS)[0]


def eta(F, X, gap, loops):
    n = len(X)
    if len(loops) > MAX_LOOPS:
        loops = [loops[i] for i in np.random.default_rng(0).choice(len(loops), MAX_LOOPS, replace=False)]
    block = np.minimum((np.arange(n) * BLOCKS) // n, BLOCKS - 1)
    I, J, Zi = np.array([l[0] for l in loops]), np.array([l[1] for l in loops]), F.inv(np.array([l[2] for l in loops]))
    res = lambda Y, h: F.se3_log(Zi[h] @ F.inv(Y[J[h]]) @ Y[I[h]]) / F.EDGE_SIGMA
    x, y = [], []
    for b in range(BLOCKS):
        h = (block[I] == b) | (block[J] == b)
        if h.any():
            Y = graph(F, X, [t for t in gap + loops if block[t[0]] != b and block[t[1]] != b])
            x.append(res(X, h))
            y.append(res(Y, h))
    x, y = np.concatenate(x), np.concatenate(y)
    nx, ny, moved = np.linalg.norm(x, axis=1), np.linalg.norm(y, axis=1), np.linalg.norm(x - y, axis=1)
    top = moved >= np.median(moved)
    return 1 - float(np.median(ny[top]) / np.median(nx[top])), float(np.median(nx[top])), float(np.median(ny[top]))


def _one(a):
    root, name, k, cid = a
    F, _ = RO.half_turns()
    t0, d = time.time(), RO.folder(root, name)
    G, names = RO.load(d)
    e = np.load(str(d / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
    X = G if cid == "clean" else np.load(str(Path(root) / "odo" / (name + ".npz")), allow_pickle=False)["X"]
    RO._used()
    r = {"name": name, "k": k, "input": cid, "frames": len(X), "loops": len(loops), "eta": None, "before": RO.T.err(X, G)}
    if len(loops) >= MIN_LOOPS:
        S = graph(F, X, gap + loops)
        r["graph"] = RO.T.err(S, G)
        if cid == "odometry":                                   # the same solve as in rule 23.29
            r["same_as_23_29"] = float(np.abs(S - np.load(str(Path(root) / "out" / ("%s_k%d.npz" % (name, k))), allow_pickle=False)["graph"]).max())
        r["eta"], r["disagreement_before"], r["disagreement_after"] = eta(F, X, gap, loops)
    r.update(half_turns=RO._used()["log"], seconds=round(time.time() - t0, 1))
    return r


def run(root, procs):
    jobs = [(root, n, k, c) for n in sorted(RO.REC, key=lambda n: n not in ("fr2_xyz", "fr2_rpy", "fr3_structure_texture_far", "desk", "office")) for k in RO.SEEDS for c in ("odometry", "clean")]
    part = Path(root) / "graph_check.part"
    with get_context("spawn").Pool(int(procs)) as pool, open(part, "w") as fh:
        for i, r in enumerate(pool.imap_unordered(_one, jobs, chunksize=1)):
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            if i % 20 == 19:
                print("%d of %d inputs, %s" % (i + 1, len(jobs), time.strftime("%H:%M:%S")), flush=True)      # no result before all are done
    part.rename(Path(root) / "graph_check.jsonl")


def show(root, dst=None):
    A = sorted((json.loads(l) for l in open(Path(root) / "graph_check.jsonl")), key=lambda r: (list(RO.REC).index(r["name"]), r["k"], r["input"]))
    if dst:
        Path(dst).write_text("".join(json.dumps(r) + "\n" for r in A))
    N = [n for n in RO.REC if min(r["loops"] for r in A if r["name"] == n) >= MIN_LOOPS]
    assert sorted(N) == sorted(CHOICE + OTHERS)
    print("%d inputs; the solve equals the one of rule 23.29 within %.1e; inputs that needed the case of half a turn: %s" % (len(A), max(r.get("same_as_23_29", 0) for r in A), sorted({(r["name"], r["input"]) for r in A if r["half_turns"]})))
    top = max(r["eta"] for r in A if r["input"] == "clean" and r["name"] in CHOICE)
    limit = max(15, 5 * math.ceil(round(1.5 * 100 * top / 5, 9))) / 100
    print("largest eta on accurate poses, ten recordings of the choice: %.1f %% -> threshold %.0f %%%s" % (100 * top, 100 * limit, "   NOT SEPARABLE" if limit >= 1 else ""))
    get = lambda n, c: [r for r in A if r["name"] == n and r["input"] == c]
    print("\n%-38s %6s | accurate poses: eta [%%] per seed, graph would move them by cm deg | odometry: eta [%%] per seed, input cm deg, output cm deg" % ("recording", "loops"))
    S = {}
    for n in N:
        c, o = get(n, "clean"), get(n, "odometry")
        out = [r["graph"] if r["eta"] >= limit else r["before"] for r in o]
        S[n] = {"kept": sum(r["eta"] < limit for r in c), "taken": sum(r["eta"] >= limit for r in o),
                "no harm": all(y[h] <= r["before"][h] + 0.5 for r, y in zip(o, out) for h in ("pos", "rot")), "better": all(y[h] < r["before"][h] for r, y in zip(o, out) for h in ("pos", "rot"))}
        m = lambda q: [st.median(x[h] for x in q) for h in ("pos", "rot")]
        S[n]["out"] = m(out)
        print("%-38s %6d | %-20s %5.1f %5.2f  %s | %-20s %6.1f %6.2f -> %6.1f %6.2f  %s%s" % (n, o[0]["loops"], " ".join("%5.1f" % (100 * r["eta"]) for r in c), *m([r["graph"] for r in c]), "kept" if S[n]["kept"] == 3 else "CHANGED %d of 3" % (3 - S[n]["kept"]),
              " ".join("%5.1f" % (100 * r["eta"]) for r in o), *m([r["before"] for r in o]), *S[n]["out"], "better" if S[n]["better"] else ("no harm" if S[n]["no harm"] else "WORSE"), "" if n in CHOICE else "   (not used for the threshold)"))
    one = sum(S[n]["kept"] for n in OTHERS)
    print("\n1. accurate poses returned: %d of 21 on the seven other recordings, %d of 30 on the ten of the choice" % (one, sum(S[n]["kept"] for n in CHOICE)))
    for t, q in (("17 recordings", N), ("the seven others", OTHERS)):
        print("2. odometry, %-17s better %d, made worse %d, correction accepted in %d of %d inputs; median output %.1f cm %.2f deg" % (t, sum(S[n]["better"] for n in q), sum(not S[n]["no harm"] for n in q), sum(S[n]["taken"] for n in q), 3 * len(q), *[st.median(S[n]["out"][h] for n in q) for h in (0, 1)]))
    a, b = one == 21, 3 * sum(S[n]["better"] for n in N) >= 2 * len(N) and all(S[n]["no harm"] for n in N)
    print("3. %s, %s -> %s" % ("accurate poses are safe" if a else "accurate poses are NOT safe", "a real odometry is corrected" if b else "a real odometry is NOT corrected well", "cannot be transferred" if limit >= 1 or not (a or b) else ("the check also works with this correction" if a and b else "works in part")))


if __name__ == "__main__":
    {"run": run, "show": show}[sys.argv[2]](*sys.argv[3:])
