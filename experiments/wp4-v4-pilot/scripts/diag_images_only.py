#!/usr/bin/env python3
"""Rule 23.39 (post hoc, report only): does the repair of a real odometry need the whole video?  The fifth version (real_errors_v5.py) with the RGB-D odometry over the whole video as
its input, against the trajectory solved from the measurements between the training images alone (real_errors_v3.alone: no input pose, no bridge over video frames).  Both
start at the reference pose of the first training image.  Trajectories only, CPU.
  python -I diag_images_only.py <bundle> <processes> <jsonl>            jsonl: one line per recording; the table is printed at the end"""
import json
import statistics as st
import sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_errors_test as RT  # noqa: E402
import numpy as np  # noqa: E402

DT, RO, NR, K = RT.DT, RT.RO, RT.NR, 4
for _d in (NR / "seq").glob("*_*"):                               # the archives are deleted, the measurements are kept
    if _d.name.startswith(RT.OTHER):
        RO.REC.setdefault(_d.name, (_d.name, _d, 100 + sum(map(ord, _d.name))))


def stored():
    """recordings in the scope of the fifth version and its stored errors with the odometry"""
    out, d = {}, Path(__file__).resolve().parents[1] / "outputs/diagnostics"
    for f in ("real_errors_used_recordings", "real_errors_fourth"):
        for r in map(json.loads, open(d / (f + ".jsonl"))):
            if r["version"] == 5 and r["input"] == "rgbd" and r["scope"]:
                out[r["name"]] = r["e_new"]
    return out


def _one(name):
    import real_errors as RE
    import real_errors_v3 as R3
    import real_errors_v5 as R5
    F, _ = RO.half_turns()
    G, _ = RO.load(RO.folder(NR.parent / "odometry", name))
    X = np.load(NR.parent / "odometry/odo" / (name + ".npz"), allow_pickle=False)
    frames, X = int(X["frames"]), X["X"]
    (gap, loops), (bridged, _) = RT.measured(name, K), RT.measured(name, K, True)
    share = RT.shares(name, K, loops)
    _, _, W, g = R5.decide(X, bridged, loops, share)
    I, P, _ = R3.alone(len(G), gap, [q for q, s in zip(loops, share) if s > RE.MAJORITY])
    P = G[I[0]] @ F.inv(P[0]) @ P
    c, r = 100 * np.linalg.norm(X[:, :3, 3] - G[:, :3, 3], axis=1), F.rot_angle_deg(F.inv(G[:])[:, :3, :3] @ X[:, :3, :3])
    d = F.inv(F.inv(G[1:]) @ G[:-1]) @ F.inv(X[1:]) @ X[:-1]                                                     # one step between neighbouring training images
    return {"name": name, "k": K, "images": len(G), "video_pairs": frames, "with_pose": len(I), "bridges": len(bridged) - len(gap), "scope": bool(g["scope"]), "used": bool(g["used"]),
            "path_m": float(np.linalg.norm(np.diff(G[:, :3, 3], axis=0), axis=1).sum()), "input_within_1_sigma": int(((c < 5) & (r < 3)).sum()),
            "step_cm_deg": [float(100 * np.median(np.linalg.norm(d[:, :3, 3], axis=1))), float(np.median(F.rot_angle_deg(d[:, :3, :3])))],
            "e_all": DT._errors(W, G), "e_input": DT._errors(X[I], G[I]), "e_odometry": DT._errors(W[I], G[I]), "e_images_only": DT._errors(P, G[I])}


def table(rows):
    med = lambda R, q, i: st.median(r[q][i] for r in R)
    ok = lambda r: all(r["e_images_only"][i] <= r["e_odometry"][i] + 0.5 for i in (2, 3))
    f = lambda v: "%6.1f cm %5.2f deg (aligned %5.1f %5.2f)" % tuple(v)
    for r in sorted(rows, key=lambda r: (r["name"].startswith(("icl_", "rep_", "nui_")), r["name"] not in ("desk", "office"), r["name"])):
        print("%-36s %3d of %3d images, video %5d pairs, %5.1f m | input %s, %3d images within 5 cm and 3 deg, one step %.1f cm %.2f deg | with odometry %s | training images only %s%s%s" % (
            r["name"], r["with_pose"], r["images"], r["video_pairs"], r["path_m"], f(r["e_input"]), r["input_within_1_sigma"], *r["step_cm_deg"], f(r["e_odometry"]), f(r["e_images_only"]),
            ", %d bridges" % r["bridges"] if r["bridges"] else "", "" if ok(r) else "   WORSE"))
    for what, R in (("all", rows), ("real cameras", [r for r in rows if not r["name"].startswith(("icl_", "rep_", "nui_"))]), ("rendered", [r for r in rows if r["name"].startswith(("icl_", "rep_", "nui_"))])):
        print("%-12s %2d recordings | medians, aligned: input %.1f cm %.2f deg, with odometry %.2f cm %.2f deg, training images only %.2f cm %.2f deg | not aligned: %.1f %.2f, %.1f %.2f, %.1f %.2f | not worse in %d of %d | at least 90 %% of the images in %d | "
              "input within 5 cm and 3 deg: %.0f %% of the images (median), one step %.1f cm %.2f deg" % (
                  what, len(R), *(med(R, q, i) for q in ("e_input", "e_odometry", "e_images_only") for i in (2, 3)), *(med(R, q, i) for q in ("e_input", "e_odometry", "e_images_only") for i in (0, 1)), sum(map(ok, R)), len(R),
                  sum(r["with_pose"] >= 0.9 * r["images"] for r in R), st.median(100 * r["input_within_1_sigma"] / r["images"] for r in R), *(med(R, "step_cm_deg", i) for i in (0, 1))))
    a = sum(map(ok, rows)) >= 0.9 * len(rows)
    b = all(med(rows, "e_images_only", i) <= 1.2 * med(rows, "e_odometry", i) for i in (2, 3))
    c = all(r["with_pose"] >= 0.9 * r["images"] for r in rows)
    print("criteria a %s, b %s, c %s -> %s" % (a, b, c, "the training images are enough" if a and b and c else "the odometry contributes"))


if __name__ == "__main__":
    old, dst = stored(), Path(sys.argv[3])
    rows = [json.loads(l) for l in open(dst)] if dst.exists() else []
    todo = [n for n in old if n not in {r["name"] for r in rows}]
    print("%d recordings in scope, %d to do" % (len(old), len(todo)), flush=True)
    with get_context("spawn").Pool(int(sys.argv[2])) as pool, open(dst, "a") as fh:
        for r in pool.imap_unordered(_one, todo, chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            rows.append(r)
    print("largest difference to the stored errors of the fifth version: %.1e" % max(abs(a - b) for r in rows for a, b in zip(r["e_all"], old[r["name"]])))
    table(rows)
