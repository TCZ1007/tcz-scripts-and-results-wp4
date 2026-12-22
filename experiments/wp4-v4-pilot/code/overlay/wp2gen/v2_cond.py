#!/usr/bin/env python
"""WP2 v2 condition builder library (EXPERIMENT_PLAN §2.4-§2.6, §4, §7.4), written for this workspace in s03 (2026-12-02).
Normalization (nerfstudio's own auto_orient_and_center_poses on the clean training cameras), init point cloud (WP1/pilot
tum_lib primitives with the scene's intrinsics), transforms.json, perturbation application, manifest. CPU only; imports
torch and nerfstudio.cameras.camera_utils (never gsplat, never a nerfstudio model).

Condition directory = data/<scene_dir>/<group>/<name>/ (always two levels below the scene dir, so the clean frames are at
'../../frames/...' for every condition: transforms.json does not depend on the group; S03-2).
  transforms.json          all held-out frames + kept training frames (time order), transform_matrix = T . c2w_gl
                           (float32 torch, one batch over ALL scene frames so the held-out values never depend on the
                           condition), applied_transform = T, ply_file_path = sparse_pc.ply, {train,val,test}_filenames
  sparse_pc.ply            plan §2.5 points from the kept training frames, own input poses and own (perturbed) colours,
                           clean depth; x T (float32 torch); built twice, bytes must match
  rgb/<name>.png           perturbed training images (image kinds only); everything else references ../../frames/
  pert.npz, pert_stats.json, CONDITION_MANIFEST.json
"""
import math
import multiprocessing as mp
import os
import shutil
import tempfile
import time

import numpy as np

import tum_lib as tl
import v2_common as V
import v2_pert as VP

GENERATOR_FILES = ("v2_common.py", "v2_pert.py", "v2_cond.py", "tum_lib.py")
SELFTEST_PREFIX = "selftest_"


def n_workers():
    try:
        return max(1, int(os.environ.get("V2_WORKERS", "0"))) if os.environ.get("V2_WORKERS") else min(12, os.cpu_count() or 1)
    except ValueError:
        return 1


# ============================================================================================ normalization §2.4
def compute_norm(c2w_cv_train):
    """plan §2.4: c2w_gl = c2w_cv @ diag(1,-1,-1,1) (float32 torch, time order) -> nerfstudio
    auto_orient_and_center_poses(method='up', center_method='poses') -> T (3x4 float32); s = 1/max|t'| exactly as
    nerfstudio_dataparser.py:244-246 (scale_factor = 1.0; scale_factor /= float(torch.max(torch.abs(poses[:, :3, 3]))))."""
    import torch
    from nerfstudio.cameras import camera_utils
    gl = np.asarray(c2w_cv_train, dtype=np.float64) @ V.GL_FLIP4
    poses = torch.from_numpy(np.array(gl).astype(np.float32))
    oriented, T = camera_utils.auto_orient_and_center_poses(poses, method="up", center_method="poses")
    s = 1.0
    s /= float(torch.max(torch.abs(oriented[:, :3, 3])))
    return T.numpy().astype(np.float32), s, oriented.numpy()


def apply_T_poses(T34, c2w_gl_all):
    """T (3x4 float32) @ poses (N,4,4) float32, batched torch (= nerfstudio's oriented_poses = transform @ poses).
    -> (N,4,4) float32 with last row [0,0,0,1]"""
    import torch
    Pt = torch.from_numpy(np.asarray(c2w_gl_all, dtype=np.float64).astype(np.float32))
    T = torch.from_numpy(np.asarray(T34, dtype=np.float32))
    out = (T @ Pt).numpy()
    full = np.zeros((len(out), 4, 4), dtype=np.float32)
    full[:, :3, :] = out
    full[:, 3, 3] = 1.0
    return full


