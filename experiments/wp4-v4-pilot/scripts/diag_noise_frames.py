#!/usr/bin/env python3
"""Rule 23.28 (post hoc, report only): what Method B does when the training images are noisy, or when only every fourth training frame is left.
Trajectories only: CPU, no training, no rendering.  Images, depth and input poses are those of the final experiment; the noise is that of work package 2; matches,
relative poses, loops, decision and corrections are those of code bundle s, called unchanged through the functions of threshold_heldout_test.py (rule 23.24).

  python -I diag_noise_frames.py <bundle> noisecheck                                   k = 0 noise equals the stored condition of work package 2
  python -I diag_noise_frames.py <bundle> run     <root> <scene> <variant> <k> <processes>      variant: none | noise5 | every4
  python -I diag_noise_frames.py <bundle> control <root>                               variant none against the stored solves of the final experiment
  python -I diag_noise_frames.py <bundle> show    <root> [<jsonl>]                     all inputs next to Method B in the final experiment"""
import json
import os
import shutil
import statistics as st
import sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import threshold_heldout_test as H  # noqa: E402
import threshold_new_scenes as T  # noqa: E402
import numpy as np  # noqa: E402

HOME = Path.home()
PKG, OUT, WP2 = HOME / "wp4v4p/data/pkg", HOME / "wp4v4p/outputs", HOME / "wp2_local/data"
SCENE = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
NOISE = 42.1                                                   # L5 of both scenes, grey levels
SEEDS = (4, 5, 6)
INPUT = {"clean": "clean", "rot5": {"fr1": "pose_rot_7p34deg", "fr3": "pose_rot_4p44deg"}, "trans5": {"fr1": "pose_trans_7p46cm", "fr3": "pose_trans_12p6cm"},
         "mix5": {"fr1": "pose_rot_7p34deg__pose_trans_7p46cm", "fr3": "pose_rot_4p44deg__pose_trans_12p6cm"},
         "yaw5": {"fr1": "drift_yaw_0p683degpm", "fr3": "drift_yaw_0p406degpm"}, "dtr5": {"fr1": "drift_trans_8p37cm", "fr3": "drift_trans_13p6cm"}}


def cond(s, cid, k):
    """package of an input, and the name of its solve in the final experiment"""
    c = "%s_%s" % (s, INPUT[cid] if cid == "clean" else INPUT[cid][s])
    return (c if cid in ("clean", "yaw5") else "%s_k%d" % (c, k)), "%s_k%d_e1h" % (c, k)


def noisy(s, k, j, src, dst):
    import v2_common as V
    import v2_pert as VP
    img = V.read_rgb(str(src))
    new, _ = VP.noise_apply(img, NOISE, V.draw_noise_z(SCENE_KEY[s], k, j, *img.shape[:2]))
    V.write_rgb_png(str(dst), new)


SCENE_KEY = {}


def scene_keys():
    """names under which the generator knows the two scenes"""
    import v2_common as V
    for s, d in SCENE.items():
        SCENE_KEY[s] = next(x for x in V.SCENES if x in (s, d))


def frames(s):
    z = np.load(str(PKG / s / ("%s_clean" % s) / "train/X.npz"), allow_pickle=False)
    return z["X"].astype(np.float64), [str(x) for x in z["names"]]


def noisecheck():
    import cv2
    scene_keys()
    X, names = frames("fr1")
    ref = WP2 / SCENE["fr1"] / "conditions/fr1_noise_42p1dn_k0"
    tmp = Path(os.environ.get("TMPDIR", "/tmp")) / "noisecheck_23_28.png"
    same = 0
    J = [round(i * (len(names) - 1) / 7) for i in range(8)]
    for j in J:
        noisy("fr1", 0, j, PKG / "fr1/frames_train" / names[j], tmp)
        same += np.array_equal(cv2.imread(str(tmp), cv2.IMREAD_UNCHANGED), cv2.imread(str(ref / names[j]), cv2.IMREAD_UNCHANGED))
    tmp.unlink()
    print("noise images equal to work package 2: %d of %d" % (same, len(J)))
    return same == len(J)


