#!/usr/bin/env python3
"""Test of rule 23.43: the seventh version (real_errors_v7.py: one graph per explanation of the growing error, the solutions averaged) against the sixth (the sizes averaged, one graph), on small
drift too.  Trajectories only: CPU, no training, no rendering.  Inside WSL with the bundle environment:
  python -I real_errors_v7_test.py <bundle> run  <processes> <laws.json> <jsonl> <inputs> <seeds> <name> ...              all versions
  python -I real_errors_v7_test.py <bundle> add  <processes> <laws.json> <jsonl> <stored jsonl> <inputs> <name> ...       only the seventh; the others are taken from the test of rule 23.40.
                                                                                      Where the sixth read no law there, both versions are the same program: copied, not computed
  python -I real_errors_v7_test.py <bundle> show  <jsonl> ...
  python -I real_errors_v7_test.py <bundle> judge <jsonl> ...
Inputs: those of real_errors_v6_test.py (y3 y4 y5 heading drift, d3 d4 d5 translation drift, slow, cam, j<input> with mixed jitter of level 5, accurate, rgbd, w1 .. w4) and
  i<input>       mixed jitter of level 4 (1.04 deg, 1.74 cm) on top
The reference is read to make the inputs and for the errors written down, never by the versions."""
import json
import statistics as st
import sys
import time
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_errors_v6_test as T6  # noqa: E402
import numpy as np  # noqa: E402

RT, U = T6.RT, (0, 1)


def make(name, tag, k, G):
    if tag[0] != "i":
        return T6.make(name, tag, k, G)
    import v2_pert as VP
    z = np.random.default_rng([20261227, sum(map(ord, name)), k]).standard_normal((2, len(G), 3))
    return VP.perturb_poses("pose_trans", 1.74, VP.perturb_poses("pose_rot", 1.04, T6.make(name, tag[1:], k, G), z[0])[0], z[1])[0]


def _one(a):
    import real_errors_v6 as R6
    import real_errors_v7 as R7
    from robust3dgs.v4p import heldout_decide as HD
    laws, name, tag, k, r = a
    T6.RO.half_turns()
    G, _ = T6.RO.load(T6.RO.folder(T6.NR.parent / "odometry", name))
    X, E, (gap, loops) = make(name, tag, k, G), lambda P: [round(float(v), 4) for v in RT.DT._errors(P, G)], RT.measured(name, k)
    share, q, new = RT.shares(name, k, loops), json.loads(Path(laws).read_text())[name], r is None
    if new:
        r = {"name": name, "input": tag, "k": k, "images": len(G), "loops": len(loops), "e_input": E(X)}
        r["decision_B"], Y, _ = HD.decide(X.copy(), gap, loops)
        r["e_B"], r["same_B"] = E(Y), bool(np.array_equal(Y, X))
    assert np.allclose(r["e_input"], E(X), atol=1e-3), (name, tag, r["e_input"], E(X))
    gap, _ = RT.measured(name, k, True)
    for v, R in ((("sixth", R6),) if new else ()) + (("seventh", R7),):
        t = time.time()
        dec, Y, W, n = R.decide(X, gap, loops, share, T6.points(name, gap, loops), [q["cm"], q["deg"]])
        r.update({"decision": dec, "e_before": E(Y), "e_" + v: E(W), "same_" + v: bool(np.array_equal(W, X)), "used_" + v: bool(n["used"]), "measured_again_" + v: bool(n.get("again")),
                  "check_" + v: [round(float(n[c]), 4) for c in ("before", "after") if c in n], "seconds_" + v: round(time.time() - t, 1)})
        r["evidence"] = [round(c["evidence"], 2) for c in n["read"]] if n.get("read") else None
        if n.get("each"):
            r["each"] = [[round(p, 4)] + [{c: (round(x[c], 4) if c != "room" else x[c]) for c in ("walk", "rate", "room")} for x in law] + E(Y)[:2] for (p, law), Y in zip(n["each"], n["solutions"])]
    return r


