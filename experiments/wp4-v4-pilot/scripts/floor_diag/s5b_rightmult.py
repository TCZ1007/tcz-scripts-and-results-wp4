"""Image-only trajectory P (anchored at frame 0): compare P dX^-1 with G after a rigid (or similarity) LEFT alignment.
If the image-consistent camera frame is G dX, then P dX^-1 = T G for one rigid T, so the aligned errors should drop.
    python s5b_rightmult.py fr1|fr3
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import fd_common as C
from scipy.spatial.transform import Rotation


def align(P, G, scale):
    a, b = P[:, :3, 3], G[:, :3, 3]
    ca, cb = a.mean(0), b.mean(0)
    A, Bc = a - ca, b - cb
    U, S, Vt = np.linalg.svd(A.T @ Bc)
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    s = (S * np.diag(D)).sum() / (A ** 2).sum() if scale else 1.0
    Q = P.copy()
    Q[:, :3, 3] = s * A @ R.T + cb
    Q[:, :3, :3] = R @ P[:, :3, :3]
    return Q, s


def errs(P, G, scale):
    Q, s = align(P, G, scale)
    E = C.inv(G) @ Q
    return {"centre_cm": float(np.sqrt((np.linalg.norm(Q[:, :3, 3] - G[:, :3, 3], axis=1) ** 2).mean()) * 100),
            "rot_rms_deg": float(np.sqrt((C.rot_deg(E[:, :3, :3]) ** 2).mean())), "scale": float(s)}


scene = sys.argv[1]
S = C.scene_info(scene)
G = S["G"]
hz = json.load(open(C.OUT / ("s2b_handeye_%s_prep.json" % scene)))["prep"]["gap+loops"]
dX = np.eye(4)
dX[:3, :3] = Rotation.from_rotvec(np.radians(hz["rotation"]["handeye_rotvec_deg"])).as_matrix()
dX[:3, 3] = np.array(hz["translation, scale + lever arm (after dR)"]["lever_arm_cm"]) / 100.0
dXr = np.eye(4); dXr[:3, :3] = dX[:3, :3]
out = {}
for v in ("prep", "tcgt", "ros_raw" if scene == "fr1" else "ros"):
    p = C.OUT / ("Ye_%s_%s_k3.npz" % (scene, v))
    if not p.exists():
        continue
    P = np.load(str(p))["Y"]
    r = {}
    for nm, M in (("P", np.eye(4)), ("P dR^-1", C.inv(dXr)), ("P dX^-1", C.inv(dX))):
        Pm = P @ M
        r[nm] = {"se3": errs(Pm, G, False), "sim3": errs(Pm, G, True)}
    out[v] = r
    print("==", scene, v)
    for nm, x in r.items():
        print("  %-8s SE3: centre %.2f cm rot %.2f deg | Sim3: centre %.2f cm rot %.2f deg scale %.4f" % (
            nm, x["se3"]["centre_cm"], x["se3"]["rot_rms_deg"], x["sim3"]["centre_cm"], x["sim3"]["rot_rms_deg"], x["sim3"]["scale"]))
json.dump(out, open(C.OUT / ("s5b_%s.json" % scene), "w"), indent=1)
