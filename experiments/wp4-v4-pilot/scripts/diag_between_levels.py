#!/usr/bin/env python3
"""Diagnosis only (user, 2026-12-23): from which size on is jitter between L3 and L4 recognised on desk and office, by the fixed limits of Method B and by the decision of rule
23.24, does a correction help at that size, and what does the uncorrected map lose there?  Sizes are L3 times a factor; the random streams are those of the final experiment.
No training; the loss is read from the measured curves of work package 2 (frozen cameras, aligned score, validation), linear in the logarithm of the size.
    python -I diag_between_levels.py run <inputs.npz of diag_same_decision.py> <out.jsonl> <processes>        bundle environment (WP4V4P_BUNDLE)
    python    diag_between_levels.py show <out.jsonl> <levels.csv fr1> <levels.csv fr3>
    python -I diag_between_levels.py new  <folder of the sequences> <out.jsonl> <processes>                  the seven new recordings with loops, L3.25, L3.5, L3.75
    python    diag_between_levels.py start <out.jsonl> <out of new> <heldout_test.jsonl>                      the level at which each decision starts to report jitter"""
import json
import math
import os
import sys
from pathlib import Path
from statistics import median

F = (1.0, 1.2, 1.4, 1.7, 2.05, 2.5, 3.0, 4.1)
L3 = {"fr1": {"rot": 0.439, "trans": 0.406}, "fr3": {"rot": 0.241, "trans": 0.683}}
L4 = {"fr1": {"rot": 1.8, "trans": 1.74}, "fr3": {"rot": 1.04, "trans": 2.93}}
NEW3, NEW4 = {"rot": 0.241, "trans": 0.406}, {"rot": 1.04, "trans": 1.74}      # sizes used on the new recordings (rules 23.22, 23.24)


