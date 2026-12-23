#!/usr/bin/env python3
"""Rule 23.22 (post hoc, written before any download): independent test of Method B's thresholds on nine TUM sequences that no
earlier step has used.  Decisions and trajectories only: CPU, no training, no rendering.

Every step is the final experiment's own code (code bundle r), called unchanged:
  association, undistortion   wp2gen/s03_10_prepare_scene.py, tum_lib.py      pose errors   wp2gen/v2_pert.perturb_poses
  matches, edges, loops       v3/match_v3.build, v4p/edges.py                 decision      audit_methodB_clean.decide (arrays only)

  python -I threshold_new_scenes.py <bundle> list    <raw sequence> <out> [step]          choose the training frames
  python -I threshold_new_scenes.py <bundle> prep    <raw sequence> <out> <fr1|fr2|fr3>   images, depth, reference poses
  python -I threshold_new_scenes.py <bundle> match   <out> <name> <scene id>              gap matches and loop matches
  python -I threshold_new_scenes.py <bundle> decide  <out> <name> <scene id> <k>          16 inputs -> decide_k<k>.jsonl
  python -I threshold_new_scenes.py <bundle> control <out> <stored package> <stored e1s folder> <k>
  python -I threshold_new_scenes.py <bundle> summary <root> <json> <name> ...             pass / fail by the written criteria
-I: the archives come from the internet, so Python must not import anything from their folders."""
import json
import math
import os
import re
import sys
from pathlib import Path

BUNDLE = Path(sys.argv[1])
sys.path[:0] = [str(BUNDLE / "Towards_Robuster_3DGS"), str(BUNDLE / "wp2gen"), str(Path(__file__).resolve().parent)]
sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

ENTROPY = 20261223
KIND_ID = {"pose_rot": 1, "pose_trans": 2, "drift_trans": 3}
TARGET = 290
MIN_FRAMES = 200
CAL = {"fr1": ((517.3, 516.5, 318.6, 255.3), (0.2624, -0.9531, -0.0054, 0.0026, 1.1633)),        # TUM file_formats page
       "fr2": ((520.9, 521.0, 325.1, 249.7), (0.2312, -0.7849, -0.0033, -0.0001, 0.9172)),
       "fr3": ((535.4, 539.2, 320.1, 247.6), None)}
# the smaller of the two scenes' values at the same level (table in 23.3)
SIZE = {"pose_rot": (0.241, 1.04, 4.44), "pose_trans": (0.406, 1.74, 7.46), "drift_yaw": (0.0237, 0.0981, 0.406),
        "drift_trans": (0.461, 1.98, 8.37)}
CONDS = {"rotation jitter": ("pose_rot",), "position jitter": ("pose_trans",), "mixed jitter": ("pose_rot", "pose_trans"),
         "heading drift": ("drift_yaw",), "translation drift": ("drift_trans",)}
WANT = {"rotation jitter": "corrects jitter", "position jitter": "corrects jitter", "mixed jitter": "corrects jitter",
        "heading drift": "corrects drift", "translation drift": "corrects drift"}
HURT = {"rotation jitter": ("rot",), "position jitter": ("pos",), "mixed jitter": ("pos", "rot"), "heading drift": ("pos", "rot"),
        "translation drift": ("pos",)}
NAME = re.compile(r"^(rgb|depth)/\d+\.\d+\.png$")


def cmd_list(raw, out, step=None):
    import s03_10_prepare_scene as P2
    raw, out = Path(raw), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    frames, rgb, dep, gt, counts = P2.associate(str(raw))
    n = int(step) if step else max(1, math.ceil(len(frames) / TARGET))
    sel = []
    for i, f in enumerate(frames[::n]):
        r, d = rgb[f["i_rgb"]][2][0], dep[f["i_dep"]][2][0]
        if not (NAME.match(r) and NAME.match(d)):
            raise SystemExit("unexpected file name %r / %r" % (r, d))
        sel.append({"i": i, "train": i % 8 not in (0, 4), "rgb": r, "depth": d, "t": rgb[f["i_rgb"]][0], "dt_gt": f["dt_gt"],
                    "c2w": P2.pose_of(gt[f["i_gt"]]).tolist()})
    tr = [s for s in sel if s["train"]]
    (out / "selection.json").write_text(json.dumps({"sequence": raw.name, "step": n, "selected": len(sel), "training": len(tr), "counts": counts, "frames": sel}))
    (out / "members.txt").write_text("".join("%s/%s\n" % (raw.name, s[k]) for s in tr for k in ("rgb", "depth")))
    print("%s: %d associated frames, every %d -> %d selected, %d for training" % (raw.name, len(frames), n, len(sel), len(tr)))
    if len(sel) < MIN_FRAMES:
        raise SystemExit("fewer than %d frames selected: sequence not usable (23.22)" % MIN_FRAMES)


