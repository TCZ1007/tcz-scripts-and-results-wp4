"""Train one WP4 v3 run (P-map) on a training package, inside the N1 sandbox (host-side wrapper).

    python -m robust3dgs.v3.train_v3 --pkg-root <wp4v3/data/pkg> --scene fr1 --pkg <package name> --k 3 --method frozen \
        --out <wp4v3/outputs> --wp2-scene-dir <WP2 data/<scene_dir>> [--max-iters 300 --run-suffix _smoke] [--dry-run]

Command (inside the sandbox; robust3dgs.v3.ns_train_v3 = v2's launcher + N11 exports [+ N12 lock]):
  ns-train robust-splatfacto --vis tensorboard --output-dir <run>/ns --experiment-name <run id> --timestamp run
    --machine.seed k --pipeline.datamanager.train-cameras-sampling-seed k  <method flags: cli.model_cli_args>
    [--max-num-iterations N]  --steps-per-eval-batch / -image / -all-images 1000000000 (D10)
    <v2 pose groups: cli.v2_cli_args>  --pipeline.model.v2-record-dir <run>/v2rec --pipeline.model.v2-max-iters N
    --pipeline.model.v2-snapshots False --pipeline.model.v2-lr-log-every 100|1
  nerfstudio-data --data <pkg>/train --orientation-method none --center-method none --auto-scale-poses False
    --scale-factor <s_cell>
Run id = <condition base>_k<k>_<method> (+ suffix): the condition base is the package's N cell without its "_k<k>" data
seed suffix (DECISIONS N4).  The method must accept the package kind (configs/wp4v3/methods.yaml: input, solve, cloud).
The package is scanned first (robust3dgs.v3.package.verify_pkg, N2).  Writes <out>/<scene>/runs/<run id>/: pmap_spec.json,
the inner process's files (robust3dgs.v3.pmap_inner), access/ (binds, strace log, check.json), run_meta.json.
Exit 0 only if the inner process exited 0 and the access check passed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from robust3dgs.methods import cli
from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import sandbox_v3 as SV

REPO = Path(__file__).resolve().parents[2]
METHODS_FILE = REPO / "configs" / "wp4v3" / "methods.yaml"
NS_METHOD = "robust-splatfacto"
MAX_ITERS = 30000
EVAL_OFF = 1000000000                                 # D10
METHOD_KEYS = {"flags", "input", "solve", "cloud", "lock_first_frame"}


def load_methods(path=METHODS_FILE) -> dict:
    import yaml

    with open(path) as fh:
        doc = yaml.safe_load(fh)["methods"]
    out = {}
    for name, m in doc.items():
        if set(m) - METHOD_KEYS:
            raise ValueError("%s: unknown keys %s" % (name, sorted(set(m) - METHOD_KEYS)))
        f = cli.resolve_flags(m["flags"], name)
        if m.get("lock_first_frame") and not f["pose_split"]:
            raise ValueError("%s: the first-frame lock needs split pose groups" % name)
        out[name] = dict(m, resolved=f, lock_first_frame=bool(m.get("lock_first_frame", False)))
    return out


def run_id(cell: str, k: int, method: str) -> str:
    m = re.match(r"^(.*)_k(\d+)$", cell)
    base = cell
    if m:
        if int(m.group(2)) != int(k):
            raise ValueError("cell %s has data seed %s, run seed k=%d" % (cell, m.group(2), k))
        base = m.group(1)
    return "%s_k%d_%s" % (base, int(k), method)


def root_cell(pkg_root: Path, scene: str, name: str) -> str:
    """the N cell a package descends from (C -> N, Y -> N or C -> N)."""
    for _ in range(3):
        man = PR.read_json(pkg_root / scene / name / "train" / "PKG_MANIFEST.json")
        if man["kind"] == "N":
            return man["cell"]
        name = man["n_cell"]
    raise RuntimeError("package chain too long")


def check_method_pkg(m: dict, man: dict) -> list:
    bad = []
    if man["kind"] not in m["input"]:
        return ["package kind %s not accepted (method input %s)" % (man["kind"], m["input"])]
    if man["kind"] == "Y":
        rec = PR.read_json(Path(man["solve_dir"]) / "solve_record.json")
        if PR.sha256_file(Path(man["solve_dir"]) / "solve_record.json") != man["solve_record_sha256"]:
            bad.append("solve_record.json changed since the package was written")
        if rec.get("mode") != m.get("solve"):
            bad.append("Y package from solve mode %s, method needs %s" % (rec.get("mode"), m.get("solve")))
        if man["cloud_poses"] != m["cloud"]:
            bad.append("package cloud from %s, method needs %s" % (man["cloud_poses"], m["cloud"]))
    return bad


def c_sibling(pkg_root: Path, scene: str, man: dict, k: int) -> Path:
    """N13: the C package of an N cell (<base>_k<k>_C); it exists only where X^C != X.  Methods with C input may use the
    N package only if this does not exist (Clean, drift)."""
    base, _ = PK.cond_base(man["cell"])
    return pkg_root / scene / ("%s_k%d_C" % (base, int(k)))


def n13_lineage(pkg_root: Path, scene: str, man: dict, m: dict, method: str, k: int) -> list:
    """N13: a method with C input (cf, cl) and the known-start method (robust_ks, a Y package whose solve read a C or N
    package) may rest on the N package only where the C package does not exist (Clean, drift)."""
    if man["kind"] == "N" and "C" in m["input"]:
        sib = c_sibling(pkg_root, scene, man, k)
        return ["C package %s exists: method %s must use it (N13)" % (sib.name, method)] if sib.exists() else []
    if man["kind"] == "Y" and m.get("solve") == "robust_ks":
        sk = man.get("solve_package_kind")
        if sk not in ("C", "N"):
            return ["Y package does not record the kind of the package its known-start solve read"]
        if sk == "N":
            n_man = PR.read_json(pkg_root / scene / root_cell(pkg_root, scene, man["n_cell"]) / "train" / "PKG_MANIFEST.json")
            sib = c_sibling(pkg_root, scene, n_man, k)
            if sib.exists():
                return ["known-start solve read the N package although C package %s exists (N13)" % sib.name]
    return []


def ns_command(rdir: Path, rid: str, pkg_train: Path, s: float, k: int, m: dict, max_iters: int, lr_every: int) -> list:
    f = m["resolved"]
    py = str(Path(sys.prefix) / "bin" / "python")
    cmd = [py, "-m", "robust3dgs.v3.ns_train_v3", "--r3dgs-cost-file", str(rdir / "cost_train.json")]
    if m["lock_first_frame"]:
        cmd.append("--lock-first-frame")
    cmd += [NS_METHOD, "--vis", "tensorboard", "--output-dir", str(rdir / "ns"), "--experiment-name", rid,
            "--timestamp", "run", "--machine.seed", str(int(k)), "--pipeline.datamanager.train-cameras-sampling-seed", str(int(k))]
    cmd += cli.model_cli_args(f)
    if max_iters != MAX_ITERS:
        cmd += ["--max-num-iterations", str(int(max_iters))]
    cmd += ["--steps-per-eval-batch", str(EVAL_OFF), "--steps-per-eval-image", str(EVAL_OFF),
            "--steps-per-eval-all-images", str(EVAL_OFF)]
    mm = "--pipeline.model."
    cmd += cli.v2_cli_args(f, progress_steps=max_iters)
    cmd += [mm + "v2-record-dir", str(rdir / "v2rec"), mm + "v2-max-iters", str(int(max_iters)), mm + "v2-snapshots", "False",
            mm + "v2-lr-log-every", str(int(lr_every))]
    cmd += ["nerfstudio-data", "--data", str(pkg_train), "--orientation-method", "none", "--center-method", "none",
            "--auto-scale-poses", "False", "--scale-factor", repr(float(s))]
    if cli.uses_depth_files(f):      # TUM depth PNGs: 5000 = 1 m (WP2's train.py passes it too); Nerfstudio's default is 1 mm
        from robust3dgs.wp2.protocol import TUM_DEPTH_UNIT

        cmd += ["--depth-unit-scale-factor", repr(TUM_DEPTH_UNIT)]
    return cmd


def host_versions() -> dict:
    v = {}
    try:
        v["nerfstudio_commit"] = subprocess.run(["git", "--no-optional-locks", "-C", SV.NERFSTUDIO_TREE, "rev-parse", "HEAD"],
                                                capture_output=True, text=True).stdout.strip() or None
        v["gpu"] = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
                                  capture_output=True, text=True).stdout.strip()
    except Exception as e:
        v["error"] = repr(e)
    for mod in ("torch", "gsplat", "nerfstudio", "numpy"):
        try:
            from importlib import metadata

            v[mod] = metadata.version(mod)
        except Exception:
            v[mod] = None
    b = PR.bundle_root()
    v["bundle"] = b.name
    for f in ("CODE_VERSION.txt", "MANIFEST.sha256"):
        v[f] = PR.sha256_file(b / f) if (b / f).exists() else None
    return v


def pre_delivery_cost(man: dict) -> dict:
    """S6: Robust's pre-delivery overhead (matching + RANSAC/pose graph + cloud) from the P-solve record of a Y package."""
    if man["kind"] != "Y":
        return {}
    c = PR.read_json(Path(man["solve_dir"]) / "cost.json")
    return {"pre_delivery": c, "pre_delivery_source": str(Path(man["solve_dir"]) / "cost.json")}


