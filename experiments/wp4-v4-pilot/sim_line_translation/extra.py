"""Extra checks: (1) solver vs scipy, (2) lever arm of a rotation error, (3) evaluation floor."""
import numpy as np, json
from scipy.optimize import least_squares
import sim
from sim import *

out = {}

# ---------------------------------------------------------------- (1) IRLS vs scipy.least_squares (plain LS, 6-DoF, lines+points)
rng = np.random.default_rng(20261220)
dmax = 0
for _ in range(30):
    R, t = gen_motion(rng)
    pts = gen_points(rng, 40, R, t, 0.0)
    P = gen_lines_geom(rng, 12, R, t, 'mixed'); l, _ = observe_lines_B(rng, P, R, t, 0.3, 0.0)
    lines = (P, l, 0.3)
    R0 = rodrigues(unit(rng.normal(size=3)) * np.radians(0.5)) @ R; t0 = t + 0.01
    Rc, tc = solve_6dof(R0, t0, pts, lines, robust=False)
    def f(x):
        Rx = rodrigues(x[:3]) @ R0
        r1, w1 = res_points(Rx, x[3:], pts); r2, w2 = res_lines(Rx, x[3:], *lines)
        return np.r_[r1 * np.sqrt(w1), r2 * np.sqrt(w2)]
    s = least_squares(f, np.r_[0, 0, 0, t0], xtol=1e-14, ftol=1e-14, gtol=1e-14)
    dmax = max(dmax, np.linalg.norm(s.x[3:] - tc), np.radians(rot_angle_deg(rodrigues(s.x[:3]) @ R0 @ Rc.T)))
out['solver_check_max_diff'] = float(dmax)
print('max |IRLS - scipy| (m / rad):', dmax)

# ---------------------------------------------------------------- (2) lever arm: noise-free data, rotation wrong by dth
def lever(kind, axis_mode, trials=1000, seed=1):
    rng = np.random.default_rng(20261220 + seed)
    dth = np.radians(0.3); L = []; Lpred = []
    for _ in range(trials):
        R, t = gen_motion(rng)
        ax = unit(rng.normal(size=3))
        if axis_mode == 'perp':
            ax = unit(np.array([ax[0], ax[1], 0.0]))
        elif axis_mode == 'optical':
            ax = np.array([0, 0, 1.0])
        Rk = rodrigues(ax * dth) @ R
        if kind == 'points':
            N = 128
            uvA = np.c_[rng.uniform(20, W - 20, N), rng.uniform(20, H - 20, N)]; Z = rng.uniform(0.5, 3.0, N)
            XA = backproj(uvA, Z); XB = XA @ R.T + t
            pts = dict(uvA=uvA, uvB=proj(XB), XA=XA, XB=XB)
            tt = solve_t(Rk, t, pts, None, robust=False)
        else:
            P = gen_lines_geom(rng, 12, R, t, 'mixed'); l, _ = observe_lines_B(rng, P, R, t, 0.0, 0.0)
            tt = solve_t(Rk, t, None, (P, l, 0.3), robust=False)
            # first-order prediction: dt = -(sum m m^T/Z^2)^-1 sum m m^T (dth x X)/Z^2 + dth x t
            XBl = P.reshape(-1, 3) @ R.T + t; ll = np.repeat(l, 2, axis=0)
            m = np.c_[F * ll[:, 0], F * ll[:, 1], CX * ll[:, 0] + CY * ll[:, 1] + ll[:, 2]] / XBl[:, 2:3]
            w = np.cross(ax * dth, XBl - t)
            pred = -np.linalg.solve(m.T @ m, m.T @ np.sum(m * w, 1))
            Lpred.append(np.linalg.norm(pred) / dth)
        L.append(np.linalg.norm(tt - t) / dth)
    L = np.array(L)
    r = dict(rms_m=float(np.sqrt(np.mean(L ** 2))), med_m=float(np.median(L)))
    if Lpred:
        r['pred_rms_m'] = float(np.sqrt(np.mean(np.array(Lpred) ** 2)))
    return r

out['lever'] = {}
for kind in ('points', 'lines'):
    for am in ('random', 'perp', 'optical'):
        out['lever'][f'{kind}|{am}'] = lever(kind, am)
        print('lever arm |dt|/dtheta [m]', kind, am, out['lever'][f'{kind}|{am}'])

# ---------------------------------------------------------------- (3) evaluation floor
def evalfloor(sig_rot_deg, sig_pos_mm, trials=1000, seed=7):
    """Reference (mocap) poses carry independent per-frame errors: rotation vector ~ N(0, s^2 I) with RMS angle
    sig_rot_deg, position ~ N(0, sig_pos^2 I) per axis.  Returns apparent errors of a PERFECT estimator and the
    true/apparent translation error of estimators that are fed the reference rotation as 'known'."""
    rng = np.random.default_rng(20261220 + seed)
    s = np.radians(sig_rot_deg) / np.sqrt(3); sp = sig_pos_mm / 1000
    res = {k: [] for k in ('perfect_rot', 'perfect_t', 'b_refR_true', 'b_refR_app', 'c_true', 'c_app', 'c_rot_app')}
    for _ in range(trials):
        R, t = gen_motion(rng)
        EA = rodrigues(rng.normal(0, s, 3)); EB = rodrigues(rng.normal(0, s, 3))
        q = rng.normal(0, sp, 3) - rng.normal(0, sp, 3)
        Rref = EB.T @ R @ EA; tref = EB.T @ (t + q)
        pts = gen_points(rng, 128, R, t, 0.1)
        Rr, tr, inl = ransac_kabsch(pts['XA'], pts['XB'], rng)
        tb = solve_t(Rref, tr, pts, None)
        Rc, tc = solve_6dof(Rr, tr, pts, None)
        res['perfect_rot'].append(rot_angle_deg(Rref @ R.T)); res['perfect_t'].append(np.linalg.norm(t - tref))
        res['b_refR_true'].append(np.linalg.norm(tb - t)); res['b_refR_app'].append(np.linalg.norm(tb - tref))
        res['c_true'].append(np.linalg.norm(tc - t)); res['c_app'].append(np.linalg.norm(tc - tref))
        res['c_rot_app'].append(rot_angle_deg(Rref @ Rc.T))
    o = {}
    for k, v in res.items():
        v = np.array(v); sc = 1 if 'rot' in k else 100
        o[k] = dict(rms=float(sc * np.sqrt(np.mean(v ** 2))), med=float(sc * np.median(v)))
    return o

out['evalfloor'] = {}
for sr in (0.1, 0.34, 0.5):
    for sp in (0.5, 3.0):
        out['evalfloor'][f'{sr}|{sp}'] = evalfloor(sr, sp)
        print('eval floor rot %.2f deg, pos %.1f mm/axis:' % (sr, sp), json.dumps(out['evalfloor'][f'{sr}|{sp}']))
json.dump(out, open('extra.json', 'w'), indent=1)