def prep(root, s, variant, k):
    """folder of the harness: pool (images, depth, hashes) and package (clean poses, names, intrinsics)"""
    from robust3dgs.v3 import proto as PR
    d = Path(root) / ("%s_%s_k%d" % (s, variant, k))
    if (d / "ready").exists():
        return d
    if d.exists():
        shutil.rmtree(d)
    X, names = frames(s)
    src = PKG / s / "frames_train"
    M = {f["rgb"]: f for f in json.loads((src / "POOL_MANIFEST.json").read_text())["frames"]}
    keep = [p for p in range(len(names)) if variant != "every4" or p % 4 == k % 4]
    for q in ("pool/rgb", "pool/depth", "pkg"):
        (d / q).mkdir(parents=True)
    rows = []
    for p in keep:
        f = M[names[p]]
        shutil.copyfile(src / f["depth"], d / "pool" / f["depth"])
        if variant == "noise5":
            noisy(s, k, p, src / f["rgb"], d / "pool" / f["rgb"])
        else:
            shutil.copyfile(src / f["rgb"], d / "pool" / f["rgb"])
        rows.append({"rgb": f["rgb"], "depth": f["depth"], "rgb_sha256": PR.sha256_file(d / "pool" / f["rgb"]), "depth_sha256": PR.sha256_file(d / "pool" / f["depth"])})
    (d / "pool/POOL_MANIFEST.json").write_text(json.dumps({"n": len(rows), "frames": rows}))
    np.savez(str(d / "pkg/X.npz"), X=X[keep], names=np.array([names[p] for p in keep]), kept=np.array(keep))
    shutil.copyfile(PKG / s / ("%s_clean" % s) / "train/transforms.json", d / "pkg/transforms.json")
    (d / "ready").write_text("")
    return d


