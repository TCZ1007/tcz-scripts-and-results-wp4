"""Vectorised re-implementation of robust3dgs.v3.pose_graph (same cost, same LM schedule, same central-difference
Jacobians), generalised: per-term sigmas, optional absolute priors, optional fixed frames, extra edge sets.
Checked against the bundle's pose_graph.solve in check_solver.py.

term kinds
  edge  : e = Log(Zinv @ inv(Y_j) @ Y_i) / sigma        (Z = Z_{j<-i})
  prior : e = Log(Xinv_i @ Y_i) / sigma
loss: Huber(delta=1) on |e| per term (IRLS weight 1 or 1/r).
"""
import math
import numpy as np
import scipy.linalg
import scipy.sparse as sp

HUBER_DELTA = 1.0
JAC_STEP = 1e-6
LM_LAMBDA0_REL = 1e-4
LM_MAX_RETRIES = 10
MAX_ITERS = 30
CONV_STEP = 1e-10
CONV_REL_COST = 1e-12
EDGE_SIGMA = np.array([0.05] * 3 + [math.radians(3.0)] * 3)
PRIOR_SIGMA = np.array([0.20] * 3 + [math.radians(10.0)] * 3)


# ---------------------------------------------------------------- batched SO(3) / SE(3)
def skew(v):
    v = np.asarray(v, dtype=np.float64)
    K = np.zeros(v.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2] = -v[..., 2], v[..., 1]
    K[..., 1, 0], K[..., 1, 2] = v[..., 2], -v[..., 0]
    K[..., 2, 0], K[..., 2, 1] = -v[..., 1], v[..., 0]
    return K


def so3_exp(w):
    w = np.asarray(w, dtype=np.float64)
    th = np.linalg.norm(w, axis=-1)
    K = skew(w)
    small = th < 1e-8
    ths = np.where(small, 1.0, th)
    a = np.where(small, 1.0, np.sin(ths) / ths)
    b = np.where(small, 0.5, 2.0 * np.sin(0.5 * ths) ** 2 / (ths * ths))
    return np.eye(3) + a[..., None, None] * K + b[..., None, None] * (K @ K)


def so3_log(R):
    R = np.asarray(R, dtype=np.float64)
    v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
    s = np.linalg.norm(v, axis=-1)
    c = np.clip((np.trace(R, axis1=-2, axis2=-1) - 1.0) / 2.0, -1.0, 1.0)
    th = np.arctan2(s, c)
    small = th < 1e-8
    f = np.where(small, 1.0 + th * th / 6.0, th / np.where(small, 1.0, s))
    if np.any(th > math.pi - 1e-4):
        raise RuntimeError("rotation near pi not supported in the fast log")
    return v * f[..., None]


def V_mat(w):
    th = np.linalg.norm(w, axis=-1)
    K = skew(w)
    small = th < 1e-5
    ths = np.where(small, 1.0, th)
    a = np.where(small, 0.5, 2.0 * np.sin(0.5 * ths) ** 2 / (ths * ths))
    b = np.where(small, 1.0 / 6.0, (ths - np.sin(ths)) / ths ** 3)
    return np.eye(3) + a[..., None, None] * K + b[..., None, None] * (K @ K)


def se3_exp(xi):
    xi = np.asarray(xi, dtype=np.float64)
    M = np.zeros(xi.shape[:-1] + (4, 4))
    M[..., :3, :3] = so3_exp(xi[..., 3:])
    M[..., :3, 3] = np.einsum("...ij,...j->...i", V_mat(xi[..., 3:]), xi[..., :3])
    M[..., 3, 3] = 1.0
    return M


def se3_log(M):
    phi = so3_log(M[..., :3, :3])
    th2 = (phi * phi).sum(-1)
    K = skew(phi)
    small = th2 < 1e-4
    x = 0.5 * np.sqrt(np.where(small, 1.0, th2))
    c = np.where(small, 1.0 / 12.0 + th2 / 720.0 + th2 * th2 / 30240.0, (1.0 - x * np.cos(x) / np.sin(x)) / np.where(small, 1.0, th2))
    Vinv = np.eye(3) - 0.5 * K + c[..., None, None] * (K @ K)
    return np.concatenate([np.einsum("...ij,...j->...i", Vinv, M[..., :3, 3]), phi], -1)


def inv(M):
    M = np.asarray(M, dtype=np.float64)
    out = np.zeros_like(M)
    Rt = np.swapaxes(M[..., :3, :3], -1, -2)
    out[..., :3, :3] = Rt
    out[..., :3, 3] = -np.einsum("...ij,...j->...i", Rt, M[..., :3, 3])
    out[..., 3, 3] = 1.0
    return out


_PERT = None


def _pert():
    global _PERT
    if _PERT is None:
        d = np.zeros((12, 6))
        for a in range(6):
            d[2 * a, a] = JAC_STEP
            d[2 * a + 1, a] = -JAC_STEP
        _PERT = se3_exp(d)                      # (12,4,4): +a, -a
    return _PERT


