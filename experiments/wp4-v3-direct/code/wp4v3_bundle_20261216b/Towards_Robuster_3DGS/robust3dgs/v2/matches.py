"""SIFT match cache for the epipolar term (plan §3.3, DECISIONS E3-1 … E3-6).  CPU only, images only (no input or
clean pose is read).

    python -m robust3dgs.v2.matches build   --cache-dir <dir> --cond <condition folder> [--cond ...]
    python -m robust3dgs.v2.matches key     --cond <condition folder>
    python -m robust3dgs.v2.matches inspect --cache-dir <dir> --key <key>     (20 pair images + check JSON template)

A condition folder is WP2's (``transforms.json`` with ``train_filenames``, ``fl_x``, ``fl_y``, ``cx``, ``cy``, ``w``,
``h``).  Frames are ordered by time (the ``<seconds>.png`` stem).  Candidate pairs (i, i+g), g in {1, 3, 10}; brute-
force L2 knn (k=2) both ways, ratio 0.75 + mutual nearest neighbour; ``findFundamentalMat`` RANSAC 1.5 px / 0.999 /
10000 with ``cv2.setRNGSeed(20261214 + pair_index)``; a pair is kept iff >= 32 F-inliers, >= 4 of the 4x4 cells covered
in each image, >= 50 % of the inliers pass ``recoverPose``'s cheirality test, and the median rotation-compensated
parallax of those inliers is >= 0.5 deg.  Conditions with the same key (training file names + PNG bytes, K, w x h,
parameters) share one cache: ``<cache-dir>/<key>/matches.npz`` + ``meta.json``; ``<cache-dir>/index.json`` maps
condition folders to keys and records first-build and reuse times.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from typing import Dict, List

import numpy as np

PARAMS = {"detector": "cv2.SIFT_create() defaults", "gray": "cv2.cvtColor(RGB2GRAY)", "gaps": [1, 3, 10],
          "matcher": "BFMatcher NORM_L2 knn k=2 both ways", "ratio": 0.75, "mutual_nn": True,
          "fundamental": {"method": "FM_RANSAC", "ransacReprojThreshold": 1.5, "confidence": 0.999, "maxIters": 10000,
                          "seed": "cv2.setRNGSeed(20261214 + pair_index)"},
          "min_inliers": 32, "grid": 4, "min_cells_each": 4, "min_cheirality_frac": 0.5, "min_median_parallax_deg": 0.5}
SEED = 20261214
STATUS = ["ok", "few_matches", "inliers", "coverage", "cheirality", "parallax"]
INSPECT_PER_GAP = {1: 7, 3: 7, 10: 6}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def name_key(path) -> str:
    p = str(path).replace("\\", "/").rstrip("/").split("/")
    return "/".join(p[-2:])


def timestamp(path) -> float:
    return float(str(path).replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0])


def condition_inputs(cond: str) -> Dict:
    """Training images (time order), their PNG sha256, K, w x h of a WP2 condition folder."""
    with open(os.path.join(cond, "transforms.json")) as fh:
        t = json.load(fh)
    files = sorted(t["train_filenames"], key=timestamp)
    paths = [os.path.normpath(os.path.join(cond, f)) for f in files]
    K = np.array([[t["fl_x"], 0.0, t["cx"]], [0.0, t["fl_y"], t["cy"]], [0.0, 0.0, 1.0]], dtype=np.float64)
    return {"paths": paths, "names": [name_key(p) for p in paths], "png_sha256": [sha256_file(p) for p in paths],
            "K": K, "wh": [int(t["w"]), int(t["h"])]}


def cache_key(inp: Dict) -> str:
    """sha256 over the ordered (file name, PNG sha256) list, K, w x h and the matching parameters (E3-5)."""
    doc = {"frames": [[n, s] for n, s in zip(inp["names"], inp["png_sha256"])], "K": [repr(float(x)) for x in np.ravel(inp["K"])],
           "wh": list(inp["wh"]), "params": PARAMS}
    return sha256_bytes(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode())


def candidates(n: int, gaps=(1, 3, 10)) -> List[tuple]:
    """(pair_index, i, j, gap) ordered by gap, then i ascending."""
    out = []
    for g in gaps:
        for i in range(n - g):
            out.append((len(out), i, i + g, g))
    return out


def grid_cells(xy: np.ndarray, w: int, h: int, grid: int = 4) -> np.ndarray:
    cx = np.clip(np.floor(xy[:, 0] * grid / float(w)).astype(int), 0, grid - 1)
    cy = np.clip(np.floor(xy[:, 1] * grid / float(h)).astype(int), 0, grid - 1)
    return cy * grid + cx


def features(path: str):
    import cv2

    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    if bgr is None:
        raise RuntimeError("cannot read %s" % path)
    gray = cv2.cvtColor(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), cv2.COLOR_RGB2GRAY)
    kp, des = cv2.SIFT_create().detectAndCompute(gray, None)
    xy = np.array([k.pt for k in kp], dtype=np.float64).reshape(-1, 2)
    stats = {"n_kp": int(len(kp)), "lap_var": float(cv2.Laplacian(gray, cv2.CV_64F).var()), "mean_intensity": float(gray.mean())}
    return xy, (des if des is not None else np.zeros((0, 128), np.float32)), stats


def mutual_ratio_matches(des_a, des_b, ratio: float = 0.75) -> np.ndarray:
    """[m, 2] index pairs (a, b): ratio test on a->b and mutual nearest neighbour (b->a best = a)."""
    import cv2

    if len(des_a) < 2 or len(des_b) < 2:
        return np.zeros((0, 2), np.int64)
    bf = cv2.BFMatcher(cv2.NORM_L2, crossCheck=False)
    ab = bf.knnMatch(des_a, des_b, k=2)
    ba = bf.knnMatch(des_b, des_a, k=2)
    best_ba = {m[0].queryIdx: m[0].trainIdx for m in ba if len(m) >= 1}
    out = [(m[0].queryIdx, m[0].trainIdx) for m in ab
           if len(m) == 2 and m[0].distance < ratio * m[1].distance and best_ba.get(m[0].trainIdx) == m[0].queryIdx]
    return np.array(out, dtype=np.int64).reshape(-1, 2)


def bearings(xy: np.ndarray, K: np.ndarray) -> np.ndarray:
    h = np.concatenate([xy, np.ones((len(xy), 1))], 1) @ np.linalg.inv(K).T
    return h / np.linalg.norm(h, axis=1, keepdims=True)


def evaluate_pair(xy_a, des_a, xy_b, des_b, K, wh, pair_index: int) -> Dict:
    """Matching + filters of one candidate pair.  Returns the stats and, if kept, the F-inlier coordinates."""
    import cv2

    P = PARAMS
    w, h = wh
    out = {"n_matches": 0, "n_inliers": 0, "cells_a": 0, "cells_b": 0, "cheirality_frac": float("nan"),
           "parallax_deg": float("nan"), "status": "few_matches"}
    m = mutual_ratio_matches(des_a, des_b, P["ratio"])
    out["n_matches"] = int(len(m))
    if len(m) < 8:
        return out
    pa, pb = xy_a[m[:, 0]], xy_b[m[:, 1]]
    cv2.setRNGSeed(SEED + int(pair_index))
    F, mask = cv2.findFundamentalMat(pa, pb, cv2.FM_RANSAC, P["fundamental"]["ransacReprojThreshold"],
                                     P["fundamental"]["confidence"], P["fundamental"]["maxIters"])
    if F is None or F.shape != (3, 3) or mask is None:
        return out
    inl = mask.ravel().astype(bool)
    ia, ib = pa[inl], pb[inl]
    out["n_inliers"] = int(inl.sum())
    if out["n_inliers"] < P["min_inliers"]:
        out["status"] = "inliers"
        return out
    out["cells_a"] = int(len(np.unique(grid_cells(ia, w, h))))
    out["cells_b"] = int(len(np.unique(grid_cells(ib, w, h))))
    if min(out["cells_a"], out["cells_b"]) < P["min_cells_each"]:
        out["status"] = "coverage"
        return out
    E = K.T @ F @ K
    n_ok, R, _t, pmask = cv2.recoverPose(E, ia, ib, K)
    passed = pmask.ravel() > 0
    out["cheirality_frac"] = float(n_ok) / float(len(ia))
    if out["cheirality_frac"] < P["min_cheirality_frac"]:
        out["status"] = "cheirality"
        return out
    ba, bb = bearings(ia[passed], K), bearings(ib[passed], K)
    cosang = np.clip(np.sum((ba @ R.T) * bb, axis=1), -1.0, 1.0)
    out["parallax_deg"] = float(np.degrees(np.median(np.arccos(cosang))))
    if out["parallax_deg"] < P["min_median_parallax_deg"]:
        out["status"] = "parallax"
        return out
    out["status"] = "ok"
    out["inl_a"], out["inl_b"] = ia, ib
    return out


def build(inp: Dict, log=print) -> Dict:
    """Build the cache arrays of one key.  Returns (arrays dict, meta dict)."""
    t0 = time.time()
    n = len(inp["paths"])
    feats = [features(p) for p in inp["paths"]]
    t_feat = time.time() - t0
    cand = candidates(n, PARAMS["gaps"])
    rows, inl_a, inl_b, off = [], [], [], [0]
    cstat = []
    for pi, i, j, g in cand:
        r = evaluate_pair(feats[i][0], feats[i][1], feats[j][0], feats[j][1], inp["K"], inp["wh"], pi)
        cstat.append([pi, i, j, g, STATUS.index(r["status"]), r["n_matches"], r["n_inliers"], r["cells_a"], r["cells_b"],
                      r["cheirality_frac"], r["parallax_deg"]])
        if r["status"] == "ok":
            rows.append([i, j, g])
            inl_a.append(r["inl_a"])
            inl_b.append(r["inl_b"])
            off.append(off[-1] + len(r["inl_a"]))
    pairs = np.array(rows, dtype=np.int64).reshape(-1, 3)
    A = np.concatenate(inl_a) if inl_a else np.zeros((0, 2))
    B = np.concatenate(inl_b) if inl_b else np.zeros((0, 2))
    partners = np.zeros(n, np.int64)
    inliers = np.zeros(n, np.int64)
    cells = [set() for _ in range(n)]
    w, h = inp["wh"]
    for r, (i, j, _g) in enumerate(pairs):
        s, e = off[r], off[r + 1]
        for f, pts in ((i, A[s:e]), (j, B[s:e])):
            partners[f] += 1
            inliers[f] += e - s
            cells[f].update(int(c) for c in np.unique(grid_cells(pts, w, h)))
    arrays = {"names": np.array(inp["names"]), "png_sha256": np.array(inp["png_sha256"]), "K": inp["K"],
              "wh": np.array(inp["wh"], np.int64), "pairs": pairs, "inl_offsets": np.array(off, np.int64),
              "inl_a": A, "inl_b": B, "frame_partners": partners, "frame_inliers": inliers,
              "frame_cells": np.array([len(c) for c in cells], np.int64),
              "frame_n_kp": np.array([f[2]["n_kp"] for f in feats], np.int64),
              "frame_lap_var": np.array([f[2]["lap_var"] for f in feats]),
              "frame_mean_intensity": np.array([f[2]["mean_intensity"] for f in feats]),
              "cand": np.array(cstat, dtype=np.float64).reshape(-1, 11)}
    no_partner = int((partners == 0).sum())
    meta = {"n_frames": n, "n_candidates": len(cand), "n_kept": int(len(pairs)),
            "kept_per_gap": {str(g): int((pairs[:, 2] == g).sum()) if len(pairs) else 0 for g in PARAMS["gaps"]},
            "status_counts": {s: int(sum(1 for c in cstat if c[4] == k)) for k, s in enumerate(STATUS)},
            "frames_without_partner": no_partner, "frac_without_partner": no_partner / float(n),
            "rule_10pct_triggered": no_partner / float(n) > 0.10, "build_time_s": round(time.time() - t0, 2),
            "feature_time_s": round(t_feat, 2), "params": PARAMS, "cand_columns": ["pair_index", "i", "j", "gap", "status",
            "n_matches", "n_inliers", "cells_a", "cells_b", "cheirality_frac", "parallax_deg"], "status_codes": STATUS}
    meta["investigation"] = investigation(arrays) if meta["rule_10pct_triggered"] else None
    log("built: %d frames, %d of %d candidate pairs kept, %d frames without partner (%.1f %%), %.0f s" % (
        n, meta["n_kept"], len(cand), no_partner, 100 * meta["frac_without_partner"], meta["build_time_s"]))
    return arrays, meta


def investigation(a: Dict) -> Dict:
    """E3-6 > 10 % rule: per cause counts over the frames without partner.  Descriptive only (no threshold changes):
    blur / low texture / exposure = the frame's Laplacian variance / keypoint count / |mean intensity - median| is
    beyond the 10th (90th for exposure) percentile of the frames that have partners; small baseline = every candidate
    pair of the frame that reached the parallax test failed it."""
    part = a["frame_partners"] > 0
    lone = np.flatnonzero(~part)
    if not len(lone) or not part.any():
        return {"frames": lone.tolist(), "note": "no reference frames with partners" if len(lone) else "none"}
    lap, kp, mi = a["frame_lap_var"], a["frame_n_kp"], a["frame_mean_intensity"]
    med = np.median(mi[part])
    dev = np.abs(mi - med)
    cand = a["cand"]
    per = []
    counts = {"blur": 0, "low_texture": 0, "exposure": 0, "small_baseline": 0}
    for f in lone:
        rows = cand[(cand[:, 1] == f) | (cand[:, 2] == f)]
        reached = rows[rows[:, 4] >= STATUS.index("parallax")]
        c = {"blur": bool(lap[f] < np.percentile(lap[part], 10)), "low_texture": bool(kp[f] < np.percentile(kp[part], 10)),
             "exposure": bool(dev[f] > np.percentile(dev[part], 90)),
             "small_baseline": bool(len(reached) > 0 and (reached[:, 4] == STATUS.index("parallax")).all())}
        for k, v in c.items():
            counts[k] += int(v)
        per.append({"frame": int(f), "name": str(a["names"][f]), "lap_var": float(lap[f]), "n_kp": int(kp[f]),
                    "mean_intensity": float(mi[f]), "causes": [k for k, v in c.items() if v],
                    "candidate_status": {str(int(r[0])): STATUS[int(r[4])] for r in rows}})
    return {"n_frames": int(len(lone)), "cause_counts": counts, "frames": per,
            "rule": "descriptive; frozen thresholds kept; frames without partner use the base loss only (plan §3.3)"}


def load_cache(path) -> Dict:
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def write_json(path, doc):
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(doc, fh, indent=1)
    os.replace(tmp, path)


def ensure(cache_dir: str, cond: str, log=print) -> Dict:
    """Key of the condition; build its cache if missing.  Returns the index entry."""
    t0 = time.time()
    inp = condition_inputs(cond)
    key = cache_key(inp)
    kdir = os.path.join(cache_dir, key)
    npz, mj = os.path.join(kdir, "matches.npz"), os.path.join(kdir, "meta.json")
    os.makedirs(cache_dir, exist_ok=True)
    idx_path = os.path.join(cache_dir, "index.json")
    index = json.load(open(idx_path)) if os.path.exists(idx_path) else {"conditions": {}, "keys": {}}
    if os.path.exists(npz) and os.path.exists(mj):
        meta = json.load(open(mj))
        if sha256_file(npz) != meta.get("npz_sha256"):
            raise RuntimeError("cache %s: matches.npz sha256 differs from meta.json" % kdir)
        built = False
    else:
        os.makedirs(kdir, exist_ok=True)
        arrays, meta = build(inp, log)
        tmp = os.path.join(kdir, "matches.tmp.npz")
        np.savez(tmp, **arrays)
        os.replace(tmp, npz)
        meta.update({"key": key, "npz_sha256": sha256_file(npz), "first_condition": os.path.abspath(cond),
                     "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "opencv": __import__("cv2").__version__})
        write_json(mj, meta)
        built = True
    entry = {"key": key, "npz": npz, "npz_sha256": meta["npz_sha256"], "built_now": built,
             "reuse_time_s": None if built else round(time.time() - t0, 2), "first_build_time_s": meta["build_time_s"]}
    index["conditions"][os.path.basename(os.path.normpath(cond))] = entry
    index["keys"].setdefault(key, []).append(os.path.basename(os.path.normpath(cond)))
    index["keys"][key] = sorted(set(index["keys"][key]))
    write_json(idx_path, index)
    log("%s: key %s… %s" % (os.path.basename(os.path.normpath(cond)), key[:12], "built" if built else "reused"))
    return entry


def inspect(cache_dir: str, key: str) -> str:
    """E3-6: 20 kept pairs (7 gap 1, 7 gap 3, 6 gap 10; fewer if a gap has fewer) drawn with default_rng(20261214),
    drawn as side-by-side match images; check JSON template with result null (filled by the inspection in s03)."""
    import cv2

    kdir = os.path.join(cache_dir, key)
    a = load_cache(os.path.join(kdir, "matches.npz"))
    meta = json.load(open(os.path.join(kdir, "meta.json")))
    first = meta["first_condition"]
    paths = {name_key(p): p for p in condition_inputs(first)["paths"]}
    rng = np.random.default_rng(SEED)
    out_dir = os.path.join(kdir, "inspect")
    os.makedirs(out_dir, exist_ok=True)
    items = []
    for g, want in INSPECT_PER_GAP.items():
        rows = np.flatnonzero(a["pairs"][:, 2] == g)
        pick = rows[rng.choice(len(rows), size=min(want, len(rows)), replace=False)] if len(rows) else []
        for r in pick:
            i, j = int(a["pairs"][r, 0]), int(a["pairs"][r, 1])
            s, e = a["inl_offsets"][r], a["inl_offsets"][r + 1]
            im = [cv2.imread(paths[str(a["names"][f])], cv2.IMREAD_COLOR) for f in (i, j)]
            canvas = np.concatenate(im, axis=1)
            dx = im[0].shape[1]
            for p, q in zip(a["inl_a"][s:e], a["inl_b"][s:e]):
                col = tuple(int(c) for c in np.random.default_rng(int(p[0] * 7 + q[1])).integers(64, 256, 3))
                cv2.line(canvas, (int(round(p[0])), int(round(p[1]))), (int(round(q[0])) + dx, int(round(q[1]))), col, 1)
            fn = "pair_%04d_g%d_%03d_%03d.png" % (r, g, i, j)
            cv2.imwrite(os.path.join(out_dir, fn), canvas)
            items.append({"pair_row": int(r), "gap": g, "i": i, "j": j, "names": [str(a["names"][i]), str(a["names"][j])],
                          "n_inliers": int(e - s), "image": fn, "result": None, "reason": ""})
    path = os.path.join(kdir, "inspect_check.json")
    write_json(path, {"key": key, "rule": "E3-6: ok / suspicious + reason per image", "items": items})
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build")
    b.add_argument("--cache-dir", required=True)
    b.add_argument("--cond", action="append", required=True)
    k = sp.add_parser("key")
    k.add_argument("--cond", required=True)
    i = sp.add_parser("inspect")
    i.add_argument("--cache-dir", required=True)
    i.add_argument("--key", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "key":
        print(cache_key(condition_inputs(a.cond)))
        return 0
    if a.cmd == "inspect":
        print(inspect(a.cache_dir, a.key))
        return 0
    for c in a.cond:
        ensure(a.cache_dir, c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
