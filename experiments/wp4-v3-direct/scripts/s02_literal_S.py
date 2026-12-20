"""s02 evidence for C1 finding 1: E3 literal A_S = X_0 inv(P_0) vs the rigidised A_S, against E4(c) (1e-9)."""
import json, sys, numpy as np
sys.path.insert(0, "/home/ryan/ws/vamr/wp4v3/code/wp4v3_bundle_20261216a/Towards_Robuster_3DGS")
sys.path.insert(0, "/home/ryan/ws/vamr/wp4v3/code/wp4v3_bundle_20261216a/Towards_Robuster_3DGS/tests")
from robust3dgs.v3 import exp1_math as m
import v3_common as c
out = {}
for run in ("fr1_pose_rot_7p34deg_k1_H", "fr3_pose_rot_4p44deg_k1_H", "fr1_clean_k1_H"):
    P, X, names, G = c.load_real(run)
    A_rig, info = m.estimate_S(P, X)
    A_lit = X[0] @ np.linalg.inv(P[0])
    R = A_lit[:3, :3]
    out[run] = {"literal_orthonormality_dev": float(np.abs(R.T @ R - np.eye(3)).max()),
                "rigid_minus_literal_max": info["dev_from_X0_invP0_max"],
                "E4c_rigid": m.invariance_check(A_rig, P, G), "E4c_literal": m.invariance_check(A_lit, P, G)}
print(json.dumps(out, indent=1))
