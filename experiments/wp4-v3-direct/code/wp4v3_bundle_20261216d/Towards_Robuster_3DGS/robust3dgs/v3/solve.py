"""P-solve inside the sandbox: match cache build, and Robust / Uniform / known-start trajectories with the cloud from Y.

    python -m robust3dgs.v3.solve match --scene fr1 --pkg <pkg>/train --pool <pool> --out <cache root>/<key>
    python -m robust3dgs.v3.solve solve --mode robust|uniform|robust_ks --scene fr1 --k 3 --pkg <pkg>/train --pool <pool>
        --cache <cache root>/<key> --out <traj dir>

Reads only the training package (X.npz, transforms.json intrinsics, norm_cell.json, PKG_MANIFEST.json), the frame pool and
the match cache.  ``solve`` writes into --out: Y.npz (Y metric OpenCV c2w, names), edges_solve.npz (per candidate edge:
pair, accepted, reason, Z, counts), edge_summary.json (counts by reason), components.json, solve_record.json, cost.json and,
for robust / robust_ks, sparse_pc_Y.ply (N8: WP2's ply_bytes with T_cell on the pool frames and Y, built twice).
Uniform is trajectory only (R7).  Known start (K14): Y_0 = X_0 of the package (the C input X^C_0), removed from the
unknowns; everything else as Robust.  RANSAC streams SeedSequence([20261216, scene_id, k, i, j]) (N5).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import match_v3 as MV
from robust3dgs.v3 import pose_graph as PG
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import ransac as RS

MODES = ("robust", "uniform", "robust_ks")


def edge_estimates(pairs: dict, mode: str, scene: str, k: int):
    sid = PR.SCENE_ID[scene]
    out = []
    for (i, j) in sorted(pairs, key=lambda p: (p[1] - p[0], p[0])):
        p = pairs[(i, j)]
        if mode == "uniform":
            r = RS.uniform(p["Pi"], p["Pj"])
        else:
            r = RS.ransac(p["Pi"], p["Pj"], RS.edge_rng(sid, k, i, j))
        r.update(i=i, j=j, n_matches=p["n_matches"], n_candidates_all=p["n_candidates"], n_sampled=p["n_sampled"])
        out.append(r)
    return out


def cmd_match(a) -> int:
    out = Path(a.out)
    MV.build(Path(a.pkg), Path(a.pool), a.scene, out)
    return 0


def cmd_solve(a) -> int:
    from robust3dgs.v3 import package as PK

    t_all = time.time()
    out = Path(a.out)
    pkg = Path(a.pkg)
    man = PR.read_json(pkg / "PKG_MANIFEST.json")
    if a.mode == "robust_ks" and man["kind"] not in ("C", "N"):
        raise SystemExit("known start needs a C (or N, when X^C = X) package")
    if a.mode != "robust_ks" and man["kind"] != "N":
        raise SystemExit("robust / uniform solve from an N package")
    nx = np.load(str(pkg / "X.npz"), allow_pickle=False)
    X = np.asarray(nx["X"], dtype=np.float64)
    names = [str(x) for x in nx["names"]]
    meta, pairs = MV.load(Path(a.cache), pkg, Path(a.pool), a.scene)
    t0, c0 = time.time(), time.process_time()
    est = edge_estimates(pairs, a.mode, a.scene, a.k)
    t_edges, c_edges = time.time() - t0, time.process_time() - c0
    acc = [(e["i"], e["j"], e["Z"]) for e in est if e["accepted"]]
    comp = PG.components(len(X), [(i, j) for i, j, _ in acc])
    Y, prec = PG.solve(X, acc, known_start=(a.mode == "robust_ks"))
    if a.mode == "robust_ks" and not np.array_equal(Y[0], X[0]):
        raise RuntimeError("known start: Y_0 != X^C_0")
    np.savez(str(out / "Y.npz"), Y=Y, names=np.array(names))
    reasons = {r: 0 for r in RS.REASONS}
    for e in est:
        if not e["accepted"]:
            reasons[e["reason"]] += 1
    Zs = np.array([e["Z"] if e["accepted"] else np.full((4, 4), np.nan) for e in est]).reshape(-1, 4, 4)
    np.savez(str(out / "edges_solve.npz"), pairs=np.array([[e["i"], e["j"]] for e in est], dtype=np.int64).reshape(-1, 2),
             accepted=np.array([e["accepted"] for e in est]), reason=np.array([e["reason"] or "" for e in est]), Z=Zs,
             n_matches=np.array([e["n_matches"] for e in est]), n_candidates=np.array([e["n_candidates_all"] for e in est]),
             n_sampled=np.array([e["n_sampled"] for e in est]), n_inliers=np.array([e["n_inliers"] for e in est]))
    by_gap = {}
    for e in est:
        g = str(e["j"] - e["i"])
        d = by_gap.setdefault(g, {"candidates": 0, "accepted": 0})
        d["candidates"] += 1
        d["accepted"] += int(e["accepted"])
    PR.write_json(out / "edge_summary.json", {"n_candidate_edges": len(est), "n_accepted": len(acc), "rejected_by_reason": reasons,
                                             "by_gap": by_gap})
    PR.write_json(out / "components.json", comp)
    cloud = None
    t_cloud = 0.0
    if a.mode != "uniform":
        T, s = PK.load_norm_cell(pkg / "norm_cell.json")
        tf = PR.read_json(pkg / "transforms.json")
        t1 = time.time()
        b, crec = PK.cloud_bytes(T, Path(a.pool), names, Y, PK.intrinsics_of(tf))
        t_cloud = time.time() - t1
        with open(out / "sparse_pc_Y.ply", "wb") as fh:
            fh.write(b)
        cloud = dict(crec, poses="Y (%s)" % a.mode)
    rec = {"mode": a.mode, "scene": a.scene, "k": a.k, "seeds": {"ransac": "SeedSequence([%d, %d, k=%d, i, j])" % (
               PR.ENTROPY_V3, PR.SCENE_ID[a.scene], a.k) if a.mode != "uniform" else None,
               "sampling": "SeedSequence([%d, %d, i, j])" % (PR.ENTROPY_V3, PR.SCENE_ID[a.scene])},
           "n_package_sha256": PR.sha256_file(pkg / "PKG_MANIFEST.json"), "package_kind": man["kind"],
           "package_cell": man["cell"], "X_sha256": PR.arr_sha(X), "Y_sha256": PR.arr_sha(Y),
           "cache_key": meta["key"], "cache_npz_sha256": meta["npz_sha256"],
           "params": {k: getattr(PR, k) for k in ("RANSAC_ITERS", "RANSAC_INLIER_M", "MIN_CAND", "MIN_INLIERS",
                                                  "NONCOLLINEAR_RATIO", "SVD_RATIO", "EDGE_SIGMA_T_M", "EDGE_SIGMA_R_DEG",
                                                  "PRIOR_SIGMA_T_M", "PRIOR_SIGMA_R_DEG", "HUBER_DELTA", "JAC_STEP",
                                                  "LM_LAMBDA0_REL", "LM_MAX_RETRIES", "MAX_ITERS", "CONV_STEP",
                                                  "CONV_REL_COST")},
           "n_candidate_edges": len(est), "n_accepted_edges": len(acc), "rejected_by_reason": reasons,
           "components": {"n": comp["n_components"], "more_than_one": comp["more_than_one"],
                          "isolated": comp["isolated_frames"]},
           "end_state": prec["end_state"], "iterations": prec["iterations"], "initial_cost": prec["initial_cost"],
           "final_cost": prec["final_cost"], "converged": prec["converged"], "fallback_fraction": prec["fallback_fraction"],
           "pose_graph": {k: v for k, v in prec.items() if k not in ("edge_residuals",)},
           "edge_residuals_final": prec["edge_residuals"], "cloud": cloud,
           "code_sha256": {f: PR.sha256_file(Path(__file__).parent / f) for f in
                           ("solve.py", "match_v3.py", "ransac.py", "pose_graph.py", "proto.py", "package.py")}}
    PR.write_json(out / "solve_record.json", rec)
    cost = {"match_cache_first_build_s": meta.get("build_time_s"), "match_cache_first_build_cpu_s": meta.get("build_cpu_s"),
            "match_cache_reuse_s": meta.get("reuse_time_s"), "edges_wall_s": round(t_edges, 3), "edges_cpu_s": round(c_edges, 3),
            "pose_graph_wall_s": prec["wall_s"], "pose_graph_cpu_s": prec["cpu_s"], "cloud_build_s": round(t_cloud, 2),
            "solve_total_wall_s": round(time.time() - t_all, 2)}
    PR.write_json(out / "cost.json", cost)
    print("solve %s %s k%d: %d/%d edges, end %s, %d iterations, fallback %.3f, %.1f s" % (
        a.mode, man["cell"], a.k, len(acc), len(est), prec["end_state"], prec["iterations"], prec["fallback_fraction"],
        cost["solve_total_wall_s"]))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("match")
    s = sub.add_parser("solve")
    for p in (m, s):
        p.add_argument("--scene", required=True, choices=sorted(PR.SCENE_ID))
        p.add_argument("--pkg", required=True)
        p.add_argument("--pool", required=True)
        p.add_argument("--out", required=True)
    s.add_argument("--mode", required=True, choices=MODES)
    s.add_argument("--k", type=int, required=True)
    s.add_argument("--cache", required=True)
    a = ap.parse_args(argv)
    return cmd_match(a) if a.cmd == "match" else cmd_solve(a)


if __name__ == "__main__":
    sys.exit(main())
