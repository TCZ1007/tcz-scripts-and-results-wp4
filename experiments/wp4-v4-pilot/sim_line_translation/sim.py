"""Monte-Carlo comparison of translation estimators (points vs 2D-3D lines), known / approximately
known rotation.  Settings mimic TUM RGB-D fr1 (f=547 px, 640x480, Kinect depth noise 0.0015 Z^2).

Convention:  X_B = R X_A + t.   Frame A = reference frame (has depth / carries the 3D lines),
frame B = current image.  Translation error = ||t_est - t_true|| (metres, reported in cm).
"""
import sys, json, time, zlib
import numpy as np
from multiprocessing import Pool

F = 547.0; CX = 319.5; CY = 239.5; W = 640; H = 480
SIG_KP = 0.5          # keypoint noise, px, each image
KZ = 0.0015           # depth noise sigma_z = KZ * Z^2
HARD = dict(kz_mult=1.0, kp=SIG_KP)   # per-process noise switches, set at the start of run_setting
PRIOR_SIG = 0.02      # m, optional Gaussian prior on t around the initial value (estimator "dp")
CAUCHY_C = 2.0        # px, scale of the Cauchy loss
SIG_PT_RES = 1.0      # nominal sigma (px) given to each symmetric point residual
ROT_LEVELS = [0.0, 0.1, 0.3, 0.6]   # deg


# ----------------------------------------------------------------- basic geometry
def unit(v):
    return v / np.linalg.norm(v)

def skew(w):
    return np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0.0]])

def rodrigues(w):
    th = np.linalg.norm(w)
    if th < 1e-12:
        return np.eye(3) + skew(w)
    k = skew(w / th)
    return np.eye(3) + np.sin(th) * k + (1 - np.cos(th)) * (k @ k)

def rot_angle_deg(R):
    return np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))

def proj(X):
    z = np.maximum(X[:, 2], 0.05)
    return np.stack([F * X[:, 0] / z + CX, F * X[:, 1] / z + CY], 1)

def backproj(uv, Z):
    return np.stack([(uv[:, 0] - CX) / F * Z, (uv[:, 1] - CY) / F * Z, Z], 1)


# ----------------------------------------------------------------- robust solver (IRLS Gauss-Newton)
def irls(resfun, x0, robust=True, c=CAUCHY_C, iters=25, eps=1e-7, prior_sig=None):
    """minimise sum_i isig2_i * rho(r_i), rho = Cauchy(c) (or plain squares). r in px.
    The normal matrix is inverted with a pseudo-inverse (rcond 1e-9) so that an unobservable
    direction simply keeps its initial value."""
    x = np.array(x0, float); p = len(x); xp = x.copy()
    lam = 0.0 if prior_sig is None else 1.0 / prior_sig ** 2      # Gaussian prior N(x0, prior_sig^2 I)
    def cost0(r, isig2):
        if robust:
            return 0.5 * np.sum(isig2 * c * c * np.log1p((r / c) ** 2))
        return 0.5 * np.sum(isig2 * r * r)
    def cost(r, isig2, xx=None):
        return cost0(r, isig2) + (0.0 if xx is None else 0.5 * lam * np.sum((xx - xp) ** 2))
    r, isig2 = resfun(x); C = cost(r, isig2, x)
    for _ in range(iters):
        w = isig2 / (1 + (r / c) ** 2) if robust else isig2
        J = np.empty((len(r), p))
        for k in range(p):
            xk = x.copy(); xk[k] += eps
            J[:, k] = (resfun(xk)[0] - r) / eps
        A = J.T @ (w[:, None] * J) + lam * np.eye(p); g = J.T @ (w * r) + lam * (x - xp)
        dx = -np.linalg.pinv(A, rcond=1e-9, hermitian=True) @ g
        step = 1.0; ok = False
        for _ls in range(8):
            xn = x + step * dx; rn, _ = resfun(xn); Cn = cost(rn, isig2, xn)
            if Cn <= C:
                ok = True; break
            step *= 0.5
        if not ok:
            break
        done = (C - Cn) < 1e-10 * max(C, 1e-12) or np.linalg.norm(step * dx) < 1e-9
        x, r, C = xn, rn, Cn
        if done:
            break
    return x


# ----------------------------------------------------------------- Kabsch / RANSAC (the "Robust" baseline)
def kabsch(A, B):
    ca, cb = A.mean(0), B.mean(0)
    Hm = (A - ca).T @ (B - cb)
    U, S, Vt = np.linalg.svd(Hm)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1, 1, d]) @ U.T
    return R, cb - R @ ca

