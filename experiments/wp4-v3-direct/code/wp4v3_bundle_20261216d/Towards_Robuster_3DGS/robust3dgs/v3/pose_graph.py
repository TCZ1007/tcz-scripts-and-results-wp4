"""R4-R6 (K9): own SE(3) pose graph, Levenberg-damped IRLS Gauss-Newton in float64 (numpy / scipy only).

Unknowns: c2w poses Y_i (metric OpenCV) of the frames with at least one accepted edge (others: Y_i = X_i, removed),
minus frame 0 when the start is known (Y_0 = X_0 of the package, i.e. X^C_0).  Right perturbation Y_i <- Y_i Exp(d_i),
d = (rho, phi), full SE(3) exponential / logarithm.
  edge  e_ij = Log(Z_ij^-1 Y_j^-1 Y_i) / [0.05 m x3, 3 deg x3]       (Z_ij = Z_{j<-i} from RANSAC / Uniform)
  prior e_i  = Log(X_i^-1 Y_i)         / [0.20 m x3, 10 deg x3]      (every camera; 0 for the fixed ones)
  loss  rho_H(r) = r^2/2 (r <= 1), r - 1/2 (r > 1) of the normalised norm r = |e|, weight 1 per term; IRLS weights
        w = 1 (r <= 1) else 1/r from the current residuals; huber=False (tests only) = least squares, w = 1.
Jacobians by central differences (step 1e-6) per term.  Normal equations (J^T W J + lam I) d = -J^T W e, Cholesky;
lam_0 = 1e-4 max diag(J^T W J); a step is accepted iff the total robust cost decreases (lam /= 10), else lam *= 10 and
retry, at most 10 retries per iteration (11 tries); <= 30 iterations.
End states: converged (accepted step with |d|_inf < 1e-10 or relative cost decrease < 1e-12; also a first try whose step
has |d|_inf < 1e-10, which is not applied: nothing left to do), stalled (all tries of one iteration fail -> keep the last
accepted Y), max_iter (30 iterations), solver_failed (non-finite cost / step, Cholesky failure at the largest damping of
an iteration, or final cost > initial cost -> Y = X for every frame).
"""
from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import scipy.linalg

from robust3dgs.v3 import proto as PR

EDGE_SIGMA = np.array([PR.EDGE_SIGMA_T_M] * 3 + [math.radians(PR.EDGE_SIGMA_R_DEG)] * 3)
PRIOR_SIGMA = np.array([PR.PRIOR_SIGMA_T_M] * 3 + [math.radians(PR.PRIOR_SIGMA_R_DEG)] * 3)


# ------------------------------------------------------------------------------------------------ fast SE(3) log / exp
def _so3_log_fast(R: np.ndarray) -> np.ndarray:
    return PR.so3_log(R)


def se3_log(M: np.ndarray) -> np.ndarray:
    """(rho, phi) with the closed-form V^-1 (equals proto.se3_log)."""
    phi = _so3_log_fast(M[:3, :3])
    th2 = float(phi @ phi)
    K = PR.skew(phi)
    if th2 < 1e-4:                     # theta < 1e-2: series of (1 - (th/2) cot(th/2)) / th^2 (no cancellation)
        c = 1.0 / 12.0 + th2 / 720.0 + th2 * th2 / 30240.0
    else:
        x = 0.5 * math.sqrt(th2)
        c = (1.0 - x * math.cos(x) / math.sin(x)) / th2
    Vinv = np.eye(3) - 0.5 * K + c * (K @ K)
    return np.concatenate([Vinv @ M[:3, 3], phi])


def inv(M: np.ndarray) -> np.ndarray:
    return PR.se3_inv(M)


def huber(r: float, on: bool = True) -> Tuple[float, float]:
    """(rho(r), IRLS weight)"""
    if not on or r <= PR.HUBER_DELTA:
        return 0.5 * r * r, 1.0
    return r - 0.5, 1.0 / r