def apply_T_points(T34, xyz):
    """[xyz, 1] @ T.T in float32 torch (= nerfstudio _load_3D_points before its *scale)"""
    import torch
    p = torch.from_numpy(np.asarray(xyz, dtype=np.float32))
    T = torch.from_numpy(np.asarray(T34, dtype=np.float32))
    return (torch.cat((p, torch.ones_like(p[..., :1])), -1) @ T.T).numpy()


# ============================================================================================ point cloud §2.5
def build_init_points_intr(frames, intr):
    """tum_lib.build_init_points with the scene's intrinsics (tum_lib hard-codes the fr3 INTR); identical composition:
    every 4th pixel, 0.1-5 m, cam_to_world, voxel 0.02 m mean, cap 300k with default_rng(0). Test T21 checks bitwise
    equality with tum_lib.build_init_points for the fr3 intrinsics."""
    xs, cs = [], []
    n_frames = 0
    for rgb, depth_u16, c2w in frames:
        d = depth_u16.astype(np.float64) / tl.DEPTH_PNG_PER_METRE
        pts, vv, uu = tl.backproject(d, intr, tl.PLY_PIXEL_STRIDE)
        xs.append(tl.cam_to_world(pts, c2w))
        cs.append(rgb[vv, uu, :3])
        n_frames += 1
    xyz = np.concatenate(xs) if xs else np.zeros((0, 3))
    col = np.concatenate(cs) if cs else np.zeros((0, 3), np.uint8)
    n_raw = len(xyz)
    vx, vc, _ = tl.voxel_downsample_mean(xyz, col, tl.PLY_VOXEL_M)
    n_vox = len(vx)
    cx_, cc_, capped = tl.cap_points(vx, vc, tl.PLY_MAX_POINTS, tl.PLY_SEED)
    return {"xyz": cx_, "rgb": cc_, "n_frames": n_frames, "n_raw_points": n_raw, "n_after_voxel": n_vox,
            "cap_applied": capped, "n_final": len(cx_)}


def ply_bytes(T34, frames_iter_fn, intr):
    """one complete PLY build -> (bytes, record). frames_iter_fn() yields (rgb_u8, depth_u16, c2w_cv)."""
    r = build_init_points_intr(frames_iter_fn(), intr)
    pts = apply_T_points(T34, r["xyz"].astype(np.float32))
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "p.ply")
        tl.write_ply(p, pts.astype(np.float32), r["rgb"])
        with open(p, "rb") as f:
            b = f.read()
    rec = {k: r[k] for k in ("n_frames", "n_raw_points", "n_after_voxel", "cap_applied", "n_final")}
    return b, rec


# ============================================================================================ components
def normalize_comps(comps):
    """[(kind, level)] -> sorted by the stacking order; validates kinds, levels and the allowed combinations"""
    out = []
    for kind, level in comps:
        if kind not in V.KIND_ID:
            raise ValueError("unknown kind %r" % kind)
        level = int(level) if kind == "stride" else float(level)
        if not math.isfinite(level) or level < 0:
            raise ValueError("bad level %r for %s" % (level, kind))
        out.append((kind, level))
    out.sort(key=lambda c: V.STACK_ORDER.index(c[0]))
    kinds = tuple(c[0] for c in out)
    if len(set(kinds)) != len(kinds):
        raise ValueError("kind repeated: %s" % (kinds,))
    if (len(kinds) > 2 or (len(kinds) == 2 and tuple(sorted(kinds)) not in [tuple(sorted(p)) for p in V.JOINT_PAIRS])) \
            and not is_v4p_combo(kinds):
        raise ValueError("combination %s is not a plan §7.4 joint pair nor a WP4 v4 combination" % (kinds,))
    return out


def is_wp2_combo(kinds):
    """a WP2 condition: at most one kind, or a plan §7.4 joint pair (incl. the WP4 v3 Mixed pair)"""
    kinds = tuple(kinds)
    return len(kinds) <= 1 or (len(kinds) == 2 and tuple(sorted(kinds)) in [tuple(sorted(p)) for p in V.JOINT_PAIRS])


