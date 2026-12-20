import numpy as np, json, sys
from pathlib import Path
ROOT = Path(r"F:\ETH\Vision Algorithm\scripts-and-results\experiments\wp4-v4-pilot\data\tool")
for sc in ("fr1","fr3"):
    nx = np.load(ROOT/f"data/pkg/{sc}/{sc}_clean/train/X.npz")
    print(sc, {k: nx[k].shape for k in nx.files}, nx["timestamps"][:3], np.median(np.diff(nx["timestamps"].astype(float))))
    zh = np.load(ROOT/f"data/pkg/{sc}/{sc}_clean/score/heldout.npz")
    print({k: zh[k].shape for k in zh.files})
    G = zh["G_train"]; X = nx["X"]
    print("X==G max", np.abs(X-G).max())
    C = G[:,:3,3]; s = np.linalg.norm(np.diff(C,axis=0),axis=1)
    print("path length", s.sum(), "extent", C.max(0)-C.min(0), "start-end dist", np.linalg.norm(C[0]-C[-1]))
    for k in (3,):
        td = ROOT/f"outputs/{sc}/traj/{sc}_clean_k{k}_robust"
        print(sorted(p.name for p in td.iterdir()))
        print(json.load(open(td/"psolve_meta.json")))
        e = np.load(td/"edges_solve.npz")
        print({k_: e[k_].shape for k_ in e.files}, e["accepted"].sum())
    man = json.load(open(ROOT/f"data/pkg/{sc}/frames_train/POOL_MANIFEST.json"))
    print(list(man.keys()), man["frames"][0])