# ------------------------------------------------------------------------------------------------ problem
class Problem:
    def __init__(self, X: np.ndarray, edges: Sequence[Tuple[int, int, np.ndarray]], known_start: bool = False,
                 huber_on: bool = True):
        self.X = np.asarray(X, dtype=np.float64)
        self.n = len(self.X)
        self.Xinv = np.array([inv(x) for x in self.X])
        self.edges = [(int(i), int(j), np.asarray(Z, dtype=np.float64)) for i, j, Z in edges]
        self.Zinv = [inv(Z) for _, _, Z in self.edges]
        self.huber_on = huber_on
        has_edge = np.zeros(self.n, dtype=bool)
        for i, j, _ in self.edges:
            has_edge[i] = has_edge[j] = True
        self.fixed = ~has_edge
        if known_start:
            self.fixed[0] = True
        self.unknown = [i for i in range(self.n) if not self.fixed[i]]
        self.col = {f: c for c, f in enumerate(self.unknown)}

    # residuals
    def e_edge(self, k: int, Yi: np.ndarray, Yj: np.ndarray) -> np.ndarray:
        return se3_log(self.Zinv[k] @ inv(Yj) @ Yi) / EDGE_SIGMA

    def e_prior(self, i: int, Yi: np.ndarray) -> np.ndarray:
        return se3_log(self.Xinv[i] @ Yi) / PRIOR_SIGMA

    def cost(self, Y: np.ndarray) -> float:
        c = 0.0
        for k, (i, j, _) in enumerate(self.edges):
            c += huber(float(np.linalg.norm(self.e_edge(k, Y[i], Y[j]))), self.huber_on)[0]
        for i in range(self.n):
            c += huber(float(np.linalg.norm(self.e_prior(i, Y[i]))), self.huber_on)[0]
        return c

    def _jac(self, f, Y0: np.ndarray, h: float = PR.JAC_STEP) -> np.ndarray:
        J = np.zeros((6, 6))
        for a in range(6):
            d = np.zeros(6)
            d[a] = h
            J[:, a] = (f(Y0 @ PR.se3_exp(d)) - f(Y0 @ PR.se3_exp(-d))) / (2.0 * h)
        return J

    def normal_equations(self, Y: np.ndarray):
        m = 6 * len(self.unknown)
        H = np.zeros((m, m))
        g = np.zeros(m)
        terms = []
        for k, (i, j, _) in enumerate(self.edges):
            e = self.e_edge(k, Y[i], Y[j])
            r = float(np.linalg.norm(e))
            rho, w = huber(r, self.huber_on)
            terms.append(("edge", k, r, w))
            blocks = []
            if not self.fixed[i]:
                blocks.append((self.col[i], self._jac(lambda Yi: self.e_edge(k, Yi, Y[j]), Y[i])))
            if not self.fixed[j]:
                blocks.append((self.col[j], self._jac(lambda Yj: self.e_edge(k, Y[i], Yj), Y[j])))
            for ca, Ja in blocks:
                g[6 * ca:6 * ca + 6] += w * Ja.T @ e
                for cb, Jb in blocks:
                    H[6 * ca:6 * ca + 6, 6 * cb:6 * cb + 6] += w * Ja.T @ Jb
        for i in self.unknown:
            e = self.e_prior(i, Y[i])
            r = float(np.linalg.norm(e))
            rho, w = huber(r, self.huber_on)
            terms.append(("prior", i, r, w))
            J = self._jac(lambda Yi: self.e_prior(i, Yi), Y[i])
            c = self.col[i]
            g[6 * c:6 * c + 6] += w * J.T @ e
            H[6 * c:6 * c + 6, 6 * c:6 * c + 6] += w * J.T @ J
        return H, g, terms

    def apply(self, Y: np.ndarray, d: np.ndarray) -> np.ndarray:
        out = Y.copy()
        for i in self.unknown:
            c = self.col[i]
            out[i] = Y[i] @ PR.se3_exp(d[6 * c:6 * c + 6])
        return out


def components(n: int, edges: Sequence[Tuple[int, int]]) -> Dict:
    """connected components of the accepted-edge graph (frames with >= 1 edge) + isolated frames."""
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    deg = np.zeros(n, dtype=int)
    for i, j in edges:
        deg[i] += 1
        deg[j] += 1
        ra, rb = find(i), find(j)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    groups = {}
    for f in range(n):
        if deg[f]:
            groups.setdefault(find(f), []).append(f)
    comps = sorted(groups.values(), key=lambda c: c[0])
    return {"n_frames": n, "n_components": len(comps), "more_than_one": len(comps) > 1,
            "components": comps, "sizes": [len(c) for c in comps], "isolated_frames": [f for f in range(n) if not deg[f]]}