def _decide(a):
    """one input: decision and output of Method B; sees input poses and measurements only, the reference is used for the errors afterwards"""
    d, s, variant, k, cid = a
    from robust3dgs.v4p import backend as BE, heldout_decide as HD
    P = np.load(str(Path(d) / "pkg/X.npz"), allow_pickle=False)
    G, keep = P["X"].astype(np.float64), P["kept"]
    z = np.load(str(PKG / s / cond(s, cid, k)[0] / "train/X.npz"), allow_pickle=False)
    assert [str(x) for x in z["names"][keep]] == [str(x) for x in P["names"]]
    X = z["X"].astype(np.float64)[keep]
    e = np.load(str(Path(d) / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
    dec, Y, g = HD.decide(X.copy(), gap, loops)
    np.savez(str(Path(d) / ("Y_%s.npz" % cid)), Y=Y)
    jt = BE.jitter_test(X, gap)
    return {"scene": s, "variant": variant, "k": k, "cid": cid, "frames": len(X), "gap_edges": len(gap), "gap1_edges": sum(j - i == 1 for i, j, _ in gap), "loops": len(loops),
            "decision": dec, "part": g.get("part"), "unchanged": bool(np.array_equal(Y, X)), "ratio_rot": jt["ratio_rot"], "ratio_trans": jt["ratio_trans"],
            **{q: g.get(q) for q in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint")}, "before": T.err(X, G), "after": T.err(Y, G)}


def run(root, s, variant, k, procs):
    from robust3dgs.v3 import match_v3 as MV
    from robust3dgs.v3 import proto as PR
    import cv2
    cv2.setNumThreads(int(procs))
    k, procs = int(k), int(procs)
    scene_keys()
    d = prep(root, s, variant, k)
    if (d / "decide.jsonl").exists():
        return
    H.SEEDS = (k,)
    X0, names, dnames, intr, K, sid = T.package(d, s, PR.SCENE_ID[s])
    if (d / "gap").exists():
        shutil.rmtree(d / "gap")
    (d / "gap").mkdir()
    MV.build(d / "pkg", d / "pool", s, d / "gap")
    with get_context("spawn").Pool(procs) as pool:
        np.savez(str(d / "loop_matches.npz"), **H.loop_match(pool, d, s, sid, procs))
        E = H.edges(pool, d, K, sid, len(X0), procs)
        print("%s %s k%d: %d frames, %d neighbour measurements, %d loops" % (s, variant, k, len(X0), len(E[k][0]), len(E[k][1])), flush=True)
        R = pool.map(_decide, [(str(d), s, variant, k, c) for c in INPUT], chunksize=1)
    (d / "decide.jsonl").write_text("".join(json.dumps(r) + "\n" for r in R))
    print("%s %s k%d: %d inputs decided" % (s, variant, k, len(R)), flush=True)


def rows(root):
    return [json.loads(l) for f in sorted(Path(root).glob("*/decide.jsonl")) for l in open(f)]


def stored(s, cid, k):
    d = OUT / s / "traj" / cond(s, cid, k)[1]
    rec = json.load(open(d / "solve_record.json"))
    return np.load(str(d / "Y.npz"), allow_pickle=False)["Y"].astype(np.float64), rec["heldout"]


def control(root):
    bad = n = 0
    for r in rows(root):
        if r["variant"] != "none":
            continue
        Y, h = stored(r["scene"], r["cid"], r["k"])
        y = np.load(str(Path(root) / ("%s_none_k%d" % (r["scene"], r["k"])) / ("Y_%s.npz" % r["cid"])), allow_pickle=False)["Y"]
        diff = float(np.abs(Y - y).max())
        ok = h["decision"] == r["decision"] and diff <= 1e-8 and h["loops"] == r["loops"]
        eta = max(abs(h[q] - r[q]) for q in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint"))
        n, bad = n + 1, bad + (not ok)
        print("%s k%d %-6s %-18s stored %-18s loops %d / %d, output differs by %.1e, eta by %.1e  %s" % (
            r["scene"], r["k"], r["cid"], r["decision"], h["decision"], r["loops"], h["loops"], diff, eta, "ok" if ok else "DIFFERENT"))
    print("control: %d of %d equal to the final experiment" % (n - bad, n))


def show(root, dst=None):
    R = [r for r in rows(root) if r["variant"] != "none"]
    for r in R:                                                # Method B of the final experiment on the same input, errors on the same frames
        d = Path(root) / ("%s_%s_k%d" % (r["scene"], r["variant"], r["k"]))
        P = np.load(str(d / "pkg/X.npz"), allow_pickle=False)
        Y, h = stored(r["scene"], r["cid"], r["k"])
        r["main_decision"], r["main_after"] = h["decision"], T.err(Y[P["kept"]], P["X"].astype(np.float64))
    if dst:
        Path(dst).write_text("".join(json.dumps(r) + "\n" for r in R))
    pc = lambda x: "   -" if x is None else "%4.0f" % (100 * x)
    print("scene variant k input | loops | eta jitter rot, pos, drift rot, joint [%] | decision (final experiment) | centre cm, rotation deg: input -> output (final experiment)")
    for r in R:
        print("%s %-6s k%d %-6s | %5d | %s | %-18s %-2s (%s) | %5.2f %5.2f -> %5.2f %5.2f (%5.2f %5.2f)%s" % (
            r["scene"], r["variant"], r["k"], r["cid"], r["loops"], " ".join(pc(r[q]) for q in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint")), r["decision"],
            (r["part"] or "") if r["decision"] == "corrects jitter" else "", r["main_decision"], r["before"]["pos"], r["before"]["rot"], r["after"]["pos"], r["after"]["rot"],
            r["main_after"]["pos"], r["main_after"]["rot"], "  unchanged" if r["unchanged"] else ""))
    print("\nmedians over the seeds: centre cm / rotation deg")
    for v in ("noise5", "every4"):
        for c in INPUT:
            for s in SCENE:
                q = [r for r in R if (r["variant"], r["cid"], r["scene"]) == (v, c, s)]
                if len(q) != 3:
                    continue
                m = {t: [st.median(r[t][h] for r in q) for h in ("pos", "rot")] for t in ("before", "after", "main_after")}
                same = abs(m["after"][0] - m["main_after"][0]) <= 0.1 and abs(m["after"][1] - m["main_after"][1]) <= 0.1
                print("%-6s %-6s %s  input %5.2f %5.2f  output %5.2f %5.2f  final experiment %5.2f %5.2f  %-12s unchanged %d of 3" % (
                    v, c, s, *m["before"], *m["after"], *m["main_after"], "as good" if same else "differs", sum(r["unchanged"] for r in q)))


if __name__ == "__main__":
    a = sys.argv[2:]
    if a[0] == "noisecheck":
        sys.exit(0 if noisecheck() else 1)
    {"run": run, "control": control, "show": show}[a[0]](*a[1:])
