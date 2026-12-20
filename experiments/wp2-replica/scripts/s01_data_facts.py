#!/usr/bin/env python
"""s01 (wp2-replica): facts about the extracted NICE-SLAM Replica scenes, for the s02 frozen plan. CPU only, read-only.

Usage (va, env nerfstudio_wp2, CUDA_VISIBLE_DEVICES=""):
  python -I scripts/s01_data_facts.py --raw data/raw --v2data ~/vamr/wp2v2/data --out logs/data/s01_data_facts.json
  python -I scripts/s01_data_facts.py --selftest-tum ~/vamr/wp2v2/data/fr3_long_office_household --out <json> [--selftest-flip]
     (self-test of the pose-convention check on v2 fr3, whose poses are known OpenCV c2w: must pick "opencv";
      with --selftest-flip the poses are first stored as OpenGL c2w and it must pick "opengl")

What it records (brief s01 §4):
  * cam_params.json content; per scene frame count, file-name pattern, image size / channels / bit depth;
  * depth in metres (png / scale): zero fraction, quantiles 1/5/50/95/99 %, max, fraction > 5.0 m (every 10th frame);
  * traj.txt: line count vs frames, 16 numbers per line = row-major 4x4, last row, rotation orthogonality, det;
  * pose convention: back-project frame i with its depth, re-project into frame i+off under "traj = OpenCV c2w" and
    "traj = OpenGL c2w" (c2w_cv = c2w_gl @ diag(1,-1,-1,1)); depth residual + photometric error per hypothesis;
    plus, for the winner, depth = z-depth vs ray length and a depth-scale sweep;
  * motion statistics of adjacent raw frames (Replica: no timestamps -> per frame; per second only under a nominal
    rate, labelled as an assumption) and of v2 fr3 / fr1 clean poses (split.json c2w_cv + rgb timestamps);
  * every-10th selection count and train/val/test counts with test i%8==0, val i%8==4.
"""
import argparse, glob, hashlib, json, math, os, re, sys, time

import numpy as np
from PIL import Image
import cv2

QS = [1, 5, 50, 95, 99]
F_GL = np.diag([1.0, -1.0, -1.0, 1.0])


def qdict(x, qs=(1, 5, 25, 50, 75, 95, 99)):
    x = np.asarray(x, dtype=np.float64)
    if x.size == 0:
        return None
    d = {f"p{q}": float(np.percentile(x, q)) for q in qs}
    d.update(min=float(x.min()), max=float(x.max()), mean=float(x.mean()), n=int(x.size))
    return d


def rot_angle_deg(R):
    c = (np.trace(R) - 1.0) / 2.0
    return float(np.degrees(np.arccos(np.clip(c, -1.0, 1.0))))


def find_cam_params(d):
    """Return the dict holding fx/fy/cx/cy (NICE-SLAM nests it under 'camera')."""
    if isinstance(d, dict):
        if all(k in d for k in ("fx", "fy", "cx", "cy")):
            return d
        for v in d.values():
            r = find_cam_params(v)
            if r is not None:
                return r
    return None


def load_traj(path):
    rows, bad = [], []
    with open(path) as f:
        lines = [ln for ln in f.read().splitlines()]
    nonempty = [ln for ln in lines if ln.strip()]
    for k, ln in enumerate(nonempty):
        v = ln.split()
        if len(v) != 16:
            bad.append((k, len(v)))
            continue
        rows.append(np.array([float(x) for x in v]).reshape(4, 4))
    return np.stack(rows), len(lines), len(nonempty), bad


def traj_checks(T):
    R = T[:, :3, :3]
    orth = np.abs(np.einsum("nji,njk->nik", R, R) - np.eye(3)).max(axis=(1, 2))
    det = np.linalg.det(R)
    last = T[:, 3, :]
    return {
        "last_row_max_abs_dev_from_0001": float(np.abs(last - np.array([0, 0, 0, 1.0])).max()),
        "orthogonality_max_abs(RtR-I)": qdict(orth, (50, 99)),
        "det": {"min": float(det.min()), "max": float(det.max())},
        "position_min_m": T[:, :3, 3].min(0).tolist(),
        "position_max_m": T[:, :3, 3].max(0).tolist(),
        "trajectory_length_m": float(np.linalg.norm(np.diff(T[:, :3, 3], axis=0), axis=1).sum()),
    }


