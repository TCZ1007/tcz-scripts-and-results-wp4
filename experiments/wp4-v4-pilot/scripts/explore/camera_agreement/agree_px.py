"""Post hoc, explanation only, no training.  Do the cameras of a run agree with the IMAGES, whatever the motion capture says?
SIFT matches between pairs of training images (1, 3 or 10 places apart, and revisits) are lifted to 3D with the sensor depth of image i, moved into image j with the
RELATIVE pose of the run, and compared with the matched pixel.  Median over the matches of a pair, then median over the pairs, in px.  A rigid motion of the whole
trajectory does not change this number, so it measures only whether the cameras agree with each other, not whether they stand in the frame of the robot.
Only pairs that Method B verified geometrically and matches that fit the relative pose measured from the images (within 4 px) are kept, so wrong matches play no role.
The matches are the ones of Method B (it uses them), Method A sees those 1, 3 and 10 apart through its epipolar loss up to step 9000, but never the revisits.
ORB-SLAM3 and the reference use neither."""
import numpy as np, json, os, sys, glob
H = os.path.expanduser("~/wp4v4p"); B = H + "/outputs/"; C = H + "/thr_heldout/ctl/"
L = {"fr1": dict(clean="clean", rot4="pose_rot_1p8deg", rot5="pose_rot_7p34deg", trans4="pose_trans_1p74cm", trans5="pose_trans_7p46cm", mix4="pose_rot_1p8deg__pose_trans_1p74cm", mix5="pose_rot_7p34deg__pose_trans_7p46cm", yaw3="drift_yaw_0p0398degpm", yaw4="drift_yaw_0p165degpm", yaw5="drift_yaw_0p683degpm", dtr3="drift_trans_0p461cm", dtr4="drift_trans_1p98cm", dtr5="drift_trans_8p37cm"),
     "fr3": dict(clean="clean", rot4="pose_rot_1p04deg", rot5="pose_rot_4p44deg", trans4="pose_trans_2p93cm", trans5="pose_trans_12p6cm", mix4="pose_rot_1p04deg__pose_trans_2p93cm", mix5="pose_rot_4p44deg__pose_trans_12p6cm", yaw3="drift_yaw_0p0237degpm", yaw4="drift_yaw_0p0981degpm", yaw5="drift_yaw_0p406degpm", dtr3="drift_trans_0p757cm", dtr4="drift_trans_3p25cm", dtr5="drift_trans_13p6cm")}
def load(s, name):
    p = f"{B}{s}/runs/{name}/delivery/cameras_final.npz"
    if not os.path.exists(p): return None
    z = np.load(p, allow_pickle=True); return np.asarray(z["c2w_metric_cv"], float)[:, :3, :4], [os.path.basename(str(x)) for x in z["names"]]
def matches(s):
    e0 = np.load(C + s + "/edges_k4.npz"); Z0 = {(int(i), int(j)): Z for q in ("gap", "loop") for (i, j), Z in zip(e0[q + "_pairs"], e0[q + "_Z"])}
    tr = json.load(open(C + s + "/pkg/transforms.json")); K = [tr[q] for q in ("fl_x", "fl_y", "cx", "cy")]
    rng = np.random.default_rng(0); out = {}
    for kind, f in (("neighbours", None), ("revisits", C + s + "/loop_matches.npz")):
        if kind == "neighbours":
            rec = json.load(open(glob.glob(f"{B}{s}/traj/*_e1h/solve_record.json")[0])); f = f"{B}match_cache_v3/{rec['cache_key']}/matches.npz"
        z = np.load(f, allow_pickle=False); P = [k[4:].split("_") for k in z.files if k.startswith("uvi_")]; I, J, G, U, V, D = [], [], [], [], [], []
        for n, (i, j) in enumerate(P):
            if (int(i), int(j)) not in Z0: continue
            u, v, d = (z["%s_%s_%s" % (q, i, j)] for q in ("uvi", "uvj", "di")); ok = np.isfinite(d) & (d > .1) & (d < 8)
            fx, fy, cx, cy = K; X = np.stack([(u[:, 0] - cx) / fx * d, (u[:, 1] - cy) / fy * d, d], 1); T = Z0[(int(i), int(j))]; c = X @ T[:3, :3].T + T[:3, 3]; zz = np.maximum(np.nan_to_num(c[:, 2]), 1e-3)
            ok &= np.nan_to_num(np.hypot(fx * c[:, 0] / zz + cx - v[:, 0], fy * c[:, 1] / zz + cy - v[:, 1]), nan=99) < 4
            k = np.flatnonzero(ok); k = rng.choice(k, 60, replace=False) if len(k) > 60 else k
            if len(k) < 20: continue
            I.append(np.full(len(k), int(i))); J.append(np.full(len(k), int(j))); G.append(np.full(len(k), n)); U.append(u[k]); V.append(v[k]); D.append(d[k])
        out[kind] = [np.concatenate(a) for a in (I, J, G, U, V, D)]
    return K, out
