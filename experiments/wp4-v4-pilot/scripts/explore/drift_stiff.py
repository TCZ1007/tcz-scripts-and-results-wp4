"""post hoc exploration: drift correction without any form.  Pose graph over all cameras; the steps of the input are nearly rigid (drift builds up slowly), image measurements count as much as they
agree with the input over one step (so the input keeps its own small deviations per image).  How stiff?  Here a grid, errors against the reference are only looked at"""
import sys, json
from pathlib import Path
from multiprocessing import get_context
sys.path.insert(0, str(Path(__file__).resolve().parent))
import drift_tiltgraph as TG
import numpy as np
RT, RO, W0 = TG.RT, TG.RO, TG.W0
GRID = [(p, r) for p, r in ((0.01, 0.01), (0.03, 0.03), (0.1, 0.03), (0.1, 0.1), (0.3, 0.1), (0.3, 0.003), (0.01, 0.1), (0.3, 0.3))]          # cm, deg per step and axis
def terms(X, gap, L, sp, sr):
    import real_errors_v2 as R2, drift_steps as DS
    from robust3dgs.v4p import fastpg as F
    near, loop = R2.measured_noise(len(X), gap, L); Z = {(i, j): z for i, j, z in gap}
    d = R2.spread(F.se3_log(np.array([F.inv(Z[i, i + 1]) @ F.inv(X[i + 1]) @ X[i] for i in range(len(X) - 1) if (i, i + 1) in Z])))
    m = [max(a, b) for a, b in zip(d, near)]; l = [float(np.sqrt(b * b + max(a * a - c * c, 0))) for a, b, c in zip(m, loop, near)]
    v = lambda q: np.array([R2.C_HUBER * q[0]] * 3 + [R2.C_HUBER * q[1]] * 3)
    return [(i, j, z, v(m)) for i, j, z in gap] + [(i, j, z, v(l)) for i, j, z in L], [(i, j, z, v((sp, sr))) for i, j, z in DS.steps(X)]
def solve(X, gap, L, sp, sr, start=None, iters=40):
    from robust3dgs.v4p import fastpg as F
    M, S = terms(X, gap, L, sp, sr); return F.solve(X if start is None else start, M + S, priors=(), fixed=(0,), max_iters=iters)[0]
def load(name, tag, k):
    import real_errors as RE, drift_steps as DS
    G, _ = RO.load(RO.folder(W0 / "odometry", name)); X = TG.given(name, tag, k); gap, loops = RT.measured(name, k)
    return G, X, gap, loops, DS.some_loops([q for q, s in zip(loops, RT.shares(name, k, loops)) if s > RE.MAJORITY])
def one(a):
    import real_errors_v5 as R5
    from robust3dgs.v4p import heldout_decide as HD
    RO.half_turns(); name, tag, k = a; G, X, gap, loops, L = load(*a); E = RT.DT._errors; med = lambda P: float(np.median(np.linalg.norm(R5.off(P, L), axis=1)))
    dec, Y, g = HD.decide(X.copy(), gap, loops); out = {"case": a, "input": E(X, G), "loops": med(X), "B": [dec, E(Y, G)], "grid": []}
    P = None
    for sp, sr in GRID:
        P = solve(X, gap, L, sp / 100, np.radians(sr), None); out["grid"].append([sp, sr, E(P, G), med(P)])
    return out
if __name__ == "__main__":
    J = [(n, t, 4) for n in ("desk", "office") for t in sys.argv[3].split(",")]
    with get_context("spawn").Pool(int(sys.argv[2])) as p:
        for r in p.imap(one, J, chunksize=1):
            print("%-6s %-5s input %5.1f cm %5.2f | loops %.2f | B %-17s %5.1f %5.2f | " % (*r["case"][:2], *r["input"][:2], r["loops"], r["B"][0], *r["B"][1][:2]) + " ".join("[%g %g: %.1f %.2f l%.2f]" % (a, b, *e[:2], m) for a, b, e, m in r["grid"]), flush=True)
