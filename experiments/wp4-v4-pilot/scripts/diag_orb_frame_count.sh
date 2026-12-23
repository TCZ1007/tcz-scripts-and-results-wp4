#!/bin/bash
# Rule 23.26 (post hoc diagnosis, report only; the scoring part reads the reference poses): how many frames does ORB-SLAM3 need on the office scene?
# The 186 training frames plus 1, 3 or 7 evenly spaced frames between neighbours (about 2, 4, 8 times as many); same executable, vocabulary, settings.
W=~/wp4v4p/outputs/diag_orb_frame_count; S=~/wp4v4p/data/ext_seq/fr3; E=~/ext/ORB_SLAM3; mkdir -p $W
export LD_LIBRARY_PATH=$E/lib:$E/Thirdparty/DBoW2/lib:$E/Thirdparty/g2o/lib:~/ext/pangolin_install/lib:$LD_LIBRARY_PATH
[ "$1" = score ] || python3 - <<'PY'
import json, os; from pathlib import Path
H = Path.home() / "wp4v4p"; W = H / "outputs/diag_orb_frame_count"
T = {os.path.basename(f["file_path"])[:-4] for f in json.load(open(H / "data/pkg/fr3/fr3_clean/train/transforms.json"))["frames"]}
L = open(H / "data/ext_seq/fr3/associations.txt").readlines(); I = [i for i, l in enumerate(L) if l.split()[0] in T]; assert len(I) == len(T)
for f in (2, 4, 8):
    keep = set(I) | {int(round(a + (b - a) * j / f)) for a, b in zip(I, I[1:]) for j in range(1, f)}
    open(W / ("x%d_assoc.txt" % f), "w").writelines(L[i] for i in sorted(keep)); t = [float(L[i].split()[0]) for i in sorted(keep)]; g = sorted(b - a for a, b in zip(t, t[1:]))
    print("x%d: %d frames, interval median %.3f s, 95 %% %.3f s, largest %.3f s" % (f, len(t), g[len(g) // 2], g[int(0.95 * len(g))], g[-1]))
PY
run() { d=$W/$1_r$2; [ -e $d ] && { echo "refused: $d exists"; return; }; mkdir -p $d; cd $d; cut -d' ' -f1 /proc/loadavg > load.txt
  timeout 300 $E/Examples/RGB-D/rgbd_tum $E/Vocabulary/ORBvoc.txt $S/orbslam3_settings.yaml $S $W/$1_assoc.txt > out.txt 2>&1; echo "exit $?" >> out.txt; }
[ "$1" = score ] || for r in 1 2 3; do for v in x2 x4 x8; do run $v $r & done; wait; echo "$(date +%T) repeat $r finished"; done
~/miniforge3/envs/r3dgs-sfw/bin/python - <<'PY'
import json, re, numpy as np; from pathlib import Path
H = Path.home() / "wp4v4p"; O = H / "outputs"; W = O / "diag_orb_frame_count"; z = np.load(H / "data/pkg/fr3/fr3_clean/train/X.npz", allow_pickle=False)
G = {round(float(Path(str(n)).stem), 4): X for n, X in zip(z["names"], z["X"])}
def rot(q):
    x, y, z, w = q / np.linalg.norm(q); return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
def read(p, ns):
    d = {}
    for l in open(p):
        v = [float(x) for x in l.replace(",", " ").split()] if l.strip() and l[0] != "#" else []
        if len(v) == 8: T = np.eye(4); T[:3, :3] = rot(np.array(v[4:8])); T[:3, 3] = v[1:4]; d.setdefault(round(v[0] / 1e9 if ns else v[0], 4), T)
    return d
ang = lambda R: np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))); rms = lambda x: float(np.sqrt(np.mean(np.square(x))))
def score(tr):
    ts = np.array(sorted(tr)); m = [(tr[ts[i]], X) for t, X in G.items() for i in [np.argmin(abs(ts - t))] if abs(ts[i] - t) < 2e-3]
    P, Q = np.array([a for a, _ in m]), np.array([b for _, b in m]); a, b = P[:, :3, 3], Q[:, :3, 3]; U, _, V = np.linalg.svd((b - b.mean(0)).T @ (a - a.mean(0))); R = U @ np.diag([1, 1, np.linalg.det(U @ V)]) @ V
    return len(m), rms(np.linalg.norm((a - a.mean(0)) @ R.T + b.mean(0) - b, axis=1)) * 100, rms([ang(q[:3, :3].T @ R @ p[:3, :3]) for p, q in zip(P, Q)])
def one(d):
    o = open(d / "out.txt", errors="ignore").read(); n, c, r = score(read(d / "CameraTrajectory_biggest_map.txt", True)); maps = re.findall(r"There are (\d+) maps in the atlas", o); kf = [int(x) for x in re.findall(r"Map \d+ has (\d+) KFs", o)]
    return dict(run=d.name, tracked=n, cm=c, deg=r, maps=int(maps[-1]) if maps else None, keyframes=kf[-int(maps[-1]):] if maps else kf, track_losses=len(re.findall("Fail to track", o)), load=float(open(d / "load.txt").read()) if (d / "load.txt").exists() else None, exit=o.split("exit ")[-1].strip())
full = [one(d) for d in sorted((O / "diag_orb_baseline").glob("*_r*"))]
for k in (4, 5, 6): n, c, r = score(read(O / ("ext/fr3/ext_orbslam3_k%d/result/CameraTrajectory.txt" % k), False)); full.append(dict(run="experiment_k%d" % k, tracked=n, cm=c, deg=r))
sets = {"x1": [one(d) for d in sorted((O / "diag_orb_train_only").glob("fr3_r*"))], **{v: [one(d) for d in sorted(W.glob(v + "_r*"))] for v in ("x2", "x4", "x8")}, "all": full}
N = {"x1": len(open(O / "diag_orb_train_only/fr3_train_assoc.txt").readlines()), **{v: len(open(W / (v + "_assoc.txt")).readlines()) for v in ("x2", "x4", "x8")}, "all": len(open(H / "data/ext_seq/fr3/associations.txt").readlines())}
med = lambda v, q: float(np.median([x[q] for x in v])); lim = {q: 1.2 * med(full, q) for q in ("cm", "deg")}; res = {}
print("limits (1.2 times the median of the %d runs with all frames): %.2f cm, %.2f deg" % (len(full), lim["cm"], lim["deg"]))
for v, R in sets.items():
    ok = all(x["tracked"] == len(G) for x in R) and all(med(R, q) <= lim[q] for q in lim); res[v] = dict(frames=N[v], as_good_as_all=bool(ok), median_cm=med(R, "cm"), median_deg=med(R, "deg"), runs=R)
    print("%-3s %4d frames: %s | tracked %s of %d | centre %.2f cm (%.2f to %.2f) | rotation %.2f deg (%.2f to %.2f)" % (v, N[v], "AS GOOD" if ok else "worse  ", " ".join(str(x["tracked"]) for x in R), len(G), med(R, "cm"), min(x["cm"] for x in R), max(x["cm"] for x in R), med(R, "deg"), min(x["deg"] for x in R), max(x["deg"] for x in R)))
    if v in ("x1", "x2", "x4", "x8"):
        for x in R: print("      %s: exit %s, load %s, maps %s, keyframes %s, track losses %d, %.2f cm, %.2f deg" % (x["run"], x["exit"], x["load"], x["maps"], x["keyframes"], x["track_losses"], x["cm"], x["deg"]))
json.dump(dict(limits=lim, n_train=len(G), sets=res), open(W / "result.json", "w"), indent=1)
PY
