#!/usr/bin/env python3
"""Diagnosis only (after the result of rule 23.24 was read): what would lower limits recognise, and what would a correction do to such weak jitter?
Same recordings, seeds and random streams as the test, seven recordings with loops; new are inputs with jitter at level 2 and a correction that is made in any case.
Nothing here changes the frozen decision (heldout_decide.py) or its limits.
    python -I diag_lower_limits.py <bundle> run <folder of the sequences> <out.jsonl> <processes>        about two minutes
    python    diag_lower_limits.py -        show <out.jsonl> <heldout_test.jsonl>"""
import json
import sys
from pathlib import Path
from statistics import median

SEQ = {"fr1_360": 14, "fr1_desk2": 15, "fr1_floor": 16, "fr2_flowerbouquet": 25, "fr2_rpy": 26, "fr3_nostructure_texture_near_withloop": 35, "fr3_structure_texture_far": 36}
PARTS = {"rotation jitter": ("pose_rot",), "position jitter": ("pose_trans",), "mixed jitter": ("pose_rot", "pose_trans")}
SIZE = {"L2 office": {"pose_rot": 0.0563, "pose_trans": 0.0947}, "L2 desk": {"pose_rot": 0.107, "pose_trans": 0.159}, "L3": {"pose_rot": 0.241, "pose_trans": 0.406}}


def one(a):
    root, name, k, cond, lev = a
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import numpy as np
    import threshold_new_scenes as T
    import v2_pert as VP
    import heldout_decide as HD
    from robust3dgs.v4p import backend as BE, splitprior as SP
    HD.BLOCKS = 1                                                              # drift is not looked at here; the jitter numbers do not depend on it
    out = Path(root) / name
    X0 = np.load(str(out / "pkg/X.npz"), allow_pickle=False)["X"].astype(float)
    z = np.load(str(out / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(z[q + "_pairs"], z[q + "_Z"])] for q in ("gap", "loop"))
    X = X0.copy()
    for q in PARTS.get(cond, ()):
        X, _ = VP.perturb_poses(q, SIZE[lev][q], X, np.random.default_rng(np.random.SeedSequence([T.ENTROPY, SEQ[name], T.KIND_ID[q], k])).standard_normal((len(X0), 3)))
    g, jt = HD.gains(X, gap, loops), BE.jitter_test(X, gap)
    r, p = cond in ("clean", "rotation jitter", "mixed jitter"), cond in ("clean", "position jitter", "mixed jitter")          # the disturbed part (clean: both) is corrected in any case
    Y = SP.b1s(X, gap, dict(jt, ratio_rot=99.0 if r else 1.0, ratio_trans=99.0 if p else 1.0))[0]
    return {"name": name, "k": k, "cond": cond, "level": lev, "jitter_rot": g["jitter_rot"], "jitter_pos": g["jitter_pos"], "ratio_rot": float(jt["ratio_rot"]), "ratio_trans": float(jt["ratio_trans"]),
            "before": T.err(X, X0), "corrected": T.err(Y, X0)}


def run(root, dst, procs):
    from multiprocessing import get_context
    A = [(root, n, k, c, l) for n in SEQ for k in (4, 5, 6) for c, l in [("clean", "none")] + [(c, l) for l in SIZE for c in PARTS]]
    with get_context("spawn").Pool(int(procs)) as pool, open(dst, "w") as fh:
        for r in pool.imap_unordered(one, A, chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()


def show(src, test):
    W, R = ([json.loads(l) for l in open(f, encoding="utf-8")] for f in (src, test))
    T = {(r["name"], r["k"], r["cond"], r["level"]): r for r in R}
    d = [abs(w[g] - T[(w["name"], w["k"], w["cond"], {"none": 0, "L3": 3}[w["level"]])]["heldout"][g]) for w in W if w["level"] in ("none", "L3") for g in ("jitter_rot", "jitter_pos")]
    print("%d inputs; control: %d numbers were also in the test, largest difference %.1e" % (len(W), len(d), max(d)))
    P = [r for r in R if r["loops"] >= 10]
    old = lambda r: (max(r["heldout"]["jitter_rot"], r["heldout"]["jitter_pos"]), max(r["fixed"]["ratio_rot"], r["fixed"]["ratio_trans"]))
    new = lambda w: (max(w["jitter_rot"], w["jitter_pos"]), max(w["ratio_rot"], w["ratio_trans"]))
    S = {"no jitter": [old(r) for r in P if "jitter" not in r["cond"]], "exact": [old(r) for r in P if r["cond"] == "clean"], **{l: [new(w) for w in W if w["level"] == l] for l in ("L2 office", "L2 desk")},
         **{"L%d" % l: [old(r) for r in P if "jitter" in r["cond"] and r["level"] == l] for l in (3, 4, 5)}}
    for i, (what, limits) in enumerate((("held-out loops, limit in percent", (30, 28, 25, 22, 20, 15, 12, 10, 8, 6, 5, 4)), ("fixed test, limit of the ratio", (12, 10, 8, 6, 5, 4, 3.5, 3, 2.5, 2)))):
        print("\n%s: inputs reported as jitter\n%6s " % (what, "") + "".join("%14s" % ("%s /%d" % (s, len(v))) for s, v in S.items()))
        for t in limits:
            print("%6s " % t + "".join("%14d" % sum(x[i] >= t / (100 if i == 0 else 1) for x in v) for v in S.values()))
    print("\nif the disturbed part is corrected in any case: median error before -> after (better / worse)")
    for l in ("none", *SIZE):
        for c in (("clean",) if l == "none" else PARTS):
            q = [w for w in W if w["level"] == l and w["cond"] == c]
            print("  %-10s %-16s" % (l, c), " ".join("%s %.3f -> %.3f (%d / %d)  " % (u, median(w["before"][u] for w in q), median(w["corrected"][u] for w in q), sum(w["corrected"][u] < w["before"][u] for w in q),
                  sum(w["corrected"][u] > w["before"][u] for w in q)) for u, s in (("rot", "rotation"), ("pos", "position")) if c in ("clean", "mixed jitter") or c.startswith(s)))


if __name__ == "__main__":
    {"run": run, "show": show}[sys.argv[2]](*sys.argv[3:])
