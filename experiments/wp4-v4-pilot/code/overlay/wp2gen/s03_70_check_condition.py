#!/usr/bin/env python
"""Condition checks (plan §10 s03 row; §2.4 N1, §2.5, §2.6): one condition directory -> JSON report, exit 0 iff all pass.
  python scripts/s03_70_check_condition.py <condition dir> [--out FILE]
Items
  FILES  every file listed in CONDITION_MANIFEST files_sha256 matches, no unlisted file; files and directories read-only
  ID     directory name = manifest name = cond_name(scene, components, k); pert.npz / pert_stats.json declare the same
         kinds, levels, k; camera block (PINHOLE, intrinsics = split.json, no distortion keys), applied_transform = T
  P01    held-out (val/test) frames: lists = split.json, entries (file_path, depth_file_path, transform_matrix) identical to
         the clean condition AND to an independent recomputation T . c2w_gl(split.json); referenced files' sha256 = split.json
  P02    training frames change only the declared quantity: kept set (stride), depth references always clean, rgb references
         clean unless an image kind is present, transform_matrix = clean unless a geometric kind is present (then = T .
         c2w_gl(pert.npz c2w_input), bitwise), kind invariants on c2w_input (rot: centres; trans/scale: rotations; yaw:
         first centre; non-geometric: all bitwise clean)
  P03    regenerated from (scene, kinds, levels, k): z/poses bitwise = pert.npz, every own training image pixel-identical to
         the file, PLY rebuilt from the files with the INPUT poses byte-identical to sparse_pc.ply
  P05    measured l_hat recomputed from the files = pert_stats.json, and = the definition (closed forms / deterministic kinds)
  N1     nerfstudio dataparser (nerfstudio-data, load_3D_points=True as in splatfacto, the 4 plan §2.4 options) for this
         condition and for the clean one: dataparser_scale == s bitwise; val/test camera_to_worlds within 1e-6 of clean;
         intrinsics/size; train names = transforms.json; PLY point count = file; no gsplat import, CUDA not initialised
  PLY    header count = manifest, manifest says built twice identical, sha256 = manifest
"""
import argparse
import contextlib
import io
import json
import math
import os
import sys
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import tum_lib as tl  # noqa: E402
import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402
import v2_pert as VP  # noqa: E402


def rel_close(a, b, tol):
    return a is not None and b is not None and math.isfinite(a) and math.isfinite(b) and abs(a - b) <= tol * max(1.0, abs(b))


class Rep:
    def __init__(self):
        self.items, self.details = {}, {}

    def set(self, key, ok, **det):
        self.items[key] = bool(self.items.get(key, True) and ok)
        if det or not ok:
            self.details.setdefault(key, []).append(dict(det, sub_ok=bool(ok)))


