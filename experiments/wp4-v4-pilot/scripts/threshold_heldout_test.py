#!/usr/bin/env python3
"""Rule 23.24: one test of heldout_decide.py on nine TUM sequences that no earlier step has used, next to the fixed limits of Method B on the same inputs.
CPU only, no training.  Frames, images, errors and seeds as in rule 23.22 (threshold_new_scenes.py); all measurements by code bundle r, called unchanged.  The two slow
loops over image pairs are spread over several processes: every pair has its own random stream, so the result is the same bit for bit (checked by "control").

  python -I threshold_heldout_test.py <bundle> list    <raw sequence> <out>                       choose the training frames
  python -I threshold_heldout_test.py <bundle> prep    <raw sequence> <out> <fr1|fr2|fr3>         images, depth (fr2: 5208 units per metre), reference poses
  python -I threshold_heldout_test.py <bundle> run     <out> <name> <scene id> <processes>        measurements, then 16 inputs x 3 seeds -> decide.jsonl
  python -I threshold_heldout_test.py <bundle> control <folder of 23.22> <name> <scene id> <processes> <new folder>      same measurements as before?
  python -I threshold_heldout_test.py <bundle> stored  <part> <parts>                             solved inputs of desk and office: same output as the final experiment?
  python -I threshold_heldout_test.py <bundle> summary <root> <json> <name> ...                   by the written criteria"""
import json
import os
import sys
from collections import Counter
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import threshold_new_scenes as T  # noqa: E402
import numpy as np  # noqa: E402

SEEDS = (4, 5, 6)
INPUTS = [("clean", 0)] + [(c, l) for c in T.CONDS for l in (3, 4, 5)]


def _match_part(a):
    """loop_match for the rows i = part, part + parts, ... (the other rows get no matches and are skipped)"""
    out, name, sid, part, parts = a
    from robust3dgs.v2 import matches as M
    from robust3dgs.v4p import edges as ED
    import cv2
    cv2.setNumThreads(1)
    _, names, dnames, intr, K, sid = T.package(out, name, sid)
    feat, mutual, row, keep = M.features, M.mutual_ratio_matches, {}, []

    def features(path):
        r = feat(path)
        row[id(r[1])] = len(keep)
        keep.append(r[1])                                      # keeps the array alive, so that its id stays unique
        return r
    M.features = features
    M.mutual_ratio_matches = lambda d1, d2, ratio: mutual(d1, d2, ratio) if row[id(d1)] % parts == part else np.zeros((0, 2), int)
    try:
        return ED.loop_match(names, Path(out) / "pool", dnames, K, intr["w"], intr["h"], sid, log=lambda *_: None)
    finally:
        M.features, M.mutual_ratio_matches = feat, mutual


def loop_match(pool, out, name, sid, parts):
    A = pool.map(_match_part, [(str(out), name, sid, p, parts) for p in range(parts)], chunksize=1)
    pairs = np.concatenate([a.pop("pairs") for a in A])
    arrays = {k: v for a in A for k, v in a.items()}
    arrays["pairs"] = pairs[np.lexsort((pairs[:, 1], pairs[:, 0]))]
    return arrays


def _edges_part(a):
    """the registrations of loop_edges for some of the pairs: results of ransac and of the refinements in the order in which they are asked for"""
    out, K, sid, k, n, part, parts = a
    from robust3dgs.v4p import edges as ED
    z = np.load(str(Path(out) / "loop_matches.npz"), allow_pickle=False)
    pairs = z["pairs"][part::parts]
    zl = {"pairs": pairs, **{q + "%d_%d" % (i, j): z[q + "%d_%d" % (i, j)] for i, j, *_ in pairs for q in ("uvi_", "uvj_", "di_", "dj_", "samp_")}}
    store, now = {}, []
    rng, ran, ref = ED.RS.edge_rng, ED.RS.ransac, ED.G.refine_reproj

    def edge_rng(s, k_, i, j):
        now[:] = [(i, j)]
        store[(i, j)] = []
        return rng(s, k_, i, j)

    def note(f):
        def g(*x, **y):
            r = f(*x, **y)
            store[now[0]].append(r)
            return r
        return g
    ED.RS.edge_rng, ED.RS.ransac, ED.G.refine_reproj = edge_rng, note(ran), note(ref)
    try:
        ED.loop_edges(zl, {}, K, sid, k, n)
    finally:
        ED.RS.edge_rng, ED.RS.ransac, ED.G.refine_reproj = rng, ran, ref          # the process is used again
    return store