def cmd_prep(raw, out, cam):
    sys.path.insert(0, os.environ["THR_CV5"])          # work package 2 undistorted desk with OpenCV 5.1.0; 4.10.0 rounds the interpolation differently
    import cv2
    if cv2.__version__ != "5.1.0":
        raise SystemExit("prep needs OpenCV 5.1.0, not %s" % cv2.__version__)
    import s03_10_prepare_scene as P2
    import v2_common as V
    from robust3dgs.v3 import proto as PR
    raw, out = Path(raw), Path(out)
    S = json.loads((out / "selection.json").read_text())
    tr = [s for s in S["frames"] if s["train"]]
    (fx, fy, cx, cy), D = CAL[cam]
    par = None
    intr = {"fx": fx, "fy": fy, "cx": cx, "cy": cy, "w": 640, "h": 480}
    if D is not None:
        V.FR1_K, V.FR1_D = CAL[cam]                    # undist_params() reads these two constants
        par = P2.undist_params()
        intr = par["intr"]
    pool, pkg = out / "pool", out / "pkg"
    for d in (pool / "rgb", pool / "depth", pkg):
        d.mkdir(parents=True)
    rows = []
    for s in tr:
        a, b = cv2.imread(str(raw / s["rgb"]), cv2.IMREAD_UNCHANGED), cv2.imread(str(raw / s["depth"]), cv2.IMREAD_UNCHANGED)
        if a is None or a.dtype != np.uint8 or a.shape != (480, 640, 3) or b is None or b.dtype != np.uint16 or b.shape != (480, 640):
            raise SystemExit("unexpected image %s / %s" % (s["rgb"], s["depth"]))
        for k, img, near in (("rgb", a, False), ("depth", b, True)):
            if par is None:
                (pool / s[k]).write_bytes((raw / s[k]).read_bytes())
            elif not cv2.imwrite(str(pool / s[k]), P2.undistort(img, par, near)):
                raise SystemExit("cannot write %s" % s[k])
        rows.append({"rgb": s["rgb"], "depth": s["depth"], "rgb_sha256": PR.sha256_file(pool / s["rgb"]), "depth_sha256": PR.sha256_file(pool / s["depth"])})
    (pool / "POOL_MANIFEST.json").write_text(json.dumps({"n": len(rows), "frames": rows}))
    np.savez(str(pkg / "X.npz"), X=np.array([s["c2w"] for s in tr], dtype=np.float64), names=np.array([s["rgb"] for s in tr]))
    (pkg / "transforms.json").write_text(json.dumps({"fl_x": intr["fx"], "fl_y": intr["fy"], "cx": intr["cx"], "cy": intr["cy"], "w": intr["w"], "h": intr["h"]}))
    print("%s: %d training images, %d x %d, f %.1f / %.1f" % (S["sequence"], len(rows), intr["w"], intr["h"], intr["fx"], intr["fy"]))


def package(out, name, sid):
    from robust3dgs.v3 import proto as PR
    from robust3dgs.v4p import solve_v4p as S4
    PR.SCENE_ID[name] = int(sid)                       # seeds the random streams only
    X, names, dnames, intr, K = S4._package(Path(out) / "pkg", Path(out) / "pool")
    return X, names, dnames, intr, K, int(sid)


def cmd_match(out, name, sid):
    import cv2
    from robust3dgs.v3 import match_v3 as MV
    from robust3dgs.v4p import edges as ED
    cv2.setNumThreads(int(os.environ.get("OMP_NUM_THREADS", "2")))
    out = Path(out)
    X, names, dnames, intr, K, sid = package(out, name, sid)
    (out / "gap").mkdir()
    MV.build(out / "pkg", out / "pool", name, out / "gap")
    arrays = ED.loop_match(names, out / "pool", dnames, K, intr["w"], intr["h"], sid, log=lambda *_: None)
    np.savez(str(out / "loop_matches.npz"), **arrays)
    print("%s: %d loop candidates" % (name, len(arrays["pairs"])))


