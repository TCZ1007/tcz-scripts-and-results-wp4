"""Final experiment (FROZEN_RULES_v4_pose.md 23.16): the SIFT match cache of Method A's epipolar term (+E), round 2's
``robust3dgs.v2.matches`` unchanged, built in the P-solve sandbox with the access check and located for training.

    python -m robust3dgs.v4p.epi_cache build --cond <WP2 condition folder> --pool <package pool> --wp2-scene-dir <WP2 scene>
                                             --cache-root <root>
    python -m robust3dgs.v4p.epi_cache key   --cond <WP2 condition folder>

The cache reads the training images only and is keyed by their names (last two path parts) and bytes, K, w x h and the
matching parameters, so every condition with the clean training images of a scene shares one cache.  The build reads the
images from the package's own pool (byte copies of the training frames; WP2's frames folder is a symlink and holds the
evaluation frames too): a staging condition folder lists the pool's files with the condition's K and w x h, and its key
must equal the WP2 condition's key before anything runs.  The sandbox binds the pool (input), the staging folder (output),
the bundle and the env; the access check denies every validation and test frame name.  A build writes
<root>/<key>/{matches.npz, meta.json} (round 2's layout) and epi_cache_record.json (exit, access check, sha256, wall).
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import time
from pathlib import Path

from robust3dgs.v3 import proto as PR


def key_of(cond: Path) -> str:
    from robust3dgs.v2 import matches as M

    return M.cache_key(M.condition_inputs(str(cond)))


def locate(cache_root: Path, cond: Path) -> dict:
    """the cache of a condition, checked (built in the sandbox, access PASS, npz sha256 as in its meta.json)"""
    key = key_of(Path(cond))
    d = Path(cache_root) / key
    if not (d / "epi_cache_record.json").exists():
        raise FileNotFoundError("no epipolar match cache for %s (key %s) under %s" % (cond, key, cache_root))
    rec = PR.read_json(d / "epi_cache_record.json")
    if not (rec.get("exit") == 0 and rec.get("access_check_pass") is True):
        raise RuntimeError("epipolar match cache %s: build exit %s, access %s" % (d, rec.get("exit"), rec.get("access_check_pass")))
    meta = PR.read_json(d / "meta.json")
    sha = PR.sha256_file(d / "matches.npz")
    if sha != meta["npz_sha256"]:
        raise RuntimeError("epipolar match cache %s: matches.npz sha256 differs from meta.json" % d)
    return {"key": key, "dir": str(d), "npz": str(d / "matches.npz"), "npz_sha256": sha, "cond": str(cond)}


def cmd_build(a) -> int:
    from robust3dgs.v3 import sandbox_v3 as SV

    import json

    cond, pool = Path(a.cond).resolve(), Path(a.pool).resolve()
    wp2, root = Path(a.wp2_scene_dir).resolve(), Path(a.cache_root).resolve()
    key = key_of(cond)
    final = root / key
    if (final / "epi_cache_record.json").exists():
        print("epipolar match cache %s exists (%s)" % (key, cond.name))
        return 0
    if final.exists():
        raise SystemExit("refused: %s exists without a build record" % final)
    root.mkdir(parents=True, exist_ok=True)
    stage = root / (".stage_%s_%d" % (key[:16], os.getpid()))
    stage.mkdir()
    out = stage / "cache"
    out.mkdir()
    sc = stage / "cond"                                       # staging condition: the pool's copies, the condition's K
    sc.mkdir()
    t = json.load(open(cond / "transforms.json"))
    files = [str(pool / "rgb" / Path(f).name) for f in t["train_filenames"]]
    json.dump(dict({kk: t[kk] for kk in ("fl_x", "fl_y", "cx", "cy", "w", "h")}, train_filenames=files),
              open(sc / "transforms.json", "w"), indent=1)
    if key_of(sc) != key:
        raise SystemExit("refused: the pool's training images give key %s, the condition %s" % (key_of(sc), key))
    py = str(Path(sys.prefix) / "bin" / "python")
    ro = [(Path(sys.prefix), "env"), (PR.bundle_root(), "code"), (pool, "input")]
    cmd = [py, "-m", "robust3dgs.v2.matches", "build", "--cache-dir", str(out), "--cond", str(sc)]
    t0 = time.time()
    r = SV.run("P-solve", ro, [stage], stage, SV.base_env(stage, False), cmd, stage / "access", wp2 / "split.json",
               extra_doc={"epipolar_match_cache": cond.name}, stdout_file=stage / "build_stdout.txt")
    wall = time.time() - t0
    built = out / key
    ok = r["exit"] == 0 and r["check"]["pass"] and (built / "matches.npz").exists() and (built / "meta.json").exists()
    if not ok:
        print("epipolar match cache %s: exit %s, access %s, built %s (kept in %s)" % (
            cond.name, r["exit"], "PASS" if r["check"]["pass"] else "FAIL", built.exists(), stage))
        return 7
    meta = PR.read_json(built / "meta.json")
    if PR.sha256_file(built / "matches.npz") != meta["npz_sha256"]:
        raise SystemExit("built cache: matches.npz sha256 differs from meta.json")
    shutil.move(str(built), str(final))
    for f in ("access", "build_stdout.txt"):
        shutil.move(str(stage / f), str(final / f))
    shutil.move(str(sc / "transforms.json"), str(final / "staging_transforms.json"))
    rec = {"rule": "FROZEN_RULES_v4_pose.md 23.16", "key": key, "cond": str(cond), "pool": str(pool), "exit": r["exit"],
           "access_check_pass": r["check"]["pass"], "wall_s": round(wall, 1), "npz_sha256": meta["npz_sha256"],
           "code_sha256": {"matches.py": PR.sha256_file(PR.bundle_root() / "Towards_Robuster_3DGS" / "robust3dgs" / "v2" /
                                                        "matches.py")},
           "built": time.strftime("%Y-%m-%dT%H:%M:%S")}
    PR.write_json(final / "epi_cache_record.json", rec)
    shutil.rmtree(stage)
    print("epipolar match cache %s: key %s, access PASS, %.0f s" % (cond.name, key, wall))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--cond", required=True)
    b.add_argument("--pool", required=True, help="the package's frame pool (its training images)")
    b.add_argument("--wp2-scene-dir", required=True)
    b.add_argument("--cache-root", required=True)
    k = sub.add_parser("key")
    k.add_argument("--cond", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "key":
        print(key_of(Path(a.cond)))
        return 0
    return cmd_build(a)


if __name__ == "__main__":
    sys.exit(main())