def check_files(cdir, man, R):
    listed = man["files_sha256"]
    found = {}
    for dp, _, fns in os.walk(cdir):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), cdir)
            if rel != "CONDITION_MANIFEST.json":
                found[rel] = V.sha256_file(os.path.join(dp, fn))
    R.set("FILES", found == listed, n_listed=len(listed), n_found=len(found),
          mismatched=sorted(k for k in set(found) | set(listed) if found.get(k) != listed.get(k))[:20])
    ro = all(not (os.lstat(os.path.join(dp, fn)).st_mode & 0o222) for dp, _, fns in os.walk(cdir) for fn in fns)
    rod = all(not (os.lstat(dp).st_mode & 0o222) for dp, _, _ in os.walk(cdir))
    links = [os.path.join(dp, n) for dp, dns, fns in os.walk(cdir) for n in dns + fns if os.path.islink(os.path.join(dp, n))]
    R.set("FILES", ro and rod and not links, all_files_read_only=ro, all_dirs_read_only=rod, n_symlinks=len(links))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cond_dir")
    ap.add_argument("--out")
    a = ap.parse_args()
    cdir = os.path.abspath(a.cond_dir)
    t0 = time.time()
    R = Rep()
    rep = {"cond_dir": os.path.relpath(cdir, V.WS), "start": V.now_iso(), "host": V.host(), "errors": []}
    try:
        run_checks(cdir, R, rep)
    except Exception:
        rep["errors"].append(traceback.format_exc()[-4000:])
    want = ["FILES", "ID", "P01", "P02", "P03", "P05", "PLY", "N1"]
    rep["items"] = R.items
    rep["details"] = R.details
    rep["missing_items"] = sorted(set(want) - set(R.items))
    rep["ok"] = not rep["errors"] and not rep["missing_items"] and all(R.items.get(k) for k in want)
    rep["wall_s"] = round(time.time() - t0, 1)
    rep["scripts_sha256"] = V.script_hashes(["s03_70_check_condition.py", "v2_cond.py", "v2_pert.py", "v2_common.py", "tum_lib.py"])
    out = a.out or os.path.join(V.LOGS_DATA, "checks", "%s_%s.json" % (os.path.basename(cdir), time.strftime("%Y%m%d_%H%M%S")))
    V.write_json(out, rep)
    print(json.dumps({"cond": os.path.basename(cdir), "ok": rep["ok"], "items": R.items, "errors": [e[-300:] for e in rep["errors"]],
                      "out": os.path.relpath(out, V.WS)}, indent=1))
    sys.exit(0 if rep["ok"] else 1)