def is_v4p_combo(kinds):
    """WP4 v4 (FROZEN_RULES_v4_pose.md section 23.3): 2..V4P_MAX_COMPS distinct kinds from V4P_COMBO_KINDS that are not
    already a WP2 condition"""
    kinds = tuple(kinds)
    return (not is_wp2_combo(kinds) and 2 <= len(kinds) <= V.V4P_MAX_COMPS and len(set(kinds)) == len(kinds)
            and all(x in V.V4P_COMBO_KINDS for x in kinds))


def scene_context(scene):
    """everything a build/check needs about the clean scene (verifies split lock and norm)"""
    S = V.load_scene(scene)
    N = V.load_norm(scene, S)
    intr = S["intrinsics"]
    ctx = {"scene": scene, "S": S, "N": N, "intr": intr, "T": N["T_f32"], "scale": N["scale"]}
    ctx["train"] = S["by_split"]["train"]
    ctx["n_train"] = len(ctx["train"])
    ctx["c2w_train"] = S["c2w_train"]
    return ctx


def gt_trajectory(scene):
    return VP.Trajectory(tl.read_tum_list(os.path.join(V.raw_dir(scene), "groundtruth.txt")))


def clean_rgb(scene, fr):
    return V.read_rgb(V.frame_path(scene, fr["rgb"]))


def clean_depth_u16(scene, fr):
    return V.read_depth_u16(V.frame_path(scene, fr["depth"]))


# ---------------------------------------------------------------------------- image chain (one training frame)
_W = {}


def _image_chain(args):
    """worker: apply the image components (stacking order blur -> exposure -> noise) to one training frame.
    args = (scene, j, frame dict, comps, k, out_path or None, intr). Returns (j, stats, sha256 or None, out array or None)."""
    scene, j, fr, comps, k, out_path, intr = args
    img = clean_rgb(scene, fr)
    clean = img
    st = {}
    for kind, level in comps:
        if kind == "blur":
            if "traj" not in _W or _W.get("traj_scene") != scene:
                _W["traj"], _W["traj_scene"] = gt_trajectory(scene), scene
            depth = clean_depth_u16(scene, fr).astype(np.float64) / V.DEPTH_PNG_PER_METRE
            rel, nc0 = VP.traj_rel_fn(_W["traj"], float(fr["rgb_ts"]))
            new, b = VP.blur_apply(img, depth, intr, rel, float(level))
            b["n_time_clamped"] += nc0
            st["blur"] = b
        elif kind == "exposure":
            z = V.draw_exposure_z(scene, k, j)
            g = float(level) * z
            new, nclip, base = VP.exposure_apply(img, g)
            ghat, nmid = VP.estimate_gain(img, new)
            st["exposure"] = {"z": z, "g": g, "new_clip": nclip, "base_below_1": base, "g_hat": ghat, "n_midtone": nmid}
        elif kind == "noise":
            h, w = img.shape[:2]
            z = V.draw_noise_z(scene, k, j, h, w)
            new, nclip = VP.noise_apply(img, level, z)
            d = new.astype(np.float64) - img.astype(np.float64)
            st["noise"] = {"n_clip": nclip, "n_values": int(img.size), "sum_d": float(d.sum()), "sum_d2": float((d * d).sum())}
        else:
            continue
        diff = new.astype(np.float64) - img.astype(np.float64)
        st.setdefault("stage_rms_dn", {})[kind] = float(np.sqrt((diff * diff).mean()))
        img = new
    d_all = img.astype(np.float64) - clean.astype(np.float64)
    st["total_sum_d2"] = float((d_all * d_all).sum())
    st["n_values"] = int(img.size)
    sha = None
    if out_path is not None:
        V.write_rgb_png(out_path, img)
        sha = V.sha256_file(out_path)
        return j, st, sha, None
    return j, st, sha, img