def solve(X: np.ndarray, edges: Sequence[Tuple[int, int, np.ndarray]], known_start: bool = False, huber_on: bool = True,
          Y_init: Optional[np.ndarray] = None, max_iters: int = PR.MAX_ITERS) -> Tuple[np.ndarray, Dict]:
    """-> (Y, record).  Y_init (tests only) replaces X as the starting point; X stays the prior."""
    t0, c0 = time.time(), time.process_time()
    P = Problem(X, edges, known_start, huber_on)
    Y = (np.asarray(Y_init, dtype=np.float64) if Y_init is not None else P.X).copy()
    for i in range(P.n):
        if P.fixed[i]:
            Y[i] = P.X[i]
    rec = {"n_frames": P.n, "n_edges": len(P.edges), "n_unknown": len(P.unknown), "known_start": bool(known_start),
           "huber": bool(huber_on), "fixed_no_edge": [int(i) for i in np.nonzero(P.fixed)[0] if not (known_start and i == 0)],
           "iterations": 0, "tries": [], "end_state": None, "converged": False}

    def fail(why):
        rec.update(end_state="solver_failed", failure=why, converged=False)
        return P.X.copy()

    try:
        cost0 = P.cost(Y)
    except Exception as e:                                             # noqa: BLE001 (numerical failure of any kind)
        cost0 = float("nan")
        rec["exception"] = repr(e)
    rec["initial_cost"] = cost0
    out = None
    if not math.isfinite(cost0):
        out = fail("non-finite initial cost")
    elif not P.unknown:
        rec.update(end_state="converged", converged=True, note="no unknowns")
        out = Y
    else:
        cur, lam = cost0, None
        it = 0
        while it < max_iters and out is None:
            it += 1
            H, g, _ = P.normal_equations(Y)
            if not (np.isfinite(H).all() and np.isfinite(g).all()):
                out = fail("non-finite normal equations")
                break
            if lam is None:
                lam = PR.LM_LAMBDA0_REL * float(np.max(np.diag(H)))
            accepted = False
            ntry = 0
            for attempt in range(PR.LM_MAX_RETRIES + 1):
                ntry += 1
                last = attempt == PR.LM_MAX_RETRIES
                try:
                    cf = scipy.linalg.cho_factor(H + lam * np.eye(len(g)), lower=True, check_finite=True)
                    d = -scipy.linalg.cho_solve(cf, g)
                except (np.linalg.LinAlgError, ValueError):
                    if last:
                        out = fail("Cholesky failure at the largest damping")
                        break
                    lam *= 10.0
                    continue
                if not np.isfinite(d).all():
                    out = fail("non-finite step")
                    break
                if attempt == 0 and float(np.abs(d).max()) < PR.CONV_STEP:
                    rec.update(end_state="converged", converged=True, converged_by="step below 1e-10 (not applied)")
                    out = Y
                    break
                Yn = P.apply(Y, d)
                c = P.cost(Yn)
                if not math.isfinite(c):
                    out = fail("non-finite cost")
                    break
                if c < cur:
                    rel = (cur - c) / cur if cur > 0 else 0.0
                    Y, cur = Yn, c
                    lam /= 10.0
                    accepted = True
                    if float(np.abs(d).max()) < PR.CONV_STEP or rel < PR.CONV_REL_COST:
                        rec.update(end_state="converged", converged=True,
                                   converged_by="step" if float(np.abs(d).max()) < PR.CONV_STEP else "relative cost decrease")
                        out = Y
                    break
                lam *= 10.0
            rec["tries"].append(ntry)
            rec["iterations"] = it
            if out is not None:
                break
            if not accepted:
                rec.update(end_state="stalled")
                out = Y
                break
        if out is None:
            rec.update(end_state="max_iter")
            out = Y
    if rec["end_state"] != "solver_failed":
        cf = P.cost(out)
        if not math.isfinite(cf) or cf > cost0:
            out = fail("final cost above the initial cost")
    rec["final_cost"] = P.cost(out) if rec["end_state"] != "solver_failed" else None
    # per-term residuals and weights at the end
    terms = []
    if rec["end_state"] != "solver_failed":
        for k, (i, j, _) in enumerate(P.edges):
            r = float(np.linalg.norm(P.e_edge(k, out[i], out[j])))
            terms.append([i, j, r, huber(r, huber_on)[1]])
    rec["edge_residuals"] = terms
    nfb = P.n if rec["end_state"] == "solver_failed" else int(P.fixed.sum()) - (1 if known_start and P.fixed[0] else 0)
    if known_start and rec["end_state"] != "solver_failed":
        nfb = len(rec["fixed_no_edge"])
    rec["fallback_frames"] = nfb
    rec["fallback_fraction"] = nfb / float(P.n)
    rec["wall_s"] = round(time.time() - t0, 3)
    rec["cpu_s"] = round(time.process_time() - c0, 3)
    return out, rec
