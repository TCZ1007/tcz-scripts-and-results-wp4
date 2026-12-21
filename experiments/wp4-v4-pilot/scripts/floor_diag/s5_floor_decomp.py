"""How much of the image-based trajectories' distance to the reference is a constant camera-frame (body-frame) offset
between the reference's camera frame and the image-consistent camera frame (dX fitted in s2b on the prep edges)?

For each trajectory P: errors against G (the reference) and against G dX (the reference moved into the image-consistent
camera frame), unaligned / SE(3)- / Sim(3)-aligned, rotation RMS, and the mean camera-frame offset E = G^-1 P.
Also the floor itself: G dX against G.

    python s5_floor_decomp.py fr1|fr3
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import fd_common as C  # noqa: E402


def ate(P, G, mode):
    a, b = P[:, :3, 3], G[:, :3, 3]
    if mode == "none":
        return float(np.sqrt(((a - b) ** 2).sum(1).mean()) * 100)
    ca, cb = a.mean(0), b.mean(0)
    A, Bc = a - ca, b - cb
    U, S, Vt = np.linalg.svd(A.T @ Bc)
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    s = (S * np.diag(D)).sum() / (A ** 2).sum() if mode == "sim3" else 1.0
    return float(np.sqrt(((s * A @ R.T + cb - b) ** 2).sum(1).mean()) * 100)


def rot_rms(P, G):
    E = C.inv(G) @ P
    return float(np.sqrt((C.rot_deg(E[:, :3, :3]) ** 2).mean()))


def cam_offset(P, G):
    E = C.inv(G) @ P
    w = C.so3_log(E[:, :3, :3])
    return {"mean_rotvec_deg": np.degrees(w.mean(0)).round(3).tolist(), "mean_trans_cam_cm": (E[:, :3, 3].mean(0) * 100).round(3).tolist()}


def evals(P, G):
    return {"centre_cm": ate(P, G, "none"), "se3_cm": ate(P, G, "se3"), "sim3_cm": ate(P, G, "sim3"), "rot_rms_deg": rot_rms(P, G)}


def main():
    scene = sys.argv[1]
    S = C.scene_info(scene)
    G = S["G"]
    hz = json.load(open(C.OUT / ("s2b_handeye_%s_prep.json" % scene)))["prep"]["gap+loops"]
    rv = np.radians(np.array(hz["rotation"]["handeye_rotvec_deg"]))
    from scipy.spatial.transform import Rotation

    dX = np.eye(4)
    dX[:3, :3] = Rotation.from_rotvec(rv).as_matrix()
    dX[:3, 3] = np.array(hz["translation, scale + lever arm (after dR)"]["lever_arm_cm"]) / 100.0
    dXr = np.eye(4); dXr[:3, :3] = dX[:3, :3]
    Gx, Gr = G @ dX, G @ dXr
    out = {"scene": scene, "dX": {"rot_deg": float(C.rot_deg(dX[:3, :3])), "rotvec_deg": hz["rotation"]["handeye_rotvec_deg"],
                                  "lever_arm_cm": hz["translation, scale + lever arm (after dR)"]["lever_arm_cm"]},
           "floor: G dX vs G": evals(Gx, G), "floor: G dR vs G": evals(Gr, G), "trajectories": {}}
    cands = {"B1 on Clean (prep)": C.OUT / ("Y1_%s_prep_k3.npz" % scene),
             "edges+loops no prior (prep)": C.OUT / ("Ye_%s_prep_k3.npz" % scene),
             "B1 on Clean (tcgt)": C.OUT / ("Y1_%s_tcgt_k3.npz" % scene),
             "edges+loops no prior (tcgt)": C.OUT / ("Ye_%s_tcgt_k3.npz" % scene),
             "round-3 Robust k3": C.ROOT / "outputs" / scene / "traj" / ("%s_clean_k3_robust" % scene) / "Y.npz",
             "NF final k3": C.ROOT / "outputs" / scene / "runs" / ("%s_clean_k3_nf" % scene) / "delivery/cameras_final.npz"}
    for nm, p in cands.items():
        if not p.exists():
            continue
        z = np.load(str(p), allow_pickle=False)
        P = np.asarray(z["Y"] if "Y" in z.files else z["c2w_metric_cv"], dtype=np.float64)
        out["trajectories"][nm] = {"vs G": evals(P, G), "vs G dR (rotation only)": evals(P, Gr), "vs G dX": evals(P, Gx),
                                   "camera-frame offset vs G": cam_offset(P, G)}
    json.dump(out, open(C.OUT / ("s5_floor_%s.json" % scene), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "trajectories"}, indent=1))
    for nm, r in out["trajectories"].items():
        print("%-30s" % nm, " | ".join("%s: c %.2f se3 %.2f sim3 %.2f rot %.2f" % (k, v["centre_cm"], v["se3_cm"], v["sim3_cm"], v["rot_rms_deg"])
                                        for k, v in r.items() if k.startswith("vs")), "| offset", r["camera-frame offset vs G"])


if __name__ == "__main__":
    main()
