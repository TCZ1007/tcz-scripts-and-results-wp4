"""post hoc exploration: drift correction that knows nothing about the form of the drift (own steps, no constant rate), with and without one fixed transformation B between the frame of the given
poses and the camera (Z_ij = B^-1 P_j^-1 P_i B), estimated from the input poses and the measurements alone"""
import sys, json
from pathlib import Path
from multiprocessing import get_context
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import real_errors_test as RT
import numpy as np
RO = RT.RO; W0 = Path.home() / "wp4v4p"
AMP = {"desk": dict(y3="0p0398", y4="0p165", y5="0p683", d3="0p461", d4="1p98", d5="8p37"), "office": dict(y3="0p0237", y4="0p0981", y5="0p406", d3="0p762", d4="3p25", d5="13p6")}
FAM = {"desk": "fr1", "office": "fr3"}
def given(name, tag, k):
    if tag == "rgbd": return np.load(W0 / "odometry/odo" / (name + ".npz"), allow_pickle=False)["X"].astype(float)
    s = FAM[name]; c = {"clean": s + "_clean", "y": s + "_drift_yaw_%sdegpm" % AMP[name].get(tag, ""), "d": s + "_drift_trans_%scm_k%d" % (AMP[name].get(tag, ""), k)}[tag if tag == "clean" else tag[0]]
    return np.load(W0 / "data/pkg" / s / c / "train/X.npz", allow_pickle=False)["X"].astype(float)
def se3(x):
    from robust3dgs.v4p import fastpg as F
    return F.se3_exp(x)
def fit_B(P, terms, sig, x0=None, iters=15, prior=None):
    """robust least squares of the 6 numbers of B; terms (i, j, Z)"""
    from robust3dgs.v4p import fastpg as F
    I, J, Z = np.array([q[0] for q in terms]), np.array([q[1] for q in terms]), np.array([q[2] for q in terms]); D = F.inv(P[J]) @ P[I]
    def res(x):
        B = F.se3_exp(x); return F.se3_log(F.inv(B @ Z @ F.inv(B)) @ D) / sig
    x = np.zeros(6) if x0 is None else x0.copy(); h = 1e-6; pr = np.zeros(6) if prior is None else prior
    for _ in range(iters):
        e = res(x); A = np.stack([(res(x + h * v) - res(x - h * v)) / (2 * h) for v in np.eye(6)], 2); q = np.linalg.norm(e, axis=1); w = np.where(q > 3.5, 3.5 / np.maximum(q, 1e-12), 1.0)
        s = -np.linalg.solve(np.einsum("e,eki,ekj->ij", w, A, A) + np.diag(pr), np.einsum("e,eki,ek->i", w, A, e) + pr * x); x = x + s
        if np.abs(s).max() < 1e-8: break
    return x
def one(a):
    import real_errors as RE, real_errors_v2 as R2, real_errors_v5 as R5, drift_steps as DS
    from robust3dgs.v4p import fastpg as F, heldout_decide as HD
    RO.half_turns(); name, tag, k = a
    G, _ = RO.load(RO.folder(W0 / "odometry", name)); X = given(name, tag, k); gap, loops = RT.measured(name, k)
    L = DS.some_loops([q for q, s in zip(loops, RT.shares(name, k, loops)) if s > RE.MAJORITY]); E = RT.DT._errors
    conj = lambda T, B: [(i, j, B @ Z @ F.inv(B)) for i, j, Z in T]; med = lambda P, T: float(np.median(np.linalg.norm(R5.off(P, T), axis=1)))
    out = {"name": name, "tag": tag, "k": k, "input": E(X, G), "loops_before": med(X, L)}
    W = R2.graph(X, gap, L, DS.graph(X, gap + L)); out.update(plain=E(W, G), plain_loops=med(W, L))
    near, loop = R2.measured_noise(len(X), gap, L); sig = np.array([near[0]] * 3 + [near[1]] * 3)
    x = fit_B(X, gap, sig); P = X
    for _ in range(4):
        B = F.se3_exp(x); g2, L2 = conj(gap, B), conj(L, B); P = R2.graph(P if _ else X, g2, L2, DS.graph(P if _ else X, g2 + L2)) if not _ else F_solve(R2, F, DS, X, g2, L2, P)
        x = fit_B(P, gap + L, sig, x)
    B = F.se3_exp(x); g2, L2 = conj(gap, B), conj(L, B); st = R2.noises(X, g2, L2)[0]; st0 = R2.noises(X, gap, L)[0]
    out.update(tilt=[float(v) for v in np.degrees(x[3:])], shift=[float(100 * v) for v in x[:3]], loops_before_B=med(X, L2), withB=E(P, G), withB_loops=med(P, L2), step=[100 * st0[0], float(np.degrees(st0[1])), 100 * st[0], float(np.degrees(st[1]))], near=[100 * near[0], float(np.degrees(near[1]))])
    return out
def F_solve(R2, F, DS, X, gap, L, start):
    """R2.graph with the steps of X, started elsewhere"""
    return R2.graph(X, gap, L, start)
if __name__ == "__main__":
    J = [(n, t, 4) for n in ("desk", "office") for t in sys.argv[3].split(",")]
    with get_context("spawn").Pool(int(sys.argv[2])) as p: R = p.map(one, J, chunksize=1)
    f = lambda v: "%5.1f cm %5.2f (al. %4.1f %4.2f)" % tuple(v)
    for r in R: print("%-6s %-5s input %s | own steps %s | with B %s | tilt x %.2f y %.2f z %.2f deg, shift %.1f %.1f %.1f cm | loops, sigma: %.2f -> %.2f; with B %.2f -> %.2f | step noise %.2f cm %.3f deg -> %.2f %.3f (measurement %.2f %.3f)" % (r["name"], r["tag"], f(r["input"]), f(r["plain"]), f(r["withB"]), *r["tilt"], *r["shift"], r["loops_before"], r["plain_loops"], r["loops_before_B"], r["withB_loops"], *r["step"], *r["near"]))
    json.dump(R, open(Path(sys.argv[4]), "w"))
