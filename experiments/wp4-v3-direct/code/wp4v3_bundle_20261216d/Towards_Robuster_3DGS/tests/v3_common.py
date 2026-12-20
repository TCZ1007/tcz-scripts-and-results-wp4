"""Shared helpers of the WP4 v3 offline tests (CPU only).  Real historical data are read (read-only) from tool:
WP4V3_V2_OUT (default /home/ryan/ws/vamr/wp4v2/outputs) and WP4V3_WP2_ROOT (default <v2 out>/vamr/wp2v2).  The tests
fail (not skip) when these are missing: on tool they must exist."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

V2_OUT = Path(os.environ.get("WP4V3_V2_OUT", "/home/ryan/ws/vamr/wp4v2/outputs"))
WP2_ROOT = Path(os.environ.get("WP4V3_WP2_ROOT", str(V2_OUT / "vamr" / "wp2v2")))
SEED = 20261216
INVENTORY = Path(os.environ.get("WP4V3_INVENTORY", "/home/ryan/ws/vamr/wp4v3/data/exp1_inventory.tsv"))


def est_hashes(run_id: str):
    """the estimator's required --expect-* arguments, from the s00 inventory (independent of the estimator)."""
    import csv

    rows = [r for r in csv.DictReader(open(INVENTORY), delimiter="\t") if r["run_id"] == run_id]
    assert len(rows) == 1, run_id
    return ["--expect-names-sha256", rows[0]["train_names_sha256"], "--expect-ckpt-sha256", rows[0]["ckpt_sha256"]]


def run_dir(run_id: str) -> Path:
    return V2_OUT / run_id[:3] / "runs" / run_id


def load_real(run_id: str):
    """(P, X, names, G_train) of a historical model: export P/X (E1) and the clean training poses (GT, tests only)."""
    from robust3dgs.v3.exp1_estimate import load_export

    rd = run_dir(run_id)
    P, X, names, _ = load_export(rd / "v2rec" / "cameras" / "step-030000.npz")
    meta = json.loads((rd / "run_meta.json").read_text())
    split = json.loads((WP2_ROOT / "data" / {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}[meta["scene"]]
                        / "split.json").read_text())
    pert = np.load(WP2_ROOT / meta["cond_dir"] / "pert.npz", allow_pickle=False)
    train = [f["rgb"] for f in split["frames"] if f["split"] == "train"]
    kept = [int(x) for x in pert["kept_positions"]]
    assert [train[k] for k in kept] == names
    return P, X, names, np.asarray(pert["c2w_clean"], dtype=np.float64)[kept]


def rot_axis_angle(axis, deg):
    a = np.asarray(axis, dtype=np.float64)
    a = a / np.linalg.norm(a)
    th = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K


def random_rotation(rng):
    q = rng.standard_normal(4)
    q /= np.linalg.norm(q)
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