def epipolar_inputs(m: dict, a, n_man: dict) -> dict:
    """final experiment 23.16: lambda (a number in methods.yaml; round 2's frozen value) and the epipolar match cache of
    the package's WP2 condition folder (robust3dgs.v4p.epi_cache; built in the P-solve sandbox, checked here)."""
    from robust3dgs.v4p import epi_cache as EC

    lam = m["resolved"]["epi_lambda"]
    if isinstance(lam, str) or not float(lam) > 0:
        raise SystemExit("refused: epi_lambda must be a positive number here (round 2's frozen lambda), not %r" % (lam,))
    if a.epi_cache_root is None:
        raise SystemExit("refused: an epipolar method needs --epi-cache-root")
    # the WP2 folder the package was built from (v4p first, as the driver looks it up), by its manifest's sha256
    conds = [a.wp2_scene_dir / g / n_man["cell"] for g in ("v4p", "conditions")
             if (a.wp2_scene_dir / g / n_man["cell"] / "CONDITION_MANIFEST.json").exists() and
             PR.sha256_file(a.wp2_scene_dir / g / n_man["cell"] / "CONDITION_MANIFEST.json") == n_man["condition_manifest_sha256"]]
    if not conds:
        raise SystemExit("refused: no WP2 condition folder of %s matches the package's condition manifest" % n_man["cell"])
    return dict(EC.locate(a.epi_cache_root, conds[0]), **{"lambda": float(lam)})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pkg-root", required=True, type=Path)
    ap.add_argument("--scene", required=True, choices=sorted(PR.SCENE_DIR))
    ap.add_argument("--pkg", required=True, help="package name under <pkg-root>/<scene>/")
    ap.add_argument("--k", type=int, required=True)
    ap.add_argument("--method", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--wp2-scene-dir", required=True, type=Path, help="for the package scan and the deny list")
    ap.add_argument("--methods-file", type=Path, default=METHODS_FILE)
    ap.add_argument("--max-iters", type=int, default=MAX_ITERS)
    ap.add_argument("--run-suffix", default="")
    ap.add_argument("--epi-cache-root", type=Path, default=None,
                    help="final experiment 23.16: root of the epipolar match caches (methods with epipolar on)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.max_iters != MAX_ITERS and not a.run_suffix:
        raise SystemExit("a shortened run needs --run-suffix (e.g. _smoke)")
    methods = load_methods(a.methods_file)
    if a.method not in methods:
        raise SystemExit("unknown method %r; known %s" % (a.method, sorted(methods)))
    m = methods[a.method]
    pkg = (a.pkg_root / a.scene / a.pkg).resolve()
    train = pkg / "train"
    man = PR.read_json(train / "PKG_MANIFEST.json")
    pool = PK.pool_of(a.pkg_root, a.scene, man).resolve()      # round-4 pilot: an image-kind cell reads its own pool
    bad = check_method_pkg(m, man)
    bad += n13_lineage(a.pkg_root, a.scene, man, m, a.method, a.k)
    scan = PK.verify_pkg(pkg, a.wp2_scene_dir)
    if not scan["pass"]:
        bad.append("package scan: %s" % scan["problems"][:5])
    if bad:
        raise SystemExit("refused: %s" % bad)
    T, s = PK.load_norm_cell(train / "norm_cell.json")
    n_man = PR.read_json(a.pkg_root / a.scene / root_cell(a.pkg_root, a.scene, a.pkg) / "train" / "PKG_MANIFEST.json")
    rid = run_id(root_cell(a.pkg_root, a.scene, a.pkg), a.k, a.method) + a.run_suffix
    rdir = (a.out / a.scene / "runs" / rid).resolve()
    lr_every = 100 if a.max_iters >= MAX_ITERS else 1
    cmd = ns_command(rdir, rid, train, s, a.k, m, a.max_iters, lr_every)
    epi = epipolar_inputs(m, a, n_man) if m["resolved"]["epipolar"] else None
    if epi is not None:                                       # round 2's options, before the dataparser subcommand
        i = cmd.index("nerfstudio-data")
        cmd[i:i] = ["--pipeline.model.epipolar", "True", "--pipeline.model.epipolar-weight", repr(float(epi["lambda"])),
                    "--pipeline.model.epipolar-cache", epi["npz"], "--pipeline.model.epipolar-seed", str(int(a.k)),
                    "--pipeline.datamanager.epipolar", "True"]
    if a.dry_run:
        print(" ".join(cmd))
        return 0
    if rdir.exists():
        if (rdir / "delivery.json").exists():
            raise SystemExit("%s already delivered: nothing done" % rdir)
        aside = rdir.parent / ("%s.attempt_%d" % (rdir.name, int(time.time())))
        rdir.rename(aside)                                    # never delete an attempt; moved aside
        print("moved an earlier attempt aside: %s" % aside)
    if not SV.out_allowed(rdir):
        raise SystemExit("refused: %s is not under an allowed output root" % rdir)
    rdir.mkdir(parents=True)
    spec = {"run_id": rid, "run_dir": str(rdir), "scene": a.scene, "k": a.k, "method": a.method, "command": cmd,
            "max_iters": a.max_iters, "pkg": str(train), "pose_opt": m["resolved"]["pose_opt"] != "off",
            "lock_first_frame": m["lock_first_frame"]}
    PR.write_json(rdir / "pmap_spec.json", spec)
    meta = {"run_id": rid, "scene": a.scene, "package": a.pkg, "package_kind": man["kind"], "n_cell": root_cell(a.pkg_root, a.scene, a.pkg),
            "k": a.k, "seeds": {"data": n_man["data_seed_k"], "data_k_dependent": bool(re.search(r"_k\d+$", n_man["cell"])),
                                "machine": a.k, "train_cameras_sampling": a.k},
            "method": a.method, "method_entry": {kk: v for kk, v in m.items() if kk != "resolved"},
            "resolved_flags": m["resolved"], "argv": cmd, "max_iters": a.max_iters,
            "package_scan": scan, "pkg_manifest_sha256": PR.sha256_file(train / "PKG_MANIFEST.json"),
            "norm_cell": {"T_float32_hex": T.tobytes().hex(), "scale_repr": repr(s)},
            "methods_file_sha256": PR.sha256_file(a.methods_file), "versions": host_versions(),
            "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "epipolar": epi}
    ext = SV.verify_caches()
    py = str(Path(sys.prefix) / "bin" / "python")
    t0 = time.time()
    binds = SV.profile_binds("pmap", train, pool) + ([(Path(epi["dir"]), "input")] if epi is not None else [])
    r = SV.run("P-map", binds, [rdir], rdir, SV.base_env(rdir, True),
               [py, "-m", "robust3dgs.v3.pmap_inner", "--spec", str(rdir / "pmap_spec.json")], rdir / "access",
               a.wp2_scene_dir / "split.json", ext, stdout_file=rdir / "pmap_stdout.txt")
    meta["pmap_wall_s"] = round(time.time() - t0, 1)
    meta["torch_ext_unchanged"] = SV.caches_unchanged(ext)
    inner = PR.read_json(rdir / "pmap_result.json") if (rdir / "pmap_result.json").exists() else {"exit": None}
    meta.update({"inner": inner, "inner_exit": r["exit"], "access_check_pass": r["check"]["pass"],
                 "access_violations": r["check"]["n_violations"]})
    if (rdir / "cost.json").exists():
        cost = PR.read_json(rdir / "cost.json")
        cost.update(pre_delivery_cost(man))
        PR.write_json(rdir / "cost.json", cost)
        meta["cost"] = cost
    rc = r["exit"] if r["exit"] != 0 else (0 if r["check"]["pass"] and meta["torch_ext_unchanged"] else 7)
    meta["exit"] = rc
    meta["ok"] = rc == 0 and (rdir / "delivery.json").exists()
    meta["end"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    PR.write_json(rdir / "run_meta.json", meta)
    print("%s: exit %d (inner %s, access %s), %.0f s" % (rid, rc, r["exit"], "PASS" if r["check"]["pass"] else "FAIL",
                                                          meta["pmap_wall_s"]))
    return rc


if __name__ == "__main__":
    sys.exit(main())