def err(K, M, P):
    fx, fy, cx, cy = K; I, J, G, U, V, D = M; X = np.stack([(U[:, 0] - cx) / fx * D, (U[:, 1] - cy) / fy * D, D], 1)
    w = np.einsum("nij,nj->ni", P[I][:, :, :3], X) + P[I][:, :, 3]; c = np.einsum("nji,nj->ni", P[J][:, :, :3], w - P[J][:, :, 3]); z = np.maximum(c[:, 2], 1e-3)
    e = np.hypot(fx * c[:, 0] / z + cx - V[:, 0], fy * c[:, 1] / z + cy - V[:, 1]); o = np.lexsort((e, G)); g, s, n = np.unique(G[o], return_index=True, return_counts=True)
    return g, e[o][s + n // 2]                                                       # median of every pair
if __name__ == "__main__":
    for s in sys.argv[1].split(","):
        K, M = matches(s); ref, names = load(s, f"{s}_clean_k4_frozen"); print("==", {"fr1": "desk", "fr3": "office"}[s], {k: (len(np.unique(v[2])), len(v[0])) for k, v in M.items()}, flush=True)
        gaps = {k: np.array([abs(int(v[1][v[2] == g][0]) - int(v[0][v[2] == g][0])) for g in np.unique(v[2])]) for k, v in M.items()}
        for c in (sys.argv[2].split(",") if len(sys.argv) > 2 else ("clean", "rot4", "rot5", "trans4", "trans5", "mix4", "mix5", "yaw4", "yaw5", "dtr4", "dtr5")):
            for m, suff in (("input", ("frozen",)), ("A L+D+E", ("nfL_depth_e",)), ("A H+D", ("nf_depth",)), ("A H+D+E", ("nf_depth_e",)), ("B", ("b6", "e1h", "e1s")), ("ORB-SLAM3", ("ext",))):
                if m == "ORB-SLAM3" and c != "clean" or m == "B" and c == "clean" or m == "A H+D" and c != "clean": continue
                r = []
                for k in (4, 5, 6):
                    E = None
                    for q in suff: E = E or load(s, f"{s}_{L[s][c]}_k{k}_{q}")
                    if E is None and m == "B": E = load(s, f"{s}_{L[s][c]}_k{k}_frozen")
                    if E is None: continue
                    assert E[1] == names; a = err(K, M["neighbours"], E[0])[1]; b = err(K, M["revisits"], E[0])[1]; g = gaps["neighbours"]
                    r.append([np.median(a[g == 1]), np.median(a[g == 3]), np.median(a[g == 10]), np.median(b), np.mean(b)])
                if r: print("%-7s %-10s n=%d  px  1 apart %5.2f  3 apart %5.2f  10 apart %5.2f  revisits %5.2f (mean %5.2f)   seeds, revisits: %s" % (c, m, len(r), *np.median(r, 0), " ".join("%.2f" % x[3] for x in r)), flush=True)
