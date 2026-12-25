#!/usr/bin/env python3
"""Diagnostic, post hoc, report only: how accurate are the poses the maps were trained with, Method B against ORB-SLAM3?  Reads stored poses, trains and scores nothing.

1. Main experiment: input and Method B (e1h; e1s where the poses are the same) on each pose error at L4 and L5, and the ORB-SLAM3 trajectory placed on Clean.
2. Real RGB-D odometry (rule 23.33): input, Method B, Method B with the additions, and the same ORB-SLAM3 trajectories in three placements: fitted to the accurate poses (as scored on
   Clean), started at the pose of the first image like the odometry, and fitted to the odometry (the placement rule of the main experiment: the given poses are the frame of the map).
Errors over the training images against the motion capture, as they are; "one alignment" is world and fixed camera tilt of rule 23.38.
Inside WSL with the bundle environment:   python scripts/diag_pose_accuracy.py <folder with data/pkg and realdrift>"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_score as AS  # noqa: E402

W = Path(sys.argv[1]).expanduser()
AMP = {"fr1": dict(r5="7p34", t5="7p46", r4="1p8", t4="1p74", y4="0p165", y5="0p683", d4="1p98", d5="8p37"),
       "fr3": dict(r5="4p44", t5="12p6", r4="1p04", t4="2p93", y4="0p0981", y5="0p406", d4="3p25", d5="13p6")}
CELLS = [("rotation L5", "pose_rot_{r5}deg"), ("translation L5", "pose_trans_{t5}cm"), ("mixed L5", "pose_rot_{r5}deg__pose_trans_{t5}cm"),
         ("rotation L4", "pose_rot_{r4}deg"), ("translation L4", "pose_trans_{t4}cm"), ("mixed L4", "pose_rot_{r4}deg__pose_trans_{t4}cm"),
         ("heading drift L4", "drift_yaw_{y4}degpm"), ("heading drift L5", "drift_yaw_{y5}degpm"), ("translation drift L4", "drift_trans_{d4}cm"), ("translation drift L5", "drift_trans_{d5}cm")]


def umeyama(P, G):
    a, b = P[:, :3, 3], G[:, :3, 3]
    U, _, Vt = np.linalg.svd((b - b.mean(0)).T @ (a - a.mean(0)))
    A = np.eye(4)
    A[:3, :3] = U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt
    A[:3, 3] = b.mean(0) - A[:3, :3] @ a.mean(0)
    return A @ P


def numbers(P, G):
    r = AS.Rotation.from_matrix(np.einsum("nji,njk->nik", G[:, :3, :3], P[:, :3, :3])).magnitude()
    d = np.linalg.norm(P[:, :3, 3] - G[:, :3, 3], axis=1)
    A, B = AS.fit(P, G, True)
    return AS.errors(P, G) + [100 * np.sqrt((d ** 2).mean()), np.degrees(np.sqrt((r ** 2).mean()))] + AS.errors(A @ P @ B, G) + [np.degrees(AS.Rotation.from_matrix(B[:3, :3]).magnitude())]


def show(what, rows):
    print("  %-52s median %6.1f cm %5.2f deg | RMS %6.1f cm %5.2f deg | one alignment, median %5.1f cm %5.2f deg, tilt %.2f deg%s" % (
        what, *np.median(np.array(rows), axis=0), " | median of %d seeds" % len(rows) if len(rows) > 1 else ""))


for s, name in (("fr1", "desk"), ("fr3", "office")):
    pkg = W / "data/pkg" / s
    z = np.load(pkg / ("%s_clean" % s) / "train/X.npz", allow_pickle=False)
    G, names = np.asarray(z["X"], np.float64), [str(q) for q in z["names"]]

    def poses(folder):
        P, n = AS.trained_poses(folder / "train")
        assert n == names
        return P

    orb = [poses(pkg / ("%s_clean_k%d_ext" % (s, k))) for k in (4, 5, 6)]
    print("%s, %d training images\n main experiment" % (name, len(G)))
    show("ORB-SLAM3 on Clean", [numbers(P, G) for P in orb])
    for what, c in CELLS:
        c, X, Y, used = c.format(**AMP[s]), [], [], set()
        for k in (4, 5, 6):
            q = next(q for q in ("e1h", "e1s") if (pkg / ("%s_%s_k%d_%s" % (s, c, k, q))).exists())
            used.add(q)
            Y.append(numbers(poses(pkg / ("%s_%s_k%d_%s" % (s, c, k, q))), G))
            X.append(numbers(poses(next(f for f in (pkg / ("%s_%s_k%d" % (s, c, k)), pkg / ("%s_%s" % (s, c))) if f.exists())), G))
        show("%s, input" % what, X)
        show("%s, Method B (%s)" % (what, ", ".join(sorted(used))), Y)
    o = np.load(W / "realdrift/gpu/poses" / ("%s_rgbd_v2.npz" % name), allow_pickle=False)
    print(" real RGB-D odometry, k4")
    for q, what in (("X", "input"), ("Y", "Method B"), ("W", "Method B with the additions")):
        show(what, [numbers(o[q].astype(np.float64), G)])
    X = o["X"].astype(np.float64)
    for i, P in enumerate(orb):
        show("ORB-SLAM3 k%d, fitted to the accurate poses" % (i + 4), [numbers(P, G)])
        show("ORB-SLAM3 k%d, started at the first image" % (i + 4), [numbers(G[0] @ np.linalg.inv(P[0]) @ P, G)])
        show("ORB-SLAM3 k%d, fitted to the odometry" % (i + 4), [numbers(umeyama(P, X), G)])
