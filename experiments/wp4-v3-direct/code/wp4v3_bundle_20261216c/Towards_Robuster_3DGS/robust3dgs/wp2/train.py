"""Train one WP4 method on one WP2 v2 condition, exactly like a WP2 run.

    python -m robust3dgs.wp2.train --wp2-root <WP2 workspace> --out <WP4 output root> \
        --scene fr1 --cond fr1_pose_trans_0p406cm --k 0 --method so3_time

WP2's command was
    ns-train splatfacto --vis tensorboard --output-dir ... --experiment-name <run> --timestamp run
        --machine.seed k --pipeline.datamanager.train-cameras-sampling-seed k [--pipeline.model.camera-optimizer.mode SO3xR3]
        nerfstudio-data --data data/<scene>/conditions/<cond> --orientation-method none --center-method none
        --auto-scale-poses False --scale-factor s
run from the WP2 workspace root.  Here: the same with ``robust-splatfacto`` and the method's
flags (all-off flags reproduce WP2's ``fixed`` arm).  The dataparser loads WP2's
depth-initialised ``sparse_pc.ply`` like WP2 did.  When a method reads sensor depth the
TUM depth unit (1/5000) is passed to the dataparser.

Writes ``<out>/<scene>/runs/<run_id>/``: ``ns/`` (Nerfstudio output), ``slim.ckpt``
({step, pipeline}, as WP2), ``run_meta.json``, ``train.log``, ``cost.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import List

from robust3dgs.methods import cli
from robust3dgs.wp2 import protocol as P

REPO = Path(__file__).resolve().parents[2]
DEFAULT_METHODS = REPO / "configs" / "wp2" / "methods.yaml"
NS_METHOD = "robust-splatfacto"
MAX_ITERS = 30000


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_dir(out: Path, scene: str, rid: str) -> Path:
    return Path(out) / scene / "runs" / rid


def train_command(wp2_root: Path, rdir: Path, scene: str, cond: Path, k: int, rid: str, flags: dict,
                  max_iters: int = 0, python: str = sys.executable) -> List[str]:
    _, s = P.load_norm(wp2_root, scene)
    f = cli.resolve_flags(flags)
    cmd = [python, "-m", "robust3dgs.adapters.ns_train", "--r3dgs-cost-file", str(rdir / "cost.json"),
           NS_METHOD, "--vis", "tensorboard", "--output-dir", str(rdir / "ns"), "--experiment-name", rid,
           "--timestamp", "run", "--machine.seed", str(int(k)),
           "--pipeline.datamanager.train-cameras-sampling-seed", str(int(k))]
    cmd += cli.model_cli_args(f)
    if max_iters:
        cmd += ["--max-num-iterations", str(int(max_iters))]
    cmd += ["nerfstudio-data", "--data", os.path.relpath(cond, wp2_root)] + P.dataparser_args(s)
    if cli.uses_depth_files(f):
        cmd += ["--depth-unit-scale-factor", repr(P.TUM_DEPTH_UNIT)]
    return cmd


def checkpoints(rdir: Path, rid: str) -> List[Path]:
    d = rdir / "ns" / rid / NS_METHOD / "run" / "nerfstudio_models"
    return sorted(d.glob("step-*.ckpt"), key=lambda p: int(p.stem.split("-")[1])) if d.exists() else []


def make_slim(rdir: Path, rid: str, expect_step: int, keep_full: bool) -> dict:
    """WP2's slim stage: {step, pipeline} of the final checkpoint; refuse non-final or non-finite."""
    import torch

    cks = checkpoints(rdir, rid)
    if not cks:
        raise RuntimeError("no checkpoint in %s" % rdir)
    try:
        st = torch.load(cks[-1], map_location="cpu", weights_only=False)   # full Nerfstudio checkpoint (own file)
    except TypeError:                                                    # torch < 1.13
        st = torch.load(cks[-1], map_location="cpu")
    if int(st["step"]) != expect_step:
        raise RuntimeError("final checkpoint step %s != %d" % (st["step"], expect_step))
    nonfin = [k for k, v in st["pipeline"].items() if hasattr(v, "dtype") and v.dtype.is_floating_point
              and not bool(torch.isfinite(v).all())]
    out = rdir / "slim.ckpt"
    torch.save({"step": st["step"], "pipeline": st["pipeline"]}, out)
    means = st["pipeline"].get("_model.gauss_params.means")
    rec = {"step": int(st["step"]), "n_gaussians": int(means.shape[0]) if means is not None else None,
           "nonfinite_param_keys": nonfin, "slim_sha256": sha256_file(out), "full": [str(c.name) for c in cks]}
    if not keep_full and not nonfin:
        for c in cks:
            c.unlink()
    return rec


