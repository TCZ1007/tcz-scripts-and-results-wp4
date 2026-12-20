"""K8 / R1 / R2: SIFT matching cache of the WP4 v3 Robust and Uniform solvers (P-solve; training frames only).

* Features and matches: ``robust3dgs.v2.matches.features`` (OpenCV ``SIFT_create()`` defaults on RGB2GRAY) and
  ``mutual_ratio_matches(ratio=0.8)`` (BF L2 knn k=2 both ways, ratio test a->b, mutual NN), imported unchanged (K8).
  The v2 F-RANSAC pair filter and the v2 cache are not used.
* Candidate edges (i, i+g), g in {1, 3, 10}, training indices in time order (R1).
* Depth at the nearest pixel (col = floor(u + 0.5), row = floor(v + 0.5)) of the frame's registered depth PNG / 5000;
  a match is a candidate iff 0.1 <= d <= 5 m at both ends (and the pixel lies inside the image).
* Grid sampling (R1): image i's 4 x 4 grid (cells w/4 x h/4); the candidates of each cell (in matcher order) are shuffled
  with one Generator(PCG64(SeedSequence([20261216, scene_id, i, j]))) per pair, cells taken in row-major order, one per
  permutation call; then rounds over the cells in row-major order take the next match of every non-empty cell until 128
  or exhausted.  The sampled set is fixed per pair (independent of k and condition) and shared by Robust and Uniform.
* Back-projection p = d K^-1 [u, v, 1]^T (OpenCV pixel convention, keypoint coordinates as returned, R2).
Cache: <cache root>/<key>/ with matches.npz + meta.json; key = sha256 of the canonical JSON of the ordered (name, PNG
sha256) list (rgb and depth), K, w x h and the matching parameters.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from robust3dgs.v3 import proto as PR

PARAMS = {"detector": "cv2.SIFT_create() defaults (robust3dgs.v2.matches.features)",
          "matcher": "robust3dgs.v2.matches.mutual_ratio_matches", "ratio": PR.RATIO, "gaps": list(PR.GAPS),
          "depth_lookup": "nearest pixel floor(x+0.5)", "depth_min_m": PR.DEPTH_MIN_M, "depth_max_m": PR.DEPTH_MAX_M,
          "depth_per_m": PR.DEPTH_PER_M, "grid": PR.GRID, "max_sample": PR.MAX_SAMPLE,
          "sample_seed": "SeedSequence([%d, scene_id, i, j])" % PR.ENTROPY_V3}


def candidates(n: int, gaps=PR.GAPS) -> List[Tuple[int, int]]:
    return [(i, i + g) for g in gaps for i in range(n - g)]


def K_of(intr: Dict) -> np.ndarray:
    return np.array([[intr["fx"], 0.0, intr["cx"]], [0.0, intr["fy"], intr["cy"]], [0.0, 0.0, 1.0]], dtype=np.float64)


def cache_inputs(pkg_train: Path, pool: Path, scene: str) -> Dict:
    """key inputs: scene (its id seeds the grid sampling), ordered (rgb, sha256, depth, sha256) of the package's training
    frames as listed in POOL_MANIFEST.json, intrinsics, w x h and the matching parameters."""
    nx = np.load(str(Path(pkg_train) / "X.npz"), allow_pickle=False)
    names = [str(x) for x in nx["names"]]
    tf = PR.read_json(Path(pkg_train) / "transforms.json")
    pm = PR.read_json(Path(pool) / "POOL_MANIFEST.json")
    sha = {f["rgb"]: (f["rgb_sha256"], f["depth"], f["depth_sha256"]) for f in pm["frames"]}
    frames = []
    for n in names:
        r, d, ds = sha[n]
        frames.append([n, r, d, ds])
    intr = {k: tf[k] for k in ("fl_x", "fl_y", "cx", "cy", "w", "h")}
    return {"scene": scene, "scene_id": PR.SCENE_ID[scene], "frames": frames, "intrinsics": {"fx": intr["fl_x"], "fy": intr["fl_y"], "cx": intr["cx"], "cy": intr["cy"],
                                             "w": int(intr["w"]), "h": int(intr["h"])}, "params": PARAMS}


def cache_key(inp: Dict) -> str:
    return PR.sha256_bytes(json.dumps(inp, sort_keys=True, separators=(",", ":")).encode())


def depth_at(depth_u16: np.ndarray, uv: np.ndarray) -> np.ndarray:
    """metres at the nearest pixel (nan outside the image)."""
    h, w = depth_u16.shape
    col = np.floor(uv[:, 0] + 0.5).astype(np.int64)
    row = np.floor(uv[:, 1] + 0.5).astype(np.int64)
    inside = (col >= 0) & (col < w) & (row >= 0) & (row < h)
    out = np.full(len(uv), np.nan)
    out[inside] = depth_u16[row[inside], col[inside]].astype(np.float64) / PR.DEPTH_PER_M
    return out


def valid_depth(d: np.ndarray) -> np.ndarray:
    return np.isfinite(d) & (d >= PR.DEPTH_MIN_M) & (d <= PR.DEPTH_MAX_M)


def grid_sample(uv_i: np.ndarray, w: int, h: int, rng: np.random.Generator, grid: int = PR.GRID,
                max_n: int = PR.MAX_SAMPLE) -> np.ndarray:
    """R1 round-robin over image i's grid cells; returns indices into uv_i (candidate order)."""
    cw, ch = w / float(grid), h / float(grid)
    cx = np.minimum((uv_i[:, 0] // cw).astype(np.int64), grid - 1)
    cy = np.minimum((uv_i[:, 1] // ch).astype(np.int64), grid - 1)
    cx = np.maximum(cx, 0)
    cy = np.maximum(cy, 0)
    cell = cy * grid + cx
    lists = []
    for c in range(grid * grid):
        idx = np.nonzero(cell == c)[0]
        lists.append(idx[rng.permutation(len(idx))] if len(idx) else idx)
    out, r = [], 0
    while len(out) < max_n:
        took = False
        for c in range(grid * grid):
            if r < len(lists[c]):
                out.append(int(lists[c][r]))
                took = True
                if len(out) >= max_n:
                    break
        if not took:
            break
        r += 1
    return np.array(out, dtype=np.int64)


def backproject(uv: np.ndarray, d: np.ndarray, K: np.ndarray) -> np.ndarray:
    h = np.concatenate([uv, np.ones((len(uv), 1))], 1) @ np.linalg.inv(K).T
    return h * d[:, None]


def ratios(des_a, des_b, ia: np.ndarray) -> np.ndarray:
    import cv2

    if len(ia) == 0:
        return np.zeros(0)
    bf = cv2.BFMatcher(cv2.NORM_L2, crossCheck=False)
    kn = bf.knnMatch(des_a[ia], des_b, k=2)
    return np.array([m[0].distance / m[1].distance if len(m) == 2 and m[1].distance > 0 else np.nan for m in kn])


def build(pkg_train: Path, pool: Path, scene: str, out: Path, log=print) -> Dict:
    """Build the cache into the (new, empty) folder out; returns meta."""
    import cv2

    from robust3dgs.v2 import matches as M

    t0, c0 = time.time(), time.process_time()
    inp = cache_inputs(pkg_train, pool, scene)
    key = cache_key(inp)
    intr = inp["intrinsics"]
    K = K_of(intr)
    w, h = intr["w"], intr["h"]
    n = len(inp["frames"])
    feats, depths = [], []
    for name, rsha, dname, dsha in inp["frames"]:
        for rel, sha in ((name, rsha), (dname, dsha)):
            if PR.sha256_file(Path(pool) / rel) != sha:
                raise RuntimeError("pool file %s: sha256 differs from POOL_MANIFEST" % rel)
        xy, des, st = M.features(str(Path(pool) / name))
        feats.append((xy, des))
        d = cv2.imread(str(Path(pool) / dname), cv2.IMREAD_UNCHANGED)
        if d is None or d.dtype != np.uint16:
            raise RuntimeError("bad depth %s" % dname)
        depths.append(d)
    sid = PR.SCENE_ID[scene]
    arrays, pairs = {}, []
    for i, j in candidates(n):
        (xa, da), (xb, db) = feats[i], feats[j]
        m = M.mutual_ratio_matches(da, db, PR.RATIO)
        uv_i, uv_j = xa[m[:, 0]], xb[m[:, 1]]
        di, dj = depth_at(depths[i], uv_i), depth_at(depths[j], uv_j)
        ok = valid_depth(di) & valid_depth(dj)
        cand = np.nonzero(ok)[0]
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([PR.ENTROPY_V3, sid, i, j])))
        samp = grid_sample(uv_i[cand], w, h, rng)
        key_p = "%d_%d" % (i, j)
        arrays["m_" + key_p] = m
        arrays["uvi_" + key_p] = uv_i
        arrays["uvj_" + key_p] = uv_j
        arrays["di_" + key_p] = di
        arrays["dj_" + key_p] = dj
        arrays["ratio_" + key_p] = ratios(da, db, m[:, 0])
        arrays["cand_" + key_p] = cand
        arrays["samp_" + key_p] = samp                       # indices into cand
        pairs.append([i, j, int(len(m)), int(len(cand)), int(len(samp))])
    arrays["pairs"] = np.array(pairs, dtype=np.int64).reshape(-1, 5)
    arrays["n_kp"] = np.array([len(f[0]) for f in feats], dtype=np.int64)
    np.savez(str(out / "matches.npz"), **arrays)
    meta = {"key": key, "inputs": inp, "n_frames": n, "n_pairs": len(pairs), "npz_sha256": PR.sha256_file(out / "matches.npz"),
            "build_time_s": round(time.time() - t0, 2), "build_cpu_s": round(time.process_time() - c0, 2),
            "pairs_summary": {"matches_median": float(np.median([p[2] for p in pairs])) if pairs else None,
                              "candidates_median": float(np.median([p[3] for p in pairs])) if pairs else None,
                              "sampled_lt16": int(sum(p[4] < PR.MIN_CAND for p in pairs))},
            "code_sha256": {"match_v3.py": PR.sha256_file(__file__)}}
    PR.write_json(out / "meta.json", meta)
    log("match cache %s: %d frames, %d pairs, %.1f s" % (key[:12], n, len(pairs), meta["build_time_s"]))
    return meta


def load(cache_dir: Path, pkg_train: Path, pool: Path, scene: str) -> Tuple[Dict, Dict]:
    """(meta, {(i, j): {...}}) after checking the key against this package's inputs (scene included), the live pool
    files against their listed sha256 and the npz sha256."""
    t0 = time.time()
    meta = PR.read_json(Path(cache_dir) / "meta.json")
    inp = cache_inputs(pkg_train, pool, scene)
    if cache_key(inp) != meta["key"] or Path(cache_dir).name != meta["key"] or meta["inputs"] != inp:
        raise RuntimeError("match cache %s does not belong to this package's frames / scene" % cache_dir)
    for name, rsha, dname, dsha in inp["frames"]:
        for rel, sha in ((name, rsha), (dname, dsha)):
            if PR.sha256_file(Path(pool) / rel) != sha:
                raise RuntimeError("pool file %s: sha256 differs from POOL_MANIFEST" % rel)
    if PR.sha256_file(Path(cache_dir) / "matches.npz") != meta["npz_sha256"]:
        raise RuntimeError("match cache npz sha256 differs from meta.json")
    z = np.load(str(Path(cache_dir) / "matches.npz"), allow_pickle=False)
    K = K_of(inp["intrinsics"])
    out = {}
    for i, j, nm, nc, ns in z["pairs"]:
        kp = "%d_%d" % (i, j)
        cand = z["cand_" + kp]
        samp = cand[z["samp_" + kp]]
        uvi, uvj = z["uvi_" + kp][samp], z["uvj_" + kp][samp]
        Pi = backproject(uvi, z["di_" + kp][samp], K)
        Pj = backproject(uvj, z["dj_" + kp][samp], K)
        out[(int(i), int(j))] = {"n_matches": int(nm), "n_candidates": int(nc), "n_sampled": int(ns), "Pi": Pi, "Pj": Pj}
    meta = dict(meta, reuse_time_s=round(time.time() - t0, 2))
    return meta, out
