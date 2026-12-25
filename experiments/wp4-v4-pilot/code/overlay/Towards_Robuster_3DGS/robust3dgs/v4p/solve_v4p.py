"""P-solve inside the sandbox for the round-4 pilot back ends B3, E1 and B3s (FROZEN_RULES_v4_pose.md sections 3, 8, 9, 16).

    python -m robust3dgs.v4p.solve_v4p loopmatch --scene fr1 --pkg <pkg>/train --pool <pool> --out <loop cache root>/<key>
    python -m robust3dgs.v4p.solve_v4p solve --mode b3|e1|b3s|b3h|e1t|e1q|e1s|e1qs|e1h|e1hqs|b6 --scene fr1 --k 3 --pkg <pkg>/train --pool <pool>
        --cache <match cache root>/<key> [--loop-cache <loop cache root>/<key>] --out <traj dir>

Reads only the training package (X.npz, transforms.json, norm_cell.json, PKG_MANIFEST.json), its frame pool and the
caches; writes only into --out (the host wrapper robust3dgs.v3.psolve runs it in the N1 sandbox and checks the access log).

B3: jitter test on the gap edges (`reproj_all`); jitter -> B1 (gap edges + prior to X); otherwise Y = X exactly.
E1: as B3, but without jitter and with >= 10 accepted loop edges Y = D_(0, w)(X), the rotation-only drift fit to gap edges
    and loops; with fewer loops Y = X.
B3s: as B3, but the jitter branch uses B1s (robust3dgs.v4p.splitprior: split L2 prior, tight on the component the jitter
    test calls clean, SURE-chosen sigma on a jittered component); without jitter Y = X exactly.
B3h (section 17): B1 when the jitter test finds jitter in rotation only, B1s for any other jitter; without jitter Y = X.
E1t (section 18.5): jitter -> as B3h; no jitter and >= 10 loops -> C1g (robust3dgs.v4p.drift_t): joint rotation and
    constant translation drift when |v| >= 1.40 cm, else E1-dz (rotation only when |w| >= 0.5 deg, else Y = X).
E1q (section 20): as E1t, but after the jitter branch C1g is also run on its output (jitter first, then the drift check).
E1s (section 21.2, the final method): jitter -> B1s for every kind of jitter (as B3s); no jitter and >= 10 loops -> C1g
    (as E1t); fewer loops -> Y = X.
E1qs (analysis arm of the final experiment): as E1s, but after the jitter branch C1g is also run on its output.
B6 (section 23.42, Method B from 2026-12-26 on): the sixth version of section 23.40 (robust3dgs.v4p.real_errors_v6, drift_law).
    Jitter as E1h; no model of the drift: how the error of the input grows along the path is read from the recording, and the
    input enters one pose graph with that weight.  Error of the image measurements: image_error_laws.json, calibrated on
    OTHER recordings of the same camera.
Writes Y.npz, sparse_pc_Y.ply (cloud from Y, as round 3's Robust), edges_v4p.npz, solve_record.json, cost.json.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import match_v3 as MV
from robust3dgs.v3 import proto as PR
from robust3dgs.v4p import backend as BE
from robust3dgs.v4p import edges as ED
from robust3dgs.v4p import drift_t as DT
from robust3dgs.v4p import splitprior as SP

MODES = ("b3", "e1", "b3s", "b3h", "e1t", "e1q", "e1s", "e1qs", "e1h", "e1hqs", "b6")
B6_FILES = ("real_errors_v6.py", "drift_law.py", "drift_steps.py", "real_errors.py", "real_errors_v2.py", "real_errors_v3.py", "real_errors_v5.py",
            "image_error_laws.json")
LOOP_CACHE_KIND = "v4p_loop_matches"


# ------------------------------------------------------------------------------------------------ loop cache
def loop_cache_inputs(pkg_train: Path, pool: Path, scene: str) -> dict:
    """key inputs of the loop-match cache: round 3's match-cache inputs (ordered frames with rgb / depth sha256,
    intrinsics, matching parameters) plus this cache's kind and parameters."""
    inp = MV.cache_inputs(pkg_train, pool, scene)
    return dict(inp, loop_cache={"kind": LOOP_CACHE_KIND, "min_gap": ED.MIN_GAP, "min_valid": ED.MIN_VALID,
                                 "sampling_stream": "SeedSequence([%d, scene_id, i, j])" % PR.ENTROPY_V3})


