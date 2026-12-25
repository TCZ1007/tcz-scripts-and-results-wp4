#!/usr/bin/env python3
"""Small GPU check of rule 23.32: do the additions for real errors (real_errors.py) also give better images?  desk and office, seed k4, validation images.
Input poses: the RGB-D odometry of the recording (rgbd) or the localisation of every single training image (far); three trainings each: input as it is, Method B, Method B
with the additions.  Conditions of the main experiment can be added: three that the additions change (translation drift, mixed jitter with either drift, L5), and heading
drift L5 corrected without Method B's drift model, by the own steps alone (yaw5): the difference to Method B is what knowing the form of the drift is worth.
Same packages, training and scoring as the main experiment, in folders of their own (~/wp4v4p/realdrift/gpu); method "frozen" = no pose optimisation, as for Method B.

  python -I real_errors_gpu.py <bundle> poses <processes> [<tag> ...]     the poses (CPU)
  python -I real_errors_gpu.py <bundle> pack  [<tag> ...]                 the packages (CPU)
  python -I real_errors_gpu.py <bundle> poses2, pack2                     the same with the second version of the additions (rule 23.34, real_errors_v2.py): "new2"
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
        "mix5+yaw5": {"desk": "pose_rot_7p34deg__pose_trans_7p46cm__drift_yaw_0p683degpm", "office": "pose_rot_4p44deg__pose_trans_12p6cm__drift_yaw_0p406degpm"},
        "yaw5": {"desk": "drift_yaw_0p683degpm", "office": "drift_yaw_0p406degpm"},
        "mix4+yaw4": {"desk": "pose_rot_1p8deg__pose_trans_1p74cm__drift_yaw_0p165degpm", "office": "pose_rot_1p04deg__pose_trans_2p93cm__drift_yaw_0p0981degpm"}}
WHAT = {"input": "X", "b": "Y", "new": "W"}
PLAIN = ("yaw5", "yaw4")                                          # conditions without a seed


def cell(name, tag, what):
    return "%s_re_%s_%s_k%d" % (SCENE[name][0], tag.replace("+", "_"), what, K)


def source(root, name, tag):
    """package of the condition's input (heading drift alone has no seed)"""
    fam = SCENE[name][0]
    return Path(root) / fam / ("%s_%s" % (fam, COND[tag][name]) + ("" if tag in PLAIN else "_k%d" % K)) / "train"


def _poses(a):
    import real_errors as RE
    from robust3dgs.v4p import heldout_decide as HD
    F, _ = DT.RO.half_turns()
    name, tag, *second = a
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
        z = np.load(source(W / "data/pkg", name, tag) / "X.npz", allow_pickle=False)
        assert [str(q) for q in z["names"]] == names
        X = z["X"].astype(float)
    dec, Y, _ = HD.decide(X.copy(), gap, loops)
    if tag in COND:                                               # Method B is not trained again: its stored poses must be these
        f = [q for q in (W / "data/pkg" / fam / ("%s_%s" % (c, m)) / "train/Y.npz" for m in ("e1h", "e1s")) if q.exists()][0]
        z = np.load(f, allow_pickle=False)
        note = ", Method B as stored: largest difference %.1e" % np.abs((z["Y"] if "Y" in z.files else z[z.files[0]]).astype(float) - Y).max()
    share = RT.shares(name, K, loops)
    if second:
        import real_errors_v2 as R2
        gap2, _ = RT.measured(name, K, True)
        dec2, _, V, r = R2.decide(X, gap2, loops, share)
    elif tag == "yaw5":
        V, used, _, _ = RE.own_steps(X, gap, [q for q, s in zip(loops, share) if s > RE.MAJORITY])
        dec2, r = "no drift model", {"gross": 0, "gross_used": False, "used": used}
    else:
        dec2, _, V, r = RE.decide(X, gap, loops, share)
    np.savez(GPU / "poses" / ("%s_%s%s.npz" % (name, tag, "_v2" if second else "")), X=X, Y=Y, W=V, names=np.array(names))
    return "%-7s %-10s B %s | gross errors %d%s, then %s, own steps %s | input %s | B %s | new %s%s" % (
        name, tag, dec, r["gross"], " replaced" if r["gross_used"] else "", dec2, "used" if r["used"] else "not used", *(np.round(DT._errors(q, G), 2) for q in (X, Y, V)), note)