def run_image_chain(scene, jobs, workers=None):
    """jobs: list of args for _image_chain; returns list of results ordered by j"""
    workers = workers or n_workers()
    if workers <= 1 or len(jobs) <= 1:
        res = [_image_chain(a) for a in jobs]
    else:
        ctx = mp.get_context("fork")
        with ctx.Pool(workers) as pool:
            res = pool.map(_image_chain, jobs, chunksize=1)
    return sorted(res, key=lambda r: r[0])


# ---------------------------------------------------------------------------------------------- pose chain
def pose_chain(ctx, comps, k):
    """apply the geometric components to the clean training poses (full training list, time order).
    Returns (c2w_in (n,4,4) float64, {kind: per-frame dict incl. z})"""
    c2w, per, _ = pose_stages(ctx, comps, k)
    return c2w, per


def pose_stages(ctx, comps, k):
    """pose_chain plus, per geometric kind, the poses before and after its own stage: {kind: (c2w_before, c2w_after)}.
    Order: V.GEOM_APPLY_ORDER (WP4 v4, FROZEN_RULES_v4_pose.md 23.3: drift first, jitter on top).  For one geometric kind
    and for the Mixed pair this is the order WP2 used (STACK_ORDER), so those conditions are unchanged."""
    c2w = ctx["c2w_train"].copy()
    per, stages = {}, {}
    geo = sorted((c for c in comps if c[0] in V.GEOM_KINDS), key=lambda c: V.GEOM_APPLY_ORDER.index(c[0]))
    for kind, level in geo:
        z = (V.draw_pose_z(ctx["scene"], kind, k, ctx["n_train"]) if kind in ("pose_rot", "pose_trans", "drift_trans")
             else None)                                                             # drift_trans: WP4 v4 (FROZEN_RULES_v4_pose.md section 18)
        before = c2w
        c2w, p = VP.perturb_poses(kind, level, c2w, z)
        if z is not None:
            p["z"] = z
        per[kind] = p
        stages[kind] = (before, c2w)
    return c2w, per, stages


def kept_positions(ctx, comps, k):
    for kind, level in comps:
        if kind == "stride":
            return VP.stride_keep(ctx["n_train"], level, k)
    return list(range(ctx["n_train"]))


# ------------------------------------------------------------------------------------------ transforms.json
def frames_relpath(rel):
    return "../../frames/" + rel


def make_transforms(ctx, c2w_in_train, keep, own_rgb):
    """transforms.json dict. own_rgb: set of training positions whose rgb lives in the condition dir (image kinds)."""
    S = ctx["S"]
    frames_all = S["frames"]
    c2w_all = S["c2w_all"].copy()
    for p, fr in enumerate(ctx["train"]):
        c2w_all[fr["i"]] = c2w_in_train[p]
    scene_m = apply_T_poses(ctx["T"], c2w_all @ V.GL_FLIP4)          # one batch over ALL scene frames
    pos_of = {fr["i"]: p for p, fr in enumerate(ctx["train"])}
    keep = set(keep)
    out_frames, lists = [], {"train": [], "val": [], "test": []}
    for fr in frames_all:
        if fr["split"] == "train" and pos_of[fr["i"]] not in keep:
            continue
        if fr["split"] == "train" and pos_of[fr["i"]] in own_rgb:
            fp = fr["rgb"]                                            # 'rgb/<name>.png' inside the condition dir
        else:
            fp = frames_relpath(fr["rgb"])
        out_frames.append({"file_path": fp, "depth_file_path": frames_relpath(fr["depth"]),
                           "transform_matrix": [[float(x) for x in row] for row in scene_m[fr["i"]]]})
        lists[fr["split"]].append(fp)
    intr = ctx["intr"]
    tf = {"camera_model": "PINHOLE", "fl_x": intr["fx"], "fl_y": intr["fy"], "cx": intr["cx"], "cy": intr["cy"],
          "w": int(intr["w"]), "h": int(intr["h"]), "ply_file_path": "sparse_pc.ply",
          "applied_transform": [[float(x) for x in row] for row in ctx["T"]],
          "train_filenames": lists["train"], "val_filenames": lists["val"], "test_filenames": lists["test"],
          "frames": out_frames}
    return tf


