"""Degraded dataset generation.

    python -m robust3dgs.degrade <clean dataset dir> --ops '[{"type":"pose_jitter","severity":2}]' --seed 0

``build_degraded_dataset`` writes a complete Nerfstudio-format copy of a clean
dataset in which the TRAINING frames are degraded (test images and poses are
byte-for-byte / value-for-value clean) plus ``manifest.json`` recording type,
resolved parameters, seed and the exact perturbation of every frame.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
from pathlib import Path

import numpy as np
import yaml

from robust3dgs.degrade.ops import DegradeContext, available_ops, get_op  # noqa: F401

DEFAULT_CONFIG = "configs/degradations.yaml"
MANIFEST_VERSION = 1


def load_degradation_config(root: Path = Path("."), path: str | None = None) -> dict:
    p = Path(root) / (path or DEFAULT_CONFIG)
    if not p.exists():
        raise FileNotFoundError(f"degradation config {p} not found")
    return yaml.safe_load(p.read_text())


def resolve_ops(ops: list[dict], config: dict) -> list[dict]:
    """Fill in parameters (defaults < severity table < inline) and sort into the canonical order."""
    order = list(config.get("order", []))
    resolved = []
    for op in ops:
        op = dict(op)
        t = op.pop("type")
        get_op(t)  # validates the name
        table = config.get(t, {})
        params = dict(table.get("defaults", {}))
        severity = op.pop("severity", None)
        if severity is not None:
            levels = table.get("severity", {})
            if severity not in levels and str(severity) not in levels:
                raise KeyError(f"{t}: severity {severity!r} not defined (have {sorted(levels)})")
            params.update(levels.get(severity, levels.get(str(severity))))
        params.update(op)
        get_op(t)(params)  # validates required parameters
        resolved.append({"type": t, "severity": severity, "params": params})
    types = [r["type"] for r in resolved]
    if len(set(types)) != len(types):
        raise ValueError(f"each degradation type may appear once per dataset, got {types}")
    rank = {t: i for i, t in enumerate(order)}
    resolved.sort(key=lambda r: rank.get(r["type"], len(rank)))
    return resolved


def ops_hash(resolved: list[dict], data_seed: int) -> str:
    blob = json.dumps({"ops": resolved, "seed": int(data_seed), "v": MANIFEST_VERSION}, sort_keys=True)
    return hashlib.sha1(blob.encode()).hexdigest()[:10]


def op_rng(data_seed: int, op_type: str) -> np.random.Generator:
    """Independent random stream per (seed, op type): adding another op never changes this one's samples."""
    key = int(hashlib.sha1(op_type.encode()).hexdigest()[:8], 16)
    return np.random.default_rng(np.random.SeedSequence([int(data_seed), key]))


def _link_or_copy(src: Path, dst: Path) -> None:
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def _pose_error_summary(clean: dict, degraded: dict) -> dict:
    from robust3dgs.geometry import rotation_angle_deg

    if not clean:
        return {}
    d = [np.linalg.norm(degraded[s][:3, 3] - clean[s][:3, 3]) for s in clean]
    r = [rotation_angle_deg(clean[s][:3, :3].T @ degraded[s][:3, :3]) for s in clean]
    return {"trans_rmse_cm": float(np.sqrt(np.mean(np.square(d))) * 100), "trans_max_cm": float(np.max(d) * 100),
            "rot_mean_deg": float(np.mean(r)), "rot_max_deg": float(np.max(r))}


