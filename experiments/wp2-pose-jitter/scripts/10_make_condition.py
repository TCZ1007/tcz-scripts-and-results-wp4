#!/usr/bin/env python
"""Build one WP2 condition directory (EXPERIMENT_PLAN §2, §3.1, §8; §13 item 2). Written for this workspace (no file copied).

  python scripts/10_make_condition.py --family {zero,rot,trn} --level L --draw K [--init-from-perturbed]
  python scripts/10_make_condition.py --run rot_1deg_d0            (same thing, from the plan §6 run name)

Writes data/conditions/<run>/ (files 0444, dir 0555):
  transforms.json        WP1 transforms.json with every transform_matrix = T_B0 . c2w_gl (float32 torch, exactly as
                         nerfstudio applies its transform: (3x4) @ (N,4,4) batched over all 249 frames); training frames use
                         the perturbed c2w_gl, test frames the WP1 value; + "applied_transform": T_B0; ply_file_path -> own PLY
  init_points.ply        WP1 init_points_A.ply points x T_B0 (float32 torch, = nerfstudio's _load_3D_points product), colours
                         unchanged (main runs); INIT runs: PLY rebuilt with WP1 tum_lib.build_init_points from the perturbed
                         c2w_cv (built twice, sha256 must match), then x T_B0
  noise.npz              family, level, unit, draw, seed, sigma_per_axis, train_filenames, z, vec, c2w_cv_clean, c2w_cv_pert
  noise_stats.json       plan §2.5 (measured RMS / median / p95 / max, mean vector, d_px, consistency)
  CONDITION_MANIFEST.json  sha256 of the four files + generator scripts, family/level/unit/draw/seed/sigma, time, provenance
  rgb, depth             symlinks to the WP1 raw TUM rgb/ and depth/ (same targets as WP1's derived dir)
Clean poses come from the TUM groundtruth rows (tum_lib.pose_c2w of the CONVERT_MANIFEST gt_ts row), exactly as WP1 built them.
Refuses to overwrite: if the directory exists, 11_check_condition.py is run on it; if it passes and its manifest has the same
(family, level, draw, init) the build is skipped (exit 0, "EXISTS-OK"), otherwise exit 2 (delete it by hand after checking).
Run in nerfstudio_wp2 (needs torch on CPU only), cwd = /home/ryan/ws/vamr/wp2. Never touches WP1 files (read-only).
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import collect_run as cr  # noqa: E402
import tum_lib as tl  # noqa: E402
import wp2_noise as wn  # noqa: E402

GENERATOR_FILES = ("10_make_condition.py", "wp2_noise.py", "tum_lib.py")   # P09 compares these with the current files


# ------------------------------------------------------------------------------------------ inputs (WP1, read-only)
def load_wp1():
    """-> dict with WP1 transforms.json, CONVERT_MANIFEST, train/test names (transforms.json order), T_B0 (3x4 list)"""
    tf = cr.read_json(cr.WP1_TRANSFORMS)
    cm = cr.read_json(cr.CONVERT_MANIFEST)
    dpt = cr.read_json(cr.B0_DPT)
    if tf is None or cm is None or dpt is None:
        raise RuntimeError("WP1 inputs missing")
    if dpt["scale"] != cr.SCALE_B0:
        raise RuntimeError("B0 dataparser scale %r != plan value %r" % (dpt["scale"], cr.SCALE_B0))
    return {"tf": tf, "cm": cm, "T_B0": dpt["transform"], "train": list(tf["train_filenames"]), "test": list(tf["test_filenames"])}


def clean_c2w_cv(cm, names):
    """OpenCV c2w (float64) of the given rgb paths from the TUM groundtruth rows, exactly as WP1 10_tum_to_ns.py built them
    (t.pose_c2w of the associated groundtruth row; the row is found by its timestamp string recorded in CONVERT_MANIFEST)"""
    gt = tl.read_tum_list(cr.RAW + "/groundtruth.txt")
    by_ts = {}
    for r in gt:
        by_ts.setdefault(r[1], r)
    sel = {f["rgb_path"]: f for f in cm["selected_frames"]}
    out = []
    for n in names:
        row = by_ts[sel[n]["gt_ts"]]
        out.append(tl.pose_c2w(*[float(x) for x in row[2][:7]]))
    return np.array(out, dtype=np.float64)


def validate_split(wp1):
    """every build: 217 train / 32 test, unique, disjoint, covering all frames, train order = CONVERT_MANIFEST selected order,
    test list = val list, all equal to the WP1 split file (code review K1)"""
    tf, cm, train, test = wp1["tf"], wp1["cm"], wp1["train"], wp1["test"]
    rows = [l.rstrip("\n").split("\t") for l in open(cr.SPLIT_FILE) if l.strip() and not l.startswith("#")]
    errs = []
    if len(train) != wn.N_TRAIN or len(test) != 32:
        errs.append("counts %d/%d" % (len(train), len(test)))
    if len(set(train)) != len(train) or len(set(test)) != len(test) or set(train) & set(test):
        errs.append("duplicates or overlap")
    if sorted(train + test) != sorted(f["file_path"] for f in tf["frames"]):
        errs.append("train+test do not cover the frames")
    if train != [f["rgb_path"] for f in cm["selected_frames"] if f["split"] == "train"] or \
            test != [f["rgb_path"] for f in cm["selected_frames"] if f["split"] == "test"]:
        errs.append("order differs from CONVERT_MANIFEST")
    if tf.get("val_filenames") != test:
        errs.append("val != test")
    if train != [r[2] for r in rows if r[0] == "train"] or test != [r[2] for r in rows if r[0] == "test"]:
        errs.append("lists differ from the WP1 split file")
    if errs:
        raise RuntimeError("WP1 split validation failed: %s" % errs)


def T_B0_4x4_f32(T34):
    import torch
    return torch.tensor(T34, dtype=torch.float32)


def apply_T_poses(T34, c2w_gl_all):
    """plan §3.1: T_B0 (3x4, float32) @ poses (N,4,4) float32 — the same batched torch product as nerfstudio's
    auto_orient_and_center_poses (oriented_poses = transform @ poses). -> (N,4,4) float32 numpy with row 3 = [0,0,0,1]"""
    import torch
    P = torch.from_numpy(np.array(c2w_gl_all).astype(np.float32))
    T = torch.tensor(T34, dtype=torch.float32)
    out = (T @ P).numpy()
    full = np.zeros((len(out), 4, 4), dtype=np.float32)
    full[:, :3, :] = out
    full[:, 3, 3] = 1.0
    return full


def apply_T_points(T34, xyz):
    """plan §3.1: [xyz, 1] @ T_B0.T in float32 torch = nerfstudio _load_3D_points (before its *scale). -> float32 (N,3)"""
    import torch
    p = torch.from_numpy(np.asarray(xyz, dtype=np.float32))
    T = torch.tensor(T34, dtype=torch.float32)
    return (torch.cat((p, torch.ones_like(p[..., :1])), -1) @ T.T).numpy()


def build_points_from_poses(cm, train_names, c2w_cv_list):
    """plan §8: WP1 build_init_points (217 training frames, every 4th pixel, 0.1-5 m, voxel 0.02 m, cap 300k, rng 0) with the
    given OpenCV c2w per training frame (in train_names order = WP1 order). -> (xyz float32 [N,3] world metres, rgb, record)"""
    from PIL import Image
    import cv2
    sel = {f["rgb_path"]: f for f in cm["selected_frames"]}
    # WP1 iterated its train frames in selected order; transforms.json train_filenames have the same order (checked below)
    wp1_train_order = [f["rgb_path"] for f in cm["selected_frames"] if f["split"] == "train"]
    if wp1_train_order != list(train_names):
        raise RuntimeError("train order differs from CONVERT_MANIFEST selected order")
    gen = ((np.array(Image.open(os.path.join(cr.RAW, n))), cv2.imread(os.path.join(cr.RAW, sel[n]["depth_path"]), cv2.IMREAD_ANYDEPTH), c)
           for n, c in zip(train_names, c2w_cv_list))
    r = tl.build_init_points(gen)
    rec = {k: r[k] for k in ("n_frames", "n_raw_points", "n_after_voxel", "cap_applied", "n_final")}
    return r["xyz"].astype(np.float32), r["rgb"], rec


def write_tmp_ply(path, xyz, rgb):
    tl.write_ply(path, np.asarray(xyz, dtype=np.float32), rgb)
    return tl.sha256_file(path)


# ------------------------------------------------------------------------------------------ build
def build_condition(family, level, draw, init, out_dir, wp1=None, noise_override=None, log=print):
    """Build the condition into out_dir (must not exist). noise_override(family, level, z) -> vec is ONLY for the offline
    negative controls (e.g. a missing 1/sqrt3); it is recorded in the manifest. Returns the manifest dict."""
    t0 = time.time()
    wp1 = wp1 or load_wp1()
    tf, cm, T34 = wp1["tf"], wp1["cm"], wp1["T_B0"]
    train, test = wp1["train"], wp1["test"]
    validate_split(wp1)
    run = wn.run_name(family, level, draw, init)
    seed = wn.seed_for(family, draw) if family != "zero" else -1
    z = wn.draw_z(family, draw)
    vec = noise_override(family, level, z) if noise_override else wn.noise_vec(family, level, z)
    if family == "rot":
        norms = np.linalg.norm(vec, axis=1)
        assert np.all(norms < math.pi), "rotation norm >= pi"
    c2w_clean = clean_c2w_cv(cm, train)
    c2w_pert = wn.perturb(c2w_clean, family, vec)
    # transforms.json: all frames in WP1 order; train frames perturbed, test frames = WP1 value
    pert_gl = {n: tl.cv_to_gl(c) for n, c in zip(train, c2w_pert)}
    frames_in = tf["frames"]
    gl_all = [pert_gl[f["file_path"]] if f["file_path"] in pert_gl else np.array(f["transform_matrix"], dtype=np.float64)
              for f in frames_in]
    scene = apply_T_poses(T34, gl_all)
    out_tf = {}
    for k, v in tf.items():
        if k == "frames":
            out_tf["frames"] = []
            for f, M in zip(frames_in, scene):
                g = dict(f)
                g["transform_matrix"] = [[float(x) for x in row] for row in M]
                out_tf["frames"].append(g)
        elif k == "ply_file_path":
            out_tf[k] = cr.COND_PLY
        else:
            out_tf[k] = v
    out_tf["applied_transform"] = [[float(x) for x in row] for row in T34]
    # PLY
    pc_rec = None
    if init:
        xyz1, rgb1, rec = build_points_from_poses(cm, train, c2w_pert)
        xyz2, rgb2, _ = build_points_from_poses(cm, train, c2w_pert)
        import tempfile
        with tempfile.TemporaryDirectory(dir=cr.WS + "/logs/data") as td:      # plan §8: two builds, PLY sha256 must match
            sha1 = write_tmp_ply(os.path.join(td, "b1.ply"), xyz1, rgb1)
            sha2 = write_tmp_ply(os.path.join(td, "b2.ply"), xyz2, rgb2)
        same = sha1 == sha2 and np.array_equal(xyz1, xyz2) and np.array_equal(rgb1, rgb2)
        wxyz, wrgb = tl.read_ply(cr.WP1_PLY)
        pc_rec = dict(rec, built_twice_identical=bool(same), build_sha256_world_ply=[sha1, sha2], n_points_wp1=int(len(wxyz)), n_minus_wp1=int(len(xyz1) - len(wxyz)),
                      source_frame_files=list(train), poses="c2w_cv_pert of noise.npz (same bits as training)",
                      constants={k: getattr(tl, k) for k in ("PLY_PIXEL_STRIDE", "PLY_VOXEL_M", "PLY_MAX_POINTS", "PLY_SEED",
                                                              "DEPTH_MIN_M", "DEPTH_MAX_M")})
        if not same:
            raise RuntimeError("INIT point cloud differs between two builds")
        pts_world, rgb = xyz1, rgb1
    else:
        pts_world, rgb = tl.read_ply(cr.WP1_PLY)
    pts_scene = apply_T_points(T34, pts_world)
    # d_px on the training frames (plan §2.4): sensor depth, clean pose back-projection, perturbed pose projection
    import cv2
    sel = {f["rgb_path"]: f for f in cm["selected_frames"]}
    depths = [cv2.imread(os.path.join(cr.RAW, sel[n]["depth_path"]), cv2.IMREAD_ANYDEPTH).astype(np.float64) / tl.DEPTH_PNG_PER_METRE
              for n in train]
    dpx = wn.dpx_over_frames(depths, c2w_clean, c2w_pert, tl.INTR)
    stats = wn.noise_stats(family, level, draw, seed, vec, c2w_clean, c2w_pert, dpx)
    # ---- write (temp dir next to the target, then rename) ----
    if os.path.exists(out_dir):
        raise FileExistsError(out_dir)
    tmp = out_dir + ".tmp_%d" % os.getpid()
    os.makedirs(tmp)
    try:
        os.symlink(cr.RAW + "/rgb", os.path.join(tmp, "rgb"))
        os.symlink(cr.RAW + "/depth", os.path.join(tmp, "depth"))
        with open(os.path.join(tmp, "transforms.json"), "w") as f:
            json.dump(out_tf, f, indent=1)
        tl.write_ply(os.path.join(tmp, cr.COND_PLY), pts_scene.astype(np.float32), rgb)
        np.savez(os.path.join(tmp, "noise.npz"), family=np.array(family), level=np.array(float(level)),
                 unit=np.array(wn.FAMILY_UNIT[family]), draw=np.array(int(draw)), seed=np.array(int(seed)),
                 sigma_per_axis=np.array(float(level) / wn.SQRT3 if family != "zero" else 0.0),
                 sigma_per_axis_si=np.array(wn.sigma_per_axis_si(family, level) if family != "zero" else 0.0),
                 vec_unit=np.array(wn.VEC_UNIT[family]), train_filenames=np.array(train), z=z, vec=vec,
                 c2w_cv_clean=c2w_clean, c2w_cv_pert=c2w_pert)
        with open(os.path.join(tmp, "noise_stats.json"), "w") as f:
            json.dump(stats, f, indent=1)
        sha = {fn: tl.sha256_file(os.path.join(tmp, fn)) for fn in ("transforms.json", cr.COND_PLY, "noise.npz", "noise_stats.json")}
        man = {
            "run": run, "family": family, "level": float(level), "unit": wn.FAMILY_UNIT[family], "draw": int(draw),
            "seed": int(seed), "seed_rule": "20261201 + 100000*f + draw, f = 1 rot / 2 trn; zero family: no generator (-1)",
            "sigma_per_axis": float(level) / wn.SQRT3 if family != "zero" else 0.0,
            "sigma_per_axis_unit": wn.FAMILY_UNIT[family], "init_from_perturbed": bool(init),
            "noise_definition": "plan §2: rot R'=R Exp(r) (OpenCV camera frame), C'=C; trn C'=C+t (world, m), R'=R; "
                                "vec = (level_SI/sqrt3) z, z = default_rng(seed).standard_normal((217,3))",
            "noise_override": None if noise_override is None else getattr(noise_override, "__name__", "override"),
            "normalization": {"T_B0": T34, "scale": cr.SCALE_B0, "source": cr.B0_DPT, "dp_options": cr.DP_OPTION_A},
            "sha256": sha,
            "generator_sha256": {fn: tl.sha256_file(os.path.join(HERE, fn)) for fn in GENERATOR_FILES},
            "inputs_sha256": {"wp1_transforms": tl.sha256_file(cr.WP1_TRANSFORMS), "wp1_ply": tl.sha256_file(cr.WP1_PLY),
                              "b0_dataparser_transforms": tl.sha256_file(cr.B0_DPT),
                              "convert_manifest": tl.sha256_file(cr.CONVERT_MANIFEST)},
            "symlinks": {"rgb": cr.RAW + "/rgb", "depth": cr.RAW + "/depth"},
            "pointcloud": pc_rec,
            "n_points": int(len(pts_scene)), "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "wall_s": round(time.time() - t0, 2),
        }
        with open(os.path.join(tmp, "CONDITION_MANIFEST.json"), "w") as f:
            json.dump(man, f, indent=1)
        for fn in cr.COND_FILES:
            os.chmod(os.path.join(tmp, fn), 0o444)
        os.rename(tmp, out_dir)
        os.chmod(out_dir, 0o555)
    except BaseException:
        make_writable_and_remove(tmp)
        raise
    log("wrote %s: %s level=%g draw=%d seed=%d init=%s n_points=%d d_px_mean=%.4g (%.1f s)" % (
        out_dir, family, level, draw, seed, init, len(pts_scene), dpx["d_px_mean"], time.time() - t0))
    return man


def make_writable_and_remove(d):
    if not os.path.lexists(d):
        return
    for root, dirs, files in os.walk(d):
        os.chmod(root, 0o755)
    shutil.rmtree(d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    ap.add_argument("--family", choices=["zero", "rot", "trn"])
    ap.add_argument("--level", type=float)
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--init-from-perturbed", action="store_true")
    a = ap.parse_args()
    if a.run:
        info = wn.parse_run(a.run)
        fam, lev, drw, init = info["family"], info["level"], info["draw"], info["init"]
        if a.family or a.level is not None or a.init_from_perturbed:
            ap.error("--run excludes --family/--level/--init-from-perturbed")
    else:
        if a.family is None:
            ap.error("--run or --family is required")
        fam, drw, init = a.family, a.draw, a.init_from_perturbed
        lev = 0.0 if fam == "zero" else a.level
        if lev is None:
            ap.error("--level is required")
    run = wn.run_name(fam, lev, drw, init)
    if os.path.abspath(os.getcwd()) != cr.WS:
        sys.exit("REFUSED: cwd must be %s" % cr.WS)
    out = cr.cond_dir(run)
    if os.path.lexists(out):
        man = cr.read_json(os.path.join(out, "CONDITION_MANIFEST.json")) or {}
        same = (man.get("family"), man.get("level"), man.get("draw"), man.get("init_from_perturbed"), man.get("noise_override")) == \
            (fam, float(lev), drw, bool(init), None)
        chk = subprocess.run([sys.executable, os.path.join(HERE, "11_check_condition.py"), "--run", run, "--out", "-"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        if same and chk.returncode == 0:
            print("EXISTS-OK %s: manifest matches (%s, %g, d%d, init=%s) and 11_check_condition.py passes; not rebuilt" % (
                out, fam, lev, drw, init))
            sys.exit(0)
        print(chk.stdout[-3000:])
        sys.exit("REFUSED: %s exists and (manifest match=%s, check exit=%d); inspect and delete it by hand" % (out, same, chk.returncode))
    os.makedirs(cr.COND_ROOT, exist_ok=True)
    build_condition(fam, lev, drw, init, out)


if __name__ == "__main__":
    main()