def _edges_seed(a):
    """gap edges and loop edges of one seed; loop_edges runs unchanged and reads the stored registrations"""
    out, K, sid, k, n, store = a
    from robust3dgs.v4p import edges as ED
    _, rep, _ = ED.gap_edges(np.load(str(Path(out) / "gap/matches.npz"), allow_pickle=False), K, sid, k)
    z = np.load(str(Path(out) / "loop_matches.npz"), allow_pickle=False)
    now, own = [], (ED.RS.edge_rng, ED.RS.ransac, ED.G.refine_reproj)
    ED.RS.edge_rng = lambda s, k_, i, j: now.__setitem__(slice(None), store[(i, j)])
    ED.RS.ransac = ED.G.refine_reproj = lambda *x, **y: now.pop(0)
    try:
        acc, _ = ED.loop_edges({x: z[x] for x in z.files}, rep, K, sid, k, n)
    finally:
        ED.RS.edge_rng, ED.RS.ransac, ED.G.refine_reproj = own
    return k, ED.as_list(rep), [(i, j, acc[(i, j)]) for i, j in ED.edge_order(acc)]


def edges(pool, out, K, sid, n, procs):
    parts = 4 * procs
    S = pool.map(_edges_part, [(str(out), K, sid, k, n, p, parts) for k in SEEDS for p in range(parts)], chunksize=1)
    stores = [{q: v for s in S[i * parts:(i + 1) * parts] for q, v in s.items()} for i in range(len(SEEDS))]
    E = {}
    for k, gap, loops in pool.imap(_edges_seed, [(str(out), K, sid, k, n, s) for k, s in zip(SEEDS, stores)], chunksize=1):
        E[k] = (gap, loops)
        np.savez(str(Path(out) / ("edges_k%d.npz" % k)), gap_pairs=np.array([e[:2] for e in gap]), gap_Z=np.array([e[2] for e in gap]),
                 loop_pairs=np.array([e[:2] for e in loops]).reshape(-1, 2), loop_Z=np.array([e[2] for e in loops]).reshape(-1, 4, 4))
    return E


def _decide(a):
    out, name, sid, k, cond, lev = a
    import v2_pert as VP
    import heldout_decide as HD
    from audit_methodB_clean import decide
    X0 = np.load(str(Path(out) / "pkg/X.npz"), allow_pickle=False)["X"].astype(float)
    z = np.load(str(Path(out) / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(z[q + "_pairs"], z[q + "_Z"])] for q in ("gap", "loop"))
    X, n = X0.copy(), len(X0)
    for q in (T.CONDS[cond] if lev else ()):
        X, _ = VP.perturb_poses(q, T.SIZE[q][lev - 3], X, np.random.default_rng(np.random.SeedSequence([T.ENTROPY, sid, T.KIND_ID[q], k])).standard_normal((n, 3)) if q in T.KIND_ID else None)
    r = {"name": name, "k": k, "cond": cond, "level": lev, "frames": n, "path_m": float(np.linalg.norm(np.diff(X0[:, :3, 3], axis=0), axis=1).sum()), "gap_edges": len(gap),
         "gap1_edges": sum(j - i == 1 for i, j, _ in gap), "loops": len(loops), "before": T.err(X, X0)}
    from robust3dgs.v4p import drift_t as DT, splitprior as SP
    b1s, c1g, memo = SP.b1s, DT.c1g, {}                                     # same input and same flags: the same correction, computed once
    def once(key, f):
        if key not in memo:
            memo[key] = f()
        return memo[key]
    SP.b1s = lambda X_, E, jt: once((jt["ratio_rot"] > SP.JIT_THR, jt["ratio_trans"] > SP.JIT_THR), lambda: b1s(X_, E, jt))
    DT.c1g = lambda X_, E: once("drift", lambda: c1g(X_, E))
    for tag, f in (("fixed", decide), ("heldout", HD.decide)):              # both see the input poses and the measurements only
        d, Y, num = f(X.copy(), gap, loops)
        r[tag] = dict(num, decision=d, unchanged=bool(np.array_equal(Y, X)), after=T.err(Y, X0))
    SP.b1s, DT.c1g = b1s, c1g
    return r