def _check_pool_files(pool: Path, names, dnames) -> None:
    pm = {r["rgb"]: r for r in PR.read_json(Path(pool) / "POOL_MANIFEST.json")["frames"]}
    for n, dn in zip(names, dnames):
        r = pm[n]
        if r["depth"] != dn:
            raise RuntimeError("pool depth name of %s differs" % n)
        for rel, sha in ((n, r["rgb_sha256"]), (dn, r["depth_sha256"])):
            if PR.sha256_file(Path(pool) / rel) != sha:
                raise RuntimeError("pool file %s: sha256 differs from POOL_MANIFEST" % rel)


def _package(pkg: Path, pool: Path):
    from robust3dgs.v3 import package as PK

    nx = np.load(str(pkg / "X.npz"), allow_pickle=False)
    X = np.asarray(nx["X"], dtype=np.float64)
    names = [str(x) for x in nx["names"]]
    tf = PR.read_json(pkg / "transforms.json")
    intr = PK.intrinsics_of(tf)
    K = np.array([[intr["fx"], 0.0, intr["cx"]], [0.0, intr["fy"], intr["cy"]], [0.0, 0.0, 1.0]])
    return X, names, PK.depth_names(pool, names), intr, K


def cmd_loopmatch(a) -> int:
    t0, c0 = time.time(), time.process_time()
    pkg, pool, out = Path(a.pkg), Path(a.pool), Path(a.out)
    X, names, dnames, intr, K = _package(pkg, pool)
    _check_pool_files(pool, names, dnames)
    inp = loop_cache_inputs(pkg, pool, a.scene)
    arrays = ED.loop_match(names, pool, dnames, K, intr["w"], intr["h"], PR.SCENE_ID[a.scene], log=print)
    np.savez(str(out / "loop_matches.npz"), **arrays)
    meta = {"key": MV.cache_key(inp), "inputs": inp, "n_frames": len(names), "n_pairs_kept": int(len(arrays["pairs"])),
            "npz_sha256": PR.sha256_file(out / "loop_matches.npz"), "build_time_s": round(time.time() - t0, 2),
            "build_cpu_s": round(time.process_time() - c0, 2),
            "code_sha256": {f: PR.sha256_file(Path(__file__).parent / f) for f in ("solve_v4p.py", "edges.py", "geom.py")}}
    PR.write_json(out / "meta.json", meta)
    print("loop match cache %s: %d frames, %d pairs kept, %.1f s" % (meta["key"][:12], len(names), meta["n_pairs_kept"],
                                                                     meta["build_time_s"]))
    return 0


def load_loop_cache(cache: Path, pkg: Path, pool: Path, scene: str):
    meta = PR.read_json(Path(cache) / "meta.json")
    if meta["key"] != MV.cache_key(loop_cache_inputs(pkg, pool, scene)):
        raise RuntimeError("loop cache key differs from this package's inputs")
    if PR.sha256_file(Path(cache) / "loop_matches.npz") != meta["npz_sha256"]:
        raise RuntimeError("loop cache npz sha256 differs from meta.json")
    return meta, np.load(str(Path(cache) / "loop_matches.npz"), allow_pickle=False)


# ------------------------------------------------------------------------------------------------ solve
def _plain(v):
    """numbers of the sixth version for the record (no arrays of the graph)"""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items() if k not in ("im", "raw")}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [_plain(x) for x in v]
    return v.item() if isinstance(v, np.generic) else v


def solve_b6(X, gap, loops, z, zl, K, scene):
    """(Y, decision on jitter, record of that decision, numbers); loops = {(i, j): Z}, in the order of the tests of 23.40 (the choice of at most 1500 loops depends on it)"""
    from robust3dgs.v4p import drift_law as DL, heldout_decide as HD, real_errors as RE, real_errors_v6 as R6

    L, k4 = [(i, j, loops[(i, j)]) for i, j in sorted(loops)], [float(K[0, 0]), float(K[1, 1]), float(K[0, 2]), float(K[1, 2])]
    law = PR.read_json(Path(__file__).parent / "image_error_laws.json")[{"fr1": "desk", "fr3": "office"}[scene]]
    share = [RE.explained(i, j, Z, *(zl["%s_%d_%d" % (q, i, j)] for q in ("uvi", "uvj", "di", "dj")), k4) for i, j, Z in L]
    points = {**DL.middles(gap, z, k4), **DL.middles(L, zl, k4)}
    dec, _, Y, g = R6.decide(X, gap, L, share, points, [law["cm"], law["deg"]])
    held = dict(_plain(g.pop("heldout", {})), decision=dec, loops=len(L), limits={"jitter_gain": HD.JITTER_GAIN, "drift_gain": HD.DRIFT_GAIN, "min_loops": HD.MIN_LOOPS,
                                                                                 "max_loops": HD.MAX_LOOPS, "blocks": HD.BLOCKS})
    return Y, dec, held, dict(_plain(g), again=bool(g.get("again")), image_error_law=law)