class Problem:
    """edges: list of (i, j, Z, sigma6 or None); priors: list of (i, X_i, sigma6) ; fixed: iterable of frame ids."""

    def __init__(self, n, edges, priors=(), fixed=(), huber_on=True, fix_no_edge=True):
        self.n = n
        self.huber_on = huber_on
        self.ei = np.array([e[0] for e in edges], dtype=np.int64)
        self.ej = np.array([e[1] for e in edges], dtype=np.int64)
        self.Zinv = inv(np.array([e[2] for e in edges], dtype=np.float64).reshape(-1, 4, 4))
        self.esig = np.array([EDGE_SIGMA if (len(e) < 4 or e[3] is None) else e[3] for e in edges]).reshape(-1, 6)
        fx = np.zeros(n, dtype=bool)
        if fix_no_edge:
            has = np.zeros(n, dtype=bool)
            has[self.ei] = True
            has[self.ej] = True
            fx |= ~has
        for f in fixed:
            fx[f] = True
        self.fixed = fx
        self.unknown = np.nonzero(~fx)[0]
        self.col = -np.ones(n, dtype=np.int64)
        self.col[self.unknown] = np.arange(len(self.unknown))
        # priors (all are kept for the cost, as in the original; only unknown ones enter the normal equations)
        self.pi = np.array([p[0] for p in priors], dtype=np.int64)
        self.Xinv = inv(np.array([p[1] for p in priors], dtype=np.float64).reshape(-1, 4, 4))
        self.psig = np.array([p[2] for p in priors], dtype=np.float64).reshape(-1, 6)

    def e_edge(self, Yi, Yj, sel=slice(None)):
        return se3_log(self.Zinv[sel] @ inv(Yj) @ Yi) / self.esig[sel]

    def e_prior(self, Yi, sel=slice(None)):
        return se3_log(self.Xinv[sel] @ Yi) / self.psig[sel]

    def _rho_w(self, r):
        if not self.huber_on:
            return 0.5 * r * r, np.ones_like(r)
        big = r > HUBER_DELTA
        return np.where(big, r - 0.5, 0.5 * r * r), np.where(big, 1.0 / np.where(big, r, 1.0), 1.0)

    def residuals(self, Y):
        ee = self.e_edge(Y[self.ei], Y[self.ej]) if len(self.ei) else np.zeros((0, 6))
        ep = self.e_prior(Y[self.pi]) if len(self.pi) else np.zeros((0, 6))
        return ee, ep

    def cost(self, Y):
        ee, ep = self.residuals(Y)
        c = self._rho_w(np.linalg.norm(ee, axis=1))[0].sum() + self._rho_w(np.linalg.norm(ep, axis=1))[0].sum()
        return float(c)

    def normal_equations(self, Y):
        P = _pert()
        m = 6 * len(self.unknown)
        rows, cols, vals = [], [], []
        ee, ep = self.residuals(Y)
        we = self._rho_w(np.linalg.norm(ee, axis=1))[1]
        wp = self._rho_w(np.linalg.norm(ep, axis=1))[1]
        ne = len(self.ei)
        Yi, Yj = Y[self.ei], Y[self.ej]
        Ji = np.zeros((ne, 6, 6))
        Jj = np.zeros((ne, 6, 6))
        for a in range(6):
            Ji[:, :, a] = (self.e_edge(Yi @ P[2 * a], Yj) - self.e_edge(Yi @ P[2 * a + 1], Yj)) / (2 * JAC_STEP)
            Jj[:, :, a] = (self.e_edge(Yi, Yj @ P[2 * a]) - self.e_edge(Yi, Yj @ P[2 * a + 1])) / (2 * JAC_STEP)
        sw = np.sqrt(we)
        r_idx = (6 * np.arange(ne)[:, None, None] + np.arange(6)[None, :, None]) + np.zeros((1, 1, 6), dtype=np.int64)
        for fr, J in ((self.ei, Ji), (self.ej, Jj)):
            c = self.col[fr]
            ok = c >= 0
            c_idx = (6 * c[:, None, None] + np.arange(6)[None, None, :]) + np.zeros((1, 6, 1), dtype=np.int64)
            rows.append(r_idx[ok].ravel()), cols.append(c_idx[ok].ravel()), vals.append((J * sw[:, None, None])[ok].ravel())
        res = [ee * sw[:, None]]
        npv = len(self.pi)
        if npv:
            Yp = Y[self.pi]
            Jp = np.zeros((npv, 6, 6))
            for a in range(6):
                Jp[:, :, a] = (self.e_prior(Yp @ P[2 * a]) - self.e_prior(Yp @ P[2 * a + 1])) / (2 * JAC_STEP)
            swp = np.sqrt(wp)
            c = self.col[self.pi]
            ok = c >= 0
            rp = 6 * ne + (6 * np.arange(npv)[:, None, None] + np.arange(6)[None, :, None]) + np.zeros((1, 1, 6), dtype=np.int64)
            cp = (6 * c[:, None, None] + np.arange(6)[None, None, :]) + np.zeros((1, 6, 1), dtype=np.int64)
            rows.append(rp[ok].ravel()), cols.append(cp[ok].ravel()), vals.append((Jp * swp[:, None, None])[ok].ravel())
            res.append(ep * swp[:, None])
        J = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(6 * (ne + npv), m))
        r = np.concatenate([x.ravel() for x in res])
        H = (J.T @ J).toarray()
        g = J.T @ r
        return H, g, J

    def apply(self, Y, d):
        out = Y.copy()
        out[self.unknown] = Y[self.unknown] @ se3_exp(d.reshape(-1, 6))
        return out


