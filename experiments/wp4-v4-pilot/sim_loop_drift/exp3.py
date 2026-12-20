"""Experiment 3 (SIMULATED loop edges on top of the REAL odometry edges).
loop candidates: pairs > 10 frames apart, co-visibility (min of both directions, from G + depth) >= 30 %, relative rotation <= 30 deg.
loop measurement: Z = T_true * E^-1, E drawn with replacement from the measured error transforms E = Z^-1 T_true of the REAL
gap-10 edges of the same estimator (bootstrap);  gross outlier: Z = T_true * Exp(xi), rotation angle U(10, 60) deg about a random
axis, translation of norm U(0.3, 1.5) m in a random direction.  Loop edges enter the graph like any edge (5 cm / 3 deg, Huber 1).
usage: exp3.py <scene> <kind> [k]
"""
import sys, json, time
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges

N_LOOPS = (10, 30, 100, "all")
OUTLIERS = (0.0, 0.1, 0.3)
SEEDS = (0, 1, 2)
PRIORS = (1.0, 4.0, 16.0)
SID = {"fr1": 1, "fr3": 3}


def candidates(sc, G):
    cov = np.load(HERE / f"covis_G_{sc}.npy")
    ov = np.minimum(cov, cov.T)
    iu, ju = np.triu_indices(len(G), 11)
    T = F.inv(G[ju]) @ G[iu]
    ang = F.rot_angle_deg(T[:, :3, :3])
    m = (ov[iu, ju] >= 0.3) & (ang <= 30.0)
    return iu[m], ju[m]


def gap10_errors(E, G):
    Es = [(i, j, Z) for i, j, Z in E if j - i == 10]
    ii = np.array([e[0] for e in Es]); jj = np.array([e[1] for e in Es]); Z = np.array([e[2] for e in Es])
    return F.inv(Z) @ (F.inv(G[jj]) @ G[ii])                    # E = Z^-1 T


def rand_unit(rng, n):
    v = rng.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def make_loops(G, ci, cj, Eerr, n, f_out, rng):
    idx = np.arange(len(ci)) if n == "all" else rng.choice(len(ci), size=min(n, len(ci)), replace=False)
    ii, jj = ci[idx], cj[idx]
    T = F.inv(G[jj]) @ G[ii]
    Z = T @ F.inv(Eerr[rng.integers(0, len(Eerr), len(idx))])
    is_out = np.zeros(len(idx), dtype=bool)
    n_out = int(round(f_out * len(idx)))
    if n_out:
        o = rng.choice(len(idx), size=n_out, replace=False)
        xi = np.concatenate([rand_unit(rng, n_out) * rng.uniform(0.3, 1.5, (n_out, 1)),
                             rand_unit(rng, n_out) * np.radians(rng.uniform(10.0, 60.0, (n_out, 1)))], 1)
        Z[o] = T[o] @ F.se3_exp(xi)
        is_out[o] = True
    return [(int(i), int(j), z) for i, j, z in zip(ii, jj, Z)], is_out


def aligned_rmse(Y, G):
    import v2_common as V
    c, R, t = V.umeyama(Y[:, :3, 3], G[:, :3, 3], with_scale=False)
    return float(np.sqrt((((Y[:, :3, 3] @ R.T + t) - G[:, :3, 3]) ** 2).sum(1).mean()) * 100)


def score(Y, G, rec):
    c, r = F.metrics(Y, G)
    return [round(c, 3), round(r, 3), round(aligned_rmse(Y, G), 3), rec["end_state"]]


def loop_resid(Y, loops):
    ii = np.array([e[0] for e in loops]); jj = np.array([e[1] for e in loops]); Z = np.array([e[2] for e in loops])
    return np.linalg.norm(F.se3_log(F.inv(Z) @ F.inv(Y[jj]) @ Y[ii]) / F.EDGE_SIGMA, axis=1)