def cmd_prep(raw, out, cam):
    T.cmd_prep(raw, out, cam)
    if cam != "fr2":
        return
    import cv2
    from robust3dgs.v3 import proto as PR
    pool = Path(out) / "pool"
    m = json.loads((pool / "POOL_MANIFEST.json").read_text())
    for f in m["frames"]:
        d = cv2.imread(str(pool / f["depth"]), cv2.IMREAD_UNCHANGED)
        assert d.dtype == np.uint16
        cv2.imwrite(str(pool / f["depth"]), np.round(d * (5000.0 / 5208.0)).astype(np.uint16))
        f["depth_sha256"] = PR.sha256_file(pool / f["depth"])
    (pool / "POOL_MANIFEST.json").write_text(json.dumps(m))
    print("depth values multiplied by 5000 / 5208")


def cmd_run(out, name, sid, procs):
    from robust3dgs.v3 import match_v3 as MV
    import cv2
    cv2.setNumThreads(int(procs))
    out, procs = Path(out), int(procs)
    X0, names, dnames, intr, K, sid = T.package(out, name, sid)
    (out / "gap").mkdir()
    MV.build(out / "pkg", out / "pool", name, out / "gap")
    with get_context("spawn").Pool(procs) as pool:
        np.savez(str(out / "loop_matches.npz"), **loop_match(pool, out, name, sid, procs))
        E = edges(pool, out, K, sid, len(X0), procs)
        print("%s: %d frames, %s neighbour measurements, %s loops" % (name, len(X0), "/".join(str(len(E[k][0])) for k in SEEDS), "/".join(str(len(E[k][1])) for k in SEEDS)), flush=True)
        R = pool.map(_decide, [(str(out), name, sid, k, c, l) for k in SEEDS for c, l in INPUTS], chunksize=1)
    (out / "decide.jsonl").write_text("".join(json.dumps(r) + "\n" for r in R))
    print("%s: %d inputs decided" % (name, len(R)))


def cmd_control(old, name, sid, procs, out):
    old, out, procs = Path(old), Path(out), int(procs)
    out.mkdir(parents=True, exist_ok=True)
    for d in ("pkg", "pool", "gap"):
        if not (out / d).exists():
            os.symlink((old / d).resolve(), out / d)
    X0, names, dnames, intr, K, sid = T.package(out, name, sid)
    with get_context("spawn").Pool(procs) as pool:
        f = out / "loop_matches.npz"                          # an interrupted control continues here
        a = {q: v for q, v in np.load(str(f), allow_pickle=False).items()} if f.exists() else loop_match(pool, out, name, sid, procs)
        b = np.load(str(old / "loop_matches.npz"), allow_pickle=False)
        same = set(a) == set(b.files) and all(np.array_equal(a[q], b[q]) for q in b.files)
        if not f.exists():
            np.savez(str(f), **a)
        edges(pool, out, K, sid, len(X0), procs)
    r = {"name": name, "pairs": len(a["pairs"]), "loop matches identical": bool(same)}
    for k in SEEDS:
        u, v = (np.load(str(d / ("edges_k%d.npz" % k)), allow_pickle=False) for d in (old, out))
        r["edges k%d identical" % k] = all(np.array_equal(u[q], v[q]) for q in ("gap_pairs", "gap_Z", "loop_pairs", "loop_Z"))
    print(json.dumps(r), flush=True)