def ransac_kabsch(PA, PB, rng, thr=0.05, iters=100):
    n = len(PA); best = None; bestn = -1
    if n < 3:
        return np.eye(3), np.zeros(3), np.zeros(n, bool)
    for _ in range(iters):
        idx = rng.choice(n, 3, replace=False)
        R, t = kabsch(PA[idx], PB[idx])
        inl = np.linalg.norm(PA @ R.T + t - PB, axis=1) < thr
        k = inl.sum()
        if k > bestn:
            bestn = k; best = inl
    inl = best
    for _ in range(2):                       # refit on inliers, re-select, refit
        if inl.sum() < 3:
            break
        R, t = kabsch(PA[inl], PB[inl])
        inl = np.linalg.norm(PA @ R.T + t - PB, axis=1) < thr
    return R, t, inl


# ----------------------------------------------------------------- scene generation
def gen_motion(rng):
    R = rodrigues(unit(rng.normal(size=3)) * np.radians(rng.uniform(1.0, 3.0)))
    t = unit(rng.normal(size=3)) * rng.uniform(0.02, 0.08)
    return R, t

def gen_points(rng, N, R, t, pout, planar=False, clustered=False):
    uvA = np.c_[rng.uniform(20, W - 20, N), rng.uniform(20, H - 20, N)]
    Z = rng.uniform(1.35, 1.65, N) if planar else rng.uniform(0.5, 3.0, N)
    if clustered:      # 3 textured blobs (sigma 70 px), each with its own depth +-15 %
        cen = np.c_[rng.uniform(100, W - 100, 3), rng.uniform(80, H - 80, 3)]; zc = rng.uniform(0.6, 2.5, 3)
        idx = rng.integers(0, 3, N)
        uvA = np.clip(cen[idx] + rng.normal(0, 70, (N, 2)), [20, 20], [W - 20, H - 20])
        Z = zc[idx] * (1 + rng.uniform(-0.15, 0.15, N))
    SIG_KP = HARD['kp']; KZ = 0.0015 * HARD['kz_mult']
    XA = backproj(uvA, Z); XB = XA @ R.T + t
    uvB = proj(XB)
    uvA_o = uvA + rng.normal(0, SIG_KP, (N, 2))
    ZA_o = Z + rng.normal(0, 1, N) * KZ * Z ** 2
    uvB_o = uvB + rng.normal(0, SIG_KP, (N, 2))
    ZB_o = XB[:, 2] + rng.normal(0, 1, N) * KZ * XB[:, 2] ** 2
    u = rng.random(N)
    rnd_uv = np.c_[rng.uniform(0, W, N), rng.uniform(0, H, N)]
    rnd_Z = rng.uniform(0.5, 3.0, N)
    out = u < pout
    uvB_o[out] = rnd_uv[out]; ZB_o[out] = rnd_Z[out]
    vis = (uvB_o[:, 0] > 0) & (uvB_o[:, 0] < W) & (uvB_o[:, 1] > 0) & (uvB_o[:, 1] < H)
    d = dict(uvA=uvA_o[vis], uvB=uvB_o[vis], XA=backproj(uvA_o, ZA_o)[vis], XB=backproj(uvB_o, ZB_o)[vis],
             out=out[vis])
    return d

LINE_MODES = {              # probabilities of the three Manhattan directions (X horiz, Y vertical, Z horiz)
    'mixed':    [1 / 3, 1 / 3, 1 / 3],
    'parallel': [0.90, 0.05, 0.05],     # "mostly parallel": 90 % along one horizontal direction
    'allpar':   [1.0, 0.0, 0.0],        # single direction (one vanishing point)
    'table':    [0.5, 0.0, 0.5],        # two horizontal directions only (table edges)
}

