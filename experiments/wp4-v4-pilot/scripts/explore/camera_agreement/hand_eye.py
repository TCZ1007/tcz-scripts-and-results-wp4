"""Is the disagreement of the reference poses with the images one constant error of the camera mount (marker to camera)?  Fit one constant rotation (and shift) B, T_i -> T_i B,
on every second pair of revisits and measure the other half and the neighbours.  Same matches as in agree_px.py."""
import numpy as np, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import agree_px as Q
s = sys.argv[1]; K, M = Q.matches(s); ref, _ = Q.load(s, f"{s}_clean_k4_frozen"); fx, fy, cx, cy = K
def ex(w):
    a = np.linalg.norm(w); k = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]]); return np.eye(3) + (np.sin(a) / a * k + (1 - np.cos(a)) / a ** 2 * k @ k if a > 1e-12 else k)
def app(P, b): R = ex(b[:3]); return np.concatenate([P[:, :, :3] @ R, (P[:, :, :3] @ b[3:] + P[:, :, 3])[:, :, None]], 2)
I, J, G, U, V, D = M["revisits"]; half = (G % 2) == 0; sub = np.flatnonzero(half)[::6]
def res(P, k):
    X = np.stack([(U[k, 0] - cx) / fx * D[k], (U[k, 1] - cy) / fy * D[k], D[k]], 1); w = np.einsum("nij,nj->ni", P[I[k]][:, :, :3], X) + P[I[k]][:, :, 3]
    c = np.einsum("nji,nj->ni", P[J[k]][:, :, :3], w - P[J[k]][:, :, 3]); z = np.maximum(c[:, 2], 1e-3); return np.stack([fx * c[:, 0] / z + cx - V[k, 0], fy * c[:, 1] / z + cy - V[k, 1]], 1)
def fit(P, free):
    b = np.zeros(6)
    for _ in range(15):
        r = res(app(P, b), sub); w = 1 / np.maximum(1, np.linalg.norm(r, axis=1) / 2)
        A = np.stack([(res(app(P, b + d), sub) - r).ravel() / 1e-5 for d in np.eye(6)[:free] * 1e-5], 1); W = np.repeat(w, 2); st = np.linalg.solve(A.T @ (A * W[:, None]) + 1e-9 * np.eye(free), -A.T @ (W * r.ravel())); b[:free] += st
        if np.abs(st).max() < 1e-8: break
    return b
other = [x[~half] for x in M["revisits"]]; px = lambda P: (float(np.median(Q.err(K, other, P)[1])), *[float(np.median(Q.err(K, M["neighbours"], P)[1]))])
print("==", s, "reference as given: revisits (other half) %.2f px, neighbours %.2f px" % px(ref))
for free, n in ((3, "one constant rotation of the camera"), (6, "one constant rotation and shift of the camera")):
    b = fit(ref, free); print("   %-46s rotation %.2f deg (%s), shift %.1f cm -> revisits (other half) %.2f px, neighbours %.2f px" % (n, np.degrees(np.linalg.norm(b[:3])), " ".join("%+.2f" % x for x in np.degrees(b[:3])), np.linalg.norm(b[3:]) * 100, *px(app(ref, b))))
for m, n in (("nfL_depth_e", "A L+D+E"), ("ext", "ORB-SLAM3")):
    E = Q.load(s, f"{s}_clean_k5_{m}")[0]; b = fit(E, 3); print("   %-10s k5 as it is: %.2f, %.2f px;  its own constant rotation would be %.2f deg -> %.2f, %.2f px" % (n, *px(E), np.degrees(np.linalg.norm(b[:3])), *px(app(E, b))))
