#!/usr/bin/env python3
"""Small GPU check of rule 23.32: do the additions for real errors (real_errors.py) also give better images?  desk and office, seed k4, validation images.
Input poses: the RGB-D odometry of the recording (rgbd) or the localisation of every single training image (far); three trainings each: input as it is, Method B, Method B
with the additions.  Three conditions of the main experiment that the additions change (translation drift, mixed jitter with either drift, L5) can be added.
Same packages, training and scoring as the main experiment, in folders of their own (~/wp4v4p/realdrift/gpu); method "frozen" = no pose optimisation, as for Method B.

  python -I real_errors_gpu.py <bundle> poses <processes> [<tag> ...]     the poses (CPU)
  python -I real_errors_gpu.py <bundle> pack  [<tag> ...]                 the packages (CPU)
  python -I real_errors_gpu.py <bundle> table                             dB against the input and against the runs of the main experiment
Training and scoring: real_errors_gpu.sh"""
import json
import os
import shutil
import sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_errors_test as RT  # noqa: E402
import numpy as np  # noqa: E402

DT, W, K = RT.DT, Path.home() / "wp4v4p", 4
GPU = W / "realdrift/gpu"
SCENE = {"desk": ("fr1", "fr1_desk"), "office": ("fr3", "fr3_long_office_household")}
REAL = ("rgbd", "far")
COND = {"dtr5": {"desk": "drift_trans_8p37cm", "office": "drift_trans_13p6cm"},
        "mix5+dtr5": {"desk": "pose_rot_7p34deg__pose_trans_7p46cm__drift_trans_8p37cm", "office": "pose_rot_4p44deg__pose_trans_12p6cm__drift_trans_13p6cm"},
        "mix5+yaw5": {"desk": "pose_rot_7p34deg__pose_trans_7p46cm__drift_yaw_0p683degpm", "office": "pose_rot_4p44deg__pose_trans_12p6cm__drift_yaw_0p406degpm"}}
WHAT = {"input": "X", "b": "Y", "new": "W"}


def cell(name, tag, what):
    return "%s_re_%s_%s_k%d" % (SCENE[name][0], tag.replace("+", "_"), what, K)