def gen_lines_geom(rng, K, R, t, mode):
    """K true 3D segments (K,2,3) in frame A, directions drawn from a random Manhattan frame."""
    pitch = np.radians(rng.uniform(20, 45)); yaw = np.radians(rng.uniform(0, 360)); roll = np.radians(rng.normal(0, 5))
    Rw = rodrigues([0, 0, roll]) @ rodrigues([pitch, 0, 0]) @ rodrigues([0, yaw, 0])
    probs = LINE_MODES[mode]
    P = np.empty((K, 2, 3)); k = 0
    while k < K:
        d = Rw[:, rng.choice(3, p=probs)]
        M = backproj(np.array([[rng.uniform(40, W - 40), rng.uniform(40, H - 40)]]), np.array([rng.uniform(0.5, 3.0)]))[0]
        Limg = rng.uniform(60, 200)
        ray = unit(M); dperp = np.linalg.norm(d - (d @ ray) * ray)
        if dperp < 0.2:
            continue
        ell = min(Limg * M[2] / F / dperp, 1.5)
        E = np.stack([M - 0.5 * ell * d, M + 0.5 * ell * d])
        if E[:, 2].min() < 0.4:
            continue
        EB = E @ R.T + t
        if EB[:, 2].min() < 0.4:
            continue
        ua, ub = proj(E), proj(EB)
        if (ua.min() < 5 or ub.min() < 5 or max(ua[:, 0].max(), ub[:, 0].max()) > W - 5
                or max(ua[:, 1].max(), ub[:, 1].max()) > H - 5):
            continue
        if np.linalg.norm(ub[1] - ub[0]) < 30 or np.linalg.norm(ua[1] - ua[0]) < 30:
            continue
        P[k] = E; k += 1
    return P

def observe_lines_B(rng, P, R, t, sig_l, lout):
    """Observed normalised image lines l (K,3), a^2+b^2=1, in image B.  Endpoint noise: sig_l px
    perpendicular to the line at each endpoint (independent) + U(-5,5) px sliding along the line.
    Outlier (prob lout): whole line displaced perpendicular by +-U(5,40) px (wrong neighbouring edge)."""
    K = len(P)
    l = np.empty((K, 3)); isout = np.zeros(K, bool)
    for k in range(K):
        ub = proj(P[k] @ R.T + t)
        d2 = unit(ub[1] - ub[0]); n2 = np.array([-d2[1], d2[0]])
        jit = rng.uniform(-5, 5, 2); e = rng.normal(0, 1, 2) * sig_l
        u_o = rng.random(); shift = rng.uniform(5, 40) * rng.choice([-1, 1])
        if u_o < lout:
            e = e + shift; isout[k] = True
        o1 = ub[0] + jit[0] * d2 + e[0] * n2; o2 = ub[1] + jit[1] * d2 + e[1] * n2
        lk = np.cross([o1[0], o1[1], 1.0], [o2[0], o2[1], 1.0])
        l[k] = lk / np.linalg.norm(lk[:2])
    return l, isout

def line3d_from_depth(rng, Pk, sig_l, m=20, p_bg=0.0):
    """3D line fitted (PCA) to m depth samples along the segment detected in image A.
    p_bg: probability that a sample carries background depth (Z + U(0.2,1.0) m), i.e. occluding edge."""
    s = np.linspace(0, 1, m); Q = Pk[0] + s[:, None] * (Pk[1] - Pk[0])
    uv = proj(Q); d2 = unit(uv[-1] - uv[0]); n2 = np.array([-d2[1], d2[0]])
    e = rng.normal(0, 1, 2) * sig_l; off = e[0] + s * (e[1] - e[0])
    Z = Q[:, 2] + rng.normal(0, 1, m) * KZ * HARD['kz_mult'] * Q[:, 2] ** 2
    bg = rng.random(m) < p_bg; Z = Z + bg * rng.uniform(0.2, 1.0, m)
    Xo = backproj(uv + off[:, None] * n2, Z)
    c = Xo.mean(0); _, _, Vt = np.linalg.svd(Xo - c); d = Vt[0]
    return np.stack([c + ((Xo[0] - c) @ d) * d, c + ((Xo[-1] - c) @ d) * d])

