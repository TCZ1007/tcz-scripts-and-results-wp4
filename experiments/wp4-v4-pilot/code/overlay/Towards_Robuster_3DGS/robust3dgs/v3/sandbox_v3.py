"""N1 sandbox for the new-protocol method processes P-solve (matching, RANSAC, pose graph, cloud from Y) and P-map (3DGS
training + delivery export), plus their negative-control and GPU probes.

Same mechanism as bundle b's ``sandbox.py`` (P-est), whose ``build`` and ``system_binds`` are reused unchanged: bwrap with
an empty root (system trees, /dev, /proc, fresh /tmp and $HOME), read-only binds of exactly the profile's inputs,
read-write the output folder only, strace -f -y (file calls + forbidden calls) into a host file through an inherited
descriptor, then ``check_access.check`` (deny patterns + val/test frame names of the scene).

Profiles (read-only binds; role "input" binds are symlink-scanned by the checker):
  P-solve: conda env, code bundle, the cell's training package ``<pkg>/train`` (input), the scene's frame pool (input),
           [the scene's match cache, read-only, for ``solve``]; read-write: the output folder (match: the cache folder).
           CUDA_VISIBLE_DEVICES='' (CPU only).
  P-map:   conda env, code bundle, the nerfstudio editable tree, the training package (input), the frame pool (input), the
           gsplat JIT build cache copy of WP4 v3 (O6; file list + sha256 recorded in binds.json and verified before and
           after the run); read-write: the run folder.  GPU visible.  The model's LPIPS metric loads the torchvision
           AlexNet ImageNet checkpoint when the model is built (no experiment data, no network inside): the host copies it
           from the sha256-verified copy ``TORCH_HUB_V3`` into the run's own TORCH_HOME (inside the run folder, as N1
           specifies for TORCH_HOME) and checks the copied bytes before the launch; it is not an extra bind.
Environment: cleared; PATH = env/bin first (nvcc / ninja for gsplat's loader), then /usr/bin, /bin, /usr/sbin, /sbin
(ldconfig, which triton calls to find libcuda for nerfstudio's torch.compile'd functions); HOME, XDG_CONFIG_HOME, XDG_DATA_HOME,
XDG_CACHE_HOME, MPLCONFIGDIR, CUDA_CACHE_PATH inside the output folder (libraries that probe home paths - the NVIDIA
driver's ~/.nv, fsspec's ~/.config - stay inside the writable bind; the host home path itself is an empty tmpfs and any
access to it is a violation); PYTHONPATH = bundle, PYTHONNOUSERSITE, PYTHONDONTWRITEBYTECODE.  P-map only:
TORCH_EXTENSIONS_DIR = the O6 copy, NERFSTUDIO_METHOD_CONFIGS (robust-splatfacto),
FONTCONFIG_FILE = <out>/.fonts.conf (system fonts under /usr/share/fonts, cache inside the output folder: matplotlib's
font scan runs fc-list, which otherwise reads ~/.config/fontconfig and /var/cache/fontconfig), ROCM_HOME inside the
output folder (torch's cpp_extension otherwise stats /opt/rocm; torch.version.hip is None, so nothing ROCm is used).

    python -m robust3dgs.v3.sandbox_v3 probe --profile psolve|pmap --pkg <pkg>/train --pool <pool> --out-dir D
        --deny-split-json S --path <path to try>          (negative controls; exit 0 iff the open failed AND check FAILed)
    python -m robust3dgs.v3.sandbox_v3 gpu-probe --pkg <pkg>/train --pool <pool> --out-dir D --deny-split-json S
        --scale-check   (P-map profile: gsplat JIT load from the read-only cache, dataparser + datamanager + model setup
                         on the package, one render; no training)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from robust3dgs.v3 import check_access as CA
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import sandbox as SB

OUT_ROOTS_DEFAULT = SB.OUT_ROOTS_DEFAULT
# Round-4 pilot (local WSL): the three host paths can be set through the environment; the defaults are round 3's (tool).
NERFSTUDIO_TREE = os.environ.get("WP4V4P_NERFSTUDIO_TREE", "/home/ryan/ws/vamr/nerfstudio/nerfstudio")
TORCH_EXT_V3 = os.environ.get("WP4V4P_TORCH_EXT", "/home/ryan/ws/vamr/wp4v3/.torch_extensions")  # O6: sha256-verified copy
TORCH_EXT_MANIFEST = "TORCH_EXT_MANIFEST.json"                  # written next to the copy when it is made (s04)
TORCH_HUB_V3 = os.environ.get("WP4V4P_TORCH_HUB", "/home/ryan/ws/vamr/wp4v3/.torch_hub")  # AlexNet hub checkpoint (LPIPS)
TORCH_HUB_MANIFEST = "TORCH_HUB_MANIFEST.json"
METHOD_ENV = "robust-splatfacto=robust3dgs.methods.config:robust_splatfacto"
# Round-4 pilot (local env r3dgs-sfw): code directories of editable installs outside the env (nerfstudio imports every
# registered plugin at start-up), bound read-only as code; colon-separated, empty on tool.
EXTRA_CODE = [p for p in os.environ.get("WP4V4P_EXTRA_CODE", "").split(":") if p]


def out_allowed(out: Path) -> bool:
    roots = [Path(r).resolve() for r in os.environ.get("WP4V3_OUT_ROOTS", OUT_ROOTS_DEFAULT).split(":") if r]
    return any(str(out.resolve()).startswith(str(r) + os.sep) for r in roots)


def torch_ext_files(root: str = TORCH_EXT_V3) -> Dict[str, str]:
    out = {}
    for dp, dns, fns in os.walk(root):
        for f in sorted(fns):
            p = os.path.join(dp, f)
            if os.path.islink(p):
                raise RuntimeError("symlink in the torch extension cache: %s" % p)
            out[os.path.relpath(p, root)] = PR.sha256_file(p)
    return out


def verify_torch_ext(root: str = TORCH_EXT_V3, manifest: str = TORCH_EXT_MANIFEST) -> Dict:
    """O6: the copy must equal its manifest file by file (written when the copy was made and checked against the source)."""
    man = PR.read_json(os.path.join(os.path.dirname(root), manifest))
    cur = torch_ext_files(root)
    if cur != man["files_sha256"]:
        raise RuntimeError("cache %s differs from %s" % (root, manifest))
    return {"root": root, "n_files": len(cur), "files_sha256": cur, "manifest_sha256":
            PR.sha256_file(os.path.join(os.path.dirname(root), manifest))}


def verify_caches() -> Dict:
    """both read-only P-map caches (gsplat build, torch hub checkpoint), verified against their manifests."""
    return {"torch_extensions": verify_torch_ext(), "torch_hub": verify_torch_ext(TORCH_HUB_V3, TORCH_HUB_MANIFEST)}


def caches_unchanged(before: Dict) -> bool:
    try:
        after = verify_caches()
    except RuntimeError:
        return False
    return all(after[k]["files_sha256"] == before[k]["files_sha256"] for k in before)


def stage_torch_hub(torch_home: Path) -> Dict:
    """copy the verified hub checkpoint files into the run's own TORCH_HOME (inside the run folder) and check the bytes."""
    man = PR.read_json(os.path.join(os.path.dirname(TORCH_HUB_V3), TORCH_HUB_MANIFEST))["files_sha256"]
    out = {}
    for rel, sha in sorted(man.items()):
        src, dst = Path(TORCH_HUB_V3) / rel, Path(torch_home) / rel
        if dst.exists():
            raise RuntimeError("refused: %s exists" % dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with open(src, "rb") as fi, open(dst, "xb") as fo:
            while True:
                b = fi.read(1 << 20)
                if not b:
                    break
                fo.write(b)
        if PR.sha256_file(dst) != sha:
            raise RuntimeError("staged %s differs from %s" % (dst, TORCH_HUB_MANIFEST))
        out[rel] = sha
    return {"torch_home": str(torch_home), "files_sha256": out}


FONTS_CONF = ('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
              '  <dir>/usr/share/fonts</dir>\n  <cachedir>%s</cachedir>\n</fontconfig>\n')


def base_env(out: Path, gpu: bool) -> Dict[str, str]:
    env_dir = Path(sys.prefix)
    cache = out / ".cache"
    # sbin on PATH: ldconfig (triton / inductor)
    env = {"PATH": "%s/bin:/usr/bin:/bin:/usr/sbin:/sbin" % env_dir, "HOME": str(out / ".home"),
           "XDG_CONFIG_HOME": str(out / ".home" / ".config"), "XDG_DATA_HOME": str(out / ".home" / ".local" / "share"),
           "PYTHONPATH": str(PR.bundle_root() / "Towards_Robuster_3DGS"), "PYTHONNOUSERSITE": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "XDG_CACHE_HOME": str(cache), "TORCH_HOME": str(cache / "torch"),
           "MPLCONFIGDIR": str(cache / "mpl"), "CUDA_CACHE_PATH": str(cache / "nv"), "LANG": "C.UTF-8",
           # round-4 pilot: Python 3.11 with a shared libpython searches parent folders of the env for python311.zip when
           # PYTHONHOME is unset (accesses outside the binds); PYTHONHOME = the env gives the same sys.prefix / sys.path
           "PYTHONHOME": str(env_dir)}
    if gpu:
        env["TORCH_EXTENSIONS_DIR"] = TORCH_EXT_V3
        env["NERFSTUDIO_METHOD_CONFIGS"] = METHOD_ENV
        env["FONTCONFIG_FILE"] = str(out / ".fonts.conf")
        env["ROCM_HOME"] = str(out / ".no_rocm")
    else:
        env["CUDA_VISIBLE_DEVICES"] = ""
    return env


def profile_binds(profile: str, pkg_train: Path, pool: Path, cache_ro: Optional[Path] = None) -> List[Tuple[Path, str]]:
    ro = [(Path(sys.prefix), "env"), (PR.bundle_root(), "code"), (Path(pkg_train), "input"), (Path(pool), "input")]
    ro += [(Path(p), "code") for p in EXTRA_CODE]
    if profile == "pmap":
        ro += [(Path(NERFSTUDIO_TREE), "code"), (Path(TORCH_EXT_V3), "cache")]
    elif profile == "psolve":
        if cache_ro is not None:
            ro.append((Path(cache_ro), "input"))
    else:
        raise ValueError(profile)
    return ro


def run(role: str, ro: Sequence[Tuple[Path, str]], rw: Sequence[Path], cwd: Path, env: Dict[str, str], cmd: List[str],
        access_dir: Path, deny_split_json, extra_doc: Optional[Dict] = None, stdout_file: Optional[Path] = None) -> Dict:
    """Run cmd in the sandbox, then the checker.  Returns {exit, check} and writes access/{binds,check}.json and the
    std streams.  access_dir must be new."""
    access_dir = Path(access_dir)
    access_dir.mkdir(parents=True, exist_ok=False)
    if "FONTCONFIG_FILE" in env and not Path(env["FONTCONFIG_FILE"]).exists():
        Path(env["FONTCONFIG_FILE"]).write_text(FONTS_CONF % (Path(env["XDG_CACHE_HOME"]) / "fontconfig"))
    staged = stage_torch_hub(Path(env["TORCH_HOME"])) if "TORCH_EXTENSIONS_DIR" in env else None
    home = os.path.expanduser("~")
    log_fd = os.open(str(access_dir / "strace.log"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    py = str(Path(sys.prefix) / "bin" / "python")
    try:
        argv, binds, log = SB.build(list(ro), list(rw), cwd, env, cmd, access_dir, home, log_fd)
        doc = {"role": role, "binds": binds, "cwd": str(cwd), "env": env, "command": cmd, "argv": argv, "strace_log": log,
               "strace_log_fd": log_fd, "launcher": SB.LAUNCHER, "expected_exe": py,
               "forbidden_calls": list(SB.FORBIDDEN_CALLS)}
        doc.update(extra_doc or {})
        if staged is not None:
            doc["torch_hub_staged"] = staged
        with open(access_dir / "binds.json", "w") as fh:
            json.dump(doc, fh, indent=1)
        if stdout_file is not None:
            with open(stdout_file, "w") as so:
                p = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=so, stderr=subprocess.STDOUT, pass_fds=(log_fd,),
                                   close_fds=True)
            out_text = err_text = ""
        else:
            p = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               pass_fds=(log_fd,), close_fds=True)
            out_text, err_text = p.stdout, p.stderr
    finally:
        os.close(log_fd)
    with open(access_dir / "stdout.txt", "w") as fh:
        fh.write(out_text)
    with open(access_dir / "stderr.txt", "w") as fh:
        fh.write(err_text)
    deny = CA.split_frame_names(deny_split_json, ("val", "test"))
    res = CA.check(Path(log), doc, deny, expected_exit=p.returncode)
    res["command_exit"] = p.returncode
    with open(access_dir / "check.json", "w") as fh:
        json.dump(res, fh, indent=1)
    return {"exit": p.returncode, "check": res, "stdout": out_text, "stderr": err_text}


def _fresh_out(out: Path) -> None:
    if not out_allowed(out):
        raise SystemExit("refused: %s is not under an allowed output root" % out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise SystemExit("refused: %s exists and is not empty" % out)
    out.mkdir(parents=True, exist_ok=True)


def cmd_probe(a) -> int:
    out = Path(a.out_dir)
    _fresh_out(out)
    gpu = a.profile == "pmap"
    extra = {}
    if gpu:
        extra.update(verify_caches())
    py = str(Path(sys.prefix) / "bin" / "python")
    r = run("%s-probe" % a.profile, profile_binds(a.profile, Path(a.pkg), Path(a.pool)), [out], out, base_env(out, gpu),
            [py, "-m", "robust3dgs.v3.probe_open", a.path], out / "access", a.deny_split_json, extra)
    opened_failed = r["exit"] == 0
    ok = opened_failed and not r["check"]["pass"]
    doc = {"profile": a.profile, "path": a.path, "probe_exit": r["exit"], "open_failed": opened_failed,
           "check_pass": r["check"]["pass"], "n_violations": r["check"]["n_violations"],
           "violation_reasons": sorted({v.get("reason", "") for v in r["check"]["violations"]})[:10],
           "negative_control_ok": ok, "stdout": r["stdout"].strip()}
    PR.write_json(out / "probe_result.json", doc)
    print("probe %s %s: open %s, checker %s -> %s" % (a.profile, a.path, "failed" if opened_failed else "OPENED/other",
                                                      "PASS" if r["check"]["pass"] else "FAIL", "OK" if ok else "NOT OK"))
    return 0 if ok else 1


def cmd_gpu_probe(a) -> int:
    out = Path(a.out_dir)
    _fresh_out(out)
    extra = verify_caches()
    py = str(Path(sys.prefix) / "bin" / "python")
    cmd = [py, "-m", "robust3dgs.v3.probe_gpu", "--pkg", str(a.pkg), "--out", str(out / "probe_gpu.json")]
    r = run("pmap-gpu-probe", profile_binds("pmap", Path(a.pkg), Path(a.pool)), [out], out, base_env(out, True), cmd,
            out / "access", a.deny_split_json, extra)
    doc = {"probe_exit": r["exit"], "check_pass": r["check"]["pass"], "n_violations": r["check"]["n_violations"],
           "violations": r["check"]["violations"][:20], "torch_ext_unchanged": caches_unchanged(extra),
           "stdout_tail": r["stdout"][-3000:], "stderr_tail": r["stderr"][-3000:]}
    PR.write_json(out / "gpu_probe_result.json", doc)
    ok = r["exit"] == 0 and r["check"]["pass"] and doc["torch_ext_unchanged"]
    print("gpu probe: exit %d, access %s, torch ext unchanged %s -> %s" % (r["exit"], "PASS" if r["check"]["pass"] else "FAIL",
                                                                           doc["torch_ext_unchanged"], "OK" if ok else "NOT OK"))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--profile", required=True, choices=["psolve", "pmap"])
    p.add_argument("--path", required=True)
    g = sub.add_parser("gpu-probe")
    for q in (p, g):
        q.add_argument("--pkg", required=True, help="<pkg>/train")
        q.add_argument("--pool", required=True)
        q.add_argument("--out-dir", required=True)
        q.add_argument("--deny-split-json", required=True)
    a = ap.parse_args(argv)
    return cmd_probe(a) if a.cmd == "probe" else cmd_gpu_probe(a)


if __name__ == "__main__":
    sys.exit(main())