def build_degraded_dataset(clean_dir: Path, degradation: dict, data_seed: int, root: Path = Path("."),
                           out_root: Path | None = None, config: dict | None = None, overwrite: bool = False) -> Path:
    """Create (or reuse) the degraded dataset.  ``degradation`` = {"name": ..., "ops": [...]}.

    Ops may be raw ({type, severity, ...}) or already resolved ({type, severity, params}).
    Returns the clean directory itself when there are no ops.
    """
    import cv2

    clean_dir = Path(clean_dir)
    ops = degradation.get("ops") or []
    if not ops:
        return clean_dir
    if all("params" in o for o in ops):
        resolved = copy.deepcopy(ops)
    else:
        resolved = resolve_ops(ops, config or load_degradation_config(root, degradation.get("config")))
    digest = ops_hash(resolved, data_seed)
    name = degradation.get("name", "degraded")
    out_root = Path(out_root) if out_root else Path(root).resolve() / "data" / "degraded" / clean_dir.name
    out_dir = out_root / f"{name}-d{int(data_seed)}-{digest}"
    if (out_dir / "manifest.json").exists() and not overwrite:
        return out_dir
    if out_dir.exists():
        shutil.rmtree(out_dir)
    tmp_dir = out_dir.with_name(out_dir.name + ".tmp")
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    (tmp_dir / "images").mkdir(parents=True)

    transforms = json.loads((clean_dir / "transforms.json").read_text())
    meta = json.loads((clean_dir / "frames_meta.json").read_text())
    split_of = {Path(f["file_path"]).stem: f["split"] for f in meta["frames"]}
    frames = [{"stem": Path(f["file_path"]).stem, "split": f["split"], "stream_index": f.get("stream_index"),
               "timestamp": f.get("timestamp")} for f in meta["frames"]]
    raw_dir = None
    if meta.get("source", {}).get("raw_dir"):
        raw_dir = Path(meta["source"]["raw_dir"])
        raw_dir = raw_dir if raw_dir.is_absolute() else Path(root).resolve() / raw_dir
    ctx = DegradeContext(clean_dir=clean_dir, frames=frames, train_stems=[f["stem"] for f in frames if f["split"] == "train"],
                         raw_dir=raw_dir, stream_rgb=meta.get("stream_rgb", []))

    instances = [(r, get_op(r["type"])(r["params"])) for r in resolved]
    records = {r["type"]: op.sample(ctx, op_rng(data_seed, r["type"])) for r, op in instances}
    image_ops = [(r["type"], op) for r, op in instances if op.kind == "image"]
    pose_ops = [(r["type"], op) for r, op in instances if op.kind == "pose"]

    clean_poses, new_poses, per_frame = {}, {}, []
    for f in transforms["frames"]:
        stem = Path(f["file_path"]).stem
        src_img = clean_dir / f["file_path"]
        dst_img = tmp_dir / f["file_path"]
        entry = {"stem": stem, "split": split_of[stem]}
        if split_of[stem] != "train":
            _link_or_copy(src_img, dst_img)  # test data stays clean
            per_frame.append(entry)
            continue
        if image_ops:
            img = cv2.cvtColor(cv2.imread(str(src_img)), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            for t, op in image_ops:
                img = op.apply_image(img, records[t][stem], ctx)
            out8 = (np.clip(img, 0, 1) * 255.0 + 0.5).astype(np.uint8)
            cv2.imwrite(str(dst_img), cv2.cvtColor(out8, cv2.COLOR_RGB2BGR))
        else:
            _link_or_copy(src_img, dst_img)
        T = np.array(f["transform_matrix"], dtype=float)
        clean_poses[stem] = T
        for t, op in pose_ops:
            T = op.apply_pose(T, records[t][stem])
        new_poses[stem] = T
        f["transform_matrix"] = T.tolist()
        for t, _ in image_ops + pose_ops:
            entry[t] = records[t][stem]
        per_frame.append(entry)

    if (clean_dir / "depths").exists():  # depth belongs to the image and is not degraded
        (tmp_dir / "depths").mkdir()
        for p in (clean_dir / "depths").iterdir():
            _link_or_copy(p, tmp_dir / "depths" / p.name)
    (tmp_dir / "transforms.json").write_text(json.dumps(transforms, indent=1))
    meta["degraded_from"] = str(clean_dir)
    (tmp_dir / "frames_meta.json").write_text(json.dumps(meta, indent=1))
    manifest = {
        "version": MANIFEST_VERSION,
        "name": name,
        "source_dataset": str(clean_dir),
        "data_seed": int(data_seed),
        "hash": digest,
        "ops": resolved,                       # in the order they were applied
        "applied_to": "training frames only; test images and poses are clean",
        "num_train": len(ctx.train_stems),
        "num_test": len(frames) - len(ctx.train_stems),
        "pose_error_summary": _pose_error_summary(clean_poses, new_poses) if pose_ops else {},
        "frames": per_frame,
    }
    (tmp_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    tmp_dir.rename(out_dir)
    return out_dir