def make_line3d(rng, P, source, sig_l):
    """3D line endpoints handed to the estimator, for the different 'sources'. Returns (Pest, keep)."""
    K = len(P); keep = np.ones(K, bool)
    if source == 'ideal':
        return P.copy(), keep
    if source == 'depth':
        return np.stack([line3d_from_depth(rng, P[k], sig_l) for k in range(K)]), keep
    if source in ('occl_naive', 'occl_drop'):          # 30 % of the lines are occluding edges
        occ = rng.random(K) < 0.3
        Pe = np.stack([line3d_from_depth(rng, P[k], sig_l, p_bg=0.3 if occ[k] else 0.0) for k in range(K)])
        if source == 'occl_drop':
            keep = ~occ
        return Pe, keep
    if source.startswith('mapshift'):                  # coherent rigid shift of all lines
        e = unit(rng.normal(size=3)) * float(source[8:]) / 100
        return P + e, keep
    if source.startswith('mapindep'):                  # independent shift per line (norm fixed)
        e = rng.normal(size=(K, 3)); e = e / np.linalg.norm(e, axis=1, keepdims=True) * float(source[8:]) / 100
        return P + e[:, None, :], keep
    if source == 'lat2px':                             # 30 % of lines displaced sideways by 2 px * Z / f
        Pe = P.copy()
        for k in range(K):
            if rng.random() < 0.3:
                M = P[k].mean(0); d = unit(P[k, 1] - P[k, 0]); side = unit(np.cross(d, unit(M)))
                Pe[k] = P[k] + side * rng.choice([-1, 1]) * 2.0 * M[2] / F
        return Pe, keep
    raise ValueError(source)


# ----------------------------------------------------------------- residuals
def res_points(R, t, D):
    rAB = proj(D['XA'] @ R.T + t) - D['uvB']
    rBA = proj((D['XB'] - t) @ R) - D['uvA']
    r = np.concatenate([rAB.ravel(), rBA.ravel()])
    return r, np.full(len(r), 1.0 / SIG_PT_RES ** 2)

def res_lines(R, t, Pest, l, sig_l):
    uv = proj(Pest.reshape(-1, 3) @ R.T + t)
    ll = np.repeat(l, 2, axis=0)
    r = ll[:, 0] * uv[:, 0] + ll[:, 1] * uv[:, 1] + ll[:, 2]
    return r, np.full(len(r), 1.0 / sig_l ** 2)

def solve_t(Rk, t0, pts=None, lines=None, robust=True, prior_sig=None):
    def rf(x):
        rs, ws = [], []
        if pts is not None:
            r, w = res_points(Rk, x, pts); rs.append(r); ws.append(w)
        if lines is not None:
            r, w = res_lines(Rk, x, *lines); rs.append(r); ws.append(w)
        return np.concatenate(rs), np.concatenate(ws)
    return irls(rf, t0, robust=robust, prior_sig=prior_sig)

def solve_6dof(R0, t0, pts=None, lines=None, robust=True):
    def rf(x):
        R = rodrigues(x[:3]) @ R0
        rs, ws = [], []
        if pts is not None:
            r, w = res_points(R, x[3:], pts); rs.append(r); ws.append(w)
        if lines is not None:
            r, w = res_lines(R, x[3:], *lines); rs.append(r); ws.append(w)
        return np.concatenate(rs), np.concatenate(ws)
    x = irls(rf, np.r_[0, 0, 0, t0], robust=robust)
    return rodrigues(x[:3]) @ R0, x[3:]


