#!/usr/bin/env python3
"""Diagnosis only: does the decision of rule 23.24 (heldout_decide.py) agree with the fixed limits of Method B on ALL pose conditions of the final experiment, also those of
phase 2 that have not been solved yet?  Conditions that change poses only use the images of Clean, so their measurements are those of Clean with the same seed.  Nothing is scored
and nothing is written into the folders of the final experiment.  The exposure conditions L3, L4 and the showcase need new images and are not covered.
    <wp2 python> diag_same_decision.py inputs <folder of v23_spec.py> <out.npz>            in ~/wp2_local/scripts_v4p's environment
    python -I    diag_same_decision.py decide <inputs.npz> <out.jsonl> <processes>         bundle environment, about two minutes; continues an interrupted run
    python       diag_same_decision.py show   <out.jsonl> <folder with stored/*.jsonl or -> """
import json
import os
import sys
from pathlib import Path

NEW = ["rot3", "rot4", "trans3", "trans4", "mix3", "mix4", "yaw3", "dtr3", "mix3+yaw3", "mix4+yaw4", "mix3+dtr3", "mix4+dtr4"]
CONTROL = ["mix5", "dtr4"]


def inputs(spec, dst):
    import numpy as np
    sys.dont_write_bytecode = True
    sys.path[:0] = [os.path.expanduser("~/wp2_local/scripts_v4p"), spec]
    import v2_cond as VC
    import v23_spec as SP
    out = {}
    for s in SP.SCENES:
        ctx = VC.scene_context(SP.SCENE_DIR[s]) if SP.SCENE_DIR[s] in getattr(VC.V, "SCENES", {}) else VC.scene_context(s)
        for c in NEW + CONTROL:
            for k in SP.SEEDS:
                out["%s|%s|%d|%s" % (s, c, k, SP.cond_name(s, c, k))] = VC.pose_chain(ctx, SP.comps(s, c), k)[0]
        out["%s|exact|0|%s_clean" % (s, s)] = np.asarray(ctx["c2w_train"], float)
    np.savez(dst, **out)
    print(len(out), "inputs")


def one(a):
    src, key = a
    import numpy as np
    B = os.environ["WP4V4P_BUNDLE"]
    sys.path[:0] = [str(Path(__file__).resolve().parent), B + "/Towards_Robuster_3DGS", B + "/wp2gen"]
    argv, sys.argv = sys.argv, [sys.argv[0], B]                                # threshold_new_scenes.py reads the bundle from its first argument
    import threshold_new_scenes as T
    sys.argv = argv
    import heldout_decide as HD
    from audit_methodB_clean import decide
    from robust3dgs.v4p import backend as BE
    s, c, k, name = key.split("|")
    z0 = np.load(src, allow_pickle=False)
    X, ref = z0[key].astype(float), z0["%s|exact|0|%s_clean" % (s, s)]
    H = Path.home() / "wp4v4p"
    e = np.load(str(H / "outputs" / s / "traj" / ("%s_clean_k%s_e1s" % (s, k)) / "edges_v4p.npz"), allow_pickle=False)
    gap, loops = ([(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"].reshape(-1, 4, 4))] for q in ("gap", "loop"))
    d1, Y1, n1 = decide(X.copy(), gap, loops)
    jt = BE.jitter_test(X, gap)
    part = "r" * (jt["ratio_rot"] > 4) + "p" * (jt["ratio_trans"] > 4)
    d2, Y2, n2 = HD.decide(X.copy(), gap, loops)
    r = {"scene": s, "cond": c, "k": int(k), "name": name, "fixed": d1 + (" " + part if d1 == "corrects jitter" else ""), "heldout": d2 + (" " + n2["part"] if d2 == "corrects jitter" else ""),
         "largest_difference_of_the_outputs": float(np.abs(Y1 - Y2).max()), "before": T.err(X, ref), "after_fixed": T.err(Y1, ref), "after_heldout": T.err(Y2, ref),
         "ratio_rot": float(jt["ratio_rot"]), "ratio_trans": float(jt["ratio_trans"]), **{g: n2[g] for g in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint")}}
    if c in CONTROL:                                                           # solved by the final experiment: same input, same measurements, same output?
        f = [q for q in (H / "data/pkg" / s / name, H / "data/pkg" / s / name.rsplit("_k", 1)[0]) if q.exists()][0]
        d = H / "outputs" / s / "traj" / ((name if "_k" in name else name + "_k" + k) + "_e1s")
        u = np.load(str(d / "edges_v4p.npz"), allow_pickle=False)
        r["control"] = {"input": float(np.abs(X - np.load(str(f / "train/X.npz"), allow_pickle=False)["X"]).max()), "gap": bool(np.array_equal(u["gap_Z"], e["gap_Z"])),
                        "output": float(np.abs(Y1 - np.load(str(d / "Y.npz"), allow_pickle=False)["Y"]).max())}
    return r


def run(src, dst, procs):
    from multiprocessing import get_context
    import numpy as np
    done = {(r["scene"], r["cond"], str(r["k"])) for r in map(json.loads, open(dst))} if os.path.exists(dst) else set()          # an interrupted run continues here
    K = [q for q in np.load(src, allow_pickle=False).files if "|exact|" not in q and tuple(q.split("|")[:3]) not in done]
    with get_context("spawn").Pool(min(int(procs), len(K))) as pool, open(dst, "a") as fh:
        for r in pool.imap_unordered(one, [(src, q) for q in K], chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()


def show(src):
    R = sorted((json.loads(l) for l in open(src, encoding="utf-8")), key=lambda r: (r["scene"], (NEW + CONTROL).index(r["cond"]), r["k"]))
    C = [r["control"] for r in R if "control" in r]
    print("control, %d solved inputs: input differs by %.0e at most, neighbour measurements identical %s, output of the fixed limits differs by %.1e m at most" % (
        len(C), max(c["input"] for c in C), all(c["gap"] for c in C), max(c["output"] for c in C)))
    N = [r for r in R if r["cond"] in NEW]
    same = [r for r in N if r["fixed"] == r["heldout"]]
    print("phase 2: same decision for %d of %d inputs, outputs then differ by %.1e at most" % (len(same), len(N), max([r["largest_difference_of_the_outputs"] for r in same] or [0])))
    for c in NEW:
        for s in ("fr1", "fr3"):
            q = [r for r in N if r["cond"] == c and r["scene"] == s]
            print("  %-10s %s  fixed: %-66s held-out: %s" % (c, s, " / ".join(r["fixed"] for r in q), " / ".join(r["heldout"] for r in q)))
    print("different:")
    for r in N:
        if r["fixed"] != r["heldout"]:
            print("  %-46s fixed %-20s held-out %-20s | before %.2f cm %.2f deg, fixed %.2f %.2f, held-out %.2f %.2f | ratios %.2f %.2f gains %.0f %.0f %.0f %.0f" % (r["name"] + ("" if "_k" in r["name"] else " k%d" % r["k"]), r["fixed"], r["heldout"],
                  r["before"]["pos"], r["before"]["rot"], r["after_fixed"]["pos"], r["after_fixed"]["rot"], r["after_heldout"]["pos"], r["after_heldout"]["rot"], r["ratio_rot"], r["ratio_trans"], *(100 * r[g] for g in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint"))))


if __name__ == "__main__":
    {"inputs": inputs, "decide": run, "show": show}[sys.argv[1]](*sys.argv[2:])