def _poses(a):
    import real_errors as RE
    from robust3dgs.v4p import heldout_decide as HD
    F, _ = DT.RO.half_turns()
    name, tag = a
    d = DT.RO.folder(W / "odometry", name)
    G, names = DT.RO.load(d)
    e = np.load(str(d / ("edges_k%d.npz" % K)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
    note = ""
    if tag == "rgbd":
        X = np.load(W / "odometry/odo" / (name + ".npz"), allow_pickle=False)["X"]
    elif tag in DT.NEAR:
        X = np.load(DT.NR / "loc" / ("%s_%s.npz" % (name, tag)), allow_pickle=False)["X"]
    else:
        fam = SCENE[name][0]
        c = "%s_%s_k%d" % (fam, COND[tag][name], K)
        z = np.load(W / "data/pkg" / fam / c / "train/X.npz", allow_pickle=False)
        assert [str(q) for q in z["names"]] == names
        X = z["X"].astype(float)
    dec, Y, _ = HD.decide(X.copy(), gap, loops)
    if tag in COND:                                               # Method B is not trained again: its stored poses must be these
        f = [q for q in (W / "data/pkg" / fam / ("%s_%s" % (c, m)) / "train/Y.npz" for m in ("e1h", "e1s")) if q.exists()][0]
        z = np.load(f, allow_pickle=False)
        note = ", Method B as stored: largest difference %.1e" % np.abs((z["Y"] if "Y" in z.files else z[z.files[0]]).astype(float) - Y).max()
    dec2, _, V, r = RE.decide(X, gap, loops, RT.shares(name, K, loops))
    np.savez(GPU / "poses" / ("%s_%s.npz" % (name, tag)), X=X, Y=Y, W=V, names=np.array(names))
    return "%-7s %-10s B %s | gross errors %d%s, then %s, own steps %s | input %s | B %s | new %s%s" % (
        name, tag, dec, r["gross"], " replaced" if r["gross_used"] else "", dec2, "used" if r["used"] else "not used", *(np.round(DT._errors(q, G), 2) for q in (X, Y, V)), note)


def poses(procs, *tags):
    (GPU / "poses").mkdir(parents=True, exist_ok=True)
    with get_context("spawn").Pool(int(procs)) as pool:
        for r in pool.imap_unordered(_poses, [(n, t) for t in (tags or (*REAL, *COND)) for n in SCENE], chunksize=1):
            print(r, flush=True)


def pack(*tags):
    from robust3dgs.v3 import package as PK, proto as PR
    for name, (s, sd) in SCENE.items():
        wp2 = Path(os.environ["WP2_DATA"]) / sd
        split = PK.scene_split(wp2)
        c = PK.read_condition(wp2 / "conditions" / (s + "_clean"), split)
        pool = GPU / "pkg" / s / PR.POOL_DIR
        if not pool.exists():
            shutil.copytree(Path(os.environ["PKG"]) / s / PR.POOL_DIR, pool)
        assert PK.check_pool(pool, split)["pass"]
        for tag in tags or (*REAL, *COND):
            z = np.load(GPU / "poses" / ("%s_%s.npz" % (name, tag)), allow_pickle=False)
            assert [str(q) for q in z["names"]] == list(c["names"])
            if tag in COND:                                       # the normalisation of the condition's input, as for Method B
                f = Path(os.environ["PKG"]) / s / ("%s_%s_k%d" % (s, COND[tag][name], K)) / "train/norm_cell.json"
                (T, sc), nb = PK.load_norm_cell(f), f.read_bytes()
            else:
                T, sc = PK.cell_norm(z["X"])
                nb = (json.dumps(PK.norm_doc(T, sc, z["X"], {"condition": tag}), indent=1, allow_nan=False) + "\n").encode()
            for what in ("new",) if tag in COND else WHAT:
                n = cell(name, tag, what)
                if (GPU / "pkg" / s / n).exists():
                    continue
                P = z[WHAT[what]].astype(np.float64)
                root, final = PK._stage(GPU / "pkg", s, n)
                train = PK._new_dir(root / "train")
                PK.write_train_pkg(train, "N", T, sc, P, c["names"], c["timestamps"], c["intr"], pool, nb, PK.cloud_bytes(T, pool, c["names"], P, c["intr"]),
                                   {"scene": s, "cell": n, "condition_manifest_sha256": c["manifest_sha256"], "kinds": ["real"], "levels": [0.0], "data_seed_k": K, "cloud_poses": "X", "image_kind": False})
                PK.write_score_pkg(root, s, n, split, wp2, c, T, sc, PR.sha256_file(train / "norm_cell.json"))
                PK._commit(root, final)
                r = PK.verify_pkg(final, wp2)
                print("%s: package check %s %s" % (n, "passed" if r["pass"] else "FAILED", r["problems"][:3]), flush=True)


def table(*dst):
    """evaluation number P (exposure of the test image predicted) as in the main experiment"""
    def P(f):
        v = json.loads(f.read_text())["val"]["P"] if f.exists() else None
        return v and [v["psnr"], v["ssim"], v["lpips"]]
    main, out = lambda n: P(W / "outputs/final_v23/expoP" / (n + ".json")), {}
    for name, (s, _) in SCENE.items():
        clean = main("%s_clean_k%d_frozen" % (s, K))
        out[name] = {"clean": clean}
        print("%s: accurate poses %.2f dB" % (name, clean[0]))
        for tag in (*REAL, *COND):
            c = "%s_%s_k%d" % (s, COND[tag][name], K) if tag in COND else ""
            v = {"input": main(c + "_frozen") if c else P(GPU / "P" / (cell(name, tag, "input") + "_frozen.json")),
                 "b": (main(c + "_e1h") or main(c + "_e1s")) if c else P(GPU / "P" / (cell(name, tag, "b") + "_frozen.json")), "new": P(GPU / "P" / (cell(name, tag, "new") + "_frozen.json"))}
            out[name][tag] = v
            if any(v.values()):
                print("  %-10s %s" % (tag, " | ".join("%s %s" % (q, "%.2f dB (%+.2f), SSIM %.3f, LPIPS %.3f, below accurate %.2f" % (x[0], x[0] - v["input"][0] if v["input"] else float("nan"), x[1], x[2], clean[0] - x[0]) if x else "-") for q, x in v.items())))
    if dst:
        Path(dst[0]).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"poses": poses, "pack": pack, "table": table}[sys.argv[2]](*sys.argv[3:])