# ----------------------------------------------------------------- one setting = many trials
def run_setting(cfg):
    """cfg keys: name, seed, trials, N, pout, planar, K, mode, sig_l, lout, source, est (list)."""
    rng = np.random.default_rng(cfg['seed'])
    HARD['kz_mult'] = 3.0 if cfg.get('hard') else 1.0; HARD['kp'] = 1.0 if cfg.get('hard') else 0.5
    est = cfg['est']; N = cfg.get('N', 0); K = cfg.get('K', 0)
    res = {}
    def put(key, val):
        res.setdefault(key, []).append(val)
    for trial in range(cfg['trials']):
        R, t = gen_motion(rng)
        ax = unit(rng.normal(size=3))                       # axis of the residual rotation error
        t0_dir = unit(rng.normal(size=3))                   # direction of the 2 cm initial translation error
        Rks = [rodrigues(ax * np.radians(a)) @ R for a in ROT_LEVELS]
        pts = None
        if N > 0:
            pts = gen_points(rng, N, R, t, cfg['pout'], cfg.get('planar', False), cfg.get('hard', False))
            Rr, tr, inl = ransac_kabsch(pts['XA'], pts['XB'], rng)
            put('a_kabsch|t', np.linalg.norm(tr - t)); put('a_kabsch|rot', rot_angle_deg(Rr @ R.T))
            put('a_kabsch|tvec', tr - t)
            t_init = tr; R_init = Rr
        else:
            t_init = t + 0.02 * t0_dir; R_init = Rks[-1]
        lines = None
        if K > 0:
            P = gen_lines_geom(rng, K, R, t, cfg['mode'])
            l, lo = observe_lines_B(rng, P, R, t, cfg['sig_l'], cfg['lout'])
            Pest, keep = make_line3d(rng, P, cfg.get('source', 'ideal'), cfg['sig_l'])
            lines = (Pest[keep], l[keep], cfg['sig_l'])
            if 'theory' in est:      # predicted covariance  sig^2 (sum m m^T / Z^2)^-1,  m = K^T l
                XB = P.reshape(-1, 3) @ R.T + t
                ll = np.repeat(l, 2, axis=0)
                m = np.c_[F * ll[:, 0], F * ll[:, 1], CX * ll[:, 0] + CY * ll[:, 1] + ll[:, 2]] / XB[:, 2:3]
                Hn = m.T @ m / cfg['sig_l'] ** 2
                put('theory|trace', np.trace(np.linalg.inv(Hn)) if np.linalg.cond(Hn) < 1e12 else np.nan)
                tt = solve_t(R, t_init, None, lines, robust=False)
                put('d_lines_LS_exactR|t', np.linalg.norm(tt - t)); put('d_lines_LS_exactR|tvec', tt - t)
        for a, Rk in zip(ROT_LEVELS, Rks):
            if 'a2' in est and pts is not None:             # known rotation, 3D-3D: t = mean over RANSAC inliers
                tt = (pts['XB'][inl] - pts['XA'][inl] @ Rk.T).mean(0) if inl.sum() > 0 else t_init
                put(f'a2_3d3d_knownR|{a}|t', np.linalg.norm(tt - t))
            if 'b' in est and pts is not None:
                tt = solve_t(Rk, t_init, pts, None)
                put(f'b_pts_tonly|{a}|t', np.linalg.norm(tt - t)); put(f'b_pts_tonly|{a}|tvec', tt - t)
            if 'd' in est and lines is not None:
                tt = solve_t(Rk, t_init, None, lines, robust=cfg.get('robust', True))
                put(f'd_lines_tonly|{a}|t', np.linalg.norm(tt - t)); put(f'd_lines_tonly|{a}|tvec', tt - t)
                tt = solve_t(Rk, t_init, None, lines, prior_sig=PRIOR_SIG)
                put(f'dp_lines_tonly_prior|{a}|t', np.linalg.norm(tt - t))
            if 'e' in est and lines is not None and pts is not None:
                tt = solve_t(Rk, t_init, pts, lines)
                put(f'e_both_tonly|{a}|t', np.linalg.norm(tt - t))
        if 'c' in est and pts is not None:
            Rc, tc = solve_6dof(R_init, t_init, pts, None)
            put('c_pts_6dof|t', np.linalg.norm(tc - t)); put('c_pts_6dof|rot', rot_angle_deg(Rc @ R.T))
            put('c_pts_6dof|tvec', tc - t)
        if 'd6' in est and lines is not None:
            Rc, tc = solve_6dof(R_init, t_init, None, lines)
            put('d6_lines_6dof|t', np.linalg.norm(tc - t)); put('d6_lines_6dof|rot', rot_angle_deg(Rc @ R.T))
        if 'e6' in est and lines is not None and pts is not None:
            Rc, tc = solve_6dof(R_init, t_init, pts, lines)
            put('e6_both_6dof|t', np.linalg.norm(tc - t)); put('e6_both_6dof|rot', rot_angle_deg(Rc @ R.T))
            put('e6_both_6dof|tvec', tc - t)
    out = {}
    for k, v in res.items():
        v = np.array(v)
        if k.endswith('|tvec'):
            out[k[:-5] + '|rmse_lat_cm'] = float(100 * np.sqrt(np.mean(np.sum(v[:, :2] ** 2, 1))))
            out[k[:-5] + '|rmse_ax_cm'] = float(100 * np.sqrt(np.mean(v[:, 2] ** 2)))
        elif k.endswith('|t'):
            out[k + '|rmse_cm'] = float(100 * np.sqrt(np.mean(v ** 2)))
            out[k + '|med_cm'] = float(100 * np.median(v))
            out[k + '|p90_cm'] = float(100 * np.percentile(v, 90))
        elif k.endswith('|rot'):
            out[k + '|med_deg'] = float(np.median(v)); out[k + '|rms_deg'] = float(np.sqrt(np.mean(v ** 2)))
        elif k == 'theory|trace':
            out['theory|rmse_cm'] = float(100 * np.sqrt(np.nanmean(v)))
    c = dict(cfg); c['result'] = out
    return c