def edges_of(out, K, sid, k, n):
    from robust3dgs.v4p import edges as ED
    z = np.load(str(Path(out) / "gap/matches.npz"), allow_pickle=False)
    zl = np.load(str(Path(out) / "loop_matches.npz"), allow_pickle=False)
    zl = {x: zl[x] for x in zl.files}
    _, rep, info = ED.gap_edges(z, K, sid, k)
    loops, summ = ED.loop_edges(zl, rep, K, sid, k, n)
    return ED.as_list(rep), [(i, j, loops[(i, j)]) for i, j in ED.edge_order(loops)], info, summ


def err(Y, ref):
    from robust3dgs.v4p import fastpg as F
    a = F.rot_angle_deg(np.transpose(ref[:, :3, :3], (0, 2, 1)) @ Y[:, :3, :3])
    d = 100 * np.linalg.norm(Y[:, :3, 3] - ref[:, :3, 3], axis=1)
    return {"pos": float(np.sqrt((d ** 2).mean())), "rot": float(np.sqrt((a ** 2).mean()))}


def cmd_decide(out, name, sid, k):
    import v2_pert as VP
    from audit_methodB_clean import decide
    out, k = Path(out), int(k)
    X0, names, dnames, intr, K, sid = package(out, name, sid)
    n = len(X0)
    gap, loops, info, summ = edges_of(out, K, sid, k, n)
    np.savez(str(out / ("edges_k%d.npz" % k)), gap_pairs=np.array([e[:2] for e in gap]), gap_Z=np.array([e[2] for e in gap]),
             loop_pairs=np.array([e[:2] for e in loops]).reshape(-1, 2), loop_Z=np.array([e[2] for e in loops]).reshape(-1, 4, 4))
    path = float(np.linalg.norm(np.diff(X0[:, :3, 3], axis=0), axis=1).sum())
    head = {"name": name, "k": k, "frames": n, "path_m": path, "gap_edges": len(gap), "gap1_edges": sum(j - i == 1 for i, j, _ in gap), "loops": len(loops)}
    z = {q: np.random.default_rng(np.random.SeedSequence([ENTROPY, sid, KIND_ID[q], k])).standard_normal((n, 3)) for q in KIND_ID}
    with open(out / ("decide_k%d.jsonl" % k), "w") as fh:
        for cond, lev in [("clean", 0)] + [(c, l) for c in CONDS for l in (3, 4, 5)]:
            X = X0.copy()
            for q in (CONDS[cond] if lev else ()):
                X, _ = VP.perturb_poses(q, SIZE[q][lev - 3], X, z.get(q))
            dec, Y, r = decide(X, gap, loops)
            fh.write(json.dumps(dict(head, cond=cond, level=lev, decision=dec, unchanged=bool(np.array_equal(Y, X)), before=err(X, X0), after=err(Y, X0), **r)) + "\n")
            fh.flush()
    print("%s k%d: %d gap edges, %d loops, done" % (name, k, len(gap), len(loops)))


def cmd_control(out, pkg, stored, k):
    """desk and office again from the raw recordings: images, edges and the output on Clean must equal the final experiment"""
    out, pkg, stored = Path(out), Path(pkg), Path(stored)
    a = json.loads((out / "pool/POOL_MANIFEST.json").read_text())["frames"]
    pm = [p for p in (pkg / "../pool", pkg.parent / "frames_train", pkg.parent.parent / "frames_train", pkg / "../../frames_train") if (p / "POOL_MANIFEST.json").exists()]
    b = {f["rgb"]: f for f in json.loads((pm[0] / "POOL_MANIFEST.json").read_text())["frames"]}
    same_img = len(a) == len(b) and all(f["rgb"] in b and b[f["rgb"]]["rgb_sha256"] == f["rgb_sha256"] and b[f["rgb"]]["depth_sha256"] == f["depth_sha256"] for f in a)
    X = np.load(out / "pkg/X.npz")["X"]
    Xs = np.load(pkg / "X.npz")["X"].astype(float)
    z, zs = np.load(out / ("edges_k%s.npz" % k)), np.load(stored / "edges_v4p.npz")
    same_edges = {q: bool(z[q].shape == zs[q].shape and np.array_equal(z[q], zs[q])) for q in ("gap_pairs", "gap_Z")}
    o, os_ = [np.lexsort((p[:, 1], p[:, 0])) for p in (z["loop_pairs"], zs["loop_pairs"])]
    same_edges["loops"] = bool(len(o) == len(os_) and np.array_equal(z["loop_pairs"][o], zs["loop_pairs"][os_]) and np.array_equal(z["loop_Z"][o], zs["loop_Z"][os_]))
    rows = [json.loads(l) for l in open(out / ("decide_k%s.jsonl" % k))]
    rec = json.loads((stored / "solve_record.json").read_text())
    c = rows[0]
    print(json.dumps({"control": out.name, "k": int(k), "images_same": same_img, "poses_same": bool(np.array_equal(X, Xs)), "poses_max_diff": float(np.abs(X - Xs).max()), **same_edges,
                      "ratios_here": [c["ratio_trans"], c["ratio_rot"]], "ratios_stored": [rec["jitter_test"]["ratio_trans"], rec["jitter_test"]["ratio_rot"]],
                      "clean_unchanged_here": c["unchanged"], "clean_unchanged_stored": rec["Y_equals_X"]}))


