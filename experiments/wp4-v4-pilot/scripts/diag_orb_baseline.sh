#!/bin/bash
# Rule 23.23 (post hoc diagnosis, the scoring part reads the reference poses): does the virtual stereo baseline of the office settings matter?
# used = 0.07732 (value of TUM1.yaml, written into both scenes by mistake), official = 0.0747 (TUM3.yaml); same sequence, executable, vocabulary.
W=~/wp4v4p/outputs/diag_orb_baseline; S=~/wp4v4p/data/ext_seq/fr3; E=~/ext/ORB_SLAM3; mkdir -p $W
export LD_LIBRARY_PATH=$E/lib:$E/Thirdparty/DBoW2/lib:$E/Thirdparty/g2o/lib:~/ext/pangolin_install/lib:$LD_LIBRARY_PATH
cp $S/orbslam3_settings.yaml $W/used.yaml; sed 's/^Stereo.b: 0.07732$/Stereo.b: 0.0747/' $W/used.yaml > $W/official.yaml
diff $W/used.yaml $W/official.yaml; [ "$(diff $W/used.yaml $W/official.yaml | grep -c '^>')" = 1 ] || { echo "settings do not differ in exactly one line"; exit 1; }
run() { d=$W/$1_r$2; [ -e $d ] && { echo "refused: $d exists"; return; }; mkdir -p $d; cd $d; cut -d' ' -f1 /proc/loadavg > load.txt
  timeout 300 $E/Examples/RGB-D/rgbd_tum $E/Vocabulary/ORBvoc.txt $W/$1.yaml $S $S/associations.txt > out.txt 2>&1; echo "exit $?" >> out.txt; }
[ "$1" = score ] || for r in "1 2" "3 4" "5 6"; do for i in $r; do run used $i & run official $i & done; wait; echo "$(date +%T) runs $r finished"; done
~/miniforge3/envs/r3dgs-sfw/bin/python - <<'PY'
import json, re, numpy as np; from pathlib import Path
H = Path.home() / "wp4v4p"; W = H / "outputs/diag_orb_baseline"; z = np.load(H / "data/pkg/fr3/fr3_clean/train/X.npz", allow_pickle=False)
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
res = {}
for v in ("used", "official"):
    for d in sorted(W.glob(v + "_r*")):
        o = open(d / "out.txt", errors="ignore").read(); n, c, r = score(read(d / "CameraTrajectory_biggest_map.txt", True)); maps = [int(x) for x in re.findall(r"There are (\d+) maps in the atlas", o)]; kf = re.findall(r"Map \d+ has (\d+) KFs", o)
        res.setdefault(v, []).append(dict(run=d.name, frames=n, cm=c, deg=r, maps=maps[-1] if maps else None, keyframes=int(kf[-1]) if kf else None, load=float(open(d / "load.txt").read()), exit=o.split("exit ")[-1].strip()))
        print("%-12s exit %s, load %4.1f, maps %s, keyframes %s, training frames %d / %d, centre %.3f cm, rotation %.3f deg" % (d.name, res[v][-1]["exit"], res[v][-1]["load"], res[v][-1]["maps"], res[v][-1]["keyframes"], n, len(G), c, r))
for k in (4, 5, 6): print("experiment k%d: training frames %d, centre %.3f cm, rotation %.3f deg" % (k, *score(read(H / ("outputs/ext/fr3/ext_orbslam3_k%d/result/CameraTrajectory.txt" % k), False))))
ok = all(x["maps"] == 1 and x["frames"] == len(G) for v in res.values() for x in v)
for q in ("cm", "deg"):
    a, b = [np.array([x[q] for x in res[v]]) for v in ("used", "official")]; d, w = float(np.median(b) - np.median(a)), float(max(np.ptp(a), np.ptp(b))); ok &= abs(d) <= w
    print("%s: median used %.3f (%.3f to %.3f), official %.3f (%.3f to %.3f), difference %+.3f, range within one setting %.3f" % (q, np.median(a), a.min(), a.max(), np.median(b), b.min(), b.max(), d, w))
print("RULE 23.23:", "no influence" if ok else "INFLUENCE, office runs are to be redone with the official value"); json.dump(dict(runs=res, n_train=len(G), no_influence=bool(ok)), open(W / "result.json", "w"), indent=1)
PY