def step_stats(T, dt=None):
    t = T[:, :3, 3]
    dtr = np.linalg.norm(np.diff(t, axis=0), axis=1)
    drot = np.array([rot_angle_deg(T[k, :3, :3].T @ T[k + 1, :3, :3]) for k in range(len(T) - 1)])
    out = {"n_steps": int(len(dtr)), "trans_step_m": qdict(dtr), "rot_step_deg": qdict(drot)}
    if dt is not None:
        dt = np.asarray(dt, dtype=np.float64)
        out["dt_s"] = qdict(dt)
        out["trans_speed_m_per_s"] = qdict(dtr / dt)
        out["rot_speed_deg_per_s"] = qdict(drot / dt)
    return out


# ---------------------------------------------------------------- reprojection check
def reproject(Ii, Di, Ij, Dj, Ti_cv, Tj_cv, K, depth_kind="z", stride=2):
    """Back-project frame i (depth Di, metres), re-project into j. Returns dict of errors."""
    h, w = Di.shape
    vs, us = np.mgrid[0:h:stride, 0:w:stride]
    d = Di[vs, us]
    m = d > 0
    us, vs, d = us[m].astype(np.float64), vs[m].astype(np.float64), d[m].astype(np.float64)
    x = (us - K[0, 2]) / K[0, 0]
    y = (vs - K[1, 2]) / K[1, 1]
    if depth_kind == "ray":  # depth value = distance along the ray -> z = d / |(x, y, 1)|
        d = d / np.sqrt(x * x + y * y + 1.0)
    Xc = np.stack([x * d, y * d, d], 0)
    Xw = Ti_cv[:3, :3] @ Xc + Ti_cv[:3, 3:4]
    Xj = Tj_cv[:3, :3].T @ (Xw - Tj_cv[:3, 3:4])
    z = Xj[2]
    ok = z > 0.05
    u2 = K[0, 0] * Xj[0] / np.where(ok, z, 1) + K[0, 2]
    v2 = K[1, 1] * Xj[1] / np.where(ok, z, 1) + K[1, 2]
    ui, vi = np.rint(u2).astype(np.int64), np.rint(v2).astype(np.int64)
    ok &= (ui >= 0) & (ui < w) & (vi >= 0) & (vi < h)
    n_src = int(len(z))
    if ok.sum() == 0:
        return {"n_src": n_src, "in_bounds_frac": 0.0}
    ui, vi, z, su, sv = ui[ok], vi[ok], z[ok], us[ok].astype(np.int64), vs[ok].astype(np.int64)
    dj = Dj[vi, ui].astype(np.float64)
    if depth_kind == "ray":
        xj = (ui - K[0, 2]) / K[0, 0]; yj = (vi - K[1, 2]) / K[1, 1]
        dj = dj / np.sqrt(xj * xj + yj * yj + 1.0)
    vd = dj > 0
    res = np.abs(z[vd] - dj[vd])
    # occlusion-tolerant summary: median and fraction within 1 cm / 5 cm
    photo = np.abs(Ii[sv, su].astype(np.float64) - Ij[vi, ui].astype(np.float64)).mean(axis=-1)
    return {
        "n_src": n_src,
        "in_bounds_frac": float(ok.sum() / n_src),
        "depth_res_median_m": float(np.median(res)) if res.size else None,
        "depth_res_within_1cm_frac": float((res < 0.01).mean()) if res.size else None,
        "depth_res_within_5cm_frac": float((res < 0.05).mean()) if res.size else None,
        "photo_mae_dn": float(photo.mean()),
        "photo_median_dn": float(np.median(photo)),
    }


def identity_photo(Ii, Ij):
    return float(np.abs(Ii.astype(np.float64) - Ij.astype(np.float64)).mean())


