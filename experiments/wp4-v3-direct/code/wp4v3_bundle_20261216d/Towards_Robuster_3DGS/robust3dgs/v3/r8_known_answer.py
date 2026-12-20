"""R8 pose-graph known-answer tests (s04, blocking; GT only here, never in a method process).

    python -m robust3dgs.v3.r8_known_answer --split-json <WP2 data/fr1_desk/split.json> --out <json>

Reference = the fr1 training trajectory G (copied from split.json into memory), exact edges Z_ij = G_j^-1 G_i for every
gap 1 / 3 / 10 pair (the R1 candidate list).
  (a) priors = G, start = G perturbed per frame (5 deg about a random axis, 10 cm in a random direction; seed 20261216)
      -> Y = G within 1e-8 m and 1e-8 rad (max over frames)
  (b) as (a) with the known start Y_0 = G_0 (frame 0 fixed) -> same tolerance
  (c) 10 % of the edges corrupted (20 deg + 20 cm about / along random directions, seeded), priors X = G perturbed by
      Mixed-like noise (rotation vector N(0, (2 deg)^2/3 I), translation N(0, (3 cm)^2/3 I), seeded), start = X:
      Huber centre RMSE vs G < 0.5 x the least-squares version's (same solver, Huber off) and <= 1 cm
  (d) RANSAC on 128 synthetic matches with 30 % outliers recovers the transform within 1e-6 (m, rad)
  (e) a frame with all its edges removed ends at Y_i = X_i exactly (bitwise)
  (f) two disconnected components (every edge across a cut removed) are each solved (as (a)) and flagged in components
  (g) a NaN injected in one edge -> Y = X for all frames, end state solver_failed
The RNG for (a)-(g) is default_rng(SeedSequence([20261216, <case id>])).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time

import numpy as np

from robust3dgs.v3 import match_v3 as MV
from robust3dgs.v3 import pose_graph as PG
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import ransac as RS

TOL = 1e-8


def rng(case: int) -> np.random.Generator:
    """cases (a), (b): seed 20261216 exactly (R8); the other seeded cases: SeedSequence([20261216, case])."""
    if case in (1, 2):
        return np.random.default_rng(PR.ENTROPY_V3)
    return np.random.default_rng(np.random.SeedSequence([PR.ENTROPY_V3, case]))


def unit(r: np.random.Generator) -> np.ndarray:
    v = r.normal(size=3)
    return v / np.linalg.norm(v)


def perturb_fixed(G: np.ndarray, deg: float, metres: float, r: np.random.Generator) -> np.ndarray:
    out = G.copy()
    for i in range(len(G)):
        D = np.eye(4)
        D[:3, :3] = PR.so3_exp(unit(r) * math.radians(deg))
        D[:3, 3] = unit(r) * metres
        out[i] = G[i] @ D
    return out


def perturb_rms(G: np.ndarray, deg_rms: float, m_rms: float, r: np.random.Generator) -> np.ndarray:
    out = G.copy()
    for i in range(len(G)):
        D = np.eye(4)
        D[:3, :3] = PR.so3_exp(r.normal(size=3) * math.radians(deg_rms) / math.sqrt(3.0))
        D[:3, 3] = r.normal(size=3) * m_rms / math.sqrt(3.0)
        out[i] = G[i] @ D
    return out


def exact_edges(G: np.ndarray):
    return [(i, j, np.linalg.inv(G[j]) @ G[i]) for i, j in MV.candidates(len(G))]


def max_err(Y: np.ndarray, G: np.ndarray, frames=None) -> dict:
    idx = range(len(G)) if frames is None else frames
    dc = max(float(np.linalg.norm(Y[i][:3, 3] - G[i][:3, 3])) for i in idx)
    da = max(float(PR.rot_angle(Y[i][:3, :3].T @ G[i][:3, :3])) for i in idx)
    return {"centre_max_m": dc, "rot_max_rad": da}


def centre_rmse(Y, G) -> float:
    return float(np.sqrt(np.mean(np.sum((Y[:, :3, 3] - G[:, :3, 3]) ** 2, axis=1))))


def _short(rec: dict) -> dict:
    return {k: rec[k] for k in ("end_state", "iterations", "initial_cost", "final_cost", "fallback_fraction", "wall_s")}


def case_a(G):
    Y0 = perturb_fixed(G, 5.0, 0.10, rng(1))
    Y, rec = PG.solve(G, exact_edges(G), Y_init=Y0)
    e = max_err(Y, G)
    return {"err": e, "solver": _short(rec), "pass": e["centre_max_m"] <= TOL and e["rot_max_rad"] <= TOL}


def case_b(G):
    Y0 = perturb_fixed(G, 5.0, 0.10, rng(2))
    Y, rec = PG.solve(G, exact_edges(G), known_start=True, Y_init=Y0)
    e = max_err(Y, G)
    return {"err": e, "solver": _short(rec), "Y0_equals_G0_bitwise": bool(np.array_equal(Y[0], G[0])),
            "pass": e["centre_max_m"] <= TOL and e["rot_max_rad"] <= TOL and bool(np.array_equal(Y[0], G[0]))}


def case_c(G):
    r = rng(3)
    edges = exact_edges(G)
    n_bad = int(round(0.10 * len(edges)))
    bad = set(int(x) for x in r.choice(len(edges), n_bad, replace=False))
    cor = []
    for k, (i, j, Z) in enumerate(edges):
        if k in bad:
            D = np.eye(4)
            D[:3, :3] = PR.so3_exp(unit(r) * math.radians(20.0))
            D[:3, 3] = unit(r) * 0.20
            Z = Z @ D
        cor.append((i, j, Z))
    X = perturb_rms(G, 2.0, 0.03, r)
    Yh, rh = PG.solve(X, cor, huber_on=True)
    Yl, rl = PG.solve(X, cor, huber_on=False)
    eh, el, ex = centre_rmse(Yh, G), centre_rmse(Yl, G), centre_rmse(X, G)
    return {"n_edges": len(edges), "n_corrupted": n_bad, "centre_rmse_m": {"huber": eh, "least_squares": el, "prior_X": ex},
            "solver_huber": _short(rh), "solver_ls": _short(rl), "pass": eh < 0.5 * el and eh <= 0.01}


def case_d():
    r = rng(4)
    n, n_out = 128, int(round(0.30 * 128))
    R = PR.so3_exp(unit(r) * math.radians(12.0))
    t = np.array([0.15, -0.05, 0.08])
    Pi = np.column_stack([r.uniform(-1.5, 1.5, n), r.uniform(-1.0, 1.0, n), r.uniform(1.0, 4.0, n)])
    Pj = Pi @ R.T + t
    out_idx = r.choice(n, n_out, replace=False)
    Pj[out_idx] = np.column_stack([r.uniform(-1.5, 1.5, n_out), r.uniform(-1.0, 1.0, n_out), r.uniform(1.0, 4.0, n_out)])
    res = RS.ransac(Pi, Pj, RS.edge_rng(1, 3, 0, 1))
    ok = res["accepted"]
    e_t = float(np.linalg.norm(res["Z"][:3, 3] - t)) if ok else float("inf")
    e_r = float(PR.rot_angle(res["Z"][:3, :3].T @ R)) if ok else float("inf")
    inl_ok = ok and set(int(x) for x in res["inliers"]) == set(range(n)) - set(int(x) for x in out_idx)
    return {"accepted": ok, "n_inliers": res["n_inliers"], "n_outliers_true": n_out, "trans_err_m": e_t, "rot_err_rad": e_r,
            "inlier_set_exact": bool(inl_ok), "pass": bool(ok and e_t <= 1e-6 and e_r <= 1e-6)}


def case_e(G, frame: int):
    edges = [e for e in exact_edges(G) if frame not in (e[0], e[1])]
    X = perturb_rms(G, 2.0, 0.03, rng(5))
    Y, rec = PG.solve(X, edges)
    return {"frame": frame, "Y_equals_X_bitwise": bool(np.array_equal(Y[frame], X[frame])), "solver": _short(rec),
            "fixed_no_edge": rec["fixed_no_edge"], "pass": bool(np.array_equal(Y[frame], X[frame])) and rec["fixed_no_edge"] == [frame]}


def case_f(G, cut: int):
    edges = [e for e in exact_edges(G) if (e[0] < cut) == (e[1] < cut)]
    Y0 = perturb_fixed(G, 5.0, 0.10, rng(6))
    comp = PG.components(len(G), [(i, j) for i, j, _ in edges])
    Y, rec = PG.solve(G, edges, Y_init=Y0)
    e = max_err(Y, G)
    ok = (comp["n_components"] == 2 and comp["more_than_one"] and comp["components"][0] == list(range(cut))
          and e["centre_max_m"] <= TOL and e["rot_max_rad"] <= TOL)
    return {"cut": cut, "components": {"n": comp["n_components"], "sizes": comp["sizes"]}, "err": e, "solver": _short(rec),
            "pass": bool(ok)}


def case_g(G):
    edges = exact_edges(G)
    i, j, Z = edges[len(edges) // 2]
    Z = Z.copy()
    Z[0, 3] = float("nan")
    edges[len(edges) // 2] = (i, j, Z)
    X = perturb_rms(G, 2.0, 0.03, rng(7))
    Y, rec = PG.solve(X, edges)
    return {"end_state": rec["end_state"], "Y_equals_X_bitwise": bool(np.array_equal(Y, X)),
            "fallback_fraction": rec["fallback_fraction"],
            "pass": rec["end_state"] == "solver_failed" and bool(np.array_equal(Y, X)) and rec["fallback_fraction"] == 1.0}


def run_all(G: np.ndarray, source: dict) -> dict:
    t0 = time.time()
    n = len(G)
    out = {"source": source, "n_frames": n, "n_exact_edges": len(exact_edges(G)), "tolerance": TOL}
    out["a"] = case_a(G)
    out["b"] = case_b(G)
    out["c"] = case_c(G)
    out["d"] = case_d()
    out["e"] = case_e(G, n // 4)
    out["f"] = case_f(G, n // 2)
    out["g"] = case_g(G)
    out["all_pass"] = all(out[c]["pass"] for c in "abcdefg")
    out["wall_s"] = round(time.time() - t0, 1)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--split-json", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    doc = PR.read_json(a.split_json)
    G = np.array([f["c2w_cv"] for f in doc["frames"] if f["split"] == "train"], dtype=np.float64)
    res = run_all(G, {"split_json": a.split_json, "split_json_sha256": PR.sha256_file(a.split_json), "G_sha256": PR.arr_sha(G)})
    PR.write_json(a.out, res)
    print(json.dumps({c: res[c]["pass"] for c in "abcdefg"}), "all_pass", res["all_pass"], "%.0f s" % res["wall_s"])
    return 0 if res["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
