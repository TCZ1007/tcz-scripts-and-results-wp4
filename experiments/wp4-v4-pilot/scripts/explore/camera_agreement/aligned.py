"""Post hoc, explanation only.  Pose error in the frame of the robot, and the same after ONE rigid motion of the whole trajectory (fitted to the reference, centres and
orientations together): what is left is the error of the shape, what goes away is the error of the place."""
import numpy as np, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import agree_px as Q
def log(R):
    c = np.clip((np.trace(R, axis1=1, axis2=2) - 1) / 2, -1, 1); a = np.arccos(c); v = np.stack([R[:, 2, 1] - R[:, 1, 2], R[:, 0, 2] - R[:, 2, 0], R[:, 1, 0] - R[:, 0, 1]], 1)
    return np.degrees(v * np.where(a < 1e-7, .5, a / (2 * np.sin(np.maximum(a, 1e-9))))[:, None])
rms = lambda x: np.sqrt((x ** 2).sum(1).mean())
def rigid(E, G, it=30):                                                            # robust fit, 5 cm and 3 deg as units (as in align_score.py), Huber 1
    w = np.ones(len(E)); q = np.ones(len(E)); sc, sr = .05, np.radians(3)
    for _ in range(it):
        M = np.einsum("n,nij,nkj->ik", q / sr ** 2, G[:, :, :3], E[:, :, :3]); cg, ce = (w[:, None] * G[:, :, 3]).sum(0) / w.sum(), (w[:, None] * E[:, :, 3]).sum(0) / w.sum()
        M += np.einsum("n,ni,nk->ik", w / sc ** 2, G[:, :, 3] - cg, E[:, :, 3] - ce); U, _, V = np.linalg.svd(M); R = U @ np.diag([1, 1, np.linalg.det(U @ V)]) @ V; t = cg - R @ ce
        d = np.linalg.norm(E[:, :, 3] @ R.T + t - G[:, :, 3], axis=1) / sc; r = np.radians(np.linalg.norm(log(np.einsum("nji,jk,nkl->nil", G[:, :, :3], R, E[:, :, :3])), axis=1)) / sr
        w, q = 1 / np.maximum(1, d), 1 / np.maximum(1, r)
    return np.concatenate([np.einsum("ij,njk->nik", R, E[:, :, :3]), (E[:, :, 3] @ R.T + t)[:, :, None]], 2)
out = lambda e, g: (rms(e[:, :, 3] - g[:, :, 3]) * 100, rms(log(np.einsum("nji,njk->nik", g[:, :, :3], e[:, :, :3]))))
for s in ("fr1", "fr3"):
    G, names = Q.load(s, f"{s}_clean_k4_frozen")
    for c in ("clean", "rot5", "trans5", "mix5", "yaw3", "yaw4", "yaw5", "dtr3", "dtr4", "dtr5"):
        for m, suff in (("input", ("frozen",)), ("A L+D+E", ("nfL_depth_e",)), ("A H+D+E", ("nf_depth_e",)), ("B", ("b6", "e1h", "e1s")), ("ORB-SLAM3", ("ext",))):
            if c == "clean" and m in ("input", "B") or m == "ORB-SLAM3" and c != "clean": continue
            r = []; loc = Q.L[s][c] if c != "dtr3" or s == "fr1" else "drift_trans_0p762cm"
            for k in (4, 5, 6):
                E = None
                for q in suff: E = E or Q.load(s, f"{s}_{loc}_k{k}_{q}")
                if E is None: continue
                assert E[1] == names; r.append(out(E[0], G) + out(rigid(E[0], G), G))
            if r: print("%-6s %-6s %-9s n=%d   in the frame of the robot %6.2f cm %5.2f deg   after one rigid motion %6.2f cm %5.2f deg" % ({"fr1": "desk", "fr3": "office"}[s], c, m, len(r), *np.median(r, 0)))