def convention_test(get_frame, T, K, n_frames, offsets=(10, 50), n_pairs=25, extra=True):
    """get_frame(k) -> (rgb uint8 HxWx3, depth metres float32). T: (N,4,4) as stored."""
    cache = {}

    def fr(k):
        if k not in cache:
            cache[k] = get_frame(k)
        return cache[k]

    out = {"offsets": {}, "hypotheses": {"opencv": "c2w_cv = traj", "opengl": "c2w_cv = traj @ diag(1,-1,-1,1)"}}
    all_wins = {"opencv": 0, "opengl": 0}
    for off in offsets:
        starts = np.unique(np.linspace(0, n_frames - 1 - off, n_pairs).round().astype(int))
        pairs = []
        for i in starts:
            j = int(i + off)
            Ii, Di = fr(int(i)); Ij, Dj = fr(j)
            rec = {"i": int(i), "j": j, "identity_photo_mae_dn": identity_photo(Ii, Ij)}
            for name, F in (("opencv", np.eye(4)), ("opengl", F_GL)):
                rec[name] = reproject(Ii, Di, Ij, Dj, T[i] @ F, T[j] @ F, K)
            a, b = rec["opencv"].get("depth_res_median_m"), rec["opengl"].get("depth_res_median_m")
            if a is None and b is None:
                rec["winner_depth"] = None
            elif b is None or (a is not None and a < b):
                rec["winner_depth"] = "opencv"
            else:
                rec["winner_depth"] = "opengl"
            if rec["winner_depth"]:
                all_wins[rec["winner_depth"]] += 1
            pairs.append(rec)
        summ = {}
        for name in ("opencv", "opengl"):
            def col(key):
                return [p[name][key] for p in pairs if p[name].get(key) is not None]
            summ[name] = {
                "depth_res_median_m (median over pairs)": float(np.median(col("depth_res_median_m"))) if col("depth_res_median_m") else None,
                "depth_res_within_1cm_frac (median over pairs)": float(np.median(col("depth_res_within_1cm_frac"))) if col("depth_res_within_1cm_frac") else None,
                "photo_mae_dn (median over pairs)": float(np.median(col("photo_mae_dn"))) if col("photo_mae_dn") else None,
                "in_bounds_frac (median over pairs)": float(np.median(col("in_bounds_frac"))),
            }
        summ["identity_photo_mae_dn (median over pairs)"] = float(np.median([p["identity_photo_mae_dn"] for p in pairs]))
        summ["n_pairs"] = len(pairs)
        summ["wins_depth"] = {n: sum(p["winner_depth"] == n for p in pairs) for n in ("opencv", "opengl")}
        summ["wins_photo"] = {
            "opencv": sum(p["opencv"].get("photo_mae_dn", 1e9) < p["opengl"].get("photo_mae_dn", 1e9) for p in pairs),
            "opengl": sum(p["opengl"].get("photo_mae_dn", 1e9) < p["opencv"].get("photo_mae_dn", 1e9) for p in pairs),
        }
        out["offsets"][str(off)] = {"summary": summ, "pairs": pairs}
    n_tot = sum(all_wins.values())
    win = max(all_wins, key=all_wins.get)
    lose = "opengl" if win == "opencv" else "opencv"
    # one-sided: winner wins >= 95 % of all pairs on depth AND on photo, and its median depth residual is <= 1/5 of the loser's
    ph = sum(out["offsets"][o]["summary"]["wins_photo"][win] for o in out["offsets"])
    ratios = []
    for o in out["offsets"]:
        s = out["offsets"][o]["summary"]
        a, b = s[win]["depth_res_median_m (median over pairs)"], s[lose]["depth_res_median_m (median over pairs)"]
        ratios.append(b / a if (a and b) else float("inf"))
    one_sided = all_wins[win] >= 0.95 * n_tot and ph >= 0.95 * n_tot and min(ratios) >= 5.0
    out["verdict"] = {
        "winner": win, "wins_depth_all_offsets": all_wins, "wins_photo_winner_all_offsets": ph, "n_pairs_total": n_tot,
        "loser_over_winner_depth_residual_ratio_per_offset": dict(zip(out["offsets"].keys(), ratios)),
        "rule": "one-sided iff winner wins >= 95 % of pairs on depth residual and on photometric MAE, and the "
                "loser/winner ratio of the median depth residual is >= 5 at every offset",
        "one_sided": bool(one_sided),
    }
    if extra:
        F = np.eye(4) if win == "opencv" else F_GL
        pairs10 = out["offsets"][str(offsets[0])]["pairs"][:: max(1, len(out["offsets"][str(offsets[0])]["pairs"]) // 8)]
        kinds = {}
        for kind in ("z", "ray"):
            r = [reproject(*fr(p["i"]), *fr(p["j"]), T[p["i"]] @ F, T[p["j"]] @ F, K, depth_kind=kind) for p in pairs10]
            kinds[kind] = {"depth_res_median_m (median over pairs)": float(np.median([x["depth_res_median_m"] for x in r])),
                           "depth_res_within_1cm_frac (median)": float(np.median([x["depth_res_within_1cm_frac"] for x in r]))}
        out["depth_kind_check (winner convention, offset %d, %d pairs)" % (offsets[0], len(pairs10))] = kinds
        sweep = {}
        for mult in (0.5, 0.8, 0.9, 1.0, 1.1, 1.25, 2.0):
            r = []
            for p in pairs10:
                (Ii, Di), (Ij, Dj) = fr(p["i"]), fr(p["j"])
                r.append(reproject(Ii, Di * mult, Ij, Dj * mult, T[p["i"]] @ F, T[p["j"]] @ F, K))
            sweep[str(mult)] = float(np.median([x["depth_res_median_m"] for x in r]))
        out["depth_scale_sweep (multiplier on metres -> median depth residual m)"] = sweep
    return out


# ---------------------------------------------------------------- Replica scene
def replica_scene(scene_dir, cam, stride_sel=10):
    res_dir = os.path.join(scene_dir, "results") if os.path.isdir(os.path.join(scene_dir, "results")) else scene_dir
    files = sorted(os.listdir(res_dir))
    pat_rgb, pat_d = re.compile(r"^frame(\d+)\.(jpg|png)$"), re.compile(r"^depth(\d+)\.png$")
    rgb = {int(m.group(1)): f for f in files if (m := pat_rgb.match(f))}
    dep = {int(m.group(1)): f for f in files if (m := pat_d.match(f))}
    other = [f for f in files if not (pat_rgb.match(f) or pat_d.match(f))]
    idx = sorted(rgb)
    out = {
        "scene_dir": scene_dir, "results_dir": res_dir,
        "n_rgb": len(rgb), "n_depth": len(dep), "other_files_in_results": other[:20], "n_other": len(other),
        "rgb_index_range": [idx[0], idx[-1]] if idx else None,
        "rgb_indices_contiguous_from_0": idx == list(range(len(idx))),
        "rgb_depth_index_sets_equal": sorted(rgb) == sorted(dep),
        "rgb_name_example": rgb[idx[0]] if idx else None, "depth_name_example": dep[idx[0]] if idx else None,
        "scene_dir_listing": sorted(os.listdir(scene_dir)),
    }
    T, n_lines_raw, n_lines, bad = load_traj(os.path.join(scene_dir, "traj.txt"))
    out["traj"] = {"n_lines_nonempty": n_lines, "n_lines_raw": n_lines_raw, "bad_lines": bad[:10], "n_bad": len(bad),
                   "values_per_line": 16 if not bad else "mixed", "n_lines_equals_n_frames": n_lines == len(rgb),
                   "format": "16 floats per line, read row-major as 4x4", **traj_checks(T)}
    scale = float(cam["scale"])
    K = np.array([[cam["fx"], 0, cam["cx"]], [0, cam["fy"], cam["cy"]], [0, 0, 1.0]])

    def get_frame(k):
        im = np.asarray(Image.open(os.path.join(res_dir, rgb[k])).convert("RGB"))
        d = cv2.imread(os.path.join(res_dir, dep[k]), cv2.IMREAD_UNCHANGED).astype(np.float32) / scale
        return im, d

    # image facts + depth stats on every 10th frame
    sel = idx[::stride_sel]
    sizes, modes, dsh, dtypes, dch = set(), set(), set(), set(), set()
    vals, n_pix, n_zero = [], 0, 0
    per_frame_zero = []
    for k in sel:
        im = Image.open(os.path.join(res_dir, rgb[k]))
        sizes.add(im.size); modes.add(im.mode)
        d = cv2.imread(os.path.join(res_dir, dep[k]), cv2.IMREAD_UNCHANGED)
        dsh.add(d.shape); dtypes.add(str(d.dtype))
        dm = d.astype(np.float32) / scale
        z = dm == 0
        n_pix += dm.size; n_zero += int(z.sum()); per_frame_zero.append(float(z.mean()))
        vals.append(dm[~z])
    v = np.concatenate(vals)
    out["images_every_10th"] = {
        "n_checked": len(sel), "rgb_sizes_wh": sorted(sizes), "rgb_modes": sorted(modes),
        "rgb_bits_per_channel": 8 if modes <= {"RGB", "RGBA", "L"} else "see mode",
        "depth_shapes_hw": sorted(dsh), "depth_dtypes": sorted(dtypes),
        "matches_cam_params_wh": sizes == {(int(cam["w"]), int(cam["h"]))},
    }
    out["depth_m_every_10th"] = {
        "scale_divisor": scale, "n_frames": len(sel), "n_pixels": n_pix,
        "zero_frac": n_zero / n_pix, "zero_frac_per_frame_max": max(per_frame_zero),
        "quantiles_of_nonzero_m": {f"p{q}": float(np.percentile(v, q)) for q in QS},
        "max_m": float(v.max()), "min_nonzero_m": float(v.min()),
        "frac_nonzero_gt_5m": float((v > 5.0).mean()), "frac_nonzero_lt_0.1m": float((v < 0.1).mean()),
        "frac_all_pixels_valid_0.1_to_5m": float(((v >= 0.1) & (v <= 5.0)).sum() / n_pix),
    }
    out["pose_convention"] = convention_test(get_frame, T, K, len(idx))
    out["motion_raw_adjacent (per frame, no timestamps)"] = step_stats(T)
    out["motion_every_10th_adjacent (per selected frame)"] = step_stats(T[::stride_sel])
    n_sel = len(sel)
    ii = np.arange(n_sel)
    out["selection"] = {"rule": "every 10th frame (0, 10, ...), i = selected index", "n_selected": n_sel,
                        "split_rule": "test i%8==0, val i%8==4, train rest (= v2 fr3 rule)",
                        "test": int((ii % 8 == 0).sum()), "val": int((ii % 8 == 4).sum()),
                        "train": int(((ii % 8 != 0) & (ii % 8 != 4)).sum())}
    return out, T


def v2_motion(scene_dir):
    sp = json.load(open(os.path.join(scene_dir, "split.json")))
    fr = sorted(sp["frames"], key=lambda f: f["i"])
    T = np.array([f["c2w_cv"] for f in fr], dtype=np.float64)
    ts = np.array([float(f["rgb_ts"]) for f in fr])
    tr = [k for k, f in enumerate(fr) if f["split"] == "train"]
    lv = json.load(open(os.path.join(scene_dir, "levels.json")))
    ceil = lv["kinds"]["blur"]["native_ceiling"]
    out = {
        "source": os.path.join(scene_dir, "split.json") + " (c2w_cv, rgb_ts; read-only)",
        "selection": sp.get("selection"), "rule": sp.get("rule"), "counts": sp.get("counts"), "n_frames": sp.get("n_frames"),
        "intrinsics": sp.get("intrinsics"),
        "all_selected_adjacent": step_stats(T, np.diff(ts)),
        "train_adjacent (clean training poses)": step_stats(T[tr], np.diff(ts[tr])),
        "blur_native_ceiling_s (levels.json = median raw source-frame interval)": ceil,
    }
    sel = out["all_selected_adjacent"]
    out["per_source_frame_motion_est (median speed x native_ceiling)"] = {
        "trans_m": sel["trans_speed_m_per_s"]["p50"] * ceil, "rot_deg": sel["rot_speed_deg_per_s"]["p50"] * ceil}
    return out


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw")
    ap.add_argument("--v2data")
    ap.add_argument("--scenes", default="room0,office0")
    ap.add_argument("--selftest-tum")
    ap.add_argument("--selftest-flip", action="store_true", help="store the TUM poses as OpenGL c2w first (expect 'opengl')")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    assert os.environ.get("CUDA_VISIBLE_DEVICES", None) == "", "run with CUDA_VISIBLE_DEVICES=\"\" (CPU only)"
    t0 = time.time()
    res = {"script": os.path.abspath(__file__), "script_sha256": sha(__file__), "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "host": os.uname().nodename}
    if a.selftest_tum:
        sp = json.load(open(os.path.join(a.selftest_tum, "split.json")))
        fr = sorted(sp["frames"], key=lambda f: f["i"])
        T = np.array([f["c2w_cv"] for f in fr])
        if a.selftest_flip:
            T = T @ F_GL  # c2w_gl = c2w_cv @ diag(1,-1,-1,1)
        c = sp["intrinsics"]
        K = np.array([[c["fx"], 0, c["cx"]], [0, c["fy"], c["cy"]], [0, 0, 1.0]])
        base = os.path.join(a.selftest_tum, "frames")

        def gf(k):
            im = np.asarray(Image.open(os.path.join(base, fr[k]["rgb"])).convert("RGB"))
            d = cv2.imread(os.path.join(base, fr[k]["depth"]), cv2.IMREAD_UNCHANGED).astype(np.float32) / 5000.0
            return im, d
        r = convention_test(gf, T, K, len(fr), offsets=(1, 3), n_pairs=20, extra=False)
        for o in r["offsets"].values():
            o.pop("pairs")
        res["selftest_tum"] = {"scene": a.selftest_tum, "known_convention": "opengl (c2w_cv flipped)" if a.selftest_flip else "opencv (v2 split.json c2w_cv)",
                               "note": "TUM selected frames are ~1/10 of raw, so offsets 1 and 3 here",
                               "result": r, "PASS": r["verdict"]["winner"] == ("opengl" if a.selftest_flip else "opencv") and r["verdict"]["one_sided"]}
    else:
        cps = glob.glob(os.path.join(a.raw, "**", "cam_params.json"), recursive=True)
        assert len(cps) == 1, cps
        camj = json.load(open(cps[0]))
        cam = find_cam_params(camj)
        res["cam_params"] = {"path": cps[0], "sha256": sha(cps[0]), "content": camj, "used": cam}
        res["scenes"] = {}
        for s in a.scenes.split(","):
            cand = [p for p in glob.glob(os.path.join(a.raw, "**", s), recursive=True) if os.path.isdir(p)]
            assert len(cand) == 1, (s, cand)
            meshes = sorted(glob.glob(os.path.join(os.path.dirname(cand[0]), f"{s}_mesh*")))
            r, _ = replica_scene(cand[0], cam)
            r["mesh_files"] = [{"path": m, "bytes": os.path.getsize(m)} for m in meshes]
            res["scenes"][s] = r
            print(s, "done", round(time.time() - t0), "s", flush=True)
        res["v2_reference_motion"] = {}
        for s in ("fr3_long_office_household", "fr1_desk"):
            res["v2_reference_motion"][s] = v2_motion(os.path.join(a.v2data, s))
        res["v2_reference_motion"]["note"] = ("fr3 = WP1 every-10th associated frame, fr1 = every-2nd associated frame "
                                              "(selected-frame index i); speeds use the v2 rgb timestamps. fr1 split rule "
                                              "differs from fr3 (fr1: val i%8==0, test i%8==4).")
        res["replica_nominal_rate_note"] = ("Replica has no timestamps. Per-second numbers for Replica are NOT data facts; "
                                            "if wanted: speed = per-frame step x assumed rate (e.g. 30 Hz).")
    res["elapsed_s"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print("wrote", a.out, res["elapsed_s"], "s")


if __name__ == "__main__":
    main()
