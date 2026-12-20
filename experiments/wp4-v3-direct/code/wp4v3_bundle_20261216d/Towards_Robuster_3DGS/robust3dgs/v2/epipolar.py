"""The single-pair symmetric epipolar term (plan §3.3, DECISIONS E3-7 … E3-12).

``EpipolarTerm`` holds a match cache (``robust3dgs.v2.matches``) mapped onto the model's training-camera indices and its
own random generator.  Each call draws one partner j of the rendered image i (uniform over i's kept partners, both
directions) and 32 inliers stratified on i's 4x4 grid, then evaluates
    L_E = mean over non-skipped points of Huber_1(r / 2),  r = (d(x_j, F x_i) + d(x_i, F^T x_j)) / 2  (px)
on the current refined cameras of i and j (``pose_fn``).  Only the pose parameters of i and j enter; no global
torch / numpy / Python random state is read or advanced.  No Nerfstudio import (unit-testable on CPU).
"""
from __future__ import annotations

import time
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

from robust3dgs.v2 import geometry as G

SEED_BASE = 20261214
N_POINTS = 32
GRID = 4


def term_rng(seed: int) -> np.random.Generator:
    """The term's own generator: PCG64(SeedSequence([20261214, k])) (E3-7)."""
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([SEED_BASE, int(seed)])))


def cell_ids(xy: np.ndarray, w: int, h: int, grid: int = GRID) -> np.ndarray:
    """4x4 grid cell (row-major id) of pixel coordinates [n, 2] over a w x h image."""
    cx = np.clip(np.floor(xy[:, 0] * grid / float(w)).astype(int), 0, grid - 1)
    cy = np.clip(np.floor(xy[:, 1] * grid / float(h)).astype(int), 0, grid - 1)
    return cy * grid + cx


def stratified(xy: np.ndarray, w: int, h: int, n: int, rng: np.random.Generator) -> np.ndarray:
    """Indices of ``n`` distinct points chosen by rounds: the cells that still hold unchosen points are visited in a
    random order and one random unchosen point is taken from each, until ``n`` are chosen (E3-7)."""
    if len(xy) < n:
        raise ValueError("pair has %d inliers < %d" % (len(xy), n))
    cid = cell_ids(xy, w, h)
    groups = {int(c): list(np.flatnonzero(cid == c)) for c in np.unique(cid)}
    chosen: List[int] = []
    while len(chosen) < n:
        cells = [c for c in sorted(groups) if groups[c]]
        for k in rng.permutation(len(cells)):
            g = groups[cells[int(k)]]
            chosen.append(int(g.pop(int(rng.integers(len(g))))))
            if len(chosen) == n:
                break
    return np.asarray(chosen, dtype=np.int64)


def name_key(path) -> str:
    p = str(path).replace("\\", "/").rstrip("/").split("/")
    return "/".join(p[-2:])


class EpipolarTerm:
    """Cache-backed term for one training run.

    cache: dict of the cache arrays (``matches.load_cache``); cam_names: training image file names in the model's
    camera-index order; K: [3,3] full-resolution intrinsics (the cache's own K is checked against it); scale: scene
    units per metre (norm.json); seed: k."""

    def __init__(self, cache: Dict, cam_names: Sequence[str], K, scale: float, seed: int, n_points: int = N_POINTS):
        names = [str(x) for x in cache["names"]]
        keys = [name_key(x) for x in cam_names]
        if sorted(names) != sorted(keys):
            raise ValueError("match cache frames (%d) differ from the training images (%d)" % (len(names), len(keys)))
        Kc = np.asarray(cache["K"], dtype=np.float64)
        K = np.asarray(K, dtype=np.float64)
        if np.abs(Kc - K).max() > 1e-6 * max(1.0, np.abs(K).max()):
            raise ValueError("match cache K %s differs from the training K %s" % (Kc.tolist(), K.tolist()))
        self.K = K
        self.w, self.h = int(cache["wh"][0]), int(cache["wh"][1])
        self.scale = float(scale)
        self.n_points = int(n_points)
        to_cam = {nm: keys.index(nm) for nm in names}
        self.cam_of_frame = np.array([to_cam[nm] for nm in names], dtype=np.int64)
        pairs = np.asarray(cache["pairs"], dtype=np.int64)            # [m, 3]: frame a, frame b, gap (a < b in time)
        off = np.asarray(cache["inl_offsets"], dtype=np.int64)
        self.inl_a = np.asarray(cache["inl_a"], dtype=np.float64)
        self.inl_b = np.asarray(cache["inl_b"], dtype=np.float64)
        self.pairs, self.off = pairs, off
        self.partners: Dict[int, List[tuple]] = {c: [] for c in range(len(keys))}
        for row, (a, b, _g) in enumerate(pairs):
            ca, cb = int(self.cam_of_frame[a]), int(self.cam_of_frame[b])
            self.partners[ca].append((row, False))                   # i = a, j = b
            self.partners[cb].append((row, True))                    # i = b, j = a (points swapped)
        self.rng = term_rng(seed)
        self.stats = {"calls": 0, "steps_with_term": 0, "no_partner": 0, "skipped_pairs": 0, "skipped_points": 0,
                      "all_points_skipped": 0, "sum_r": 0.0, "n_r": 0, "sum_loss": 0.0, "time_s": 0.0}

    def has_partner(self, i: int) -> bool:
        return bool(self.partners.get(int(i)))

    def draw(self, i: int) -> Optional[Dict]:
        """Partner and points for rendered image i, or None (no partner; counted)."""
        cand = self.partners.get(int(i)) or []
        if not cand:
            return None
        row, swap = cand[int(self.rng.integers(len(cand)))]
        s, e = self.off[row], self.off[row + 1]
        pa, pb = self.inl_a[s:e], self.inl_b[s:e]
        a, b = int(self.pairs[row, 0]), int(self.pairs[row, 1])
        xi, xj, fj = (pb, pa, a) if swap else (pa, pb, b)
        idx = stratified(xi, self.w, self.h, self.n_points, self.rng)
        return {"j": int(self.cam_of_frame[fj]), "xi": xi[idx], "xj": xj[idx], "pair_row": int(row), "points": idx}

    def __call__(self, i: int, pose_fn: Callable):
        """L_E for rendered image i (a 0-dim float64 tensor) or None, and the per-call info.
        pose_fn(list of camera indices [i, j]) -> refined scene-frame OpenGL c2w [2, 3, 4] (differentiable)."""
        import torch

        t0 = time.time()
        st = self.stats
        st["calls"] += 1
        d = self.draw(i)
        if d is None:
            st["no_partner"] += 1
            st["time_s"] += time.time() - t0
            return None, {"no_partner": 1}
        c2w = pose_fn([int(i), d["j"]])
        dev = c2w.device
        K = torch.as_tensor(self.K, dtype=torch.float64, device=dev)
        xi = torch.as_tensor(d["xi"], dtype=torch.float64, device=dev)
        xj = torch.as_tensor(d["xj"], dtype=torch.float64, device=dev)
        loss, info = G.pair_loss(c2w[0], c2w[1], K, xi, xj, self.scale)
        info.update({"j": d["j"], "pair_row": d["pair_row"]})
        st["skipped_pairs"] += info["skip_pair"]
        st["skipped_points"] += info["skip_points"]
        if loss is None:
            st["all_points_skipped"] += int(not info["skip_pair"])
        else:
            st["steps_with_term"] += 1
            st["sum_r"] += info["r_mean"] * info["n"]
            st["n_r"] += info["n"]
            st["sum_loss"] += float(loss.detach())
        st["time_s"] += time.time() - t0
        return loss, info
