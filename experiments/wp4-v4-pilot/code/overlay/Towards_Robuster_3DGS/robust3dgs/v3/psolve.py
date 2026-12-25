"""P-solve host wrapper: run robust3dgs.v3.solve inside the N1 sandbox (CPU) and check its access log.

Round-4 pilot additions: `loopmatch` (all-pairs loop-match cache, robust3dgs.v4p.solve_v4p) and the solve modes b3 / e1 / b3s / b3h / e1t / e1q / e1s / e1qs / e1h / e1hqs / b6
(robust3dgs.v4p.solve_v4p; e1 also binds the package's loop cache read-only, --loop-cache-root); the package's own frame
pool is bound (image-kind cells have one).

    python -m robust3dgs.v3.psolve match --pkg-root R --scene fr1 --pkg <N package> --cache-root <outputs/match_cache_v3>
        --wp2-scene-dir D
    python -m robust3dgs.v3.psolve solve --pkg-root R --scene fr1 --pkg <N | C package> --k 3 --mode robust|uniform|robust_ks
        --cache-root <outputs/match_cache_v3> --out <outputs> --wp2-scene-dir D

match: the cache folder <cache root>/<key> (key from the package's frame list, K, w x h and the parameters) is the sandbox's
only writable path; an existing complete cache (meta.json + access check PASS) is reused, not rebuilt.
solve: <out>/<scene>/traj/<condition base>_k<k>_<mode>/ (N4) is the writable path; the cache is bound read-only.
Both: the package (<pkg>/train) and the scene's frame pool are bound read-only; the deny list is the scene's val/test frame
names (+ check_access's patterns).  Exit 0 only if the inner command exited 0 and the access check passed.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from robust3dgs.v3 import match_v3 as MV
from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import sandbox_v3 as SV
from robust3dgs.v3 import train_v3 as TV


def _paths(a):
    pkg = (a.pkg_root / a.scene / a.pkg).resolve()
    man = PR.read_json(pkg / "train" / "PKG_MANIFEST.json")
    return pkg, pkg / "train", PK.pool_of(a.pkg_root, a.scene, man).resolve()   # round-4 pilot: the package's own pool


def cmd_match(a) -> int:
    pkg, train, pool = _paths(a)
    scan = PK.verify_pkg(pkg, a.wp2_scene_dir)
    if not scan["pass"]:
        raise SystemExit("refused: package scan %s" % scan["problems"][:5])
    key = MV.cache_key(MV.cache_inputs(train, pool, a.scene))
    out = (a.cache_root / key).resolve()
    if (out / "meta.json").exists():
        chk = PR.read_json(out / "access" / "check.json")
        if chk.get("pass"):
            print("match cache %s exists (access PASS): reused" % key[:12])
            return 0
        raise SystemExit("match cache %s exists but its access check did not pass: inspect it" % out)
    SV._fresh_out(out)
    py = str(Path(sys.prefix) / "bin" / "python")
    cmd = [py, "-m", "robust3dgs.v3.solve", "match", "--scene", a.scene, "--pkg", str(train), "--pool", str(pool),
           "--out", str(out)]
    r = SV.run("P-solve-match", SV.profile_binds("psolve", train, pool), [out], out, SV.base_env(out, False), cmd,
               out / "access", a.wp2_scene_dir / "split.json")
    print(r["stdout"][-2000:], end="")
    sys.stderr.write(r["stderr"][-4000:])
    rc = r["exit"] if r["exit"] != 0 else (0 if r["check"]["pass"] else 7)
    print("psolve match %s: exit %d, access %s" % (key[:12], r["exit"], "PASS" if r["check"]["pass"] else "FAIL"))
    return rc


def cmd_loopmatch(a) -> int:
    """round-4 pilot: the all-pairs loop-match cache of a package (robust3dgs.v4p.solve_v4p loopmatch, in the sandbox)."""
    from robust3dgs.v4p import solve_v4p as V4

    pkg, train, pool = _paths(a)
    scan = PK.verify_pkg(pkg, a.wp2_scene_dir)
    if not scan["pass"]:
        raise SystemExit("refused: package scan %s" % scan["problems"][:5])
    key = MV.cache_key(V4.loop_cache_inputs(train, pool, a.scene))
    out = (a.cache_root / key).resolve()
    if (out / "meta.json").exists():
        if PR.read_json(out / "access" / "check.json").get("pass"):
            print("loop cache %s exists (access PASS): reused" % key[:12])
            return 0
        raise SystemExit("loop cache %s exists but its access check did not pass: inspect it" % out)
    SV._fresh_out(out)
    py = str(Path(sys.prefix) / "bin" / "python")
    cmd = [py, "-m", "robust3dgs.v4p.solve_v4p", "loopmatch", "--scene", a.scene, "--pkg", str(train), "--pool", str(pool),
           "--out", str(out)]
    r = SV.run("P-solve-loopmatch", SV.profile_binds("psolve", train, pool), [out], out, SV.base_env(out, False), cmd,
               out / "access", a.wp2_scene_dir / "split.json")
    print(r["stdout"][-2000:], end="")
    sys.stderr.write(r["stderr"][-4000:])
    rc = r["exit"] if r["exit"] != 0 else (0 if r["check"]["pass"] else 7)
    print("psolve loopmatch %s: exit %d, access %s" % (key[:12], r["exit"], "PASS" if r["check"]["pass"] else "FAIL"))
    return rc


def traj_name(a) -> str:
    cell = TV.root_cell(a.pkg_root, a.scene, a.pkg)
    return TV.run_id(cell, a.k, a.mode)


def cmd_solve(a) -> int:
    pkg, train, pool = _paths(a)
    scan = PK.verify_pkg(pkg, a.wp2_scene_dir)
    if not scan["pass"]:
        raise SystemExit("refused: package scan %s" % scan["problems"][:5])
    man = PR.read_json(train / "PKG_MANIFEST.json")
    want = {"robust": ("N",), "uniform": ("N",), "robust_ks": ("C", "N"), "b3": ("N",), "e1": ("N",), "b3s": ("N",), "b3h": ("N",), "e1t": ("N",), "e1q": ("N",), "e1s": ("N",), "e1qs": ("N",), "e1h": ("N",), "e1hqs": ("N",), "b6": ("N",), "ext": ("N",)}[a.mode]
    if man["kind"] not in want:
        raise SystemExit("refused: mode %s needs a package of kind %s, not %s" % (a.mode, want, man["kind"]))
    if a.mode == "robust_ks" and man["kind"] == "N" and TV.c_sibling(a.pkg_root, a.scene, man, a.k).exists():
        raise SystemExit("refused: C package %s exists: known start must use it (N13)" % TV.c_sibling(a.pkg_root, a.scene, man, a.k).name)
    key = MV.cache_key(MV.cache_inputs(train, pool, a.scene))
    cache = (a.cache_root / key).resolve()
    if not PR.read_json(cache / "access" / "check.json").get("pass"):
        raise SystemExit("match cache %s: access check not PASS" % cache)
    out = (a.out / a.scene / "traj" / (traj_name(a) + a.suffix)).resolve()
    py = str(Path(sys.prefix) / "bin" / "python")
    ro = SV.profile_binds("psolve", train, pool, cache_ro=cache)
    if a.mode == "ext":                                              # final experiment 23.5: external trajectory placement
        if a.ext_root is None:
            raise SystemExit("ext needs --ext-root")
        ext = (a.ext_root / a.scene / ("ext_%s_k%d" % (a.ext_engine, a.k)) / "result").resolve()
        if not (ext / "ext_record.json").exists():
            raise SystemExit("external result %s missing" % ext)
        cmd = [py, "-m", "robust3dgs.v4p.ext_place", "solve", "--scene", a.scene, "--k", str(a.k), "--pkg", str(train),
               "--pool", str(pool), "--ext", str(ext), "--out", str(out)]
        ro = ro + [(ext, "input")]
    elif a.mode in ("b3", "e1", "b3s", "b3h", "e1t", "e1q", "e1s", "e1qs", "e1h", "e1hqs", "b6"):  # round-4 back ends (robust3dgs.v4p)
        from robust3dgs.v4p import solve_v4p as V4

        cmd = [py, "-m", "robust3dgs.v4p.solve_v4p", "solve", "--mode", a.mode, "--scene", a.scene, "--k", str(a.k),
               "--pkg", str(train), "--pool", str(pool), "--cache", str(cache), "--out", str(out)]
        if a.mode in ("e1", "e1t", "e1q", "e1s", "e1qs", "e1h", "e1hqs", "b6"):
            if a.loop_cache_root is None:
                raise SystemExit("e1 / e1t / e1q / e1s / e1qs / e1h / e1hqs / b6 need --loop-cache-root")
            lc = (a.loop_cache_root / MV.cache_key(V4.loop_cache_inputs(train, pool, a.scene))).resolve()
            if not PR.read_json(lc / "access" / "check.json").get("pass"):
                raise SystemExit("loop cache %s: access check not PASS" % lc)
            cmd += ["--loop-cache", str(lc)]
            ro = ro + [(lc, "input")]
    else:
        cmd = [py, "-m", "robust3dgs.v3.solve", "solve", "--mode", a.mode, "--scene", a.scene, "--k", str(a.k), "--pkg",
               str(train), "--pool", str(pool), "--cache", str(cache), "--out", str(out)]
    SV._fresh_out(out)
    t0 = time.time()
    r = SV.run("P-solve", ro, [out], out, SV.base_env(out, False), cmd, out / "access", a.wp2_scene_dir / "split.json")
    print(r["stdout"][-2000:], end="")
    sys.stderr.write(r["stderr"][-4000:])
    rc = r["exit"] if r["exit"] != 0 else (0 if r["check"]["pass"] else 7)
    PR.write_json(out / "psolve_meta.json", {"package": a.pkg, "mode": a.mode, "k": a.k, "cache": str(cache), "exit": rc,
                                            "inner_exit": r["exit"], "access_check_pass": r["check"]["pass"],
                                            "wall_s": round(time.time() - t0, 2), "package_scan": scan})
    print("psolve solve %s: exit %d, access %s" % (out.name, r["exit"], "PASS" if r["check"]["pass"] else "FAIL"))
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("match")
    lm = sub.add_parser("loopmatch")
    s = sub.add_parser("solve")
    for p in (m, lm, s):
        p.add_argument("--pkg-root", required=True, type=Path)
        p.add_argument("--scene", required=True, choices=sorted(PR.SCENE_ID))
        p.add_argument("--pkg", required=True)
        p.add_argument("--cache-root", required=True, type=Path)
        p.add_argument("--wp2-scene-dir", required=True, type=Path)
    s.add_argument("--k", type=int, required=True)
    s.add_argument("--mode", required=True, choices=["robust", "uniform", "robust_ks", "b3", "e1", "b3s", "b3h", "e1t", "e1q", "e1s", "e1qs", "e1h", "e1hqs", "b6", "ext"])
    s.add_argument("--ext-root", type=Path, default=None, help="ext: root of the external runs (<root>/<scene>/ext_<engine>_k<k>/result)")
    s.add_argument("--ext-engine", default="orbslam3", choices=["orbslam3", "open3d"],
                   help="ext: which external run (23.13: ORB-SLAM3; Open3D only as the 23.5 fallback)")
    s.add_argument("--out", required=True, type=Path)
    s.add_argument("--loop-cache-root", type=Path, default=None, help="e1: root of the loop-match caches")
    s.add_argument("--suffix", default="", help="scratch / test runs only")
    a = ap.parse_args(argv)
    return {"match": cmd_match, "loopmatch": cmd_loopmatch, "solve": cmd_solve}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