def cmd_stored(part, parts):
    import glob
    import heldout_decide as HD
    H = os.path.expanduser("~/wp4v4p/")
    for d in sorted(glob.glob(H + "outputs/fr[13]/traj/*_e1s"))[int(part)::int(parts)]:
        name = os.path.basename(d)[:-4]
        s, k = name[:3], int(name[-1])
        if not os.path.exists(d + "/Y.npz"):
            continue
        rec = json.load(open(d + "/solve_record.json"))
        z = np.load(d + "/edges_v4p.npz", allow_pickle=False)
        X = np.load([f for f in (H + "data/pkg/%s/%s/train/X.npz" % (s, c) for c in (name, name[:-3])) if os.path.exists(f)][0], allow_pickle=False)["X"].astype(float)
        lp, lZ = z["loop_pairs"], z["loop_Z"]
        if not len(lp):                                       # the final experiment skips the loops when it finds jitter: take those of the same images
            b = [u for u in name[4:-3].split("__") if u.startswith(("exposure", "blur"))]
            u = np.load(H + "outputs/%s/traj/%s_%s_k%d_e1s/edges_v4p.npz" % (s, s, "__".join(b) or "clean", k), allow_pickle=False)
            lp, lZ = u["loop_pairs"], u["loop_Z"]
        gap = [(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(z["gap_pairs"], z["gap_Z"])]
        loops = [(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(lp, lZ.reshape(-1, 4, 4))]
        dec, Y, g = HD.decide(X, gap, loops)
        a, b = rec["jitter_test"]["ratio_rot"] > 4, rec["jitter_test"]["ratio_trans"] > 4
        old = "corrects jitter " + "r" * a + "p" * b if a or b else ("returns the input" if rec["Y_equals_X"] else "corrects drift")
        new = dec + (" " + g["part"] if dec == "corrects jitter" else "")
        print(json.dumps({"name": name, "final": old, "heldout": new, "same decision": old == new, "largest difference of the output": float(np.abs(Y - np.load(d + "/Y.npz", allow_pickle=False)["Y"]).max()),
                          "output equals input": bool(np.array_equal(Y, X)), **{q: g[q] for q in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint")}}), flush=True)


def cmd_summary(root, dst, *names):
    R = [json.loads(l) for n in names for l in open(Path(root) / n / "decide.jsonl")]
    M = ("fixed", "heldout")
    better = lambda r, m: all(r[m]["after"][h] < r["before"][h] for h in T.HURT[r["cond"]])
    worse = lambda r, m: any(r[m]["after"][h] > r["before"][h] * (1 + 1e-9) for h in T.HURT[r["cond"]])
    harm = lambda r, m: r[m]["after"]["pos"] > r["before"]["pos"] + 0.5 or r[m]["after"]["rot"] > r["before"]["rot"] + 0.5
    out = {"rule": "23.24", "inputs": len(R), "sequences": {}, "conditions": {}}
    for n in names:
        q = [r for r in R if r["name"] == n]
        c = [r for r in q if r["cond"] == "clean"]
        s = {"frames": c[0]["frames"], "path_m": c[0]["path_m"], "gap1_edges": c[0]["gap1_edges"], "loops": [r["loops"] for r in c], "can_be_checked": all(r["loops"] >= 10 for r in c)}
        for m in M:
            s[m] = {"clean_unchanged": sum(r[m]["unchanged"] for r in c), "clean_decisions": [r[m]["decision"] for r in c], "clean_after": [r[m]["after"] for r in c],
                    "jitter_L5_better": sum(better(r, m) and r[m]["decision"] == "corrects jitter" for r in q if r["level"] == 5 and "jitter" in r["cond"]),
                    "heading_L5_better": sum(better(r, m) for r in q if r["level"] == 5 and r["cond"] == "heading drift"), "made_worse": sum(harm(r, m) for r in q)}
        s["clean_gains"] = [{g: r["heldout"].get(g) for g in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint")} for r in c]
        out["sequences"][n] = s
    for l in (5, 4, 3):
        for c in T.CONDS:
            q = [r for r in R if r["cond"] == c and r["level"] == l]
            out["conditions"]["%s L%d" % (c, l)] = {"of": len(q), "before": {h: float(np.median([r["before"][h] for r in q])) for h in ("pos", "rot")},
                **{m: {"better": sum(better(r, m) for r in q), "worse": sum(worse(r, m) for r in q), "decisions": dict(Counter(r[m]["decision"] for r in q)),
                       "after": {h: float(np.median([r[m]["after"][h] for r in q])) for h in ("pos", "rot")}} for m in M}}
    S = out["sequences"]
    chk = [n for n in names if S[n]["can_be_checked"]]
    out["criterion_1"] = {m: [n for n in names if S[n][m]["clean_unchanged"] == 3] for m in M}
    out["criterion_2"] = {m: [sum(S[n][m]["jitter_L5_better"] for n in chk), 9 * len(chk)] for m in M}
    out["made_worse"] = {m: sum(harm(r, m) for r in R) for m in M}
    Path(dst).write_text(json.dumps(out, indent=1))
    p = lambda v: "/".join("-" if x is None else "%.0f" % (100 * x) for x in v)
    print("%-34s %6s %6s %-17s | exact poses kept (of 3), error if not | jitter L5 (of 9) | heading L5 (of 3) | made worse (of 48) | gains on exact poses in %%: jitter rot, pos, drift" % ("sequence", "frames", "path", "loops"))
    for n, s in S.items():
        w = lambda m: "%d%s" % (s[m]["clean_unchanged"], "" if s[m]["clean_unchanged"] == 3 else " (%.2f cm %.2f deg)" % tuple(np.median([a[h] for a in s[m]["clean_after"]]) for h in ("pos", "rot")))
        g = s["clean_gains"]
        print("%-34s %6d %5.1fm %-17s | fixed %s, left-out %s | %d, %d | %d, %d | %d, %d | %s  %s  %s" % (n, s["frames"], s["path_m"], "/".join(map(str, s["loops"])), w("fixed"), w("heldout"),
              s["fixed"]["jitter_L5_better"], s["heldout"]["jitter_L5_better"], s["fixed"]["heading_L5_better"], s["heldout"]["heading_L5_better"], s["fixed"]["made_worse"], s["heldout"]["made_worse"],
              p([x["jitter_rot"] for x in g]), p([x["jitter_pos"] for x in g]), p([None if x["drift_rot"] is None else max(x["drift_rot"], x["drift_joint"]) for x in g])))
    print("\ncondition: before | fixed limits: better / worse, median after | left-out loops: better / worse, median after")
    for c, v in out["conditions"].items():
        print("%-21s %.2f cm %.2f deg | " % (c, v["before"]["pos"], v["before"]["rot"]) + " | ".join("%2d / %2d of %d, %.2f cm %.2f deg" % (v[m]["better"], v[m]["worse"], v["of"], v[m]["after"]["pos"], v[m]["after"]["rot"]) for m in M))
    print("\n1. exact poses returned unchanged: fixed limits %d, left-out loops %d of %d sequences (%d of them have loops to check with)" % (len(out["criterion_1"]["fixed"]), len(out["criterion_1"]["heldout"]), len(names), len(chk)))
    print("2. jitter L5 found and reduced, sequences with loops: fixed limits %d, left-out loops %d of %d" % (out["criterion_2"]["fixed"][0], *out["criterion_2"]["heldout"]))
    print("3. made worse by more than 0.5 cm or 0.5 deg: fixed limits %d, left-out loops %d of %d" % (out["made_worse"]["fixed"], out["made_worse"]["heldout"], len(R)))


if __name__ == "__main__":
    c = sys.argv[2]
    (T.cmd_list if c == "list" else globals()["cmd_" + c])(*sys.argv[3:])
