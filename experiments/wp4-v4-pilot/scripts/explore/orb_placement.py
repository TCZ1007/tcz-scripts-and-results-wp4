"""post hoc: where the finished trajectory of ORB-SLAM3 is put in the given coordinates (rule 23.41).  ORB-SLAM3 never reads the given poses, so its map is the same in every condition and only
one rigid motion differs; every score here is the strict score of its Clean map after another motion, by rendering only (no training).
    all        rule 23.5: the camera centres of all tracked training images are fitted to the given poses
    first      the given pose of the first image, as SLAM and odometry define their coordinates
    weighted   the rule chosen for the main experiment: every given pose counts as much as it can be relied on (generalised least squares over positions and rotations), and how much that is
               is read from the data as Method B does it for itself: the part of the error that adds up along the path by the sixth version from the same input, the error that every pose has of
               its own as the size that explains the differences between the two trajectories best.  Where Method B finds nothing in the input worth keeping and measures everything again, only
               the first image is left, as for itself
    seen       what the training images see (sensor depth, a grid of points) is fitted instead of the camera centres, every point weighted by 1 / depth, all images alike
    extra      weighted, and two steps that Method B does not have: a fixed tilt of the camera, and the map placed by what the images see
None of them reads the reference; it is used for the printed errors only.  Inside WSL with the bundle environment:
    orb_placement.py <bundle> <fr1 | fr3> <seeds> <out.json> <ways, comma> [<rows, comma>]
    orb_placement.py <bundle> <fr1 | fr3> <seeds> <out.json> anchors       accurate poses only: the given pose of one image, for twelve images along the path (is the first one a lucky one?)
    orb_placement.py <bundle> <fr1 | fr3> <seeds> <out.json> own           Method B at jitter: its own maps, as they are and after the step "extra" (does it favour ORB-SLAM3?)"""
import sys, json
from pathlib import Path
B = Path(sys.argv[1]); sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for p in (B, B / "src", B / "scripts"):
    if p.exists(): sys.path.insert(0, str(p))
import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation
import align_score as AS, drift_law as DL, placement_scores as PS
W, PK = PS.W, PS.PK
PS.COND.update({"rot5": ("pose_rot_7p34deg_k%d", "pose_rot_4p44deg_k%d"), "trans5": ("pose_trans_7p46cm_k%d", "pose_trans_12p6cm_k%d")})
ROWS = ("clean", "rot5", "trans5", "mix5", "yaw4", "dtr4", "yaw5", "dtr5", "mix5+yaw5", "mix5+dtr5", "real odometry")

def move(x):                                                      # cm and deg in the room
    T = np.eye(4); T[:3, :3], T[:3, 3] = Rotation.from_rotvec(np.radians(x[3:])).as_matrix(), x[:3] / 100; return T

def weighted(P, X, law, start, tilt=False):
    """rigid motion T with T P = X (tilt: T P D = X, D a fixed tilt of the camera) by generalised least squares, D, and the two sizes of the error of a single pose (cm and deg per axis)"""
    n, ds, turn = len(P), np.linalg.norm(np.diff(P[:, :3, 3], axis=0), axis=1), lambda M: np.degrees(Rotation.from_matrix(M).as_rotvec())
    grown = np.linalg.inv(DL.precision(start @ P, start @ P, ds, law, np.ones(2))) - np.eye(6 * n) if any(q["walk"] + q["rate"] > 0 for q in law) else 0                    # covariance of what adds up
    def fit(still, T, D, rounds):
        own = np.tile(np.repeat(np.maximum(still, DL.FLOOR) ** 2, 3), n)
        if np.ndim(grown): L = np.linalg.cholesky(grown + np.diag(own)); white, size = lambda b: solve_triangular(L, b, lower=True, check_finite=False), 2 * np.log(np.diag(L)).sum()
        else: white, size = lambda b: b / (np.sqrt(own) if b.ndim == 1 else np.sqrt(own)[:, None]), np.log(own).sum()
        for _ in range(rounds):
            Q = T @ P @ D; c = Q[:, :3, 3].mean(0); e = np.concatenate([100 * (X[:, :3, 3] - Q[:, :3, 3]), turn(X[:, :3, :3] @ Q[:, :3, :3].transpose(0, 2, 1))], axis=1).ravel()
            q = 100 * (Q[:, :3, 3] - c) * np.pi / 180; A = np.zeros((n, 6, 9)); A[:, :3, :3] = A[:, 3:, 3:6] = np.eye(3); A[:, 3:, 6:] = Q[:, :3, :3]
            A[:, 0, 4], A[:, 0, 5], A[:, 1, 3], A[:, 1, 5], A[:, 2, 3], A[:, 2, 4] = q[:, 2], -q[:, 1], -q[:, 2], q[:, 0], q[:, 1], -q[:, 0]                      # w x q
            A, e = white(A.reshape(6 * n, 9)[:, :9 if tilt else 6]), white(e); N = A.T @ A; x = np.linalg.solve(N, A.T @ e); C, E = np.eye(4), np.eye(4); C[:3, 3], E[:3, 3] = c, -c
            T, D = C @ move(x[:6]) @ E @ T, D @ move(np.r_[0, 0, 0, x[6:]]) if tilt else D
        r = e - A @ x; return T, D, float(r @ r) + size + np.linalg.slogdet(N)[1]                                                          # minus twice the (restricted) log likelihood
    Q = start @ P; first = [100 * np.sqrt(((X - Q)[:, :3, 3] ** 2).mean()), np.sqrt((turn(X[:, :3, :3] @ Q[:, :3, :3].transpose(0, 2, 1)) ** 2).mean())]
    z = min((minimize(lambda z: fit(np.exp(z), start, np.eye(4), 2)[2], np.log(q), method="Nelder-Mead", options={"xatol": 0.05, "fatol": 0.1, "maxiter": 60}) for q in ([first, [0.5, 0.5]] if any(q["walk"] + q["rate"] > 0 for q in law) else [first])), key=lambda q: q.fun).x
    T, D, _ = fit(np.exp(z), start, np.eye(4), 8); return T, D, np.exp(z)