def cmd_solve(a) -> int:
    from robust3dgs.v3 import package as PK

    t_all = time.time()
    pkg, pool, out = Path(a.pkg), Path(a.pool), Path(a.out)
    man = PR.read_json(pkg / "PKG_MANIFEST.json")
    if man["kind"] != "N":
        raise SystemExit("b3 / e1 solve from an N package")
    X, names, dnames, intr, K = _package(pkg, pool)
    sid = PR.SCENE_ID[a.scene]
    meta, _ = MV.load(Path(a.cache), pkg, pool, a.scene)          # key, pool files and npz sha256 checked here
    z = np.load(str(Path(a.cache) / "matches.npz"), allow_pickle=False)
    t0 = time.time()
    kab, rep, info = ED.gap_edges(z, K, sid, a.k)
    Er = ED.as_list(rep)
    t_edges = time.time() - t0
    jt = BE.jitter_test(X, Er)
    rec = {"mode": a.mode, "scene": a.scene, "k": a.k, "jitter_test": jt, "n_gap_candidates": len(info),
           "n_gap_edges": len(Er), "gap_edges_by_gap": {str(g): sum(1 for i, j, _ in Er if j - i == g) for g in (1, 3, 10)}}
    loops, loop_summary, loop_meta, w, drift_rec = {}, None, None, None, None
    t1 = time.time()
    held = None
    if a.mode in ("e1h", "e1hqs"):                             # section 23.25: a correction counts only if loops that it did not use agree better
        from robust3dgs.v4p import heldout_decide as HD

        if not a.loop_cache:
            raise SystemExit("e1h / e1hqs need --loop-cache")
        loop_meta, zl = load_loop_cache(Path(a.loop_cache), pkg, pool, a.scene)
        loops, loop_summary = ED.loop_edges(zl, rep, K, sid, a.k, len(X))
        L = ED.as_list(loops)
        dec, Yd, held = HD.decide(X, Er, L)
        held = dict(held, decision=dec, limits={"jitter_gain": HD.JITTER_GAIN, "drift_gain": HD.DRIFT_GAIN, "min_loops": HD.MIN_LOOPS,
                                                "max_loops": HD.MAX_LOOPS, "blocks": HD.BLOCKS})
        if dec == "corrects jitter":                           # the same corrections as e1s, called again for their records
            Y, prec = SP.b1s(X, Er, dict(jt, ratio_rot=99.0 if "r" in held["part"] else 1.0, ratio_trans=99.0 if "p" in held["part"] else 1.0))
            branch, end_state = "left-out loops accept jitter (%s): B1s" % held["part"], prec["end_state"]
            rec["pose_graph"] = {k: v for k, v in prec.items() if k != "edge_residuals"}
        elif dec == "corrects drift":
            Y, drift_rec = DT.c1g(X, Er + L)
            w = np.radians(np.array(drift_rec["w_e1_deg"]))
            branch, end_state = "left-out loops accept drift, %d loops: C1g %s" % (len(loops), drift_rec["branch"]), "drift_fit"
        else:
            Y, branch, end_state = X.copy(), "left-out loops accept nothing, %d loops: Y = X" % len(loops), "input"
        if not np.array_equal(Y, Yd):
            raise RuntimeError("e1h: the correction differs from the one that was judged")
        if a.mode == "e1hqs" and dec == "corrects jitter":     # analysis arm: then the drift check on the output, as e1qs
            Y, drift_rec = DT.c1g(Y, Er + L)
            w = np.radians(np.array(drift_rec["w_e1_deg"]))
            branch += "; then %d loops: C1g %s" % (len(loops), drift_rec["branch"])
    elif a.mode == "b6":                                       # section 23.42
        if not a.loop_cache:
            raise SystemExit("b6 needs --loop-cache")
        loop_meta, zl = load_loop_cache(Path(a.loop_cache), pkg, pool, a.scene)
        loops, loop_summary = ED.loop_edges(zl, rep, K, sid, a.k, len(X))
        Y, dec, held, six = solve_b6(X, Er, loops, z, zl, K, a.scene)
        rec["sixth"], end_state = six, "input" if np.array_equal(Y, X) else "b6"
        branch = "%s; %s, %d loops" % (dec if six["scope"] else "out of scope: returns the input", "no drift read" if not six["used"] else
                                       "drift: measured again as a whole" if six["again"] else "drift read from the recording", len(loops))
    elif jt["jitter"]:
        rot_only = jt["ratio_rot"] > BE.JIT_THR and not jt["ratio_trans"] > BE.JIT_THR
        if a.mode in ("b3s", "e1s", "e1qs") or (a.mode in ("b3h", "e1t", "e1q") and not rot_only):
            Y, prec = SP.b1s(X, Er, jt)
            branch = "jitter: B1s (gap edges + component-aware split prior to X)"
        else:
            Y, prec = BE.b1(X, Er)
            branch = "jitter: B1 (gap edges + prior to X)"
        rec["pose_graph"] = {k: v for k, v in prec.items() if k != "edge_residuals"}
        end_state = prec["end_state"]
        if a.mode in ("e1q", "e1qs"):                          # sections 20 / 23: then the drift check on the output
            if not a.loop_cache:
                raise SystemExit("e1q / e1qs need --loop-cache")
            loop_meta, zl = load_loop_cache(Path(a.loop_cache), pkg, pool, a.scene)
            loops, loop_summary = ED.loop_edges(zl, rep, K, sid, a.k, len(X))
            if len(loops) >= BE.MIN_LOOPS:
                Y, drift_rec = DT.c1g(Y, Er + ED.as_list(loops))
                w = np.radians(np.array(drift_rec["w_e1_deg"]))
                branch += "; then %d loops: C1g %s" % (len(loops), drift_rec["branch"])
            else:
                branch += "; then %d loops < %d: no drift check" % (len(loops), BE.MIN_LOOPS)
    elif a.mode in ("b3", "b3s", "b3h"):
        Y, branch, end_state = X.copy(), "no jitter: Y = X", "input"
    else:
        if not a.loop_cache:
            raise SystemExit("e1 needs --loop-cache")
        loop_meta, zl = load_loop_cache(Path(a.loop_cache), pkg, pool, a.scene)
        loops, loop_summary = ED.loop_edges(zl, rep, K, sid, a.k, len(X))
        if len(loops) >= BE.MIN_LOOPS and a.mode in ("e1t", "e1q", "e1s", "e1qs"):
            Y, drift_rec = DT.c1g(X, Er + ED.as_list(loops))
            w = np.radians(np.array(drift_rec["w_e1_deg"]))
            branch, end_state = "no jitter, %d loops: C1g %s" % (len(loops), drift_rec["branch"]), "drift_fit"
        elif len(loops) >= BE.MIN_LOOPS:
            w, Y = BE.fit_rot_drift(X, Er + ED.as_list(loops))
            branch, end_state = "no jitter, %d loops: Y = D_(0, w)(X)" % len(loops), "drift_fit"
        else:
            Y, branch, end_state = X.copy(), "no jitter, %d loops < %d: Y = X" % (len(loops), BE.MIN_LOOPS), "input"
    t_backend = time.time() - t1
    np.savez(str(out / "Y.npz"), Y=Y, names=np.array(names))
    gp = ED.edge_order(rep)
    lp = sorted(loops)
    np.savez(str(out / "edges_v4p.npz"), gap_pairs=np.array(gp, dtype=np.int64).reshape(-1, 2),
             gap_Z=np.array([rep[p] for p in gp]).reshape(-1, 4, 4),
             loop_pairs=np.array(lp, dtype=np.int64).reshape(-1, 2), loop_Z=np.array([loops[p] for p in lp]).reshape(-1, 4, 4))
    T, s = PK.load_norm_cell(pkg / "norm_cell.json")
    t2 = time.time()
    b, crec = PK.cloud_bytes(T, pool, names, Y, intr)
    t_cloud = time.time() - t2
    with open(out / "sparse_pc_Y.ply", "wb") as fh:
        fh.write(b)
    if held is not None:
        rec["heldout"] = held
    rec.update({"branch": branch, "end_state": end_state, "Y_equals_X": bool(np.array_equal(Y, X)),
                "n_loops_accepted": len(loops), "loops": loop_summary,
                "omega_deg": None if w is None else [float(x) for x in np.degrees(w)],
                "kappa": 0.0 if a.mode in ("e1", "e1t", "e1q", "e1s", "e1qs", "e1h", "e1hqs") else None, "drift_t": drift_rec,
                "n_package_sha256": PR.sha256_file(pkg / "PKG_MANIFEST.json"), "package_kind": man["kind"],
                "package_cell": man["cell"], "X_sha256": PR.arr_sha(X), "Y_sha256": PR.arr_sha(Y),
                "cache_key": meta["key"], "cache_npz_sha256": meta["npz_sha256"],
                "loop_cache_key": None if loop_meta is None else loop_meta["key"],
                "loop_cache_npz_sha256": None if loop_meta is None else loop_meta["npz_sha256"],
                "params": {"jitter_threshold": BE.JIT_THR, "min_loops": BE.MIN_LOOPS, "gap_reproj_px": ED.GAP_REPROJ_PX,
                           "edge_sigma": [float(x) for x in BE.F.EDGE_SIGMA], "prior_sigma": [float(x) for x in BE.F.PRIOR_SIGMA],
                           "huber_delta": BE.F.HUBER_DELTA, "lm_max_iters": BE.F.MAX_ITERS,
                           "omega_prior_deg": [float(x) for x in np.degrees(BE.SHRINK_OMEGA)],
                           "split_prior": SP.params() if a.mode in ("b3s", "b3h", "e1t", "e1q", "e1s", "e1qs", "e1h", "e1hqs", "b6") else None,
                           "drift_t": DT.params() if a.mode in ("e1t", "e1q", "e1s", "e1qs", "e1h", "e1hqs") else None},
                "seeds": {"ransac": "SeedSequence([%d, %d, k=%d, i, j])" % (PR.ENTROPY_V3, sid, a.k)},
                "cloud": dict(crec, poses="Y (%s)" % a.mode),
                "code_sha256": {f: PR.sha256_file(Path(__file__).parent / f) for f in
                                ("solve_v4p.py", "edges.py", "backend.py", "geom.py", "fastpg.py", "splitprior.py",
                                 "drift_t.py", "heldout_decide.py") + (B6_FILES if a.mode == "b6" else ())}})
    PR.write_json(out / "solve_record.json", rec)
    cost = {"match_cache_first_build_s": meta.get("build_time_s"), "match_cache_first_build_cpu_s": meta.get("build_cpu_s"),
            "loop_cache_first_build_s": None if loop_meta is None else loop_meta.get("build_time_s"),
            "gap_edges_wall_s": round(t_edges, 3), "backend_wall_s": round(t_backend, 3), "cloud_build_s": round(t_cloud, 2),
            "solve_total_wall_s": round(time.time() - t_all, 2)}
    PR.write_json(out / "cost.json", cost)
    print("solve %s %s k%d: %s (jitter ratios %.2f / %.2f), %d gap edges, %d loops, %.1f s" % (
        a.mode, man["cell"], a.k, branch, jt["ratio_trans"], jt["ratio_rot"], len(Er), len(loops), cost["solve_total_wall_s"]))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("loopmatch")
    s = sub.add_parser("solve")
    for p in (m, s):
        p.add_argument("--scene", required=True, choices=sorted(PR.SCENE_ID))
        p.add_argument("--pkg", required=True)
        p.add_argument("--pool", required=True)
        p.add_argument("--out", required=True)
    s.add_argument("--mode", required=True, choices=MODES)
    s.add_argument("--k", type=int, required=True)
    s.add_argument("--cache", required=True)
    s.add_argument("--loop-cache", default=None)
    a = ap.parse_args(argv)
    return cmd_loopmatch(a) if a.cmd == "loopmatch" else cmd_solve(a)


if __name__ == "__main__":
    sys.exit(main())
