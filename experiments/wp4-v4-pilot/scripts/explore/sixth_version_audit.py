"""post hoc audit of the sixth version (rule 23.40): does it use something that it should not know, and how much does it owe to the exact way in which the errors were simulated?  Poses only, k4,
CPU; the reference is read to make the inputs and for the printed errors.  Inside WSL with the bundle environment:
    sixth_version_audit.py <processes> <out.json>
  stored    the L5 input as it is, laws from the same camera (the poses that are trained)
  moved     the whole input turned and shifted at random: the result must be turned and shifted in the same way, otherwise something absolute (gravity, room axes, reference) is used
  foreign   error of the image measurements taken from the other cameras instead of other recordings with the same camera and the same motion capture
  coupled   translation drift: orientations get a random walk as well (rms 1 deg); heading drift: positions get one (rms 2 cm).  WP2 leaves the other half of the pose exact
  related   accurate poses with L5 jitter whose errors are related from image to image (memory 5 images) instead of independent; "single" = independent, same size"""
import sys, json
from multiprocessing import get_context
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
W = Path.home() / "wp4v4p"; D = Path(__file__).resolve().parents[2] / "outputs/diagnostics"; NAME = {"fr1": "desk", "fr3": "office"}
CELL = {"fr1": {"yaw5": "fr1_drift_yaw_0p683degpm_k4", "dtr5": "fr1_drift_trans_8p37cm_k4", "mix5+yaw5": "fr1_pose_rot_7p34deg__pose_trans_7p46cm__drift_yaw_0p683degpm_k4",
                "mix5+dtr5": "fr1_pose_rot_7p34deg__pose_trans_7p46cm__drift_trans_8p37cm_k4", "clean": "fr1_clean_k4"},
        "fr3": {"yaw5": "fr3_drift_yaw_0p406degpm_k4", "dtr5": "fr3_drift_trans_13p6cm_k4", "mix5+yaw5": "fr3_pose_rot_4p44deg__pose_trans_12p6cm__drift_yaw_0p406degpm_k4",
                "mix5+dtr5": "fr3_pose_rot_4p44deg__pose_trans_12p6cm__drift_trans_13p6cm_k4", "clean": "fr3_clean_k4"}}
JIT = {"fr1": (7.34, 7.46), "fr3": (4.44, 12.6)}

def one(q):
    import sixth_version_main as M, real_errors_test as RT, real_errors_v6 as R6
    from robust3dgs.v4p import fastpg as F
    s, c, how = q; RT.RO.half_turns(); _, _, G, X, gap, loops, share, points, _ = M.load(str(W / "outputs" / s / "traj" / (CELL[s][c] + "_e1h"))); E = lambda P: [round(float(v), 3) for v in RT.DT._errors(P, G)[:2]]
    law = json.loads((D / ("image_error_laws%s.json" % ("_foreign" if how == "foreign" else ""))).read_text())[NAME[s]]; z, T = np.random.default_rng([20261226, len(G)]).standard_normal((2, len(G), 3)), np.eye(4)
    if how == "moved": T = F.se3_exp(np.array([1.3, -2.1, 0.7, 0.9, -1.4, 0.6])); X = T @ X
    if how == "coupled":
        X, d = X.copy(), np.r_[0, np.linalg.norm(np.diff(G[:, :3, 3], axis=0), axis=1)]; w = np.cumsum(np.sqrt(d)[:, None] * z[0], 0); w /= np.sqrt((w ** 2).sum(1).mean())
        if c == "dtr5": X[:, :3, :3] = np.array([F.so3_exp(np.radians(1.0) * v) for v in w]) @ X[:, :3, :3]
        else: X[:, :3, 3] += 0.02 * w
    if how in ("related", "single"):
        if how == "related":
            a = np.exp(-1 / 5)
            for i in range(1, len(G)): z[:, i] = a * z[:, i - 1] + np.sqrt(1 - a * a) * z[:, i]
        z *= np.sqrt(3 / (z ** 2).sum(2).mean(1))[:, None, None]; X = G.copy()
        X[:, :3, :3] = np.array([R @ F.so3_exp(np.radians(JIT[s][0]) / np.sqrt(3) * v) for R, v in zip(G[:, :3, :3], z[0])]); X[:, :3, 3] += JIT[s][1] / 100 / np.sqrt(3) * z[1]
    dec, _, V, g = R6.decide(X, gap, loops, share, points, [law["cm"], law["deg"]]); V, X = F.inv(T) @ V if how == "moved" else V, F.inv(T) @ X if how == "moved" else X
    r = {"scene": NAME[s], "input": c, "how": how, "decision": dec, "drift_step": bool(g["used"]), "measured_again": bool(g.get("again")), "input_error": E(X), "result": E(V)}
    f = W / "realdrift/noform7" / (CELL[s][c] + ".npz")
    if how in ("moved", "stored", "foreign") and f.exists(): w = np.load(f)["W"]; r["off"] = float(np.abs(w - V).max()); r["stored"] = E(w)
    return r

if __name__ == "__main__":
    J = [(s, c, h) for s in CELL for c, h in (("yaw5", "moved"), ("dtr5", "moved"), ("yaw5", "foreign"), ("dtr5", "foreign"), ("mix5+yaw5", "foreign"), ("mix5+dtr5", "foreign"), ("dtr5", "coupled"), ("yaw5", "coupled"), ("clean", "related"), ("clean", "single"))]
    J = [j for j in J if not (j[0] == "fr3" and j[1:] in (("yaw5", "moved"), ("yaw5", "coupled")))]; R = []
    with get_context("spawn").Pool(int(sys.argv[1])) as p:
        for r in p.imap_unordered(one, J, chunksize=1): R.append(r); print(json.dumps(r), flush=True); Path(sys.argv[2]).write_text(json.dumps(R, indent=1))
