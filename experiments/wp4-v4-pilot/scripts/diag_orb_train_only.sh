#!/bin/bash
# Diagnosis only (post hoc, report only; the scoring part reads the reference poses): ORB-SLAM3 on the training frames only (what Method B gets); same executable, vocabulary and settings as the external runs
W=~/wp4v4p/outputs/diag_orb_train_only; mkdir -p $W; E=~/ext/ORB_SLAM3; export LD_LIBRARY_PATH=$E/lib:$E/Thirdparty/DBoW2/lib:$E/Thirdparty/g2o/lib:~/ext/pangolin_install/lib:$LD_LIBRARY_PATH
python3 - <<'PY'
import json, os; from pathlib import Path
H = Path.home() / "wp4v4p"
for s in ("fr1", "fr3"):
    t = json.load(open(H / "data/pkg" / s / (s + "_clean") / "train/transforms.json")); T = {os.path.basename(f["file_path"])[:-4] for f in t["frames"]}
    L = [l for l in open(H / "data/ext_seq" / s / "associations.txt") if l.split()[0] in T]
    open(H / "outputs/diag_orb_train_only" / (s + "_train_assoc.txt"), "w").writelines(L); d = [float(l.split()[0]) for l in L]
    print(s, "training frames", len(T), "associated", len(L), "median interval %.2f s" % sorted(b - a for a, b in zip(d, d[1:]))[len(d) // 2])
PY
run() { d=$W/$1_r$2; rm -rf $d; mkdir -p $d; cd $d; timeout 150 $E/Examples/RGB-D/rgbd_tum $E/Vocabulary/ORBvoc.txt ~/wp4v4p/data/ext_seq/$1/orbslam3_settings.yaml ~/wp4v4p/data/ext_seq/$1 $W/$1_train_assoc.txt > out.txt 2>&1; echo "exit $?" >> out.txt; }
(run fr1 1; run fr1 2; run fr1 3) & run fr3 1 & run fr3 2 & run fr3 3 & wait
ls $W/fr1_r1; tail -2 $W/fr1_r1/out.txt; grep -hcE "Fail to track|New map|Creation of new map" $W/*/out.txt | tr '\n' ' '
# ---- coverage of the training frames and error after one rigid alignment; the external runs (all frames) for comparison
~/miniforge3/envs/r3dgs-sfw/bin/python - <<'PY'
import json, re, numpy as np; from pathlib import Path
H = Path.home() / "wp4v4p"; W = H / "outputs/diag_orb_train_only"
def ref(s):
    z = np.load(H / "data/pkg" / s / (s + "_clean") / "train/X.npz", allow_pickle=False); return {round(float(Path(str(n)).stem), 4): X for n, X in zip(z["names"], z["X"])}
def rot(q):
    x, y, z, w = q / np.linalg.norm(q); return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
def read(p, ns):
    d = {}
    for l in open(p):
        if l.startswith("#") or not l.strip(): continue
        v = [float(x) for x in l.replace(",", " ").split()]; t = round(v[0] / 1e9 if ns else v[0], 4); T = np.eye(4); T[:3, :3] = rot(np.array(v[4:8])); T[:3, 3] = v[1:4]; d.setdefault(t, T)
    return d
ang = lambda R: np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))
def score(tr, G):
    ts = np.array(sorted(tr)); P, Q = [], []
    for t, X in G.items():
        i = np.argmin(abs(ts - t)); 
        if abs(ts[i] - t) < 2e-3: P.append(tr[ts[i]]); Q.append(X)
    if len(P) < 5: return len(P), None, None
    P, Q = np.array(P), np.array(Q); a, b = P[:, :3, 3], Q[:, :3, 3]; U, _, Vt = np.linalg.svd((b - b.mean(0)).T @ (a - a.mean(0))); R = U @ np.diag([1, 1, np.linalg.det(U @ Vt)]) @ Vt
    e = np.linalg.norm((a - a.mean(0)) @ R.T + b.mean(0) - b, axis=1) * 100; r = [ang(q[:3, :3].T @ R @ p[:3, :3]) for p, q in zip(P, Q)]; return len(P), np.sqrt((e ** 2).mean()), np.sqrt(np.mean(np.square(r)))
for s in ("fr1", "fr3"):
    G = ref(s)
    for r in (1, 2, 3):
        o = open(W / ("%s_r%d" % (s, r)) / "out.txt", errors="ignore").read(); c = score(read(W / ("%s_r%d" % (s, r)) / "CameraTrajectory_biggest_map.txt", True), G); maps = re.findall(r"There are (\d+) maps in the atlas", o)
        print("%s training frames only, run %d: poses for %3d / %d training frames (%.0f %%), aligned error %s cm %s deg, maps %s, track losses %d" % (s, r, c[0], len(G), 100 * c[0] / len(G), *("%.1f" % x if x is not None else "-" for x in c[1:]), maps[-1:] , len(re.findall("Fail to track", o))))
    for k in (4, 5, 6):
        d = H / "outputs/ext" / s / ("ext_orbslam3_k%d" % k) / "result"; c = score(read(d / "CameraTrajectory.txt", False), G); print("%s all frames, k%d:             poses for %3d / %d training frames (%.0f %%), aligned error %.1f cm %.1f deg" % (s, k, c[0], len(G), 100 * c[0] / len(G), *c[1:]))
PY
# ---- error of the external runs on Clean as placed, split into tracked and interpolated frames
~/miniforge3/envs/r3dgs-sfw/bin/python - <<'PY'
import json, numpy as np; from pathlib import Path
H = Path.home() / "wp4v4p"; O = H / "outputs"; key = lambda n: "/".join(str(n).split("/")[-2:])
def load(s, r):
    z = np.load(O / s / "runs" / r / "delivery/cameras_final.npz", allow_pickle=False); n = [key(x) for x in z["names"]]; o = np.argsort(n); return z["c2w_metric_cv"].astype(float)[o], [n[i] for i in o]
ang = lambda R: np.degrees(np.arccos(np.clip((np.trace(R, axis1=1, axis2=2) - 1) / 2, -1, 1))); rms = lambda x: float(np.sqrt((x ** 2).mean()))
for s in ("fr1", "fr3"):
    G, names = load(s, s + "_clean_k4_frozen"); t = np.array([float(Path(n).stem) for n in names])
    for k in (4, 5, 6):
        P, n = load(s, "%s_clean_k%d_ext" % (s, k)); assert n == names
        tr = np.array(sorted({round(float(l.split()[0]), 4) for l in open(O / "ext" / s / ("ext_orbslam3_k%d" % k) / "result/CameraTrajectory.txt") if l.strip() and not l.startswith("#")})); ok = np.array([abs(tr - x).min() < 2e-3 for x in t])
        c, r = np.linalg.norm(P[:, :3, 3] - G[:, :3, 3], axis=1) * 100, ang(np.einsum("nji,njk->nik", G[:, :3, :3], P[:, :3, :3]))
        print("%s k%d placed on Clean: all %5.1f cm %4.1f deg | tracked frames (%d) %4.1f cm %4.1f deg (median %.1f deg) | interpolated (%d) %s" % (s, k, rms(c), rms(r), ok.sum(), rms(c[ok]), rms(r[ok]), np.median(r[ok]), (~ok).sum(), "%.1f cm %.1f deg" % (rms(c[~ok]), rms(r[~ok])) if (~ok).any() else "-"))
PY