def solve_all(X, E, loops, G, is_out, trim):
    """-> dict setting -> score.  trim: also the 'solve, drop loop edges with normalised residual > 3, solve again' variant."""
    n = len(X)
    out = {}

    def one(tag, pri, fixed, edges, mi):
        return F.solve(X, edges, priors=pri, fixed=fixed, max_iters=mi)

    for s in PRIORS:
        pri = [(i, X[i], F.PRIOR_SIGMA * s) for i in range(n)]
        Y, rec = one("p", pri, (), E + loops, 30)
        out["prior x%g" % s] = score(Y, G, rec)
        if trim and s == 1.0:
            keep = loop_resid(Y, loops) <= 3.0
            for _ in range(2):
                Y2, rec2 = one("p", pri, (), E + [l for l, k_ in zip(loops, keep) if k_], 30)
                keep = loop_resid(Y2, loops) <= 3.0
            out["prior x1 +trim"] = score(Y2, G, rec2) + [int(keep.sum()), int((keep & is_out).sum())]
    Y, rec = one("f", (), (0,), E + loops, 100)
    out["none Y0=X0"] = score(Y, G, rec)
    out["none mean"] = score(F.align_se3(Y, X)[0], G, rec)
    out["none first20"] = score(F.align_se3(Y, X, frames=np.arange(20))[0], G, rec)
    if trim:
        keep = loop_resid(Y, loops) <= 3.0
        for _ in range(2):
            Y2, rec2 = one("f", (), (0,), E + [l for l, k_ in zip(loops, keep) if k_], 100)
            keep = loop_resid(Y2, loops) <= 3.0
        extra = [int(keep.sum()), int((keep & is_out).sum())]
        out["none Y0=X0 +trim"] = score(Y2, G, rec2) + extra
        out["none mean +trim"] = score(F.align_se3(Y2, X)[0], G, rec2) + extra
        out["none first20 +trim"] = score(F.align_se3(Y2, X, frames=np.arange(20))[0], G, rec2) + extra
    return out


if __name__ == "__main__":
    sc, kind = sys.argv[1], sys.argv[2]
    k = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    S = load_scene(sc); G = S["G"]
    E = load_edges(sc, k, kind)
    ci, cj = candidates(sc, G)
    Eerr = gap10_errors(E, G)
    info = {"n_candidates": int(len(ci)), "gap10_error_rms_trans_cm": float(np.sqrt((Eerr[:, :3, 3] ** 2).sum(1).mean()) * 100),
            "gap10_error_rms_rot_deg": float(np.sqrt((F.rot_angle_deg(Eerr[:, :3, :3]) ** 2).mean())),
            "gap10_error_median_trans_cm": float(np.median(np.linalg.norm(Eerr[:, :3, 3], axis=1)) * 100),
            "gap10_error_median_rot_deg": float(np.median(F.rot_angle_deg(Eerr[:, :3, :3]))), "n_gap10": int(len(Eerr))}
    print(sc, kind, info, flush=True)
    inputs = make_inputs(sc, G, k)
    res = {"info": info, "rows": {}}
    t0 = time.time()
    for nm, X in inputs.items():
        res["rows"]["%s|0|0|0" % nm] = solve_all(X, E, [], G, np.zeros(0, bool), False)
        for n in N_LOOPS:
            for f in OUTLIERS:
                for seed in (SEEDS if n != "all" else (0,)):
                    rng = np.random.default_rng([20261220, SID[sc], seed, 0 if n == "all" else n, int(round(100 * f))])
                    loops, is_out = make_loops(G, ci, cj, Eerr, n, f, rng)
                    res["rows"]["%s|%s|%g|%d" % (nm, n, f, seed)] = solve_all(X, E, loops, G, is_out, f > 0)
            print(sc, kind, nm, n, "%.0f s" % (time.time() - t0), flush=True)
        json.dump(res, open(HERE / f"out_exp3_{sc}_{kind}_k{k}.json", "w"), indent=1)
    print("done", flush=True)