def points(s):
    """points seen by every training image, in its camera (images x points x 3, m), and their weights"""
    import cv2
    base = PK / s / ("%s_clean" % s) / "train"; t = json.loads((base / "transforms.json").read_text()); u, v = (q.ravel() for q in np.meshgrid(np.arange(20, 620, 40), np.arange(20, 470, 40)))
    d = {f["file_path"].split("/")[-1]: base / f["depth_file_path"] for f in t["frames"]}; names = [str(n).split("/")[-1] for n in np.load(base / "X.npz", allow_pickle=False)["names"]]
    z = np.array([cv2.imread(str(d[n if n in d else n + ".png"].resolve()), -1)[v, u] / 5000.0 for n in names]); ok = (z > 0.3) & (z < 8)
    return np.stack([(u - t["cx"]) / t["fl_x"] * z, (v - t["cy"]) / t["fl_y"] * z, z], -1), np.where(ok, 1 / np.maximum(z, 0.3) ** 2, 0)

def seen(P, X, pts, w):
    a, b = (np.einsum("nij,nmj->nmi", T[:, :3, :3], pts) + T[:, None, :3, 3] for T in (P, X)); ma, mb = ((w[..., None] * q).sum((0, 1)) / w.sum() for q in (a, b))
    U, _, Vt = np.linalg.svd(np.einsum("nm,nmi,nmj->ij", w, b - mb, a - ma)); T = np.eye(4); T[:3, :3] = U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt; T[:3, 3] = mb - T[:3, :3] @ ma; return T

def shift(P, G, pts, w, K):
    """by how many pixels the map is off in the images: median over the points that the training images see, placed with P and looked at from G"""
    E = np.linalg.inv(G) @ P; q = np.einsum("nij,nmj->nmi", E[:, :3, :3], pts) + E[:, None, :3, 3]; d = (q[..., :2] / np.maximum(q[..., 2:], 0.05) - pts[..., :2] / np.maximum(pts[..., 2:], 0.05)) * np.array(K)
    return float(np.median(np.linalg.norm(d, axis=-1)[w > 0]))