def seed_of(*key):
    return 20261220 + zlib.crc32(repr(key).encode()) % 1000000


def build_settings(trials):
    S = []
    # E1: points only
    for N in (6, 10, 20, 40, 128):
        for pout in (0.1, 0.2):
            S.append(dict(name='E1', N=N, pout=pout, est=['a2', 'b', 'c'], seed=seed_of('pts', N, pout), trials=trials))
    S.append(dict(name='E1planar', N=128, pout=0.2, planar=True, est=['a2', 'b', 'c'], seed=seed_of('pts', 128, 0.2), trials=trials))
    S.append(dict(name='E1planar', N=40, pout=0.2, planar=True, est=['a2', 'b', 'c'], seed=seed_of('pts', 40, 0.2), trials=trials))
    # E2: lines only, ideal 3D line
    for mode in ('mixed', 'parallel'):
        for K in (3, 6, 12, 24):
            for sig_l in (0.2, 0.3, 0.5):
                for lout in (0.0, 0.1):
                    est = ['d'] + (['d6'] if K >= 6 else [])
                    S.append(dict(name='E2', K=K, mode=mode, sig_l=sig_l, lout=lout, source='ideal', est=est,
                                  seed=seed_of('lines', K, mode), trials=trials))
    for mode in ('allpar', 'table'):
        for K in (6, 12, 24):
            S.append(dict(name='E2', K=K, mode=mode, sig_l=0.3, lout=0.0, source='ideal', est=['d'],
                          seed=seed_of('lines', K, mode), trials=trials))
    # E3: source of the 3D line
    for source in ('ideal', 'depth', 'occl_naive', 'occl_drop', 'lat2px', 'mapshift1', 'mapshift2', 'mapindep1', 'mapindep2'):
        for K in (12, 24):
            S.append(dict(name='E3', K=K, mode='mixed', sig_l=0.3, lout=0.0, source=source, est=['d'],
                          seed=seed_of('lines', K, 'mixed'), trials=trials))
    # E3b: same as E3 but plain least squares (no robust kernel) for the map-error cases
    for source in ('ideal', 'depth', 'lat2px', 'mapshift1', 'mapindep1', 'mapindep2'):
        for K in (12, 24):
            S.append(dict(name='E3b', K=K, mode='mixed', sig_l=0.3, lout=0.0, source=source, est=['d'], robust=False,
                          seed=seed_of('lines', K, 'mixed'), trials=trials))
    # E4: lines + points
    for N in (6, 10, 20, 40, 128):
        for K in (6, 12, 24):
            for mode in ('mixed', 'parallel'):
                S.append(dict(name='E4', N=N, pout=0.2, K=K, mode=mode, sig_l=0.3, lout=0.1, source='depth',
                              est=['b', 'c', 'd', 'e', 'e6'], seed=seed_of('both', N, K, mode), trials=trials))
    # E4hard: pessimistic point noise (1 px keypoints, 3x depth noise, clustered points), line sigma 0.5 px
    for N in (20, 40, 128):
        for K in (12, 24):
            S.append(dict(name='E4hard', N=N, pout=0.2, K=K, mode='mixed', sig_l=0.5, lout=0.1, source='depth', hard=True,
                          est=['a2', 'b', 'c', 'd', 'e', 'e6'], seed=seed_of('hard', N, K), trials=trials))
    # E5: theory check for the line covariance formula (no outliers, plain LS, exact R, ideal 3D)
    for mode in ('mixed', 'parallel', 'table'):
        for K in (6, 12, 24):
            S.append(dict(name='E5', K=K, mode=mode, sig_l=0.3, lout=0.0, source='ideal', est=['theory'],
                          seed=seed_of('lines', K, mode), trials=trials))
    return S


if __name__ == '__main__':
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    outp = sys.argv[2] if len(sys.argv) > 2 else 'results.json'
    only = sys.argv[3].split(',') if len(sys.argv) > 3 else None
    S = build_settings(trials)
    if only:
        S = [s for s in S if s['name'] in only]
    t0 = time.time()
    with Pool(int(sys.argv[4]) if len(sys.argv) > 4 else 16) as pool:
        R = pool.map(run_setting, S, chunksize=1)
    json.dump(R, open(outp, 'w'), indent=1)
    print('settings', len(S), 'trials', trials, 'time %.1fs' % (time.time() - t0))