# ============================================================================================ build
def is_selftest_group(group):
    return group.startswith(SELFTEST_PREFIX)


def build_condition(scene, comps, k, group="conditions", hooks=None, log=print, ctx=None, workers=None):
    """Build one condition into data/<scene_dir>/<group>/<name>/ (refuses to overwrite).
    hooks (negative controls / known-answer only, refused outside selftest_* groups):
      {'ply_poses': 'clean'}  build the PLY with the CLEAN poses (plan §2.5 negative control)
      {'allow_zero': True}    allow level 0 (zero-perturbation generator check)"""
    t0 = time.time()
    hooks = dict(hooks or {})
    import re
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_]*", group or ""):
        raise ValueError("group must be one plain path component ([A-Za-z0-9_], not '.'/'..'): %r" % group)
    if hooks and not is_selftest_group(group):
        raise RuntimeError("hooks are only allowed in selftest_* groups")
    comps = normalize_comps(comps)
    v4p_combo = is_v4p_combo([c[0] for c in comps])
    if v4p_combo and group != V.V4P_GROUP and not is_selftest_group(group):
        raise ValueError("WP4 v4 combinations are generated only into group %r (FROZEN_RULES_v4_pose.md 23.3)" % V.V4P_GROUP)
    if len(comps) == 2 and scene != "fr1" and tuple(c[0] for c in comps) not in V.JOINT_PAIRS_ALL_SCENES and not v4p_combo:
        # WP4 v3 (K5): the Mixed pair (pose_rot, pose_trans) is also allowed on fr3; every other joint stays fr1-only
        raise ValueError("joint conditions exist only for fr1 (plan §7.4)")
    for kind, level in comps:
        if level <= 0 and not hooks.get("allow_zero"):
            raise ValueError("level must be > 0 (%s %r)" % (kind, level))
        if kind == "stride" and level < 2:
            raise ValueError("stride must be >= 2")
    k = int(k)
    if k < 0:
        raise ValueError("k must be >= 0")
    ctx = ctx or scene_context(scene)
    levels_lock = V.P(scene, "levels.lock.json")
    if group == "conditions" and comps:
        if not os.path.exists(levels_lock):
            raise RuntimeError("production conditions need levels.lock.json (plan §4.6)")
        V.load_levels(scene)                     # raises if levels.json does not match its lock
    name = V.cond_name(scene, comps, k)
    gdir = os.path.join(V.scene_dir(scene), group)
    out_dir = os.path.join(gdir, name)
    if os.path.lexists(out_dir):
        raise FileExistsError(out_dir)
    os.makedirs(gdir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".tmp_%s_" % name, dir=gdir)
    try:
        man = _build_into(ctx, comps, k, tmp, name, group, hooks, workers)
        man["wall_s"] = round(time.time() - t0, 2)
        V.write_json(os.path.join(tmp, "CONDITION_MANIFEST.json"), man)
        V.make_readonly_tree(tmp)
        os.chmod(tmp, 0o755)
        os.rename(tmp, out_dir)
        os.chmod(out_dir, 0o555)
    except BaseException:
        if os.path.exists(tmp):
            V.make_writable_tree(tmp)
            shutil.rmtree(tmp)
        raise
    log("built %s (%s) in %.1f s" % (out_dir, ", ".join("%s=%s" % c for c in comps) or "clean", time.time() - t0))
    return out_dir, man


