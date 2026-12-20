"""shared loading for the loop / drift experiments (read-only on the project trees)."""
import json, math, sys, os
from pathlib import Path
import numpy as np

PROJ = Path(r"F:\ETH\Vision Algorithm\scripts-and-results\experiments")
ROOT = PROJ / "wp4-v4-pilot" / "data" / "tool"
BUNDLE = PROJ / "wp4-v3-direct" / "code" / "wp4v3_bundle_20261216d"
DIAG_OUT = PROJ / "wp4-v4-pilot" / "outputs"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(BUNDLE / "Towards_Robuster_3DGS"))
sys.path.insert(0, str(BUNDLE / "wp2gen"))
sys.path.insert(0, str(PROJ / "wp4-v4-pilot" / "scripts"))

CACHE = {"fr1": "c2692fe9aeec9c24ead207a474dad963a8fc678105611262d0ad8cbebd2ff5f3",
         "fr3": "ed8506754cbaf13152364f0993f09092a25f7feba33aab3d90e86c6a54c69a97"}
TRANS_CELL = {"fr1": "fr1_pose_trans_7p46cm", "fr3": "fr3_pose_trans_12p6cm"}
SCALE = {"fr1": {"L4": 1.62, "L5": 7.21}, "fr3": {"L4": 1.15, "L5": 5.1}}        # percent (docs/data.md section 7)
YAW = {"fr1": {"L4": 0.165, "L5": 0.683}, "fr3": {"L4": 0.0981, "L5": 0.406}}    # deg per metre


def load_scene(sc):
    nx = np.load(ROOT / f"data/pkg/{sc}/{sc}_clean/train/X.npz", allow_pickle=False)
    zh = np.load(ROOT / f"data/pkg/{sc}/{sc}_clean/score/heldout.npz", allow_pickle=False)
    meta = json.load(open(ROOT / f"outputs/match_cache_v3/{CACHE[sc]}/meta.json"))
    intr = meta["inputs"]["intrinsics"]
    K = np.array([[intr["fx"], 0, intr["cx"]], [0, intr["fy"], intr["cy"]], [0, 0, 1.0]])
    return {"X": np.asarray(nx["X"], dtype=np.float64), "names": [str(x) for x in nx["names"]],
            "ts": np.asarray(nx["timestamps"], dtype=np.float64), "G": np.asarray(zh["G_train"], dtype=np.float64), "K": K}


def load_cell_X(sc, cell):
    return np.asarray(np.load(ROOT / f"data/pkg/{sc}/{cell}/train/X.npz", allow_pickle=False)["X"], dtype=np.float64)


def stored_edges(sc, traj):
    e = np.load(ROOT / f"outputs/{sc}/traj/{traj}/edges_solve.npz", allow_pickle=False)
    return [(int(i), int(j), Z) for (i, j), acc, Z in zip(e["pairs"], e["accepted"], e["Z"]) if acc]


def stored_Y(sc, traj):
    return np.asarray(np.load(ROOT / f"outputs/{sc}/traj/{traj}/Y.npz", allow_pickle=False)["Y"], dtype=np.float64)


def make_inputs(sc, G, k=3):
    """all input pose sets X (dict name -> (n,4,4)); drift built with the project's generator v2_pert.perturb_poses."""
    import v2_pert as VP
    out = {"Clean": G.copy()}
    Xt = load_cell_X(sc, "%s_k%d" % (TRANS_CELL[sc], k))
    out["TransL5"] = Xt
    jit = Xt[:, :3, 3] - G[:, :3, 3]
    for lv in ("L4", "L5"):
        out["Scale" + lv] = VP.perturb_poses("drift_scale", SCALE[sc][lv], G)[0]
        out["Yaw" + lv] = VP.perturb_poses("drift_yaw", YAW[sc][lv], G)[0]
    for nm in ("ScaleL4", "YawL4"):
        Xc = out[nm].copy()
        Xc[:, :3, 3] += jit                      # drift + the pulled Translation L5 jitter of seed k (world frame)
        out[nm + "+TransL5"] = Xc
    return out
