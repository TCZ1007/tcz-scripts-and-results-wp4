#!/usr/bin/env python3
"""Rule 23.22, repeat after the result was read (post hoc): the three fr2 sequences with corrected depth.  The depth of freiburg2 is 4 % too
long (ORB-SLAM2 paper, section IV-C; ORB-SLAM3's TUM2.yaml uses 5208 units per metre instead of 5000), so every depth value is multiplied by
5000 / 5208.  Images, frames, poses, errors, seeds and all code of the method are those of threshold_new_scenes.py.  Loops are computed only when a
condition is not decided by the jitter test, because Method B does not read them otherwise; the outputs are the same.
    python -I threshold_fr2_depth.py <bundle> <folder of the test> <new folder> <name> <scene id> <units per metre>      5000 = control"""
import json, os, sys
from multiprocessing import get_context
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import threshold_new_scenes as T
import numpy as np


def one_seed(a):
    out, name, sid, k = a
    import v2_pert as VP
    from audit_methodB_clean import decide
    from robust3dgs.v4p import backend as BE, edges as ED
    X0, names, dnames, intr, K, sid = T.package(out, name, sid); n = len(X0)
    z = np.load(str(out / "gap/matches.npz"), allow_pickle=False); _, rep, _ = ED.gap_edges(z, K, sid, k); gap = ED.as_list(rep); loops = None
    rnd = {q: np.random.default_rng(np.random.SeedSequence([T.ENTROPY, sid, T.KIND_ID[q], k])).standard_normal((n, 3)) for q in T.KIND_ID}; rows = []
    for cond, lev in [("clean", 0)] + [(c, l) for c in T.CONDS for l in (3, 4, 5)]:
        X = X0.copy()
        for q in (T.CONDS[cond] if lev else ()): X, _ = VP.perturb_poses(q, T.SIZE[q][lev - 3], X, rnd.get(q))
        if loops is None and not BE.jitter_test(X, gap)["jitter"]:
            zl = np.load(str(out / "loop_matches.npz"), allow_pickle=False); acc, _ = ED.loop_edges({x: zl[x] for x in zl.files}, rep, K, sid, k, n)
            loops = [(i, j, acc[(i, j)]) for i, j in ED.edge_order(acc)]
        dec, Y, r = decide(X, gap, loops or [])
        rows.append(dict(name=name, k=k, frames=n, cond=cond, level=lev, decision=dec, unchanged=bool(np.array_equal(Y, X)), before=T.err(X, X0), after=T.err(Y, X0), **r))
    for r in rows: r.update(path_m=float(np.linalg.norm(np.diff(X0[:, :3, 3], axis=0), axis=1).sum()), gap_edges=len(gap), gap1_edges=sum(j - i == 1 for i, j, _ in gap), loops=-1 if loops is None else len(loops))
    (out / ("decide_k%d.jsonl" % k)).write_text("".join(json.dumps(r) + "\n" for r in rows)); return "%s k%d: %s loops" % (name, k, "no" if loops is None else len(loops))


if __name__ == "__main__":
    src, dst, name, sid, unit = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], int(sys.argv[5]), float(sys.argv[6])
    import cv2
    from robust3dgs.v3 import match_v3 as MV, proto as PR
    from robust3dgs.v4p import backend as BE, edges as ED
    cv2.setNumThreads(3); (dst / "pool/depth").mkdir(parents=True); os.symlink(src.resolve() / "pkg", dst / "pkg"); os.symlink(src.resolve() / "pool/rgb", dst / "pool/rgb")
    m = json.loads((src / "pool/POOL_MANIFEST.json").read_text())
    for f in m["frames"]:
        d = cv2.imread(str(src / "pool" / f["depth"]), cv2.IMREAD_UNCHANGED); assert d.dtype == np.uint16
        cv2.imwrite(str(dst / "pool" / f["depth"]), np.round(d * (5000.0 / unit)).astype(np.uint16)); f["depth_sha256"] = PR.sha256_file(dst / "pool" / f["depth"])
    (dst / "pool/POOL_MANIFEST.json").write_text(json.dumps(m)); X, names, dnames, intr, K, sid = T.package(dst, name, sid); (dst / "gap").mkdir()
    MV.build(dst / "pkg", dst / "pool", name, dst / "gap")
    import v2_pert as VP
    need = False
    for k in (4, 5, 6):                                   # is there a condition that is not decided by the jitter test?
        _, rep, _ = ED.gap_edges(np.load(str(dst / "gap/matches.npz"), allow_pickle=False), K, sid, k); gap = ED.as_list(rep)
        need |= any(not BE.jitter_test(Xc, gap)["jitter"] for Xc in [X] + [VP.perturb_poses(q, T.SIZE[q][l], X, None)[0] for q in ("drift_yaw",) for l in range(3)])
        rnd = np.random.default_rng(np.random.SeedSequence([T.ENTROPY, sid, T.KIND_ID["drift_trans"], k])).standard_normal((len(X), 3))
        need |= any(not BE.jitter_test(VP.perturb_poses("drift_trans", T.SIZE["drift_trans"][l], X, rnd)[0], gap)["jitter"] for l in range(3))
    print(name, "loops needed:", need, flush=True)
    a = ED.loop_match(names, dst / "pool", dnames, K, intr["w"], intr["h"], sid, log=lambda *_: None) if need else None
    if need: np.savez(str(dst / "loop_matches.npz"), **a)
    with get_context("spawn").Pool(3) as p:
        for x in p.imap(one_seed, [(dst, name, sid, k) for k in (4, 5, 6)]): print(x, flush=True)