def versions() -> dict:
    out = {"python": platform.python_version(), "host": platform.node()}
    for mod in ("torch", "gsplat", "nerfstudio", "numpy"):
        try:
            from importlib import metadata

            out[mod] = metadata.version(mod)
        except Exception:
            out[mod] = None
    try:
        out["wp4_git"] = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        out["wp4_dirty"] = bool(subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True,
                                               text=True).stdout.strip())
    except Exception:
        pass
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--wp2-root", required=True, type=Path, help="WP2 v2 workspace (has data/<scene>/...)")
    ap.add_argument("--out", required=True, type=Path, help="WP4 output root")
    ap.add_argument("--scene", required=True, choices=sorted(P.SCENES))
    ap.add_argument("--cond", required=True, help="condition base name, e.g. fr1_clean or fr1_pose_trans_0p406cm")
    ap.add_argument("--k", type=int, required=True, help="repeat index = both seeds (WP2 seed semantics)")
    ap.add_argument("--method", required=True)
    ap.add_argument("--methods-file", type=Path, default=DEFAULT_METHODS)
    ap.add_argument("--max-iters", type=int, default=0, help="smoke runs only (0 = WP2's 30000)")
    ap.add_argument("--run-suffix", default="", help="appended to the run id (e.g. _smoke)")
    ap.add_argument("--keep-full", action="store_true", help="keep Nerfstudio's full checkpoints")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="print the command only")
    a = ap.parse_args(argv)

    wp2 = a.wp2_root.resolve()
    methods = P.load_methods(a.methods_file)
    if a.method not in methods:
        raise SystemExit("unknown method %r; known: %s" % (a.method, sorted(methods)))
    flags = dict(methods[a.method]["flags"])
    cond = P.condition_dir(wp2, a.scene, a.cond, a.k)
    for key, val in flags.items():               # per-condition files: "{cond}" = condition folder name
        if isinstance(val, str) and "{cond}" in val:
            flags[key] = os.path.expanduser(val.replace("{cond}", cond.name))
    rid = P.run_id(a.cond, a.k, a.method) + a.run_suffix
    rdir = run_dir(a.out.resolve(), a.scene, rid)
    cmd = train_command(wp2, rdir, a.scene, cond, a.k, rid, flags, a.max_iters)
    if a.dry_run:
        print(" ".join(cmd))
        return 0
    if (rdir / "slim.ckpt").exists():
        if a.skip_existing:
            print("skip (slim.ckpt exists): %s" % rid)
            return 0
        raise SystemExit("%s already trained; use --skip-existing or remove it" % rdir)
    expect_step = (a.max_iters or MAX_ITERS) - 1
    cks = checkpoints(rdir, rid)
    finished = bool(cks) and int(cks[-1].stem.split("-")[1]) == expect_step
    if (rdir / "ns").exists() and not finished:
        shutil.rmtree(rdir / "ns")              # leftover of an interrupted attempt
    rdir.mkdir(parents=True, exist_ok=True)
    meta = {"run_id": rid, "scene": a.scene, "cond_base": a.cond, "cond_dir": os.path.relpath(cond, wp2), "k": a.k,
            "seeds": {"machine": a.k, "train_cameras_sampling": a.k}, "method": a.method, "flags": flags,
            "resolved_flags": cli.resolve_flags(flags), "argv": cmd, "cwd": str(wp2),
            "max_iters": a.max_iters or MAX_ITERS, "condition_manifest_sha256": sha256_file(cond / "CONDITION_MANIFEST.json")
            if (cond / "CONDITION_MANIFEST.json").exists() else None, "versions": versions(),
            "start": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    t0 = time.time()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    P.register_method_env(env)
    if finished:                                # training completed earlier, only the slim stage failed
        rc = 0
        meta["resumed"] = "final checkpoint present; training not repeated"
    else:
        with open(rdir / "train.log", "w") as log:
            rc = subprocess.run(cmd, cwd=str(wp2), stdout=log, stderr=subprocess.STDOUT, env=env).returncode
    meta["train_wall_s"] = round(time.time() - t0, 1)
    meta["train_exit"] = rc
    if rc == 0:
        try:
            meta["slim"] = make_slim(rdir, rid, expect_step, a.keep_full)
        except Exception as e:                  # record the failure in run_meta, keep the full checkpoint
            meta["slim_error"] = repr(e)
            rc = 3
    if (rdir / "cost.json").exists():
        meta["cost"] = P.read_json(rdir / "cost.json")
    with open(rdir / "run_meta.json", "w") as fh:
        json.dump(meta, fh, indent=1)
    print("%s: exit %d, %.0f s, %s" % (rid, rc, meta["train_wall_s"], rdir))
    return rc


if __name__ == "__main__":
    sys.exit(main())