def pool(procs, dst, jobs):
    done = {(r["name"], r["input"], r["k"]) for r in map(json.loads, open(dst))} if Path(dst).exists() else set()
    jobs = [j for j in jobs if tuple(j[1:4]) not in done]
    print(len(jobs), "inputs", flush=True)
    with get_context("spawn").Pool(int(procs)) as p, open(dst, "a") as fh:
        for r in p.imap_unordered(_one, jobs, chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            print("%-38s %-9s | input %5.2f %5.2f |" % (r["name"], r["input"], *r["e_input"][:2]), " | ".join("%s %5.2f %5.2f" % (v, *r["e_" + v][:2]) for v in ("B", "sixth", "seventh")), "|", r.get("evidence"), flush=True)


def run(procs, laws, dst, kinds, seeds, *names):
    pool(procs, dst, [(laws, n, q, int(k), None) for q in kinds.split(",") for k in seeds.split(",") for n in names])


def add(procs, laws, dst, stored, kinds, *names):
    S, jobs, copied = {(r["name"], r["input"], r["k"]): r for r in map(json.loads, open(stored))}, [], []
    done = {(r["name"], r["input"], r["k"]) for r in map(json.loads, open(dst))} if Path(dst).exists() else set()
    for q in kinds.split(","):
        for n in names:
            r = S[n, q, 4]
            r = {**{c: r[c] for c in ("name", "input", "k", "images", "loops", "e_input", "e_B", "same_B", "e_sixth", "same_sixth")}, "used_sixth": r["used"], "measured_again_sixth": r["measured_again"], "law": r.get("law") is not None}
            if r["law"]:
                jobs.append((laws, n, q, 4, r))
            elif (n, q, 4) not in done:
                copied.append({**r, "e_seventh": r["e_sixth"], "same_seventh": r["same_sixth"], "used_seventh": r["used_sixth"], "measured_again_seventh": r["measured_again_sixth"], "copied": True})
    with open(dst, "a") as fh:
        for r in copied:
            fh.write(json.dumps(r) + "\n")
    print(len(copied), "copied (no law was read)", flush=True)
    pool(procs, dst, jobs)


ORDER = "accurate y3 y4 y5 d3 d4 d5 iy4 id4 jy5 jd5 slow cam jaccurate rgbd w1 w2 w3 w4".split()
read = lambda src: [json.loads(q) for s in src for q in open(s)]
worse = lambda r, a, b, t=0.5: any(r["e_" + a][h] > r["e_" + b][h] + t for h in U)
med = lambda q, v: [st.median(r["e_" + v][h] for r in q) for h in U]


def show(*src):
    """all inputs of a kind, medians in cm / deg; seen = the sixth version found that the error grows; harmed = more than 0.5 cm or 0.5 deg worse than the input"""
    R = read(src)
    for q in sorted({r["input"] for r in R}, key=ORDER.index):
        A = [r for r in R if r["input"] == q and r["loops"] >= 10]
        print("%-9s %2d, changed %2d | input %5.2f %5.2f |" % (q, len(A), sum(not r["same_sixth"] for r in A), *med(A, "input")), " | ".join("%s %5.2f %5.2f, harmed %d" % (v, *med(A, v), sum(worse(r, v, "input") for r in A)) for v in ("B", "sixth", "seventh")),
              "| seventh better %d, worse %d (by 0.1 cm or 0.1 deg)" % (sum(worse(r, "sixth", "seventh", 0.1) and not worse(r, "seventh", "sixth", 0.1) for r in A), sum(worse(r, "seventh", "sixth", 0.1) for r in A)), flush=True)


def judge(*src):
    """the criteria of rule 23.43"""
    R, out = [r for r in read(src) if r["loops"] >= 10], []
    for q in ORDER:
        A = [r for r in R if r["input"] == q]
        if A:
            x, y = med(A, "sixth"), med(A, "seventh")
            out.append(("a  %-9s %2d inputs, medians sixth %.2f cm %.3f deg, seventh %.2f cm %.3f deg (not worse)" % (q, len(A), *x, *y), all(v <= max(1.05 * u, u + t) for u, v, t in zip(x, y, (0.1, 0.05)))))
    A = [r for r in R if r["input"] == "y4" and not (r["same_sixth"] and r["same_seventh"])]
    x, y = med(A, "sixth"), med(A, "seventh")
    out.append(("b  y4 where a version corrects: %d inputs, input %.2f cm %.3f deg, sixth %.2f cm %.3f deg, seventh %.2f cm %.3f deg (both at least 20 %% smaller)" % (len(A), *med(A, "input"), *x, *y), all(v <= 0.8 * u for u, v in zip(x, y))))
    D = [r for r in R if r["input"] not in ("accurate", "jaccurate")]
    n = [sum(worse(r, v, "input") for r in D) for v in ("sixth", "seventh")]
    out.append(("c  made worse than the input by 0.5 cm or 0.5 deg, of %d inputs with drift: sixth %d, seventh %d (not more)" % (len(D), *n), n[1] <= n[0]))
    n = [sum(worse(r, "seventh", "sixth") for r in R), sum(worse(r, "sixth", "seventh") for r in R)]
    out.append(("d  against the sixth, by 0.5 cm or 0.5 deg: seventh worse %d, better %d (not more often worse)" % tuple(n), n[0] <= n[1]))
    for t, ok in out:
        print("yes" if ok else "NO ", "|", t)
    print("all criteria hold" if all(ok for _, ok in out) else "not all criteria hold")


if __name__ == "__main__":
    {"run": run, "add": add, "show": show, "judge": judge}[sys.argv[2]](*sys.argv[3:])