def _build_into(ctx, comps, k, out, name, group, hooks, workers):
    scene, intr = ctx["scene"], ctx["intr"]
    train = ctx["train"]
    n = ctx["n_train"]
    keep = kept_positions(ctx, comps, k)
    if len(keep) < 2:
        raise RuntimeError("fewer than 2 training frames kept")
    c2w_in, pose_per, stages = pose_stages(ctx, comps, k)
    img_comps = [c for c in comps if c[0] in V.IMAGE_KINDS]
    own_rgb = set(keep) if img_comps else set()
    img_stats = {}
    rgb_sha = {}
    if img_comps:
        os.makedirs(os.path.join(out, "rgb"))
        jobs = [(scene, p, train[p], img_comps, k, os.path.join(out, train[p]["rgb"]), intr) for p in keep]
        for j, st, sha, _ in run_image_chain(scene, jobs, workers):
            img_stats[j] = st
            rgb_sha[j] = sha

    def rgb_of(p):
        return V.read_rgb(os.path.join(out, train[p]["rgb"])) if p in own_rgb else clean_rgb(scene, train[p])

    ply_c2w = ctx["c2w_train"] if hooks.get("ply_poses") == "clean" else c2w_in

    def frames_iter():
        for p in keep:
            yield rgb_of(p), clean_depth_u16(scene, train[p]), ply_c2w[p]

    b1, prec = ply_bytes(ctx["T"], frames_iter, intr)
    b2, _ = ply_bytes(ctx["T"], frames_iter, intr)
    if b1 != b2:
        raise RuntimeError("PLY differs between two builds")
    with open(os.path.join(out, "sparse_pc.ply"), "wb") as f:
        f.write(b1)
    tf = make_transforms(ctx, c2w_in, keep, own_rgb)
    V.write_json(os.path.join(out, "transforms.json"), tf)
    stats = condition_stats(ctx, comps, k, c2w_in, pose_per, keep, img_stats, stages=stages)
    npz = {"kinds": np.array([c[0] for c in comps]), "levels": np.array([float(c[1]) for c in comps]), "k": np.array(k),
           "train_rgb": np.array([fr["rgb"] for fr in train]), "kept_positions": np.array(keep, dtype=np.int64),
           "c2w_clean": ctx["c2w_train"], "c2w_input": c2w_in}
    for kind, p in pose_per.items():
        for key, val in p.items():
            npz["%s__%s" % (kind, key)] = np.asarray(val)
    if any(c[0] == "exposure" for c in comps):
        npz["exposure__z"] = np.array([img_stats[p]["exposure"]["z"] for p in keep])
        npz["exposure__g"] = np.array([img_stats[p]["exposure"]["g"] for p in keep])
        npz["exposure__g_hat"] = np.array([img_stats[p]["exposure"]["g_hat"] for p in keep])
    if any(c[0] == "blur" for c in comps):
        for key in ("M", "p99_endpoint_blur_px", "mean_endpoint_blur_px", "projection_coverage", "source_depth_valid_frac",
                    "n_time_clamped", "n_px_no_valid_sample", "n_depth_replaced"):
            npz["blur__" + key] = np.array([img_stats[p]["blur"][key] for p in keep])
    np.savez(os.path.join(out, "pert.npz"), **npz)
    V.write_json(os.path.join(out, "pert_stats.json"), stats)
    files = {}
    for dp, _, fns in os.walk(out):
        for fn in sorted(fns):
            if fn == "CONDITION_MANIFEST.json":
                continue
            rel = os.path.relpath(os.path.join(dp, fn), out)
            files[rel] = V.sha256_file(os.path.join(dp, fn))
    S = ctx["S"]
    referenced = {}
    for fr in tf["frames"]:
        for key in ("file_path", "depth_file_path"):
            if fr[key].startswith("../../frames/"):
                referenced[fr[key]] = None
    sha_by_rel = {}
    for f in S["frames"]:
        sha_by_rel[frames_relpath(f["rgb"])] = f["rgb_sha256"]
        sha_by_rel[frames_relpath(f["depth"])] = f["depth_sha256"]
    referenced = {r: sha_by_rel[r] for r in sorted(referenced)}
    lv_lock = V.P(scene, "levels.lock.json")
    man = {"name": name, "scene": scene, "group": group, "selftest": is_selftest_group(group),
           "components": [{"kind": c[0], "level": c[1], "unit": V.UNIT_LONG[c[0]], "kind_id": V.KIND_ID[c[0]]} for c in comps],
           "k": k, "k_matters": any(c[0] in V.RANDOM_KINDS or c[0] == "stride" for c in comps),
           "stream_rule": "PCG64(SeedSequence(entropy=%d, spawn_key=(scene_id, kind_id, k[, j])))" % V.ENTROPY,
           "hooks": hooks or None, "negative_control": hooks.get("ply_poses") == "clean",
           "n_train_kept": len(keep), "n_val": len(tf["val_filenames"]), "n_test": len(tf["test_filenames"]),
           "pointcloud": dict(prec, built_twice_identical=True, sha256=V.sha256_bytes(b1),
                              poses="clean (NEGATIVE CONTROL)" if hooks.get("ply_poses") == "clean" else "input poses",
                              colours="own training images (after image perturbations)", depth="clean registered depth",
                              constants={c: getattr(tl, c) for c in ("PLY_PIXEL_STRIDE", "PLY_VOXEL_M", "PLY_MAX_POINTS",
                                                                     "PLY_SEED", "DEPTH_MIN_M", "DEPTH_MAX_M")}),
           "files_sha256": files, "referenced_clean_files_sha256": referenced,
           "generator_sha256": {f: V.sha256_file(os.path.join(V.HERE, f)) for f in GENERATOR_FILES},
           "lib_versions": V.lib_versions(),
           "split_lock_sha256": S["split_lock_sha256"], "norm_json_sha256": V.sha256_file(V.P(scene, "norm.json")),
           "levels_lock_sha256": V.sha256_file(lv_lock) if os.path.exists(lv_lock) else None,
           "sequence_metadata_sha256": {f: V.sha256_file(os.path.join(V.raw_dir(scene), f)) for f in ("groundtruth.txt", "rgb.txt")},
           "normalization": {"T": [[float(x) for x in r] for r in ctx["T"]], "scale": ctx["scale"],
                             "dataparser_options": dataparser_option_list(ctx["scale"])},
           "host": V.host(), "created": V.now_iso()}
    return man