def cmd_summary(root, dst, *names):
    R = []
    for n in names:
        for f in sorted((Path(root) / n).glob("decide_k*.jsonl")):
            R += [json.loads(l) for l in open(f)]
    out = {"rule": "23.22", "sequences": {}}
    for n in names:
        Q = [r for r in R if r["name"] == n]
        cl = [r for r in Q if r["cond"] == "clean"]
        enough = all(r["loops"] >= 10 for r in cl)
        s = {"frames": cl[0]["frames"], "path_m": cl[0]["path_m"], "loops": [r["loops"] for r in cl], "gap1_edges": [r["gap1_edges"] for r in cl],
             "clean_unchanged": sum(r["unchanged"] for r in cl), "clean_decisions": [r["decision"] for r in cl],
             "clean_ratio_trans": [r["ratio_trans"] for r in cl], "clean_ratio_rot": [r["ratio_rot"] for r in cl],
             "clean_w_deg": [r.get("w_deg") for r in cl], "clean_v_cm": [r.get("v_cm") for r in cl], "clean_after": [r["after"] for r in cl],
             "enough_loops": enough, "passes_1": len(cl) == 3 and all(r["unchanged"] for r in cl), "levels": {}}
        for c in CONDS:
            for l in (3, 4, 5):
                q = [r for r in Q if r["cond"] == c and r["level"] == l]
                s["levels"]["%s L%d" % (c, l)] = {
                    "right_branch": sum(r["decision"] == WANT[c] for r in q), "better": sum(all(r["after"][h] < r["before"][h] for h in HURT[c]) for r in q),
                    "worse": sum(any(r["after"][h] > r["before"][h] * (1 + 1e-9) for h in HURT[c]) for r in q), "of": len(q), "decisions": [r["decision"] for r in q],
                    "before": {h: float(np.median([r["before"][h] for r in q])) for h in ("pos", "rot")}, "after": {h: float(np.median([r["after"][h] for r in q])) for h in ("pos", "rot")}}
        s["passes_2"] = all(v["right_branch"] == v["of"] == v["better"] == 3 for c, v in s["levels"].items() if c.endswith("L5") and (enough or "drift" not in c))
        out["sequences"][n] = s
    out["passes_1"] = [n for n in names if out["sequences"][n]["passes_1"]]
    out["passes_2"] = [n for n in names if out["sequences"][n]["passes_2"]]
    Path(dst).write_text(json.dumps(out, indent=1))
    f = lambda v: "/".join("-" if x is None else "%.2f" % x for x in v)
    print("%-28s %6s %6s %12s  %-14s %-16s %-16s %-16s %-16s %s" % ("sequence", "frames", "path", "loops", "clean same", "ratio pos", "ratio rot", "fitted deg", "fitted cm", "pass 1 / 2"))
    for n, s in out["sequences"].items():
        print("%-28s %6d %5.1fm %12s  %d of 3         %-16s %-16s %-16s %-16s %s / %s" % (n, s["frames"], s["path_m"], "/".join(map(str, s["loops"])), s["clean_unchanged"],
              f(s["clean_ratio_trans"]), f(s["clean_ratio_rot"]), f(s["clean_w_deg"]), f(s["clean_v_cm"]), "yes" if s["passes_1"] else "NO", "yes" if s["passes_2"] else "NO"))
    for l in (3, 4, 5):
        for c in CONDS:
            v = [s["levels"]["%s L%d" % (c, l)] for s in out["sequences"].values()]
            print("L%d %-18s right branch %2d, better %2d, worse %2d of %d" % (l, c, sum(x["right_branch"] for x in v), sum(x["better"] for x in v), sum(x["worse"] for x in v), sum(x["of"] for x in v)))


if __name__ == "__main__":
    globals()["cmd_" + sys.argv[2]](*sys.argv[3:])
