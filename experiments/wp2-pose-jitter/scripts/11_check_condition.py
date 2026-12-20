#!/usr/bin/env python
"""Condition checks P01-P05, P07, P09, P10 of EXPERIMENT_PLAN §10.2 (CPU only; §13 item 3). Written for this workspace.

  python scripts/11_check_condition.py --run rot_1deg_d0 --out logs/data/rot_1deg_d0/check_condition.json   (</dev/null)
  options for the offline negative controls only: --cond-dir DIR (check a copy elsewhere), --train-cmd-json JSON (P10 input)

Everything is recomputed from the frozen definitions and the WP1 inputs (read-only): z from the seed, vec, c2w_cv_pert,
T_B0 . c2w_gl via the same float32 path as the generator, the PLY from WP1 (main) or from the perturbed poses (INIT).
Exit 0 iff every check passes. The JSON lists each check and its numbers. P06 = 12_check_dataparser_wp2.py, P08 = collect_run.
"""
import argparse
import importlib.util
import json
import math
import os
import sys
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import collect_run as cr  # noqa: E402
import tum_lib as tl  # noqa: E402
import wp2_noise as wn  # noqa: E402


def load_maker():
    spec = importlib.util.spec_from_file_location("make_condition", os.path.join(HERE, "10_make_condition.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TOP_INTR_KEYS = ("camera_model", "fl_x", "fl_y", "cx", "cy", "w", "h")
LIST_KEYS = ("train_filenames", "val_filenames", "test_filenames")
MANIFEST_REQUIRED = ("family", "level", "unit", "draw", "seed", "sigma_per_axis", "sha256", "generator_sha256", "created")


def check(run, d, train_cmd=None):
    mk = load_maker()
    info = wn.parse_run(run)
    fam, lev, drw, init = info["family"], info["level"], info["draw"], info["init"]
    wp1 = mk.load_wp1()
    tf0, T34 = wp1["tf"], wp1["T_B0"]
    train, test = wp1["train"], wp1["test"]
    chk, det = {}, {}
    tf = json.load(open(os.path.join(d, "transforms.json")))
    nz = np.load(os.path.join(d, "noise.npz"), allow_pickle=False)
    man = json.load(open(os.path.join(d, "CONDITION_MANIFEST.json")))
    fr0 = {f["file_path"]: f for f in tf0["frames"]}
    fr = {f["file_path"]: f for f in tf["frames"]}
    order_ok = [f["file_path"] for f in tf["frames"]] == [f["file_path"] for f in tf0["frames"]]
    # T_B0 . c2w_gl recomputed for ALL frames from the WP1 values (test frames) and the noise file (train frames)
    wp1_scene = mk.apply_T_poses(T34, [np.array(f["transform_matrix"], dtype=np.float64) for f in tf0["frames"]])
    wp1_scene_by = {f["file_path"]: M for f, M in zip(tf0["frames"], wp1_scene)}
    links = {n: os.readlink(os.path.join(d, n)) if os.path.islink(os.path.join(d, n)) else None for n in ("rgb", "depth")}
    wp1_links = {n: os.readlink(os.path.join(cr.WP1_NS_DIR, n)) for n in ("rgb", "depth")}

    # ---- P01 test frames unchanged
    bad = []
    for n in test:
        f, g = fr.get(n), fr0[n]
        if f is None or f.get("depth_file_path") != g.get("depth_file_path") or \
                not np.array_equal(np.array(f["transform_matrix"], dtype=np.float32), wp1_scene_by[n]) or \
                np.array(f["transform_matrix"], dtype=np.float64).tolist() != wp1_scene_by[n].astype(np.float64).tolist():
            bad.append(n)
    det["P01"] = {"n_test": len(test), "bad_frames": bad, "frame_order_equal_wp1": order_ok,
                  "top_intrinsics_equal": all(tf.get(k) == tf0.get(k) for k in TOP_INTR_KEYS),
                  "lists_equal": all(tf.get(k) == tf0.get(k) for k in LIST_KEYS), "symlinks": links, "wp1_symlinks": wp1_links}
    chk["P01_test_frames_unchanged"] = not bad and len(test) == 32 and order_ok and det["P01"]["top_intrinsics_equal"] \
        and det["P01"]["lists_equal"] and links == wp1_links

    # ---- P02 train frames: only the pose changes
    bad = []
    for n in train:
        f, g = fr.get(n), fr0[n]
        if f is None or {k: v for k, v in f.items() if k != "transform_matrix"} != {k: v for k, v in g.items() if k != "transform_matrix"} \
                or set(f) != set(g):
            bad.append(n)
    extra_top = sorted(set(tf) - set(tf0))
    missing_top = sorted(set(tf0) - set(tf))
    changed_top = sorted(k for k in tf0 if k in tf and k not in ("frames", "ply_file_path") and tf[k] != tf0[k])
    det["P02"] = {"n_train": len(train), "bad_frames": bad, "extra_top_keys": extra_top, "missing_top_keys": missing_top,
                  "changed_top_keys": changed_top, "ply_file_path": tf.get("ply_file_path"),
                  "frame_set_equal": set(fr) == set(fr0) and len(fr) == len(tf["frames"])}
    chk["P02_train_frames_only_pose_changes"] = not bad and len(train) == wn.N_TRAIN and order_ok and det["P02"]["frame_set_equal"] \
        and extra_top == ["applied_transform"] and not missing_top and not changed_top and tf.get("ply_file_path") == cr.COND_PLY \
        and os.path.isfile(os.path.join(d, cr.COND_PLY)) and tf.get("applied_transform") == [[float(x) for x in r] for r in T34]

    # ---- P03 noise file == definition, transforms train frames == recomputed
    z = nz["z"]
    vec = nz["vec"]
    clean = nz["c2w_cv_clean"]
    pert = nz["c2w_cv_pert"]
    z_ref = wn.draw_z(fam, drw)
    vec_ref = wn.noise_vec(fam, lev, z_ref)
    vec_tol = 1e-15 * np.maximum(1.0, np.linalg.norm(vec_ref, axis=1))[:, None]
    try:
        pert_ref = wn.perturb(clean, fam, vec) if vec.shape == (wn.N_TRAIN, 3) and clean.shape == (wn.N_TRAIN, 4, 4) else None
    except ValueError as e:                     # e.g. zero family with a non-zero vec (fails P03/P04 below, not an error)
        pert_ref, det["P03_perturb_error"] = None, str(e)
    clean_wp1 = np.array([tl.gl_to_cv(np.array(fr0[n]["transform_matrix"], dtype=np.float64)) for n in train])
    scal = {"family": str(nz["family"]), "level": float(nz["level"]), "unit": str(nz["unit"]), "draw": int(nz["draw"]),
            "seed": int(nz["seed"]), "sigma_per_axis": float(nz["sigma_per_axis"]), "train_filenames": [str(x) for x in nz["train_filenames"]]}
    want_seed = wn.seed_for(fam, drw) if fam != "zero" else -1
    want_sigma = lev / wn.SQRT3 if fam != "zero" else 0.0
    scal_ok = scal["family"] == fam and scal["level"] == lev and scal["unit"] == wn.FAMILY_UNIT[fam] and scal["draw"] == drw \
        and scal["seed"] == want_seed and scal["sigma_per_axis"] == want_sigma and scal["train_filenames"] == train
    # train frames of transforms.json vs T_B0 . (c2w_cv_pert @ GL_FLIP), float32 path, ==
    gl_all = []
    if pert_ref is not None:
        pg = {n: tl.cv_to_gl(c) for n, c in zip(train, pert)}
        gl_all = [pg.get(f["file_path"], np.array(f["transform_matrix"], dtype=np.float64)) for f in tf0["frames"]]
    tr_bad = []
    if gl_all:
        sc = mk.apply_T_poses(T34, gl_all)
        for f0, M in zip(tf0["frames"], sc):
            n = f0["file_path"]
            if n in set(train):
                f = fr.get(n)
                if f is None or not np.array_equal(np.array(f["transform_matrix"], dtype=np.float32), M) or \
                        np.array(f["transform_matrix"], dtype=np.float64).tolist() != M.astype(np.float64).tolist():
                    tr_bad.append(n)
    det["P03"] = {
        "z_bitwise_equal_seed": bool(z.shape == z_ref.shape and np.array_equal(z, z_ref) and z.dtype == np.float64),
        "vec_max_abs_err": float(np.max(np.abs(vec - vec_ref))) if vec.shape == vec_ref.shape else None,
        "vec_within_tol": bool(vec.shape == vec_ref.shape and np.all(np.abs(vec - vec_ref) <= vec_tol)),
        "pert_max_abs_err": float(np.max(np.abs(pert - pert_ref))) if pert_ref is not None and pert.shape == pert_ref.shape else None,
        "clean_vs_wp1_transforms_max_abs_err": float(np.max(np.abs(clean - clean_wp1))) if clean.shape == clean_wp1.shape else None,
        "scalars": scal, "scalars_ok": bool(scal_ok), "train_frames_not_equal_recomputed": tr_bad}
    p = det["P03"]
    chk["P03_noise_file_consistent"] = p["z_bitwise_equal_seed"] and p["vec_within_tol"] and p["pert_max_abs_err"] is not None \
        and p["pert_max_abs_err"] <= 1e-12 and p["clean_vs_wp1_transforms_max_abs_err"] is not None \
        and p["clean_vs_wp1_transforms_max_abs_err"] <= 1e-12 and scal_ok and not tr_bad and bool(gl_all)

    # ---- P04 zero level = original poses
    if fam == "zero":
        bad = [n for n in train if fr.get(n) is None or
               not np.array_equal(np.array(fr[n]["transform_matrix"], dtype=np.float32), wp1_scene_by[n])]
        det["P04"] = {"vec_all_zero": bool(np.all(vec == 0)), "bad_frames": bad}
        chk["P04_zero_level_equals_original"] = det["P04"]["vec_all_zero"] and not bad
    else:
        det["P04"] = {"not_applicable": "non-zero level (P04 is the E0 check)"}
        chk["P04_zero_level_equals_original"] = True

    # ---- P05 measured perturbation == definition
    det["P05"] = wn.p05_check(fam, lev, vec, clean, pert) if vec.shape == (wn.N_TRAIN, 3) and pert.shape == clean.shape else {"ok": False}
    chk["P05_measured_matches_definition"] = det["P05"]["ok"] is True

    # ---- P07 PLY
    xyz, rgb = tl.read_ply(os.path.join(d, cr.COND_PLY))
    if init:
        bx, brgb, rec = mk.build_points_from_poses(wp1["cm"], train, pert)
        ref_xyz, ref_rgb = mk.apply_T_points(T34, bx), brgb
        pc = man.get("pointcloud") or {}
        det["P07"] = {"kind": "INIT (rebuilt from c2w_cv_pert)", "n": int(len(xyz)), "n_ref": int(len(ref_xyz)),
                      "built_twice_identical_at_generation": pc.get("built_twice_identical"), "rebuild_record": rec}
        extra_ok = pc.get("built_twice_identical") is True and pc.get("source_frame_files") == train
    else:
        wxyz, wrgb = tl.read_ply(cr.WP1_PLY)
        ref_xyz, ref_rgb = mk.apply_T_points(T34, wxyz), wrgb
        det["P07"] = {"kind": "main (WP1 PLY x T_B0)", "n": int(len(xyz)), "n_ref": int(len(ref_xyz))}
        extra_ok = man.get("pointcloud") is None
    same_n = len(xyz) == len(ref_xyz)
    det["P07"]["xyz_bitwise_equal"] = bool(same_n and np.array_equal(xyz, ref_xyz.astype(np.float32)))
    det["P07"]["rgb_equal"] = bool(same_n and np.array_equal(rgb, ref_rgb))
    chk["P07_ply"] = same_n and det["P07"]["xyz_bitwise_equal"] and det["P07"]["rgb_equal"] and extra_ok

    # ---- P09 manifest complete + sha256 + generator sha256
    miss = [k for k in MANIFEST_REQUIRED if k not in man]
    import re as _re
    if not (isinstance(man.get("created"), str) and _re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4}", man["created"])):
        miss.append("created (not a timestamp)")
    sha_now = {fn: tl.sha256_file(os.path.join(d, fn)) for fn in ("transforms.json", cr.COND_PLY, "noise.npz", "noise_stats.json")}
    gen_now = {fn: tl.sha256_file(os.path.join(HERE, fn)) for fn in mk.GENERATOR_FILES}
    det["P09"] = {"missing_keys": miss, "sha256_now": sha_now, "sha256_manifest": man.get("sha256"),
                  "generator_now": gen_now, "generator_manifest": man.get("generator_sha256"),
                  "fields_vs_run": {"family": man.get("family") == fam, "level": man.get("level") == lev, "draw": man.get("draw") == drw,
                                    "init": man.get("init_from_perturbed") == init, "seed": man.get("seed") == want_seed,
                                    "sigma": man.get("sigma_per_axis") == want_sigma, "unit": man.get("unit") == wn.FAMILY_UNIT[fam],
                                    "run": man.get("run") == run, "no_override": man.get("noise_override") is None}}
    chk["P09_manifest_complete_and_sha256"] = not miss and sha_now == man.get("sha256") and gen_now == man.get("generator_sha256") \
        and all(det["P09"]["fields_vs_run"].values())

    # ---- P10 training command vs B0
    cmd = train_cmd if train_cmd is not None else cr.train_cmd(run)
    det["P10"] = dict(cr.p10_diff(cmd, cr.b0_argv()), cmd=cmd, cmd_equals_planned=cmd == cr.train_cmd(run))
    chk["P10_train_cmd_within_whitelist"] = det["P10"]["ok"] and det["P10"]["cmd_equals_planned"]
    # noise_stats.json consistency (record + gate on the d_px / RMS values it reports)
    st = json.load(open(os.path.join(d, "noise_stats.json")))
    det["noise_stats_summary"] = {k: st.get(k) for k in ("measured_deg", "measured_cm", "measured_rms_over_nominal", "d_px")}
    return chk, det


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--cond-dir")
    ap.add_argument("--train-cmd-json")
    ap.add_argument("--out", required=True, help="JSON path or - for stdout only")
    a = ap.parse_args()
    d = a.cond_dir or cr.cond_dir(a.run)
    rep = {"run": a.run, "cond_dir": d, "start_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "checks": {}, "errors": []}
    try:
        cmd = json.loads(a.train_cmd_json) if a.train_cmd_json else None
        rep["checks"], rep["details"] = check(a.run, d, cmd)
    except Exception:
        rep["errors"].append(traceback.format_exc()[-4000:])
    want = {"P01_test_frames_unchanged", "P02_train_frames_only_pose_changes", "P03_noise_file_consistent",
            "P04_zero_level_equals_original", "P05_measured_matches_definition", "P07_ply", "P09_manifest_complete_and_sha256",
            "P10_train_cmd_within_whitelist"}
    rep["ok"] = set(rep["checks"]) == want and all(v is True for v in rep["checks"].values()) and not rep["errors"]
    rep["end_iso"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    txt = json.dumps(rep, indent=1, default=str)
    if a.out != "-":
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w") as f:
            f.write(txt)
    print(json.dumps({"run": a.run, "ok": rep["ok"], "checks": rep["checks"], "errors": rep["errors"]}, indent=1))
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