def run_checks(cdir, R, rep):
    man = V.read_json(os.path.join(cdir, "CONDITION_MANIFEST.json"))
    scene = man["scene"]
    ctx = VC.scene_context(scene)
    S, T = ctx["S"], ctx["T"]
    comps = VC.normalize_comps([(c["kind"], c["level"]) for c in man["components"]])
    k = int(man["k"])
    rep.update(scene=scene, components=comps, k=k, selftest=man.get("selftest"), hooks=man.get("hooks"))
    if man.get("split_lock_sha256") != S["split_lock_sha256"] or man.get("norm_json_sha256") != V.sha256_file(V.P(scene, "norm.json")):
        R.set("FILES", False, reason="condition built for another split lock / norm")
    check_files(cdir, man, R)
    tf = V.read_json(os.path.join(cdir, "transforms.json"))
    npz = dict(np.load(os.path.join(cdir, "pert.npz")))
    stats = V.read_json(os.path.join(cdir, "pert_stats.json"))
    # ---------------- ID: the condition is what its name says (directory, manifest, npz, stats agree)
    want_name = V.cond_name(scene, comps, k)
    base = os.path.basename(cdir)
    parent = os.path.basename(os.path.dirname(cdir))
    in_negctl = parent == "selftest_negctl" and man.get("group") == parent and man.get("selftest") is True
    name_ok = (man["name"] == want_name and man.get("group") == parent and
               (base == want_name or (in_negctl and base.startswith(want_name + "__"))))
    R.set("ID", man.get("selftest") is (parent.startswith(VC.SELFTEST_PREFIX)), selftest_flag_matches_parent=True)
    R.set("ID", name_ok, dir=base, manifest_name=man["name"], expected=want_name)
    R.set("ID", list(npz["kinds"]) == [c[0] for c in comps] and [float(x) for x in npz["levels"]] == [float(c[1]) for c in comps]
          and int(npz["k"]) == k, npz_kinds=[str(x) for x in npz["kinds"]])
    R.set("ID", stats["scene"] == scene and int(stats["k"]) == k and set(stats["components"]) == {c[0] for c in comps} and
          all(stats["components"][kd]["request"] == lv for kd, lv in comps), stats_ok=True)
    intr = ctx["intr"]
    cam_ok = (tf.get("camera_model") == "PINHOLE" and tf["fl_x"] == intr["fx"] and tf["fl_y"] == intr["fy"] and
              tf["cx"] == intr["cx"] and tf["cy"] == intr["cy"] and tf["w"] == intr["w"] and tf["h"] == intr["h"] and
              not any(key in tf for key in ("k1", "k2", "k3", "k4", "p1", "p2")) and
              all(not any(key in fr for key in ("fl_x", "fl_y", "cx", "cy", "w", "h", "k1", "k2", "p1", "p2", "camera_model"))
                  for fr in tf["frames"]))
    R.set("ID", cam_ok and tf.get("applied_transform") == [[float(x) for x in r] for r in T] and
          tf.get("ply_file_path") == "sparse_pc.ply", camera_and_transform_fields_ok=cam_ok)
    clean_dir = os.path.join(V.scene_dir(scene), "conditions", "%s_clean" % scene)
    clean_tf = V.read_json(os.path.join(clean_dir, "transforms.json")) if os.path.isdir(clean_dir) else None
    if clean_tf is None:
        R.set("P01", False, reason="clean condition missing")
    train = ctx["train"]
    kinds = [c[0] for c in comps]
    has_img = any(x in V.IMAGE_KINDS for x in kinds)
    has_geo = any(x in V.GEOM_KINDS for x in kinds)
    keep = VC.kept_positions(ctx, comps, k)
    # independent recomputation of every frame's scene matrix (clean, and with the npz input poses)
    c2w_all = S["c2w_all"]
    clean_scene = VC.apply_T_poses(T, c2w_all @ V.GL_FLIP4)
    c2w_in = npz["c2w_input"]
    all_in = c2w_all.copy()
    for p, fr in enumerate(train):
        all_in[fr["i"]] = c2w_in[p]
    in_scene = VC.apply_T_poses(T, all_in @ V.GL_FLIP4)
    ent = {f["file_path"]: f for f in tf["frames"]}
    cent = {f["file_path"]: f for f in clean_tf["frames"]} if clean_tf else {}
    tm = lambda M: [[float(x) for x in r] for r in M]
    # ---------------- P01
    for split in ("val", "test"):
        exp = [VC.frames_relpath(f["rgb"]) for f in S["by_split"][split]]
        R.set("P01", tf["%s_filenames" % split] == exp, split=split, list_equal=tf["%s_filenames" % split] == exp)
        if clean_tf:
            R.set("P01", clean_tf["%s_filenames" % split] == exp)
        for f in S["by_split"][split]:
            e = ent.get(VC.frames_relpath(f["rgb"]))
            ok = e is not None and e["depth_file_path"] == VC.frames_relpath(f["depth"]) and e["transform_matrix"] == tm(clean_scene[f["i"]])
            if clean_tf:
                ok = ok and e == cent.get(e["file_path"])
            ok = ok and V.sha256_file(os.path.join(cdir, e["file_path"])) == f["rgb_sha256"] and \
                V.sha256_file(os.path.join(cdir, e["depth_file_path"])) == f["depth_sha256"]
            if not ok:
                R.set("P01", False, frame=f["rgb"])
            else:
                R.set("P01", True)
    # ---------------- P02
    exp_train = [(train[p]["rgb"] if has_img else VC.frames_relpath(train[p]["rgb"])) for p in keep]
    R.set("P02", tf["train_filenames"] == exp_train, train_list_equal=tf["train_filenames"] == exp_train, n_kept=len(keep))
    R.set("P02", len(tf["frames"]) == len(keep) + len(tf["val_filenames"]) + len(tf["test_filenames"]))
    R.set("P02", np.array_equal(npz["c2w_clean"], ctx["c2w_train"]), c2w_clean_npz_equals_split=True)
    for p in keep:
        fr = train[p]
        e = ent.get(exp_train[keep.index(p)])
        if e is None:
            R.set("P02", False, missing=fr["rgb"])
            continue
        ok = e["depth_file_path"] == VC.frames_relpath(fr["depth"])
        ok = ok and V.sha256_file(os.path.join(cdir, e["depth_file_path"])) == fr["depth_sha256"]
        if has_img:
            ok = ok and e["file_path"] == fr["rgb"] and os.path.isfile(os.path.join(cdir, fr["rgb"]))
        else:
            ok = ok and V.sha256_file(os.path.join(cdir, e["file_path"])) == fr["rgb_sha256"]
            if clean_tf:
                ok = ok and e["file_path"] == cent[e["file_path"]]["file_path"]
        if has_geo:
            ok = ok and e["transform_matrix"] == tm(in_scene[fr["i"]])
        else:
            ok = ok and e["transform_matrix"] == tm(clean_scene[fr["i"]])
        if not ok:
            R.set("P02", False, frame=fr["rgb"])
    C0, Ci = ctx["c2w_train"][:, :3, 3], c2w_in[:, :3, 3]
    R0, Ri = ctx["c2w_train"][:, :3, :3], c2w_in[:, :3, :3]
    if not has_geo:
        R.set("P02", np.array_equal(c2w_in, ctx["c2w_train"]), invariant="no geometric kind: input poses = clean")
    geo = [x for x in kinds if x in V.GEOM_KINDS]
    mixed = tuple(geo) == ("pose_rot", "pose_trans")
    drift_geo = [x for x in geo if x not in ("pose_rot", "pose_trans")]
    staged = VC.is_v4p_combo(kinds) and bool(drift_geo) and len(geo) >= 2
    if staged:
        # WP4 v4 (FROZEN_RULES_v4_pose.md 23.3): drift on the clean trajectory first, jitter on top.  Joint invariant,
        # recomputed here explicitly: input rotations = R_D Exp(r) and input centres = C_D + t (bitwise), where D is the
        # drift-only chain (the same level's single-drift condition) and r, t are this condition's stored jitter draws.
        lv = dict(comps)
        D, _ = VC.pose_chain(ctx, [(x, lv[x]) for x in drift_geo], k)
        RD, CD = D[:, :3, :3], D[:, :3, 3]
        if "pose_rot" in geo:
            r = npz["pose_rot__r_rad"]
            R_exp = np.array([RD[j] @ V.exp_so3(r[j]) for j in range(len(RD))])
        else:
            R_exp = RD
        C_exp = CD + npz["pose_trans__t_m"] if "pose_trans" in geo else CD
        R.set("P02", np.array_equal(Ri, R_exp), invariant="v4p combo: rotations = drift chain, then rotation jitter (bitwise)")
        R.set("P02", np.array_equal(Ci, C_exp), invariant="v4p combo: centres = drift chain, then translation jitter (bitwise)")
        for x in drift_geo:
            if x == "drift_yaw":
                R.set("P02", np.array_equal(CD[0], C0[0]), invariant="v4p combo, drift part: first centre unchanged")
            elif x == "drift_trans":
                R.set("P02", np.array_equal(CD[0], C0[0]) and (len(drift_geo) > 1 or np.array_equal(RD, R0)),
                      invariant="v4p combo, drift_trans part: first centre (and rotations) unchanged")
    elif mixed:
        # WP4 v3 (DECISIONS K5, deviation DV1): for the Mixed pair the two single-kind invariants cannot both hold; they
        # are replaced by the joint invariant: rotations of c2w_input bitwise = the rot-only chain's (same scene, level,
        # k) and centres bitwise = the trans-only chain's.  Every other item is unchanged.
        lv = dict(comps)
        rot_only, _ = VC.pose_chain(ctx, [("pose_rot", lv["pose_rot"])], k)
        trans_only, _ = VC.pose_chain(ctx, [("pose_trans", lv["pose_trans"])], k)
        R.set("P02", np.array_equal(Ri, rot_only[:, :3, :3]), invariant="mixed: rotations = rot-only chain (bitwise)")
        R.set("P02", np.array_equal(Ci, trans_only[:, :3, 3]), invariant="mixed: centres = trans-only chain (bitwise)")
    for kind in ([] if (mixed or staged) else geo):
        if kind == "pose_rot":
            R.set("P02", np.array_equal(Ci, C0), invariant="pose_rot: centres unchanged")
        elif kind in ("pose_trans", "drift_scale"):
            R.set("P02", np.array_equal(Ri, R0), invariant="%s: rotations unchanged" % kind)
        elif kind == "drift_yaw":
            R.set("P02", np.array_equal(Ci[0], C0[0]), invariant="drift_yaw: first centre unchanged")
        elif kind == "drift_trans":                                                 # WP4 v4 (FROZEN_RULES_v4_pose.md section 18)
            R.set("P02", np.array_equal(Ri, R0), invariant="drift_trans: rotations unchanged")
            R.set("P02", np.array_equal(Ci[0], C0[0]), invariant="drift_trans: first centre unchanged")
    own_rgb_dir = os.path.join(cdir, "rgb")
    R.set("P02", os.path.isdir(own_rgb_dir) == has_img, own_rgb_dir=os.path.isdir(own_rgb_dir))
    # ---------------- P03
    c2w_re, per_re, stages_re = VC.pose_stages(ctx, comps, k)
    R.set("P03", np.array_equal(c2w_re, c2w_in), poses_regenerated_equal=bool(np.array_equal(c2w_re, c2w_in)))
    for kind, p in per_re.items():
        if "z" in p:
            R.set("P03", np.array_equal(p["z"], npz["%s__z" % kind]), z=kind)
    R.set("P03", list(npz["kept_positions"]) == keep, kept_equal=list(npz["kept_positions"]) == keep)
    img_comps = [c for c in comps if c[0] in V.IMAGE_KINDS]
    regen = {}
    if img_comps:
        jobs = [(scene, p, train[p], img_comps, k, None, ctx["intr"]) for p in keep]
        nbad = 0
        for j, st, _, arr in VC.run_image_chain(scene, jobs):
            regen[j] = st
            if not np.array_equal(arr, V.read_rgb(os.path.join(cdir, train[j]["rgb"]))):
                nbad += 1
        R.set("P03", nbad == 0, n_images_regenerated=len(keep), n_images_differ=nbad)

    def frames_iter():
        for p in keep:
            rgb = V.read_rgb(os.path.join(cdir, train[p]["rgb"])) if has_img else VC.clean_rgb(scene, train[p])
            yield rgb, VC.clean_depth_u16(scene, train[p]), c2w_in[p]
    b, prec = VC.ply_bytes(T, frames_iter, ctx["intr"])
    b2, _ = VC.ply_bytes(T, frames_iter, ctx["intr"])
    with open(os.path.join(cdir, "sparse_pc.ply"), "rb") as f:
        fb = f.read()
    R.set("P03", b == fb and b2 == fb, ply_rebuilt_twice_from_input_poses_equal=b == fb and b2 == fb,
          n_points_rebuilt=prec["n_final"])
    # ---------------- P05
    if not comps:
        R.set("P05", stats["components"] == {} and np.array_equal(c2w_in, ctx["c2w_train"]), note="clean: no component")
    for kind, level in comps:
        st = stats["components"][kind]
        lh = st["l_hat"]
        if kind in V.GEOM_KINDS:
            before, after = stages_re[kind]                  # own stage (WP4 v4, 23.3); = clean -> input for WP2 conditions
            m = VP.measured_pose(kind, before, after)
            R.set("P05", rel_close(m["l_hat"], lh, 1e-12), kind=kind, recomputed=m["l_hat"], stored=lh)
            if kind in ("pose_rot", "pose_trans"):
                z = npz["%s__z" % kind]
                rms_z = math.sqrt(float((z * z).sum(1).mean()))
                expect = level / math.sqrt(3.0) * rms_z
                if kind == "pose_rot":
                    assert np.all(np.linalg.norm(z, axis=1) * math.radians(level) / math.sqrt(3.0) < math.pi)
                R.set("P05", rel_close(lh, expect, 1e-9), kind=kind, definition=expect)
            elif kind == "drift_scale":
                R.set("P05", rel_close(lh, level, 1e-9), kind=kind, definition=level)
            elif kind == "drift_yaw":
                R.set("P05", rel_close(lh, level, 1e-6) and st["max_abs_psi_hat_minus_psi_deg"] <= 1e-6, kind=kind,
                      definition=level, max_psi_err=st["max_abs_psi_hat_minus_psi_deg"])
            elif kind == "drift_trans":                                             # WP4 v4 (FROZEN_RULES_v4_pose.md section 18)
                R.set("P05", rel_close(lh, level, 1e-9), kind=kind, definition=level)
        elif kind == "blur":
            R.set("P05", lh == level, kind=kind)
        elif kind == "exposure":
            z = np.array([V.draw_exposure_z(scene, k, p) for p in keep])
            R.set("P05", np.array_equal(z, npz["exposure__z"]) and rel_close(lh, level * float(np.std(z)), 1e-12), kind=kind,
                  definition=level * float(np.std(z)), max_abs_g_hat_minus_g_record_only=st["max_abs_g_hat_minus_g"])
        elif kind == "noise":
            s1 = s2 = nv = 0.0
            for p in keep:
                cur = V.read_rgb(os.path.join(cdir, train[p]["rgb"])).astype(np.float64)
                if len(img_comps) == 1:
                    base = VC.clean_rgb(scene, train[p]).astype(np.float64)
                else:                                   # noise after exposure: its input is the regenerated exposure image
                    base = None
                if base is None:
                    continue
                d = cur - base
                s1 += d.sum()
                s2 += (d * d).sum()
                nv += d.size
            if nv:
                mu = s1 / nv
                rec = math.sqrt(max(0.0, s2 / nv - mu * mu))
                R.set("P05", rel_close(rec, lh, 1e-9), kind=kind, recomputed_from_files=rec, stored=lh, request=level)
            else:
                R.set("P05", regen and rel_close(math.sqrt(max(0.0, sum(regen[p]["noise"]["sum_d2"] for p in keep) /
                                                         sum(regen[p]["noise"]["n_values"] for p in keep) -
                                                         (sum(regen[p]["noise"]["sum_d"] for p in keep) /
                                                          sum(regen[p]["noise"]["n_values"] for p in keep)) ** 2)), lh, 1e-9),
                      kind=kind, note="joint: noise stage recomputed from the regenerated chain")
        elif kind == "stride":
            R.set("P05", lh == level and keep == VP.stride_keep(ctx["n_train"], level, k), kind=kind)
    # ---------------- PLY
    hdr = open(os.path.join(cdir, "sparse_pc.ply"), "rb").read(400).split(b"end_header")[0].decode("ascii", "replace")
    n_hdr = int([l for l in hdr.splitlines() if l.startswith("element vertex")][0].split()[-1])
    pc = man["pointcloud"]
    R.set("PLY", n_hdr == pc["n_final"] and pc["built_twice_identical"] is True and pc["sha256"] == V.sha256_bytes(fb),
          n_header=n_hdr, n_manifest=pc["n_final"])
    # ---------------- N1
    n1(cdir, clean_dir, ctx, tf, n_hdr, R, rep)


