"""Train one WP4 v2 run on one WP2 v2 condition (plan §2.2, §6).

    python -m robust3dgs.v2.train --wp2-root <ws> --out <root> --scene fr1 --cond fr1_pose_rot_7p34deg --k 0 --method HE \
        --cache-dir <match cache dir> --lambda-file <lambda.json> [--curve] [--max-iters 200 --run-suffix _smoke]

The command is round 1's (``robust3dgs.wp2.train.train_command``: robust-splatfacto, --machine.seed k,
--pipeline.datamanager.train-cameras-sampling-seed k, the method's round-1 flags, WP2's dataparser options) plus the
v2 options before ``nerfstudio-data``: the pose groups (``cli.v2_cli_args``), the record folder ``<run>/v2rec``, and for
E methods the epipolar term (cache of the condition by its key, lambda, seed k).  Writes ``<out>/<scene>/runs/<run_id>/``
with ``slim.ckpt``, ``run_meta.json``, ``train.log``, ``cost.json`` and ``v2rec/``; exit 0 only if the record is
complete (§6).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.methods import cli
from robust3dgs.v2 import schedule as S
from robust3dgs.wp2 import protocol as P
from robust3dgs.wp2 import train as T

REPO = Path(__file__).resolve().parents[2]
BUNDLE = REPO.parent
DEFAULT_METHODS = REPO / "configs" / "wp4v2" / "methods.yaml"


def sha256_file(p) -> str:
    return T.sha256_file(p)


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def code_version() -> dict:
    out = {"bundle": BUNDLE.name}
    for f in ("CODE_VERSION.txt", "MANIFEST.sha256"):
        p = BUNDLE / f
        out[f] = sha256_file(p) if p.exists() else None
    return out


def env_versions() -> dict:
    v = T.versions()
    try:
        import cv2

        v["opencv"] = cv2.__version__
    except Exception:
        v["opencv"] = None
    try:
        import nerfstudio

        d = os.path.dirname(os.path.dirname(os.path.abspath(nerfstudio.__file__)))
        v["nerfstudio_commit"] = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or None
    except Exception:
        v["nerfstudio_commit"] = None
    try:
        v["gpu_driver"] = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
                                         capture_output=True, text=True).stdout.strip()
    except Exception:
        v["gpu_driver"] = None
    return v


def input_hashes(cond: Path) -> dict:
    t = json.load(open(cond / "transforms.json"))
    out = {"transforms.json": sha256_file(cond / "transforms.json")}
    for f in ("pert.npz", "sparse_pc.ply", "CONDITION_MANIFEST.json", "pert_stats.json"):
        out[f] = sha256_file(cond / f) if (cond / f).exists() else None
    man = cond / "CONDITION_MANIFEST.json"
    if man.exists():
        m = json.load(open(man))
        ih = m.get("input_hash")
        out["condition_input_hash"] = ih.get("sha256") if isinstance(ih, dict) else ih
    for split in ("train", "val"):
        names = [P.name_key(x) for x in t["%s_filenames" % split]]
        out["%s_names_sha256" % split] = sha256_text("\n".join(names))
        out["n_%s" % split] = len(names)
    return out


def resolve_lambda(flags: dict, a) -> tuple:
    """(lambda, source) of an E method: --lambda (smokes only) or the lambda file written in s03 (no fallback)."""
    if a.lam is not None:
        if (a.max_iters or T.MAX_ITERS) >= T.MAX_ITERS:
            raise SystemExit("--lambda is for smoke runs only; full runs read the calibrated lambda from --lambda-file")
        return float(a.lam), "command line (smoke)"
    v = flags.get("epi_lambda")
    if v != "file":
        return float(v), "methods file"
    if not a.lambda_file or not Path(a.lambda_file).exists():
        raise SystemExit("E method needs the calibrated lambda: --lambda-file %s not found (s03 writes it)" % a.lambda_file)
    doc = json.load(open(a.lambda_file))
    lam = float(doc["lambda"])
    if not np.isfinite(lam) or lam <= 0:
        raise SystemExit("lambda file %s: lambda %r is not a positive finite number" % (a.lambda_file, lam))
    return lam, "%s (sha256 %s)" % (a.lambda_file, sha256_file(a.lambda_file))


def extra_args(flags: dict, rdir: Path, max_iters: int, k: int, curve: bool, lr_every: int, epi=None) -> list:
    m = "--pipeline.model."
    args = cli.v2_cli_args(flags, progress_steps=max_iters)
    args += [m + "v2-record-dir", str(rdir / "v2rec"), m + "v2-max-iters", str(int(max_iters)),
             m + "v2-snapshots", str(bool(curve)), m + "v2-lr-log-every", str(int(lr_every))]
    if epi is not None:
        args += [m + "epipolar", "True", m + "epipolar-weight", repr(float(epi["lambda"])), m + "epipolar-cache", epi["npz"],
                 m + "epipolar-seed", str(int(k)), "--pipeline.datamanager.epipolar", "True"]
    return args


def add_metric_cameras(rdir: Path, T34, s) -> int:
    n = 0
    for f in sorted((rdir / "v2rec" / "cameras").glob("step-*.npz")):
        z = dict(np.load(f, allow_pickle=False))
        if "c2w_metric_cv" in z:
            continue
        z["c2w_metric_cv"] = P.scene_to_metric(z["c2w_scene_gl"], T34, s)
        z["c2w_input_metric_cv"] = P.scene_to_metric(z["c2w_input_scene_gl"], T34, s)
        np.savez(f, **z)
        n += 1
    return n


def record_problems(rdir: Path, max_iters: int, epi: bool, curve: bool, lr_every: int = 0) -> list:
    """What is missing from the §6 record (empty = complete)."""
    r = rdir / "v2rec"
    bad = []
    for f in ("lr_log.tsv", "loss_log.tsv", "final_state.json", "image_order.npy"):
        if not (r / f).exists():
            bad.append(f)
    if epi and not (r / "epi_log.tsv").exists():
        bad.append("epi_log.tsv")
    for n in S.export_points(max_iters):
        f = r / "cameras" / ("step-%06d.npz" % n)
        if not f.exists() or "c2w_metric_cv" not in np.load(f).files:
            bad.append(str(f.relative_to(rdir)))
    if curve:
        for n in S.snapshot_points(max_iters):
            if not (r / "snapshots" / ("step-%06d.ckpt" % n)).exists():
                bad.append("snapshots/step-%06d.ckpt" % n)
    for f in ("slim.ckpt", "cost.json"):
        if not (rdir / f).exists():
            bad.append(f)
    if (r / "image_order.npy").exists():
        order = np.load(r / "image_order.npy")
        if len(order) != max_iters or (order < 0).any():
            bad.append("image_order.npy length / missing camera index")
    if (r / "final_state.json").exists():
        fs = json.load(open(r / "final_state.json"))
        if not fs.get("train_camera_check", {}).get("pass"):
            bad.append("final_state.json: train-camera check failed")
        steps = [x for g, v in (fs.get("adam_steps") or {}).items() if g.startswith("camera_opt") for x in v]
        if any(x != max_iters for x in steps):                # every open pose group steps once per iteration
            bad.append("final_state.json: pose Adam step counters %s" % sorted(set(steps), key=str))
        if epi:
            st = fs.get("epipolar") or {}
            if not st.get("calls") or not all(np.isfinite(float(st.get(k, 0.0))) for k in ("sum_r", "sum_loss", "time_s")):
                bad.append("final_state.json: epipolar statistics missing or not finite")
    for f, cols in (("lr_log.tsv", None), ("loss_log.tsv", None)) + ((("epi_log.tsv", None),) if epi else ()):
        p = r / f
        if p.exists():
            with open(p) as fh:
                rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip()]
            if len(rows) < 2 or any(len(x) != len(rows[0]) for x in rows):
                bad.append("%s: empty or ragged" % f)
            elif f == "epi_log.tsv":
                want = {x for x in range(max_iters) if (x + 1) % 100 == 0} | {max_iters - 1}
                if {int(x[0]) for x in rows[1:]} != want:
                    bad.append("epi_log.tsv: rows are not every 100 steps + the last")
            elif f == "lr_log.tsv":
                got = {int(x[0]) for x in rows[1:]}
                miss = sorted(set(S.lr_log_steps(max_iters, lr_every or (100 if max_iters >= T.MAX_ITERS else 1))) - got)
                if miss:
                    bad.append("lr_log.tsv: missing steps %s" % miss[:5])
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--wp2-root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--scene", required=True, choices=sorted(P.SCENES))
    ap.add_argument("--cond", required=True, help="condition base name, e.g. fr1_pose_rot_7p34deg")
    ap.add_argument("--k", type=int, required=True)
    ap.add_argument("--method", required=True)
    ap.add_argument("--methods-file", type=Path, default=DEFAULT_METHODS)
    ap.add_argument("--cache-dir", type=Path, default=None, help="match cache folder (E methods)")
    ap.add_argument("--lambda-file", default=None, help="lambda.json written in s03 (E methods)")
    ap.add_argument("--lambda", dest="lam", type=float, default=None, help="smokes only: lambda override")
    ap.add_argument("--curve", action="store_true", help="curve run: snapshots at 0/10/30/60 %%")
    ap.add_argument("--lr-log-every", type=int, default=0, help="default 100 (1 for runs shorter than 30000 steps)")
    ap.add_argument("--max-iters", type=int, default=0)
    ap.add_argument("--run-suffix", default="")
    ap.add_argument("--keep-full", action="store_true")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    wp2 = a.wp2_root.resolve()
    methods = P.load_methods(a.methods_file)
    if a.method not in methods:
        raise SystemExit("unknown method %r; known: %s" % (a.method, sorted(methods)))
    flags = dict(methods[a.method]["flags"])
    f = cli.resolve_flags(flags)
    max_iters = a.max_iters or T.MAX_ITERS
    lr_every = a.lr_log_every or (100 if max_iters >= T.MAX_ITERS else 1)
    cond = P.condition_dir(wp2, a.scene, a.cond, a.k)
    rid = P.run_id(a.cond, a.k, a.method) + a.run_suffix
    rdir = T.run_dir(a.out.resolve(), a.scene, rid)
    epi = None
    if f["epipolar"]:
        from robust3dgs.v2 import matches as M

        if a.cache_dir is None:
            raise SystemExit("E method needs --cache-dir")
        t_reuse0 = time.time()                                 # cache reuse time of this run (§6): key + sha check
        key = M.cache_key(M.condition_inputs(str(cond)))
        npz = a.cache_dir.resolve() / key / "matches.npz"
        meta_p = a.cache_dir.resolve() / key / "meta.json"
        if not npz.exists() or not meta_p.exists():
            raise SystemExit("no match cache for %s (key %s) in %s: build it first (robust3dgs.v2.matches build)" % (cond.name, key, a.cache_dir))
        meta = json.load(open(meta_p))
        lam, lam_src = resolve_lambda(flags, a)
        epi = {"key": key, "npz": str(npz), "npz_sha256": meta["npz_sha256"], "lambda": lam, "lambda_source": lam_src,
               "first_build_time_s": meta.get("build_time_s"), "reuse_t0": t_reuse0}
    cmd = T.train_command(wp2, rdir, a.scene, cond, a.k, rid, flags, a.max_iters)
    cut = cmd.index("nerfstudio-data")
    cmd = cmd[:cut] + extra_args(f, rdir, max_iters, a.k, a.curve, lr_every, epi) + cmd[cut:]
    if a.dry_run:
        print(" ".join(cmd))
        return 0
    if (rdir / "slim.ckpt").exists():
        if a.skip_existing and not record_problems(rdir, max_iters, epi is not None, a.curve, lr_every):
            print("skip (complete): %s" % rid)
            return 0
        raise SystemExit("%s already trained (record incomplete or no --skip-existing): remove it first" % rdir)
    if epi is not None:
        if sha256_file(epi["npz"]) != epi["npz_sha256"]:
            raise SystemExit("match cache %s: sha256 differs from its meta.json" % epi["npz"])
        epi["reuse_time_s"] = round(time.time() - epi.pop("reuse_t0"), 2)
    if rdir.exists():
        # never delete a run whose training finished (post-processing may have failed: recover it by hand); an
        # interrupted attempt is moved aside, not deleted
        old_meta = rdir / "run_meta.json"
        finished = (old_meta.exists() and json.load(open(old_meta)).get("train_exit") == 0) or \
            any(int(c.stem.split("-")[1]) == max_iters - 1 for c in T.checkpoints(rdir, rid))
        if finished:
            raise SystemExit("%s: training finished but slim.ckpt is missing: recover it by hand (nothing deleted)" % rdir)
        aside = rdir.parent / ("%s.interrupted_%d" % (rdir.name, int(time.time())))
        rdir.rename(aside)
        print("moved an interrupted attempt aside: %s" % aside)
    rdir.mkdir(parents=True)
    T34, s = P.load_norm(wp2, a.scene)
    meta = {"run_id": rid, "scene": a.scene, "cond_base": a.cond, "cond_dir": os.path.relpath(cond, wp2), "k": a.k,
            "seeds": {"machine": a.k, "train_cameras_sampling": a.k, "epipolar": a.k if epi else None},
            "method": a.method, "flags": flags, "resolved_flags": f, "argv": cmd, "cwd": str(wp2), "max_iters": max_iters,
            "curve": bool(a.curve), "lr_log_every": lr_every, "code": code_version(), "versions": env_versions(),
            "inputs": input_hashes(cond), "epipolar": epi, "norm_scale": s, "start": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    P.register_method_env(env)
    t0 = time.time()
    with open(rdir / "train.log", "w") as log:
        rc = subprocess.run(cmd, cwd=str(wp2), stdout=log, stderr=subprocess.STDOUT, env=env).returncode
    meta["train_wall_s"] = round(time.time() - t0, 1)
    meta["train_exit"] = rc
    if rc == 0:
        try:
            meta["slim"] = T.make_slim(rdir, rid, max_iters - 1, a.keep_full)
            add_metric_cameras(rdir, T34, s)
        except Exception as e:
            meta["slim_error"] = repr(e)
            rc = 3
    cost = P.read_json(rdir / "cost.json") if (rdir / "cost.json").exists() else {}
    cost.update({"train_wall_s": meta["train_wall_s"], "n_gaussians": (meta.get("slim") or {}).get("n_gaussians")})
    fs = rdir / "v2rec" / "final_state.json"
    if epi is not None:
        cost["match_cache_first_build_s"] = epi["first_build_time_s"]
        cost["match_cache_reuse_s"] = epi.get("reuse_time_s")
        if fs.exists():
            st = json.load(open(fs)).get("epipolar") or {}
            cost["epipolar"] = st
            cost["epipolar_time_share"] = st.get("time_s", 0.0) / meta["train_wall_s"] if meta["train_wall_s"] else None
    with open(rdir / "cost.json", "w") as fh:
        json.dump(cost, fh, indent=1)
    meta["cost"] = cost
    if rc == 0:
        probs = record_problems(rdir, max_iters, epi is not None, a.curve, lr_every)
        meta["record_problems"] = probs
        if probs:
            rc = 4
    with open(rdir / "run_meta.json", "w") as fh:
        json.dump(meta, fh, indent=1)
    print("%s: exit %d, %.0f s, %s" % (rid, rc, meta["train_wall_s"], rdir))
    return rc


if __name__ == "__main__":
    sys.exit(main())
