#!/usr/bin/env python3
"""Diagnosis only (post hoc, 2026-12-24): the numbers behind eta (heldout_decide.gains), that is the median disagreement with the loop closures before and after the
trial correction, (1) on the accurate poses of all 17 recordings with loops, (2) for position and rotation jitter of growing size on a recording with precise
(fr1 floor) and one with noisy measurements (fr1 360).  Same code and random streams as the test of rule 23.24; nothing here is used by Method B.
    WP4V4P_BUNDLE=<bundle> python diag_raw_eta.py > outputs/diagnostics/raw_eta.jsonl
one line per input: recording, seed, kind, level, size, loops, [eta rotation, position in %], [rotation deg before, after, position cm before, after]"""
import inspect, json, os, sys
from pathlib import Path
SEQ = {"fr1_360": 14, "fr1_floor": 16}
S3, S4, S5 = {"rot": 0.241, "trans": 0.406}, {"rot": 1.04, "trans": 1.74}, {"rot": 4.44, "trans": 7.46}


def one(a):
    folder, name, k, kind, lev = a
    import numpy as np
    B = os.environ["WP4V4P_BUNDLE"]
    sys.path[:0] = [str(Path(__file__).resolve().parent), B + "/Towards_Robuster_3DGS", B + "/wp2gen"]
    argv, sys.argv = sys.argv, [sys.argv[0], B]
    import threshold_new_scenes as T
    sys.argv = argv
    import v2_pert as VP
    from robust3dgs.v4p import heldout_decide as HD
    s = inspect.getsource(HD.gains); key = "    block = np.minimum("
    assert s.count(key) == 1
    ns = dict(vars(HD)); exec(s.replace(key, '    return g, [float(v) for v in (loop_rotation_error(X), loop_rotation_error(Y), loop_position_error(without_drift(Q)), loop_position_error(without_drift(Y)))]\n' + key), ns)
    d = Path.home() / "wp4v4p" / folder / name
    X0 = np.load(str(d / "pkg/X.npz"), allow_pickle=False)["X"].astype(float); X = X0.copy()
    z = np.load(str(d / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), np.asarray(Z, float)) for (i, j), Z in zip(z[q + "_pairs"], z[q + "_Z"])] for q in ("gap", "loop"))
    size = 0.0
    if kind != "clean":
        size = S5[kind] if lev == 5 else S3[kind] * (S4[kind] / S3[kind]) ** (lev - 3)
        q = "pose_" + kind
        X, _ = VP.perturb_poses(q, size, X, np.random.default_rng(np.random.SeedSequence([T.ENTROPY, SEQ[name], T.KIND_ID[q], k])).standard_normal((len(X0), 3)))
    if len(loops) < 10: return [name, k, kind, lev, size, len(loops), None, None]
    g, raw = ns["gains"](X, gap, loops)
    return [name, k, kind, lev, round(size, 3), len(loops), [round(100 * g["jitter_rot"], 1), round(100 * g["jitter_pos"], 1)], [round(v, 2) for v in raw]]


if __name__ == "__main__":
    from multiprocessing import get_context
    H = Path.home() / "wp4v4p"; A = []
    for f in ("thr_heldout/seq", "thr_new/seq", "thr_heldout/ctl"):
        A += [(f, p.name, k, "clean", 0) for p in sorted((H / f).iterdir()) if (p / "edges_k4.npz").exists() and (p / "pkg/X.npz").exists() for k in (4, 5, 6)]
    A += [("thr_heldout/seq", n, k, kind, l) for n in SEQ for kind in ("trans", "rot") for l in (3, 3.75, 4, 5) for k in (4, 5, 6)]
    with get_context("spawn").Pool(4) as p:
        for r in p.imap(one, A, chunksize=1): print(json.dumps(r), flush=True)
