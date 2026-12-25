"""post hoc exploration: strict scores of ONE trained map under other placements, by rendering only.  ORB-SLAM3 never reads the given poses: its trajectory, and so its map, is the same in every condition,
only the rigid placement on the given poses differs (rule 23.5).  So its Clean map, with the test cameras moved by the inverse of that placement, gives the strict score of the
conditions in which it was not trained; those in which it was trained (yaw4, dtr4, mix5) check the shortcut.  The same for the version without the form: k4 map, other inputs.
Inside WSL with the bundle environment, after without_drift_model.py:   placement_scores.py <bundle> orb | new  <scene>  <seeds, orb only>
Only the images that ORB-SLAM3 tracked are used for the placement, with the code of the main experiment (ext_place.place)."""
import sys, os, json
from pathlib import Path
B = Path(sys.argv[1]); sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for p in (B, B / "src", B / "scripts"):
    if p.exists(): sys.path.insert(0, str(p))
import numpy as np
import align_score as AS
W = Path.home() / "wp4v4p"; GPU = W / "realdrift/gpu"; PK = W / "data/pkg"; OUT = W / "realdrift/place"
COND = {"yaw4": ("drift_yaw_0p165degpm", "drift_yaw_0p0981degpm"), "yaw5": ("drift_yaw_0p683degpm", "drift_yaw_0p406degpm"), "dtr4": ("drift_trans_1p98cm_k%d", None), "dtr5": ("drift_trans_8p37cm_k%d", "drift_trans_13p6cm_k%d"),
        "mix5": ("pose_rot_7p34deg__pose_trans_7p46cm_k%d", "pose_rot_4p44deg__pose_trans_12p6cm_k%d"), "mix5+yaw5": ("pose_rot_7p34deg__pose_trans_7p46cm__drift_yaw_0p683degpm_k%d", "pose_rot_4p44deg__pose_trans_12p6cm__drift_yaw_0p406degpm_k%d"),
        "mix5+dtr5": ("pose_rot_7p34deg__pose_trans_7p46cm__drift_trans_8p37cm_k%d", "pose_rot_4p44deg__pose_trans_12p6cm__drift_trans_13p6cm_k%d")}
def load(s, c): return np.load(PK / s / ("%s_%s" % (s, c)) / "train/X.npz", allow_pickle=False)["X"].astype(float)
def given(s, tag, k):
    c = COND[tag][s == "fr3"]
    if c is None: c = [q.name[4:] for q in sorted((PK / s).glob("%s_drift_trans_*cm_k%d" % (s, k)), key=lambda q: float(q.name.split("trans_")[1].split("cm")[0].replace("p", ".")))][1].replace("_k%d" % k, "_k%d"); COND[tag] = (COND[tag][0], c)
    return load(s, c % k if "%d" in c else c)
def umeyama(P, G):
    a, b = P[:, :3, 3], G[:, :3, 3]; U, _, Vt = np.linalg.svd((b - b.mean(0)).T @ (a - a.mean(0))); A = np.eye(4); A[:3, :3] = U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt; A[:3, 3] = b.mean(0) - A[:3, :3] @ a.mean(0); return A
def score(run, pkg_root, expo, ways):
    """{way: S} with S the rigid motion of the map; strict scores"""
    import align_score as AS, tto_v23 as TTO
    from robust3dgs.v3 import score_v3 as SC
    TTO.STEPS, old, S = 0, SC.score_pkg, list(ways.values())
    def moved(*q):
        doc, h = old(*q); h = {k: h[k] for k in h.files}; V = np.asarray(h["G_val"], np.float64)
        h["names_val"] = np.array(["./" * i + str(n) for i in range(len(S)) for n in h["names_val"]]); h["G_val"] = np.concatenate([np.linalg.inv(A) @ V for A in S]); return doc, h
    pv = json.loads((expo / (run.name + ".json")).read_text())
    if "per_view" in pv: pv["per_view"] = {"./" * i + n: v for i in range(len(S)) for n, v in pv["per_view"].items()}
    (OUT / "P").mkdir(parents=True, exist_ok=True); (OUT / "P" / (run.name + ".json")).write_text(json.dumps(pv)); SC.score_pkg = moved
    try: v = list(TTO.tto_run(run, pkg_root, Path(os.environ["WP2_DATA"]), OUT / "P")["per_view"].values())
    finally: SC.score_pkg = old
    m = len(v) // len(S); return {w: {k: float(np.mean([q["before"][k] for q in v[i * m:(i + 1) * m]])) for k in ("psnr", "ssim", "lpips")} for i, w in enumerate(ways)}
