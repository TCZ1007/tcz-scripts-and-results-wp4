"""Experiment matrices: YAML -> list of fully resolved run specs.

A matrix file looks like

    name: stage0
    results_dir: results/stage0
    datasets: [configs/datasets/tum_fr3_office.yaml]
    degradations:
      - {name: clean, ops: []}
      - {name: jitter_s2, ops: [{type: pose_jitter, severity: 2}]}
    data_seeds: [0]            # seed of the degradation
    methods:
      - {name: baseline, adapter: splatfacto, flags: {}}
    seeds: [0]                 # training seed
    train: {max_iterations: 300}
    eval: {alignment: sim3}
    variants:                  # optional: flag overlays applied to every method
      - {name: rgb, flags: {}}
      - {name: depth, flags: {depth_init: true, depth_loss: 0.2}, adapters: [robust_splatfacto]}
    groups:                    # optional: extra blocks, each overriding any axis above
      - {degradations: [...], methods: [...]}

With ``variants`` every method is run once per variant that applies to its adapter
(``adapters`` omitted = all); the run is named ``<method>@<variant>`` and the
variant's flags are merged over the method's.  This is how "with and without
depth" is expressed without writing every method twice.

Runs are the cartesian product datasets x degradations x data_seeds x methods x
seeds, for the top level (if it has methods) and for every group.
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import re
from pathlib import Path

import yaml

AXES = ("datasets", "degradations", "data_seeds", "methods", "seeds")
DEFAULTS = {"data_seeds": [0], "seeds": [0], "degradations": [{"name": "clean", "ops": []}], "train": {}, "eval": {}}


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9.+-]+", "-", str(text)).strip("-")


def spec_hash(spec: dict) -> str:
    """Hash of everything that determines the result of a run."""
    keys = ("dataset_config", "dataset", "degradation", "data_seed", "method", "seed", "train", "eval")
    blob = json.dumps({k: spec[k] for k in keys}, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:12]


def _normalise_method(m) -> dict:
    if isinstance(m, str):
        m = {"name": m, "adapter": m}
    m = dict(m)
    m.setdefault("adapter", m["name"])
    m.setdefault("flags", {})
    extra = set(m) - {"name", "adapter", "flags", "train"}
    if extra:
        raise ValueError(f"method {m['name']!r}: unknown keys {sorted(extra)}")
    return m


def _normalise_degradation(d) -> dict:
    if isinstance(d, str):
        if d != "clean":
            raise ValueError(f"degradation given as a string must be 'clean', got {d!r}")
        d = {"name": "clean", "ops": []}
    d = dict(d)
    d.setdefault("ops", [])
    if "name" not in d:
        raise ValueError(f"degradation needs a name: {d}")
    return d


def apply_variants(methods: list, variants: list | None) -> list[dict]:
    """Cross methods with flag overlays.  Methods no variant applies to are kept unchanged."""
    methods = [_normalise_method(m) for m in methods]
    if not variants:
        return methods
    out = []
    for m in methods:
        matched = False
        for v in variants:
            if "name" not in v:
                raise ValueError(f"variant needs a name: {v}")
            unknown = set(v) - {"name", "flags", "adapters"}
            if unknown:
                raise ValueError(f"variant {v['name']!r}: unknown keys {sorted(unknown)}")
            if v.get("adapters") and m["adapter"] not in v["adapters"]:
                continue
            matched = True
            out.append({**m, "name": f"{m['name']}@{v['name']}", "flags": {**m["flags"], **(v.get("flags") or {})}})
        if not matched:
            out.append(m)
    return out


def expand(matrix: dict, root: Path = Path(".")) -> list[dict]:
    from robust3dgs.data import load_dataset_config
    from robust3dgs.degrade import load_degradation_config, resolve_ops

    name = matrix.get("name", "matrix")
    degr_config = None
    blocks = []
    if matrix.get("methods"):
        blocks.append({})
    blocks += list(matrix.get("groups") or [])
    if not blocks:
        raise ValueError(f"matrix {name!r} defines no methods")
    specs, seen = [], set()
    for block in blocks:
        cfg = {**DEFAULTS, **{k: v for k, v in matrix.items() if k != "groups"}, **block}
        for axis in AXES:
            if not cfg.get(axis):
                raise ValueError(f"matrix {name!r}: axis '{axis}' is empty")
        cfg["methods"] = apply_variants(cfg["methods"], cfg.get("variants"))
        for ds_path, degr, data_seed, method, seed in itertools.product(*(cfg[a] for a in AXES)):
            ds_cfg = load_dataset_config(Path(root) / ds_path)
            degr = _normalise_degradation(degr)
            if degr["ops"]:
                # resolve severities now: the run hash then covers the real parameters
                if degr_config is None:
                    degr_config = load_degradation_config(root, matrix.get("degradation_config"))
                degr = {"name": degr["name"], "ops": resolve_ops(degr["ops"], degr_config)}
            method = _normalise_method(method)
            train = {**matrix.get("train", {}), **block.get("train", {}), **method.get("train", {})}
            spec = {
                "matrix": name,
                "dataset_config": str(ds_path),
                "dataset": ds_cfg["name"],
                "degradation": copy.deepcopy(degr),
                "data_seed": int(data_seed),
                "method": {"name": method["name"], "adapter": method["adapter"], "flags": copy.deepcopy(method["flags"])},
                "seed": int(seed),
                "train": train,
                "eval": {**matrix.get("eval", {}), **block.get("eval", {})},
            }
            spec["run_id"] = "__".join([_slug(ds_cfg["name"]), _slug(degr["name"]), f"d{int(data_seed)}",
                                        _slug(method["name"]), f"s{int(seed)}"])
            spec["hash"] = spec_hash(spec)
            if spec["run_id"] in seen:
                raise ValueError(f"matrix {name!r}: duplicate run id {spec['run_id']} (method/degradation names must be unique)")
            seen.add(spec["run_id"])
            specs.append(spec)
    return specs


def load_matrix(path: str | Path) -> dict:
    m = yaml.safe_load(Path(path).read_text())
    m.setdefault("name", Path(path).stem)
    m.setdefault("results_dir", f"results/{m['name']}")
    return m