def one(a):
    src, s, kind, k, f = a
    import numpy as np
    B = os.environ["WP4V4P_BUNDLE"]
    sys.path[:0] = [str(Path(__file__).resolve().parent), B + "/Towards_Robuster_3DGS", B + "/wp2gen"]
    argv, sys.argv = sys.argv, [sys.argv[0], B]
    import threshold_new_scenes as T
    sys.argv = argv
    import heldout_decide as HD
    from robust3dgs.v4p import backend as BE, fastpg as FP, splitprior as SP
    HD.BLOCKS = 1                                                              # drift is not looked at; the jitter numbers do not depend on it
    z0 = np.load(src, allow_pickle=False)
    ref = z0["%s|exact|0|%s_clean" % (s, s)].astype(float)
    key = [q for q in z0.files if q.startswith("%s|%s3|%d|" % (s, kind, k))][0]
    X3, X = z0[key].astype(float), ref.copy()                                  # the L3 input of the final experiment, its error scaled by f
    if kind == "trans":
        X[:, :3, 3] += f * (X3[:, :3, 3] - ref[:, :3, 3])
    else:
        w = FP.so3_log(np.swapaxes(ref[:, :3, :3], 1, 2) @ X3[:, :3, :3])
        X[:, :3, :3] = ref[:, :3, :3] @ np.array([FP.so3_exp(v) for v in f * w])
    e = np.load(str(Path.home() / "wp4v4p/outputs" / s / "traj" / ("%s_clean_k%d_e1s" % (s, k)) / "edges_v4p.npz"), allow_pickle=False)
    gap, loops = ([(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"].reshape(-1, 4, 4))] for q in ("gap", "loop"))
    g, jt, u = HD.gains(X, gap, loops), BE.jitter_test(X, gap), "rot" if kind == "rot" else "pos"
    Y = SP.b1s(X, gap, dict(jt, ratio_rot=99.0 if kind == "rot" else 1.0, ratio_trans=99.0 if kind == "trans" else 1.0))[0]
    return {"scene": s, "kind": kind, "k": k, "factor": f, "size": T.err(X, ref)[u], "corrected": T.err(Y, ref)[u], "gain": max(g["jitter_rot"], g["jitter_pos"]), "gain_own": g["jitter_rot" if kind == "rot" else "jitter_pos"],
            "ratio": max(float(jt["ratio_rot"]), float(jt["ratio_trans"]))}


def run(src, dst, procs):
    from multiprocessing import get_context
    A = [(src, s, kind, k, f) for f in F for s in L3 for kind in ("rot", "trans") for k in (4, 5, 6)]
    with get_context("spawn").Pool(int(procs)) as pool, open(dst, "w") as fh:
        for r in pool.imap_unordered(one, A, chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()


def one_new(a):
    root, name, sid, kind, k, lev = a
    import numpy as np
    B = os.environ["WP4V4P_BUNDLE"]
    sys.path[:0] = [str(Path(__file__).resolve().parent), B + "/Towards_Robuster_3DGS", B + "/wp2gen"]
    argv, sys.argv = sys.argv, [sys.argv[0], B]
    import threshold_new_scenes as T
    sys.argv = argv
    import heldout_decide as HD
    import v2_pert as VP
    from robust3dgs.v4p import backend as BE
    HD.BLOCKS = 1
    X0 = np.load(str(Path(root) / name / "pkg/X.npz"), allow_pickle=False)["X"].astype(float)
    z = np.load(str(Path(root) / name / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(z[q + "_pairs"], z[q + "_Z"])] for q in ("gap", "loop"))
    q, size = "pose_" + kind, NEW3[kind] * (NEW4[kind] / NEW3[kind]) ** (lev - 3)
    X, _ = VP.perturb_poses(q, size, X0.copy(), np.random.default_rng(np.random.SeedSequence([T.ENTROPY, sid, T.KIND_ID[q], k])).standard_normal((len(X0), 3)))
    g, jt = HD.gains(X, gap, loops), BE.jitter_test(X, gap)
    return {"scene": name, "kind": kind, "k": k, "level": lev, "gain": max(g["jitter_rot"], g["jitter_pos"]), "ratio": max(float(jt["ratio_rot"]), float(jt["ratio_trans"]))}


def new(root, dst, procs):
    from multiprocessing import get_context
    SEQ = {"fr1_360": 14, "fr1_desk2": 15, "fr1_floor": 16, "fr2_flowerbouquet": 25, "fr2_rpy": 26, "fr3_nostructure_texture_near_withloop": 35, "fr3_structure_texture_far": 36}
    A = [(root, n, i, kind, k, l) for l in (3.25, 3.5, 3.75) for n, i in SEQ.items() for kind in ("rot", "trans") for k in (4, 5, 6)]
    with get_context("spawn").Pool(int(procs)) as pool, open(dst, "w") as fh:
        for r in pool.imap_unordered(one_new, A, chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()


def start(src, src_new, test):
    R = [dict(r, level=3 + math.log(r["factor"]) / math.log(L4[r["scene"]][r["kind"]] / L3[r["scene"]][r["kind"]])) for r in map(json.loads, open(src, encoding="utf-8"))]
    R += [json.loads(l) for l in open(src_new, encoding="utf-8")]
    for r in map(json.loads, open(test, encoding="utf-8")):
        if r["loops"] >= 10 and r["cond"] in ("rotation jitter", "position jitter") and r["level"] < 5:
            R.append({"scene": r["name"], "kind": "rot" if r["cond"][0] == "r" else "trans", "k": r["k"], "level": r["level"], "gain": max(r["heldout"]["jitter_rot"], r["heldout"]["jitter_pos"]), "ratio": max(r["fixed"]["ratio_rot"], r["fixed"]["ratio_trans"])})
    S = {}
    for what, key, lim in (("left-out loops", "gain", 0.25), ("fixed limits", "ratio", 4.0)):
        for s in dict.fromkeys(r["scene"] for r in R):
            for kind in ("rot", "trans"):
                for k in (4, 5, 6):
                    q = sorted((r["level"], r[key]) for r in R if r["scene"] == s and r["kind"] == kind and r["k"] == k)
                    i = next((i for i, (_, v) in enumerate(q) if v >= lim), None)
                    S[(what, s, kind, k)] = float("inf") if i is None else float("-inf") if i == 0 else q[i - 1][0] + (q[i][0] - q[i - 1][0]) * (lim - q[i - 1][1]) / (q[i][1] - q[i - 1][1])
    f = lambda v: "below L3" if v == float("-inf") else "above L4" if v == float("inf") else "L%.2f" % v
    for what in ("left-out loops", "fixed limits"):
        print("%s: level at which jitter starts to be reported (seeds 4 / 5 / 6), rotation | position" % what)
        for s in dict.fromkeys(q[1] for q in S):
            size = lambda kind, v: "" if abs(v) == float("inf") else " = %.2f %s" % ((L3.get(s, NEW3)[kind]) * (L4.get(s, NEW4)[kind] / L3.get(s, NEW3)[kind]) ** (v - 3), {"rot": "deg", "trans": "cm"}[kind])
            print("  %-38s" % s, " | ".join(" / ".join(f(S[(what, s, kind, k)]) for k in (4, 5, 6)) + "  (median%s)" % size(kind, median(S[(what, s, kind, k)] for k in (4, 5, 6))) for kind in ("rot", "trans")))
        v = [x for q, x in S.items() if q[0] == what]
        print("  all: median %s, smallest %s, largest %s, below L3 %d of %d" % (f(median(v)), f(min(v)), f(max(v)), sum(x == float("-inf") for x in v), len(v)))


def show(src, *csvs):
    import csv
    R = [json.loads(l) for l in open(src, encoding="utf-8")]
    curve = {}
    for s, f in zip(L3, csvs):
        for r in csv.DictReader(open(f, encoding="utf-8")):
            if r["arm"] == "fixed" and r["score_type"] == "aligned" and r["kind"] in ("pose_rot", "pose_trans"):
                curve.setdefault((s, r["kind"][5:]), []).append((float(r["level"]), float(r["delta_psnr"])))

    def loss(s, kind, x):
        c = sorted(curve[(s, kind)])
        i = max([j for j in range(len(c) - 1) if c[j][0] <= x * (1 + 1e-9)] or [0])
        (a, p), (b, q) = c[i], c[i + 1]
        return p + (q - p) * math.log(x / a) / math.log(b / a)
    for s in L3:
        for kind in ("rot", "trans"):
            print("%s %s: size, as nominal level | recognised by fixed limits, by left-out loops (of 3) | error before -> after a correction | loss of the uncorrected map" % (s, {"rot": "rotation (deg)", "trans": "position (cm)"}[kind]))
            for f in F:
                q = [r for r in R if r["scene"] == s and r["kind"] == kind and r["factor"] == f]
                x = f * L3[s][kind]
                print("   %.2f  L%.1f | %d %d (gain %s %%, ratio %s) | %.2f -> %.2f (better %d of 3) | %.2f dB, %.2f dB of it back if corrected (remaining error read on the same curve)" % (x, 3 + math.log(f) / math.log(L4[s][kind] / L3[s][kind]), sum(r["ratio"] > 4 for r in q), sum(r["gain"] >= 0.25 for r in q), "/".join("%.0f" % (100 * r["gain"]) for r in sorted(q, key=lambda r: r["k"])),
                      "/".join("%.1f" % r["ratio"] for r in sorted(q, key=lambda r: r["k"])), median(r["size"] for r in q), median(r["corrected"] for r in q), sum(r["corrected"] < r["size"] for r in q), loss(s, kind, x), median(loss(s, kind, r["size"]) - loss(s, kind, r["corrected"]) for r in q)))
            for tag, hit in (("fixed limits", lambda r: r["ratio"] > 4), ("left-out loops", lambda r: r["gain"] >= 0.25)):
                miss = max(r["factor"] for r in R if r["scene"] == s and r["kind"] == kind and not hit(r))
                q = [r for r in R if r["scene"] == s and r["kind"] == kind and r["factor"] == miss]
                print("   largest size missed at least once, %-14s: %.2f (L%.1f), %d of 3 missed, loss %.2f dB, back if corrected %.2f dB" % (tag, miss * L3[s][kind], 3 + math.log(miss) / math.log(L4[s][kind] / L3[s][kind]), sum(not hit(r) for r in q), loss(s, kind, miss * L3[s][kind]),
                      median(loss(s, kind, r["size"]) - loss(s, kind, r["corrected"]) for r in q)))


if __name__ == "__main__":
    {"run": run, "show": show, "new": new, "start": start}[sys.argv[1]](*sys.argv[2:])