def solve(X_init, edges, priors=(), fixed=(), huber_on=True, max_iters=MAX_ITERS, fix_no_edge=True, fixed_values=None):
    """-> (Y, rec).  X_init: start (n,4,4); fixed frames keep X_init (or fixed_values)."""
    X_init = np.asarray(X_init, dtype=np.float64)
    P = Problem(len(X_init), edges, priors, fixed, huber_on, fix_no_edge)
    Y = X_init.copy()
    if fixed_values is not None:
        for f, v in fixed_values.items():
            Y[f] = v
    rec = {"n_unknown": int(len(P.unknown)), "iterations": 0, "end_state": None}
    cost0 = P.cost(Y)
    rec["initial_cost"] = cost0
    cur, lam, it, out = cost0, None, 0, None
    if len(P.unknown) == 0:
        rec["end_state"] = "converged"
        out = Y
    while out is None and it < max_iters:
        it += 1
        H, g, _ = P.normal_equations(Y)
        if lam is None:
            lam = LM_LAMBDA0_REL * float(np.max(np.diag(H)))
        accepted = False
        for attempt in range(LM_MAX_RETRIES + 1):
            last = attempt == LM_MAX_RETRIES
            try:
                cf = scipy.linalg.cho_factor(H + lam * np.eye(len(g)), lower=True, check_finite=True)
                d = -scipy.linalg.cho_solve(cf, g)
            except (np.linalg.LinAlgError, ValueError):
                if last:
                    rec["end_state"] = "solver_failed"
                    out = X_init.copy()
                    break
                lam *= 10.0
                continue
            if attempt == 0 and float(np.abs(d).max()) < CONV_STEP:
                rec["end_state"] = "converged"
                out = Y
                break
            Yn = P.apply(Y, d)
            c = P.cost(Yn)
            if c < cur:
                rel = (cur - c) / cur if cur > 0 else 0.0
                Y, cur = Yn, c
                lam /= 10.0
                accepted = True
                if float(np.abs(d).max()) < CONV_STEP or rel < CONV_REL_COST:
                    rec["end_state"] = "converged"
                    out = Y
                break
            lam *= 10.0
        rec["iterations"] = it
        if out is not None:
            break
        if not accepted:
            rec["end_state"] = "stalled"
            out = Y
    if out is None:
        rec["end_state"] = "max_iter"
        out = Y
    rec["final_cost"] = P.cost(out)
    rec["last_rel_step"] = None
    return out, rec


# ---------------------------------------------------------------- metrics / helpers
def rot_angle_deg(R):
    v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
    return np.degrees(np.arctan2(np.linalg.norm(v, axis=-1), (np.trace(R, axis1=-2, axis2=-1) - 1.0) / 2.0))


def metrics(M, G):
    """unaligned centre RMSE (cm), rotation RMS (deg) against the reference (same definition as exp1_math.unaligned_metrics)."""
    dC = np.linalg.norm(M[:, :3, 3] - G[:, :3, 3], axis=1)
    ang = rot_angle_deg(np.swapaxes(G[:, :3, :3], 1, 2) @ M[:, :3, :3])
    return float(np.sqrt((dC ** 2).mean()) * 100.0), float(np.sqrt((ang ** 2).mean()))


def align_se3(Y, X, sigma=PRIOR_SIGMA, frames=None, huber_on=True, iters=20):
    """one rigid A (left-multiplied, world frame) minimising sum_i rho(|Log(X_i^-1 A Y_i) / sigma|) over `frames`
    (= the weak-prior limit of the pose graph: the edge cost is invariant under A).  Returns A @ Y, A."""
    idx = np.arange(len(Y)) if frames is None else np.asarray(frames)
    A = np.eye(4)
    Xi = inv(X[idx])
    for _ in range(iters):
        YA = A @ Y[idx]
        e = se3_log(Xi @ YA) / sigma
        r = np.linalg.norm(e, axis=1)
        w = np.where((r > 1.0) & huber_on, 1.0 / np.maximum(r, 1e-12), 1.0)
        J = np.zeros((len(idx), 6, 6))
        h = 1e-6
        for a in range(6):
            d = np.zeros(6)
            d[a] = h
            J[:, :, a] = (se3_log(Xi @ (se3_exp(d) @ YA)) - se3_log(Xi @ (se3_exp(-d) @ YA))) / sigma / (2 * h)
        H = np.einsum("n,nij,nik->jk", w, J, J)
        g = np.einsum("n,nij,ni->j", w, J, e)
        d = -np.linalg.solve(H, g)
        A = se3_exp(d) @ A
        if np.abs(d).max() < 1e-12:
            break
    return A @ Y, A
