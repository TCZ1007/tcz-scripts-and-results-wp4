"""post hoc exploration: slowly growing drift (nearly rigid steps) together with one fixed transformation B between the given poses and the camera, both from input and images only"""
import sys, json
from pathlib import Path
from multiprocessing import get_context
sys.path.insert(0, str(Path(__file__).resolve().parent))
import drift_stiff as ST, drift_tiltgraph as TG
import numpy as np
RT, RO = ST.RT, ST.RO
GRID = [(0.003, 0.003), (0.01, 0.01), (0.03, 0.01), (0.03, 0.03), (0.3, 0.003), (0.3, 0.01), (0.1, 0.1)]
def one(a):
    import real_errors_v2 as R2, real_errors_v5 as R5
    from robust3dgs.v4p import fastpg as F
    RO.half_turns(); G, X, gap, loops, L = ST.load(*a); E = RT.DT._errors; med = lambda P, T: float(np.median(np.linalg.norm(R5.off(P, T), axis=1))); conj = lambda T, B: [(i, j, B @ Z @ F.inv(B)) for i, j, Z in T]
    near, _ = R2.measured_noise(len(X), gap, L); sig = np.array([max(near[0], 0.004)] * 3 + [max(near[1], np.radians(0.3))] * 3); out = {"case": a, "input": E(X, G), "grid": []}
    x0 = TG.fit_B(X, gap, sig)
    for sp, sr in GRID:
        x, P = x0, None
        for _ in range(4):
            B = F.se3_exp(x); g2, L2 = conj(gap, B), conj(L, B); P = ST.solve(X, g2, L2, sp / 100, np.radians(sr), P, 40 if P is None else 12); x = TG.fit_B(P, gap + L, sig, x)
        out["grid"].append([sp, sr, E(P, G), med(P, L2), [float(v) for v in np.degrees(x[3:])], [float(100 * v) for v in x[:3]]])
    return out
if __name__ == "__main__":
    J = [(n, t, 4) for n in ("desk", "office") for t in sys.argv[3].split(",")]
    with get_context("spawn").Pool(int(sys.argv[2])) as p:
        for r in p.imap(one, J, chunksize=1):
            print("%-6s %-5s input %5.1f cm %5.2f | " % (*r["case"][:2], *r["input"][:2]) + " ".join("[%g %g: %.1f %.2f l%.2f]" % (a, b, *e[:2], m) for a, b, e, m, *_ in r["grid"]) + " | B at 0.01: tilt %.2f %.2f %.2f deg, shift %.1f %.1f %.1f cm" % (*r["grid"][1][4], *r["grid"][1][5]), flush=True)
