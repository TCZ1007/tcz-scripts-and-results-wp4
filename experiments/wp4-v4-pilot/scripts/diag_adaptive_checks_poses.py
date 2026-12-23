#!/usr/bin/env python3
"""Exploration only (post hoc, see diag_adaptive_checks.py): pose error after Method B when the decision comes from the check on left-out loops (jitter 25 %,
drift 10 % or 15 %) instead of the fixed limits.  Recordings and conditions of rule 23.22.  The corrections are those of Method B (split prior, C1g); an input with the same
decision takes the stored result.  The reference poses are used only to measure the error.
    python -I diag_adaptive_checks_poses.py <bundle> <adaptive_checks.jsonl> <recording> <scene id> <seed>    (run in ~/wp4v4p/thr_new)
    python -I diag_adaptive_checks_poses.py table <file with the lines of all calls>"""
import collections, json, sys
from pathlib import Path
import numpy as np
TJ, TD, ENT, KID = 0.25, {"drift10": 0.10, "drift15": 0.15}, 20261223, {"pose_rot": 1, "pose_trans": 2, "drift_trans": 3}
SIZE = {"pose_rot": (0.241, 1.04, 4.44), "pose_trans": (0.406, 1.74, 7.46), "drift_yaw": (0.0237, 0.0981, 0.406), "drift_trans": (0.461, 1.98, 8.37)}
C = {"rotation jitter": ("pose_rot",), "position jitter": ("pose_trans",), "mixed jitter": ("pose_rot", "pose_trans"), "heading drift": ("drift_yaw",), "translation drift": ("drift_trans",)}
if sys.argv[1] == "table":
    R = [json.loads(l) for l in open(sys.argv[2])]; G = collections.defaultdict(list)
    for r in R: G[(r["cond"], r["level"])].append(r)
    HURT = {"rotation jitter": ("rot",), "position jitter": ("pos",), "mixed jitter": ("pos", "rot"), "heading drift": ("pos", "rot"), "translation drift": ("pos",)}
    Q = ("fixed", "drift10", "drift15"); med = lambda v: "%.2f" % np.median(v)
    better = lambda r, q: all(r[q][h] < r["before"][h] - 1e-9 for h in HURT[r["cond"]]); worse = lambda r, q: any(r[q][h] > r["before"][h] + 1e-9 for h in HURT[r["cond"]])
    harm = lambda r, q: r[q]["pos"] > r["before"]["pos"] + 0.5 or r[q]["rot"] > r["before"]["rot"] + 0.5
    print("%d inputs, nine recordings, three seeds; better / worse in the disturbed component (criterion of rule 23.22), median error after" % len(R))
    print("condition | before | fixed limits | left-out loops, drift 10 % | left-out loops, drift 15 %")
    print("exact poses (27), unchanged | " + " | ".join(str(sum(r[q] == r["before"] for r in G[("clean", 0)])) for q in Q) + " | recordings with all three unchanged: " + ", ".join("%s %d" % (q, len({r["name"] for r in G[("clean", 0)]} - {r["name"] for r in G[("clean", 0)] if r[q] != r["before"]})) for q in Q))
    for l in (5, 4, 3):
        for c in C:
            g = G[(c, l)]; print("%s L%d | %s cm %s deg | " % (c, l, med([r["before"]["pos"] for r in g]), med([r["before"]["rot"] for r in g])) + " | ".join("%d / %d of %d, %s cm %s deg" % (sum(better(r, q) for r in g), sum(worse(r, q) for r in g), len(g), med([r[q]["pos"] for r in g]), med([r[q]["rot"] for r in g])) for q in Q))
    print("made worse by more than 0.5 cm or 0.5 deg | " + " | ".join("%s %d of %d" % (q, sum(harm(r, q) for r in R), len(R)) for q in Q))
    for q in Q: print("   ", q, dict(collections.Counter("%s, %s L%d" % (r["name"], r["cond"], r["level"]) for r in R if harm(r, q))))
    sys.exit()
B, f, name, sid, k = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]); sys.dont_write_bytecode = True
sys.path[:0] = [B + "/Towards_Robuster_3DGS", B + "/wp2gen", B]
from robust3dgs.v4p import backend as BE, drift_t as DT, fastpg as F, splitprior as SP
import v2_pert as VP
S = Path("seq") / name; X0 = np.load(S / "pkg/X.npz")["X"].astype(float); n = len(X0); z = np.load(S / ("edges_k%d.npz" % k)); T = lambda p, Z: [(int(i), int(j), z) for (i, j), z in zip(p, Z)]
gap, loops = T(z["gap_pairs"], z["gap_Z"]), T(z["loop_pairs"], z["loop_Z"].reshape(-1, 4, 4))
new = {(r["c"], r["l"]): r for r in map(json.loads, open(f)) if r["kind"] == "new" and r["name"] == name and r["k"] == k}
def err(Y): return {"pos": float(100 * np.sqrt(((Y[:, :3, 3] - X0[:, :3, 3]) ** 2).sum(1).mean())), "rot": float(np.sqrt((F.rot_angle_deg(np.swapaxes(X0[:, :3, :3], 1, 2) @ Y[:, :3, :3]) ** 2).mean()))}
for d in map(json.loads, open(S / ("decide_k%d.jsonl" % k))):
    c, l = d["cond"], d["level"]; a, b = d["ratio_rot"] > 4, d["ratio_trans"] > 4; old = "jitter " + "r" * a + "p" * b if a or b else ("input" if d["unchanged"] else "drift")
    r = new.get((c, l)); q = {"name": name, "k": k, "cond": c, "level": l, "fixed_decision": old, "before": d["before"], "fixed": d["after"]}; done = {old: d["after"], "input": d["before"]}
    for v, td in TD.items():
        nd = "input"                                                      # fewer than ten loops: nothing can be checked
        if r and r["loops"] >= 10:
            a, b = r["jit_rot"] >= TJ, r["jit_pos"] >= TJ; nd = "jitter " + "r" * a + "p" * b if a or b else ("drift" if max(r["rot"]["top"], r["joint"]["top"]) >= td else "input")
        if nd not in done:
            X = X0.copy()
            for u in (C[c] if l else ()): X, _ = VP.perturb_poses(u, SIZE[u][l - 3], X, np.random.default_rng(np.random.SeedSequence([ENT, sid, KID[u], k])).standard_normal((n, 3)) if u in KID else None)
            assert abs(err(X)["pos"] - d["before"]["pos"]) < 1e-9 and abs(err(X)["rot"] - d["before"]["rot"]) < 1e-9
            if nd == "drift": Y, _ = DT.c1g(X, gap + loops)
            else: jt = BE.jitter_test(X, gap); Y, _ = SP.b1s(X, gap, dict(jt, ratio_rot=99.0 if "r" in nd[7:] else 1.0, ratio_trans=99.0 if "p" in nd[7:] else 1.0))
            done[nd] = err(Y)
        q[v + "_decision"], q[v] = nd, done[nd]
    print(json.dumps(q), flush=True)
