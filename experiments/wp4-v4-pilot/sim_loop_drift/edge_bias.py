"""why is the edge-only trajectory worse with 'reproj' edges?  bias of the real edges against the reference, and
ATE of the edge-only solution after SE(3) / Sim(3) alignment (analysis with G)."""
import json
import numpy as np
from common import *
import fastpg as F
from exp1 import load_edges
import v2_common as V

out = {}
for sc in ("fr1", "fr3"):
    S = load_scene(sc); G = S["G"]
    for kind in ("kabsch", "reproj"):
        E = load_edges(sc, 3, kind)
        row = {}
        for gap in (1, 3, 10):
            Es = [(i, j, Z) for i, j, Z in E if j - i == gap]
            ii = np.array([e[0] for e in Es]); jj = np.array([e[1] for e in Es])
            Z = np.array([e[2] for e in Es])
            T = F.inv(G[jj]) @ G[ii]                         # true Z_{j<-i}
            err = F.se3_log(F.inv(Z) @ T)                    # E = Z^-1 T (R9), as (rho, phi)
            # translation of the camera centre motion expressed in frame i: c = -R^T t ; scale = <c_Z, c_T>/<c_T,c_T>
            cZ = -np.einsum("nji,nj->ni", Z[:, :3, :3], Z[:, :3, 3]); cT = -np.einsum("nji,nj->ni", T[:, :3, :3], T[:, :3, 3])
            sc_ = float((cZ * cT).sum() / (cT * cT).sum())
            row[gap] = {"n": len(Es), "mean_rho_cm": (err[:, :3].mean(0) * 100).round(3).tolist(), "sd_rho_cm": (err[:, :3].std(0) * 100).round(3).tolist(),
                        "mean_phi_deg": np.degrees(err[:, 3:].mean(0)).round(3).tolist(), "sd_phi_deg": np.degrees(err[:, 3:].std(0)).round(3).tolist(),
                        "rms_trans_cm": float(np.sqrt((np.linalg.norm(F.inv(Z) @ T, axis=(1,2))**0).mean())) if False else float(np.sqrt(((F.inv(Z) @ T)[:, :3, 3] ** 2).sum(1).mean()) * 100),
                        "rms_rot_deg": float(np.sqrt((F.rot_angle_deg((F.inv(Z) @ T)[:, :3, :3]) ** 2).mean())),
                        "centre_motion_scale": sc_, "mean_baseline_cm": float(np.linalg.norm(cT, axis=1).mean() * 100)}
        Y, rec = F.solve(G, E, priors=(), fixed=(0,), max_iters=100)
        c, R, t = V.umeyama(Y[:, :3, 3], G[:, :3, 3], with_scale=True)
        ate_sim = float(np.sqrt((((c * Y[:, :3, 3] @ R.T + t) - G[:, :3, 3]) ** 2).sum(1).mean()) * 100)
        c1, R1, t1 = V.umeyama(Y[:, :3, 3], G[:, :3, 3], with_scale=False)
        ate_se = float(np.sqrt((((Y[:, :3, 3] @ R1.T + t1) - G[:, :3, 3]) ** 2).sum(1).mean()) * 100)
        row["edge_only"] = {"end": rec["end_state"], "it": rec["iterations"], "unaligned_first_frame_anchor": F.metrics(Y, G),
                            "ATE_se3_cm": ate_se, "ATE_sim3_cm": ate_sim, "sim3_scale_Y_to_G": float(c)}
        out[f"{sc}|{kind}"] = row
        print(sc, kind, json.dumps(row, indent=None), flush=True)
json.dump(out, open(HERE / "out_edge_bias.json", "w"), indent=1)