def main():
    s, seeds, res = sys.argv[2], [int(q) for q in sys.argv[3].split(",")], {}; name = {"fr1": "desk", "fr3": "office"}[s]; NONE = [DL.NONE, DL.NONE]; pts, weight = points(s)
    K = [json.loads((PK / s / ("%s_clean" % s) / "train/transforms.json").read_text())[q] for q in ("fl_x", "fl_y")]
    from robust3dgs.v4p import ext_place as EP
    names, rows = sys.argv[5].split(","), sys.argv[6].split(",") if len(sys.argv) > 6 else ROWS; DG = Path(__file__).resolve().parents[2] / "outputs/diagnostics"
    laws = {r["run"]: (r["law"] or NONE, r["measured_again"]) for f in ("sixth_version_main.json", "sixth_version_lower.json") if (DG / f).exists() for r in json.loads((DG / f).read_text())}
    G = PS.load(s, "clean"); odo = np.load(W / "odometry/odo" / (name + ".npz"), allow_pickle=False)["X"].astype(float); tt = np.asarray(np.load(PK / s / ("%s_clean" % s) / "train/X.npz", allow_pickle=False)["timestamps"], np.float64)
    for k in seeds:
        if names == ["own"]:
            for c in ("rot5", "trans5", "mix5"):
                X = PS.given(s, c, k); base = "%s_%s" % (s, PS.COND[c][s == "fr3"] % k); cell = [base + e for e in ("_e1h", "_e1s") if (W / "outputs" / s / "runs" / (base + e)).exists()][0]; P, _ = AS.trained_poses(PK / s / cell / "train")
                T0, _, _ = weighted(P, X, NONE, np.eye(4)); T, D, own = weighted(P, X, NONE, np.eye(4), tilt=True); ways = {"as it is": np.eye(4), "weighted": T0, "extra": seen(P, T @ P @ D, pts, weight)}
                r = PS.score(W / "outputs" / s / "runs" / cell, PK, W / "outputs/final_v23/expoP", ways)
                for w, A in ways.items(): r[w]["poses"], r[w]["px"] = AS.errors(A @ P, G), shift(A @ P, G, pts, weight, K)
                res["%s k%d %s" % (name, k, c)] = r; print("%s k%d %-7s Method B (%s)" % (name, k, c, cell[-3:]), " | ".join("%s %5.2f dB (%4.1f cm %5.2f, %4.1f px)" % (w, r[w]["psnr"], *r[w]["poses"], r[w]["px"]) for w in ways), flush=True)
            continue
        cell = "%s_clean_k%d_ext" % (s, k); P, _ = AS.trained_poses(PK / s / cell / "train"); rec = json.loads((W / "outputs" / s / "traj" / cell / "solve_record.json").read_text()); T0 = np.array(rec["placement"]["T_fit"])
        raw = EP.read_tum([q for q in W.glob("outputs/**/CameraTrajectory.txt") if EP.PR.sha256_file(q) == rec["external_trajectory_sha256"]][0]); ways, note = {}, {}
        m = EP.at_frames(*raw, tt)[1]; f = int(np.flatnonzero(m)[0]); print("%s k%d | tracked %d of %d, first tracked image %d" % (name, k, m.sum(), len(m), f), flush=True)                  # only these place the trajectory
        if sys.argv[5:] == ["anchors"]:
            J = np.flatnonzero(m)[np.linspace(0, m.sum() - 1, 12).round().astype(int)]; ways = {"image %d" % j: G[j] @ np.linalg.inv(P[j]) for j in J}; ways["all"], ways["seen"] = np.array(EP.place(G, tt, *raw)[1]["T_fit"]) @ np.linalg.inv(T0), seen(P[m], G[m], pts[m], weight[m])
            r = PS.score(W / "outputs" / s / "runs" / cell, PK, W / "outputs/final_v23/expoP", ways)
            for w, A in ways.items(): r[w]["poses"], r[w]["px"] = AS.errors(A @ P, G), shift(A @ P, G, pts, weight, K); print("%s k%d | %-9s %5.2f dB (%5.1f cm %5.2f) %5.1f px" % (name, k, w, r[w]["psnr"], *r[w]["poses"], r[w]["px"]), flush=True)
            res["%s k%d" % (name, k)] = r; continue
        for c in rows:
            X = G if c == "clean" else odo if c == "real odometry" else PS.given(s, c, k); tag = PS.COND[c][s == "fr3"] if c in PS.COND else None
            run = "%s_rgbd_k4" % s if c == "real odometry" else None if tag is None else "%s_%s" % (s, tag % k if "%d" in tag else tag + "_k%d" % k); law, again = laws.get(run, (NONE, False)); assert run in laws or c in ("clean", "rot5", "trans5", "mix5"), run
            alls = np.array(EP.place(X, tt, *raw)[1]["T_fit"]) @ np.linalg.inv(T0); first = X[f] @ np.linalg.inv(P[f]); own = np.zeros(2)
            for w in names:
                if w == "all": T = alls
                elif w == "seen": T = seen(P[m], X[m], pts[m], weight[m])
                elif w == "first" or again: T = first
                else:
                    T, D, own = weighted(P[m], X[m], law, alls, tilt=w == "extra")
                    if w == "extra": T = seen(P[m], T @ P[m] @ D, pts[m], weight[m])
                ways["%s | %s" % (c, w)] = T
                if w in ("weighted", "extra"): note["%s | %s" % (c, w)] = ["again" if again else run in laws, *np.round(own, 2).tolist()]
        r = PS.score(W / "outputs" / s / "runs" / cell, PK, W / "outputs/final_v23/expoP", ways)
        for w, A in ways.items(): r[w]["poses"], r[w]["px"] = AS.errors(A @ P, G), shift(A @ P, G, pts, weight, K)
        for w in note: r[w]["reading"] = note[w]
        for c in rows: print("%s k%d %-14s" % (name, k, c), " | ".join("%s %5.2f dB (%5.1f cm %5.2f, %4.1f px)%s" % (w, r["%s | %s" % (c, w)]["psnr"], *r["%s | %s" % (c, w)]["poses"], r["%s | %s" % (c, w)]["px"], " law %s own %.1f %.1f" % tuple(note["%s | %s" % (c, w)]) if "%s | %s" % (c, w) in note else "") for w in names), flush=True)
        res["%s k%d" % (name, k)] = r
    Path(sys.argv[4]).write_text(json.dumps(res, indent=1))
if __name__ == "__main__": main()