def dataparser_option_list(scale):
    """plan §2.4: the four dataparser options of every run (s04's wrapper must use exactly these)"""
    return ["--orientation-method", "none", "--center-method", "none", "--auto-scale-poses", "False",
            "--scale-factor", repr(float(scale))]


# ============================================================================================ statistics
def condition_stats(ctx, comps, k, c2w_in, pose_per, keep, img_stats, stages=None):
    """pert_stats.json: per component the request l, the measured l_hat (plan §4.2) and the recorded extras.
    stages (pose_stages): a geometric kind's l_hat is measured on its own stage (poses before -> after it; WP4 v4, 23.3).
    For one geometric kind and for the Mixed pair this equals measuring clean -> input, bit for bit."""
    scene = ctx["scene"]
    out = {"scene": scene, "k": k, "n_train": ctx["n_train"], "n_kept": len(keep), "components": {}}
    clean = ctx["c2w_train"]
    for kind, level in comps:
        rec = {"request": level, "unit": V.UNIT_LONG[kind]}
        if kind in V.GEOM_KINDS:
            before, after = stages[kind] if stages else (clean, c2w_in)
            m = VP.measured_pose(kind, before, after)
            rec["l_hat"] = m["l_hat"]
            for key, val in m.items():
                if key != "l_hat" and np.ndim(val) == 0:
                    rec[key] = float(val)
            if kind == "drift_yaw":
                rec["psi_end_deg"] = float(pose_per[kind]["psi_deg"][-1])
                rec["psi_hat_end_deg"] = float(m["psi_hat_deg"][-1])
                rec["max_abs_psi_hat_minus_psi_deg"] = float(np.abs(m["psi_hat_deg"] - pose_per[kind]["psi_deg"]).max())
            if kind in ("drift_scale", "drift_yaw", "drift_trans"):
                rec["path_length_m"] = float(m["path_m"][-1])
            if kind == "drift_trans":
                rec["walk_amplitude_sqrt_m"] = float(pose_per[kind]["a"])
            rec.update({"input_vs_clean": V.ate_rpe(c2w_in, clean)})
            depths = [clean_depth_u16(scene, ctx["train"][p]).astype(np.float64) / V.DEPTH_PNG_PER_METRE for p in keep]
            db = VP.dbar_frames(depths, clean[keep], c2w_in[keep], ctx["intr"], strict=False)
            rec["d_bar_px_all_train"] = db["d_bar_px"]
            rec["d_bar_n_frames_nan"] = db["n_frames_nan"]
            rec["d_bar_n_dropped_proj_depth"] = db["n_dropped_proj_depth"]
        elif kind == "blur":
            b = [img_stats[p]["blur"] for p in keep]
            rec["l_hat"] = float(level)
            pv = [x["p90_endpoint_blur_px"] for x in b]
            mv = [x["mean_endpoint_blur_px"] for x in b]
            rec.update({"mean_blur_px_mean_over_frames": _nanmean(mv), "p90_blur_px_mean_over_frames": _nanmean(pv),
                        "projection_coverage_mean": float(np.mean([x["projection_coverage"] for x in b])),
                        "source_depth_valid_frac_mean": float(np.mean([x["source_depth_valid_frac"] for x in b])),
                        "M_min": int(min(x["M"] for x in b)), "M_max": int(max(x["M"] for x in b)),
                        "n_frames_endpoint_set_empty": int(sum(x["endpoint_set_empty"] for x in b)),
                        "n_time_clamped": int(sum(x["n_time_clamped"] for x in b)),
                        "n_depth_replaced": int(sum(x["n_depth_replaced"] for x in b)),
                        "n_px_no_valid_sample": int(sum(x["n_px_no_valid_sample"] for x in b)),
                        "exposure_midpoint_assumption": "t0 = RGB timestamp is the exposure centre"})
        elif kind == "exposure":
            e = [img_stats[p]["exposure"] for p in keep]
            g = np.array([x["g"] for x in e])
            gh = np.array([x["g_hat"] for x in e])
            fin = np.isfinite(gh)
            rec["l_hat"] = float(np.std(g))
            rec.update({"g_min": float(g.min()), "g_max": float(g.max()),
                        "new_clip_ratio": float(sum(x["new_clip"] for x in e)) / max(1, sum(x["base_below_1"] for x in e)),
                        "max_abs_g_hat_minus_g": float(np.abs(gh[fin] - g[fin]).max()) if fin.any() else float("nan"),
                        "n_frames_g_hat_nan": int((~fin).sum())})
        elif kind == "noise":
            e = [img_stats[p]["noise"] for p in keep]
            nv = float(sum(x["n_values"] for x in e))
            s1 = sum(x["sum_d"] for x in e)
            s2 = sum(x["sum_d2"] for x in e)
            mu = s1 / nv
            rec["l_hat"] = float(math.sqrt(max(0.0, s2 / nv - mu * mu)))
            rec.update({"mean_diff_dn": mu, "clip_ratio": float(sum(x["n_clip"] for x in e)) / nv})
        elif kind == "stride":
            rec["l_hat"] = int(level)
            rec.update(VP.stride_stats(clean, keep))
        if img_stats and kind in V.IMAGE_KINDS:
            rec["stage_rms_dn_mean_over_frames"] = float(np.mean([img_stats[p]["stage_rms_dn"][kind] for p in keep]))
        out["components"][kind] = rec
    if img_stats:
        tot = sum(img_stats[p]["total_sum_d2"] for p in keep)
        nv = sum(img_stats[p]["n_values"] for p in keep)
        out["image_rms_dn_all_train"] = math.sqrt(tot / nv)
    return out


def _nanmean(x):
    x = np.array(x, dtype=np.float64)
    return float(np.nanmean(x)) if np.isfinite(x).any() else float("nan")