def dataparser_outputs(cond_dir, scale):
    import tyro
    from nerfstudio.data.dataparsers.nerfstudio_dataparser import NerfstudioDataParserConfig
    args = ["--data", cond_dir] + VC.dataparser_option_list(scale)
    cfg = tyro.cli(tyro.conf.FlagConversionOff[NerfstudioDataParserConfig], args=args,
                   default=NerfstudioDataParserConfig(load_3D_points=True))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        dp = cfg.setup()
        outs = {s: dp.get_dataparser_outputs(split=s) for s in ("train", "val", "test")}
    return cfg, outs, buf.getvalue()


def n1(cdir, clean_dir, ctx, tf, n_hdr, R, rep):
    import torch
    s = ctx["scale"]
    cfg, out, log = dataparser_outputs(cdir, s)
    _, cl, _ = dataparser_outputs(clean_dir, s)
    rep["n1_config"] = {k: str(getattr(cfg, k)) for k in ("orientation_method", "center_method", "auto_scale_poses", "scale_factor",
                                                          "load_3D_points")}
    R.set("N1", cfg.orientation_method == "none" and cfg.center_method == "none" and cfg.auto_scale_poses is False and
          cfg.scale_factor == s and cfg.load_3D_points is True, parsed_config_ok=True)
    for sp in ("train", "val", "test"):
        R.set("N1", float(out[sp].dataparser_scale) == s and float(cl[sp].dataparser_scale) == s, split=sp,
              scale=float(out[sp].dataparser_scale))
        # orientation/center 'none' -> transform = I; the recorded dataparser_transform = I . [applied_transform; 0001] = T
        dpt = out[sp].dataparser_transform.double()
        dT = float((dpt - torch.from_numpy(np.asarray(ctx["T"], dtype=np.float64))).abs().max())
        R.set("N1", dT <= V.NORM_TOL, split=sp, dataparser_transform_minus_T=dT)
    for sp in ("val", "test"):
        a, b = out[sp].cameras.camera_to_worlds, cl[sp].cameras.camera_to_worlds
        d = float((a.double() - b.double()).abs().max()) if a.shape == b.shape else float("inf")
        # nerfstudio keeps '<cond dir>/../../frames/...': compare the normalised paths (same physical clean frame)
        na = [os.path.normpath(str(x)) for x in out[sp].image_filenames]
        nb = [os.path.normpath(str(x)) for x in cl[sp].image_filenames]
        R.set("N1", d <= V.NORM_TOL and na == nb and len(na) > 0, split=sp, max_abs_c2w_diff_vs_clean=d,
              bitwise=bool(a.shape == b.shape and torch.equal(a, b)), same_frames=na == nb)
    ent = {f["file_path"]: f for f in tf["frames"]}
    exp = np.array([ent[x]["transform_matrix"] for x in tf["train_filenames"]], dtype=np.float32)[:, :3, :4]
    exp[:, :, 3] *= np.float32(s)
    got = out["train"].cameras.camera_to_worlds.numpy()
    dtr = float(np.abs(got.astype(np.float64) - exp.astype(np.float64)).max()) if got.shape == exp.shape else float("inf")
    R.set("N1", dtr <= V.NORM_TOL, train_c2w_vs_transforms_times_s=dtr)
    names = [os.path.normpath(os.path.join(cdir, x)) for x in tf["train_filenames"]]
    R.set("N1", [os.path.normpath(str(x)) for x in out["train"].image_filenames] == names, train_names_equal=True)
    intr = ctx["intr"]
    for sp in ("train", "val", "test"):
        cam = out[sp].cameras
        f32 = lambda x: float(np.float32(x))
        ok = (bool((cam.fx == f32(intr["fx"])).all()) and bool((cam.fy == f32(intr["fy"])).all()) and
              bool((cam.cx == f32(intr["cx"])).all()) and bool((cam.cy == f32(intr["cy"])).all()) and
              bool((cam.width == intr["w"]).all()) and bool((cam.height == intr["h"]).all()) and
              bool((cam.camera_type == 1).all()) and
              (cam.distortion_params is None or float(cam.distortion_params.abs().max()) == 0.0))
        R.set("N1", ok, split=sp, intrinsics_ok=ok, fx=float(cam.fx[0]), fy=float(cam.fy[0]), cx=float(cam.cx[0]),
              cy=float(cam.cy[0]), w=int(cam.width[0]), h=int(cam.height[0]), camera_type=int(cam.camera_type[0]))
    pts = out["train"].metadata.get("points3D_xyz")
    R.set("N1", pts is not None and int(pts.shape[0]) == n_hdr, n_points_dataparser=None if pts is None else int(pts.shape[0]))
    R.set("N1", not any(m.startswith("gsplat") for m in sys.modules) and not torch.cuda.is_initialized(),
          gsplat_imported=any(m.startswith("gsplat") for m in sys.modules))
    rep["n1_dataparser_log_tail"] = log[-1500:]


if __name__ == "__main__":
    main()