def poses(procs, *tags, second=()):
    (GPU / "poses").mkdir(parents=True, exist_ok=True)
    with get_context("spawn").Pool(int(procs)) as pool:
        for r in pool.imap_unordered(_poses, [(n, t, *second) for t in (tags or (*REAL, *COND)) for n in SCENE], chunksize=1):
            print(r, flush=True)


def poses2(procs, *tags):
    poses(procs, *tags, second=(2,))


def pack2(*tags):
    pack(*tags, second=True)


def pack(*tags, second=False):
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
            z = np.load(GPU / "poses" / ("%s_%s%s.npz" % (name, tag, "_v2" if second else "")), allow_pickle=False)
            assert [str(q) for q in z["names"]] == list(c["names"])
            if tag in COND:                                       # the normalisation of the condition's input, as for Method B
                f = source(os.environ["PKG"], name, tag) / "norm_cell.json"
                (T, sc), nb = PK.load_norm_cell(f), f.read_bytes()
            else:
                T, sc = PK.cell_norm(z["X"])
                nb = (json.dumps(PK.norm_doc(T, sc, z["X"], {"condition": tag}), indent=1, allow_nan=False) + "\n").encode()
            for what in ("new",) if tag in COND or second else WHAT:
                n = cell(name, tag, what + "2" if second else what)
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
    """evaluation number P (exposure of the test image predicted) as in the main experiment, and PSNR after test-time pose optimisation (rule 23.6) where it was done"""
    def read(P, run, *T):
        if not (P / (run + ".json")).exists():
            return None
        v, t = json.loads((P / (run + ".json")).read_text())["val"]["P"], [json.loads((d / (run + ".json")).read_text()) for d in T if (d / (run + ".json")).exists()]
        return {"psnr": v["psnr"], "ssim": v["ssim"], "lpips": v["lpips"], "tto": t[0]["after"]["psnr"] if t else None,
                **({"tto_ssim": t[0]["after"]["ssim"], "tto_lpips": t[0]["after"]["lpips"], "tto_turn_deg": t[0]["median_rot_change_deg"], "tto_move_cm": t[0]["median_trans_change_cm"]} if t else {})}
    F = W / "outputs/final_v23"
    main, own, out = (lambda n: read(F / "expoP", n, F / "tto", GPU / "tto_main")), (lambda n: read(GPU / "P", n + "_frozen", GPU / "tto")), {}
    for name, (s, _) in SCENE.items():
        clean, orb = main("%s_clean_k%d_frozen" % (s, K)), main("%s_clean_k%d_ext" % (s, K))
        out[name] = {"clean": clean, "clean, ORB-SLAM3": orb}
        for what, x in (("accurate poses", clean), ("ORB-SLAM3 on Clean", orb)):
            print("%s: %s %.2f dB, SSIM %.3f, LPIPS %.3f, after optimising the test poses %s" % (name, what, x["psnr"], x["ssim"], x["lpips"], x["tto"] and "%.2f" % x["tto"]))
        for tag in (*REAL, *COND):
            c = "%s_%s_k%d" % (s, COND[tag][name], K) if tag in COND else ""
            v = {"input": main(c + "_frozen") if c else own(cell(name, tag, "input")), "b": (main(c + "_e1h") or main(c + "_e1s")) if c else own(cell(name, tag, "b")), "new": own(cell(name, tag, "new")), "new2": own(cell(name, tag, "new2"))}
            out[name][tag] = v
            if not (v["new"] or v["new2"] or tag in REAL):
                continue
            for q, x in v.items():
                if x:
                    print("  %-10s %-5s %6.2f dB%s, below accurate %5.2f | SSIM %.3f, LPIPS %.3f | after optimising the test poses %s" % (
                        tag, q, x["psnr"], " (%+.2f)" % (x["psnr"] - v["input"]["psnr"]) if v["input"] else "", clean["psnr"] - x["psnr"], x["ssim"], x["lpips"], x["tto"] and "%.2f" % x["tto"]))
    if dst:
        Path(dst[0]).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"poses": poses, "pack": pack, "poses2": poses2, "pack2": pack2, "table": table}[sys.argv[2]](*sys.argv[3:])