def main():
    what, only, seeds, res = sys.argv[2], sys.argv[3], [int(q) for q in (sys.argv[4] if len(sys.argv) > 4 else "4").split(",")], {}
    from robust3dgs.v4p import ext_place as EP
    for s, name in (("fr1", "desk"), ("fr3", "office")):
        if s != only: continue
        G = load(s, "clean"); odo = np.load(W / "odometry/odo" / (name + ".npz"), allow_pickle=False)["X"].astype(float)
        if what == "orb":
            for k in seeds:
                run = W / "outputs" / s / "runs" / ("%s_clean_k%d_ext" % (s, k)); P, _ = AS.trained_poses(PK / s / ("%s_clean_k%d_ext" % (s, k)) / "train")
                rec = json.loads((W / "outputs" / s / "traj" / ("%s_clean_k%d_ext" % (s, k)) / "solve_record.json").read_text()); f = [q for q in W.glob("outputs/**/CameraTrajectory.txt") if EP.PR.sha256_file(q) == rec["external_trajectory_sha256"]][0]
                tt = np.asarray(np.load(PK / s / ("%s_clean" % s) / "train/X.npz", allow_pickle=False)["timestamps"], np.float64); raw = EP.read_tum(f); T0 = np.array(rec["placement"]["T_fit"])
                def umeyama(_, X):
                    Y, i = EP.place(X, tt, *raw); return np.array(i["T_fit"]) @ np.linalg.inv(T0)
                assert np.abs(umeyama(0, G) - np.eye(4)).max() < 1e-6; m = EP.at_frames(*raw, tt)[1]; print(name, "k%d" % k, "tracked %d of %d, first image tracked: %s |" % (m.sum(), len(m), m[0]), "not tracked:", np.flatnonzero(~m)[[0, -1]] if not m.all() else "-", flush=True)
                ways = {"clean": np.eye(4), **{t: umeyama(P, given(s, t, k)) for t in ("yaw4", "dtr4", "mix5", "yaw5", "dtr5", "mix5+yaw5", "mix5+dtr5")}, "real odometry": umeyama(P, odo), "first image": G[0] @ np.linalg.inv(P[0])}
                r = score(run, PK, W / "outputs/final_v23/expoP", ways)
                for w, A in ways.items(): r[w]["poses"] = AS.errors(A @ P, G)
                res["%s k%d" % (name, k)] = r; print(name, "k%d" % k, " | ".join("%s %.2f (%.1f cm %.2f)" % (w, r[w]["psnr"], *r[w]["poses"]) for w in ways), flush=True)
        else:
            N = lambda run: np.load(W / "realdrift/noform" / (run + ".npz"), allow_pickle=False)["W"]
            for base in ("rgbd_new2",):
                n = "%s_re_%s_k4" % (s, base); run = GPU / "out" / s / "runs" / (n + "_frozen"); P, _ = AS.trained_poses(GPU / "pkg" / s / n / "train"); ways, rest = {"as trained": np.eye(4)}, {"as trained": [0, 0]}
                for t in ("rgbd", "yaw5", "dtr5", "mix5+yaw5", "mix5+dtr5"):
                    for k in (4, 5, 6):
                        if t == "rgbd" and k > 4: continue
                        c = "rgbd_k4" if t == "rgbd" else (COND[t][s == "fr3"] % k if "%d" in COND[t][s == "fr3"] else COND[t][s == "fr3"] + "_k%d" % k)
                        V = N("%s_%s" % (s, c)); A, _ = AS.fit(P, V, False); ways["%s k%d" % (t, k)] = A; rest["%s k%d" % (t, k)] = AS.errors(A @ P, V)
                r = score(run, GPU / "pkg", GPU / "P", ways)
                for w in ways: r[w]["rest"] = rest[w]
                res["%s %s" % (name, base)] = r; print(name, "map", base, " | ".join("%s %.2f (rest %.1f cm %.2f)" % (w, r[w]["psnr"], *rest[w]) for w in ways), flush=True)
    (OUT / ("%s_%s_%s.json" % (what, only, "".join(map(str, seeds))))).write_text(json.dumps(res, indent=1))
if __name__ == "__main__": main()
