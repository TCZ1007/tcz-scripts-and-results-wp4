#!/usr/bin/env python
"""Preflight + post-run collection/validation for one WP1 nerfstudio run (called by 20_run_ns.sh).
Adapted (copied, then changed) from /home/ryan/ws/vamr/nerfstudio/scripts/collect_run.py
(sha256 eb3f836029091fd80f88ef2d7f63f54309476b63c9eaff5ba4a75106cbcb6f90); that file is not touched.
Runs in the `nerfstudio_wp1` env with cwd = workspace root /home/ryan/ws/vamr/wp1.

  collect_run.py pre  ...  -> identity checks (git, env, GPU, TUM data digest, derived files, symlinks, gsplat JIT cache),
                              validates the whitelisted extra args, writes <out>/_wrap/meta_pre.json
  collect_run.py post ...  -> collects + validates the checks C01-C20 of EXPERIMENT_PLAN §8 (thresholds below, each with its
                              plan section), writes run_meta.json / summary.json / CSVs

Never re-computes quality metrics: unified PSNR/SSIM/LPIPS come verbatim from the official 3DGS metrics.py results.json, ns-eval
numbers verbatim from ns_eval.json, depth numbers from 40_depth_metrics.py. TensorBoard scalars are exported to CSV.
post exits 0 only if every check passes; it always writes run_meta.json / summary.json (also after a crash/OOM).
"""
import argparse
import csv
import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import traceback

# reading the 3dgs repo must not write to it: no optional git index refresh, no bytecode caches
os.environ["GIT_OPTIONAL_LOCKS"] = "0"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tum_lib as tl  # noqa: E402

WS = "/home/ryan/ws/vamr/wp1"
NS_WS = "/home/ryan/ws/vamr/nerfstudio"
REPO = NS_WS + "/nerfstudio"
EXPECTED_COMMIT = "6b60855003011b2ca23c2fe3f8e2ca6314c69924"   # tag v1.1.5 (plan §5)
EXPECTED_ENV = "nerfstudio_wp1"
EXPECTED_GPU = "NVIDIA GeForce RTX 4060 Ti"
GS_WS = "/home/ryan/ws/vamr/3dgs"
GS_REPO = GS_WS + "/gaussian-splatting"
GS_COMMIT = "54c035f7834b564019656c3e3fcc3646292f727d"
RAW = "%s/data/tum/%s" % (WS, tl.SEQ)
MANIFEST = WS + "/data/tum/DATA_MANIFEST.json"
NS_DIR = "%s/data/tum_ns/%s_s%d" % (WS, tl.SEQ_SHORT, tl.STEP)
CONVERT_MANIFEST = NS_DIR + "/CONVERT_MANIFEST.json"
SPLIT_FILE = "%s/outputs/SPLIT_%s_A.txt" % (WS, tl.SEQ_SHORT)
NS_DIR_ENTRIES_A = {"rgb": "link:" + RAW + "/rgb", "depth": "link:" + RAW + "/depth", "transforms.json": "file",
                    "init_points_A.ply": "file", "frames_index.csv": "file", "CONVERT_MANIFEST.json": "file"}
# dataparser part of every ns-train command (plan §3 dataparser 参数); 20_run_ns.sh must use exactly these (offline test)
DP_ARGS = ["nerfstudio-data", "--data", "data/tum_ns/%s_s%d" % (tl.SEQ_SHORT, tl.STEP), "--depth-unit-scale-factor", "0.0002",
           "--downscale-factor", "1"]
LOCK_PIP = WS + "/logs/env/lock_nerfstudio_wp1_pip_freeze.txt"
LOCK_CONDA = WS + "/logs/env/lock_nerfstudio_wp1_conda_explicit.txt"
TORCH_EXT_DIR = WS + "/.torch_extensions"
PLUGIN_DIST = "ns-wp1-plugin"
METHODS = ("splatfacto", "splatfacto-depth-wp1")
DEPTH_METHOD = "splatfacto-depth-wp1"
# the only extra ns-train option a run may add (plan §5 白名单参数), exact "--opt value" form, placed before the dataparser
ALLOWED_EXTRA = {"--max-num-iterations": int}
# planned runs only (plan §8/§9): run name -> (method, parsed extras). Anything else is refused in preflight.
PROFILES = {
    "M0_smoke": ("splatfacto", {"max-num-iterations": 1000}),
    "B0_A": ("splatfacto", {}),
    "B0b_A": ("splatfacto", {}),
    "B1_smoke": (DEPTH_METHOD, {"max-num-iterations": 1000}),
    "B1_A": (DEPTH_METHOD, {}),
}
# for the B1 config-neutrality check (C19 / T1): the run to compare with
B1_REFERENCE = {"B1_smoke": "M0_smoke", "B1_A": "B0_A"}
DEFAULT_ITERS = 30000
STAGES = ("train", "ns_eval", "render", "render_identity", "render_small", "metrics", "metrics_identity", "depth_metrics")
LOG_FILES = ("train.log", "ns_eval.log", "render.log", "render_identity.log", "render_small.log", "metrics.log",
             "metrics_identity.log", "depth_metrics.log", "wrapper.log")
# plan §5 禁止出现在日志里 (C01)
FORBIDDEN_LOG_STRINGS = ("Generating pseudodepth", "No depth data found", "ZoeDepth", "torch.hub", "Would you like")
GSPLAT_COMPILE_PATTERN = "gsplat: Setting up CUDA"
PSNR_CONSISTENCY_DB = 0.05                       # C13, plan §8
MIN_MEAN_VALID_DEPTH_FRAC = 0.5                  # C15, plan §8
DEPTH_RATIO_RANGE = (0.5, 2.0)                   # C16, plan §6.2/§8
SMALL_TRANSFORM_PSNR_MAX_DB = 40.0               # C17, plan §6.3: small transform must move the render by > this PSNR
G1_ABS_TOL = 1e-6                                # G1, plan §7: first logged step identical
G1_REL_TOL_IF_NOT_STEP0 = 1e-3
B1_T1_ALLOWED_DIFF = {"method_name", "pipeline.datamanager._target", "pipeline.model._target",
                      "pipeline.model.output_depth_during_training", "pipeline.model.depth_lambda"}
RUN_IDENTITY_KEYS = {"experiment_name"}          # keys that differ between runs by construction
MAX_SAMPLE_GAP_S = 2.0
# C19 trend check, plan revision R2 (§15, decided 2026-11-28 BEFORE any B1 run): smoke runs only; mean of the logged
# depth_loss values with step in [0, 100) must be larger than the mean with step in [N-100, N) (N = 1000).
C19_WINDOW_STEPS = 100
C19_MIN_POINTS_PER_WINDOW = 10            # = 100 steps / steps_per_log 10; fewer points -> the check fails


def depth_loss_window_check(points, n_iters, window=C19_WINDOW_STEPS, min_points=C19_MIN_POINTS_PER_WINDOW):
    """points: [(step, depth_loss)] from TB. -> dict with both window means and 'ok' = early mean > late mean
    (plan §15 R2). Both windows must hold at least min_points logged values and only finite values."""
    early = [v for s, v in points if 0 <= s < window]
    late = [v for s, v in points if n_iters - window <= s < n_iters]
    res = {"window_steps": window, "early_steps": [0, window], "late_steps": [n_iters - window, n_iters],
           "n_early": len(early), "n_late": len(late),
           "early_mean": sum(early) / len(early) if early else None, "late_mean": sum(late) / len(late) if late else None}
    res["ok"] = (len(early) >= min_points and len(late) >= min_points and all(finite(v) for v in early + late)
                 and res["late_mean"] < res["early_mean"])
    return res


def stdin_is_devnull():
    try:
        return os.path.samestat(os.fstat(0), os.stat(os.devnull))
    except OSError:
        return False


def require_root_and_devnull():
    """Hard guard for every entry point that runs nerfstudio code: cwd = workspace root (config.yml uses
    relative paths) and stdin = /dev/null (a non-tty pipe could still answer a prompt)."""
    if os.path.abspath(os.getcwd()) != WS:
        sys.exit("REFUSED: cwd %s != workspace root %s" % (os.getcwd(), WS))
    if not stdin_is_devnull():
        sys.exit("REFUSED: stdin is not /dev/null (run with </dev/null)")


def parse_extra(extra):
    """-> dict of whitelisted options; raises on anything else or on repeats."""
    out, i = {}, 0
    while i < len(extra):
        k = extra[i]
        if k not in ALLOWED_EXTRA:
            raise ValueError("ns-train option %r not allowed (whitelist %s)" % (k, sorted(ALLOWED_EXTRA)))
        if i + 1 >= len(extra):
            raise ValueError("%s needs a value" % k)
        if k.lstrip("-") in out:
            raise ValueError("%s given twice" % k)
        spec, v = ALLOWED_EXTRA[k], extra[i + 1]
        v = spec(v)
        if v <= 0:
            raise ValueError("%s must be > 0" % k)
        out[k.lstrip("-")] = v
        i += 2
    return out


# ------------------------------------------------------------------------------------------ utils
def read_json(p, default=None):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return default


def write_json(p, obj):
    with open(p, "w") as f:
        json.dump(obj, f, indent=2)


def sh(cmd):
    return subprocess.run(cmd, shell=True, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, universal_newlines=True).stdout


def sha256_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


sha256_file = tl.sha256_file


def dir_stat_digest(d):
    """(count, sha256 over sorted name/size/mtime_ns/mode) of the files under d (recursive):
    catches any added/removed/rewritten file even if contents were restored."""
    rows = []
    for root, dirs, files in os.walk(d):
        dirs.sort()
        for fn in files:
            p = os.path.join(root, fn)
            st = os.lstat(p)
            rows.append("%s\0%d\0%d\0%o" % (os.path.relpath(p, d), st.st_size, st.st_mtime_ns, st.st_mode))
    rows.sort()
    return {"n_files": len(rows), "stat_sha256": sha256_text("\n".join(rows))}


def derived_state():
    """data/tum_ns/<seq>_s10: exact entry set (A only; B files may be added later by 10_tum_to_ns.py --split B and are then
    listed too), symlink targets, sha256 of transforms.json / PLY / split file (plan §5 数据)."""
    ent = {}
    if os.path.islink(NS_DIR) or not os.path.isdir(NS_DIR):
        return {"entries": {"<missing or link>": ""}, "ok": False}
    for n in sorted(os.listdir(NS_DIR)):
        p = os.path.join(NS_DIR, n)
        ent[n] = ("link:" + os.readlink(p)) if os.path.islink(p) else ("dir" if os.path.isdir(p) else "file")
    b_names = {"transforms_B.json": "file", "init_points_B.ply": "file", "frames_index_B.csv": "file", "CONVERT_MANIFEST_B.json": "file"}
    extra_b = {k: v for k, v in ent.items() if k in b_names}
    ok = {k: v for k, v in ent.items() if k not in b_names} == NS_DIR_ENTRIES_A and (not extra_b or extra_b == b_names)
    sha = {}
    for n, kind in ent.items():
        if kind == "file":
            sha[n] = sha256_file(os.path.join(NS_DIR, n))
    sha["__split_A__"] = sha256_file(SPLIT_FILE) if os.path.exists(SPLIT_FILE) else None
    return {"entries": ent, "ok": bool(ok), "sha256": sha}


def gsplat_so():
    base = os.environ.get("TORCH_EXTENSIONS_DIR")
    d = os.path.join(base, "gsplat_cuda") if base else os.path.expanduser("~/.cache/torch_extensions/py38_cu118/gsplat_cuda")
    p = os.path.join(d, "gsplat_cuda.so")
    if not os.path.exists(p):
        return {"path": p, "exists": False}
    return {"path": p, "exists": True, "sha256": sha256_file(p), "mtime_ns": os.stat(p).st_mtime_ns}


def git_state():
    return {
        "ns_head": sh("git -C %s rev-parse HEAD" % REPO).strip(),
        "ns_status_porcelain": sh("git -C %s status --porcelain" % REPO),
        "gs_head": sh("git -C %s rev-parse HEAD" % GS_REPO).strip(),
        # full porcelain incl. untracked files of the 3dgs repo itself; only untracked build output INSIDE submodules is
        # ignored (submodules/simple-knn has build/ and *.egg-info from the 3dgs env install, pre-existing since E0)
        "gs_status": sh("git -C %s status --porcelain --ignore-submodules=untracked" % GS_REPO),
        "gs_status_full_record_only": sh("git -C %s status --porcelain" % GS_REPO),
    }


def snapshot():
    """Everything that must be identical before and after a run (also used by 12_check_ns_dataparser.py)."""
    dg, files = tl.tree_digest(RAW)
    return {
        "epoch": time.time(),
        "git": git_state(),
        "raw_digest_sha256": dg, "raw_n_files": len(files),
        "raw_stat": dir_stat_digest(RAW),
        "manifest_sha256": sha256_file(MANIFEST) if os.path.exists(MANIFEST) else None,
        "derived": derived_state(),
        "gsplat_so": gsplat_so(),
    }


def snapshot_errors(s, man, cm):
    errs = []
    g = s["git"]
    if g["ns_head"] != EXPECTED_COMMIT:
        errs.append("nerfstudio HEAD %s != %s" % (g["ns_head"], EXPECTED_COMMIT))
    if g["ns_status_porcelain"].strip():
        errs.append("nerfstudio clone not clean:\n" + g["ns_status_porcelain"])
    if g["gs_head"] != GS_COMMIT:
        errs.append("3dgs HEAD %s != %s" % (g["gs_head"], GS_COMMIT))
    if g["gs_status"].strip():
        errs.append("3dgs repo not clean (incl. untracked; submodule build output ignored):\n" + g["gs_status"])
    if not (man and man.get("files_digest_sha256")):
        errs.append("data manifest missing or lacks files_digest_sha256: " + MANIFEST)
    elif s["raw_digest_sha256"] != man["files_digest_sha256"]:
        errs.append("raw data digest %s != manifest %s" % (s["raw_digest_sha256"], man["files_digest_sha256"]))
    if man and s["raw_n_files"] != man.get("n_files"):
        errs.append("raw tree has %d files, manifest %s" % (s["raw_n_files"], man.get("n_files")))
    d = s["derived"]
    if not d["ok"]:
        errs.append("derived dir entries unexpected: %s" % d["entries"])
    elif not cm:
        errs.append("CONVERT_MANIFEST.json missing/unreadable")
    else:
        want = cm["sha256"]
        for key, name in (("transforms.json", "transforms_json"), ("init_points_A.ply", "ply"), ("frames_index.csv", "frames_index")):
            if d["sha256"].get(key) != want[name]:
                errs.append("%s sha256 %s != CONVERT_MANIFEST %s" % (key, d["sha256"].get(key), want[name]))
        if d["sha256"].get("__split_A__") != want["split_file"]:
            errs.append("split file sha256 != CONVERT_MANIFEST")
        if cm.get("symlinks") != {"rgb": RAW + "/rgb", "depth": RAW + "/depth"}:
            errs.append("CONVERT_MANIFEST symlink record unexpected: %s" % cm.get("symlinks"))
    if not s["gsplat_so"]["exists"]:
        errs.append("gsplat JIT cache missing (%s): training would compile for ~3 min" % s["gsplat_so"]["path"])
    return errs


def snapshot_diff(a, b):
    """keys whose values differ between two snapshots (epoch excluded)"""
    if not (a and b):
        return ["<missing snapshot>"]
    return [k for k in a if k != "epoch" and a.get(k) != b.get(k)]


PLUGIN_SRC = WS + "/scripts/ns_wp1_plugin"
PLUGIN_VERSION = "0.1.0"
# the exact lines `pip freeze` adds for the editable plugin (recorded by 16_install_plugin_t8.sh, logs/env/16_T8.json)
PLUGIN_FREEZE_LINES = {"# Editable install with no version control (ns-wp1-plugin==%s)" % PLUGIN_VERSION, "-e " + PLUGIN_SRC}


def plugin_state():
    """exact identity of the installed plugin: version, editable source path, entry point name/target"""
    st = {"installed": False}
    try:
        import importlib.metadata as md
        d = md.distribution(PLUGIN_DIST)
        du = json.loads(d.read_text("direct_url.json") or "{}")
        eps = [(e.name, e.value) for e in d.entry_points if e.group == "nerfstudio.method_configs"]
        st.update(installed=True, version=d.version, direct_url=du.get("url"), editable=bool(du.get("dir_info", {}).get("editable")),
                  entry_points=eps)
        st["ok"] = (d.version == PLUGIN_VERSION and du.get("url") == "file://" + PLUGIN_SRC and st["editable"]
                    and eps == [(DEPTH_METHOD, "ns_wp1_plugin.config:splatfacto_depth_wp1_spec")])
    except Exception as e:
        st["error"] = repr(e)[:200]
        st["ok"] = False
    return st


def plugin_installed():
    try:
        import importlib.metadata as md
        md.distribution(PLUGIN_DIST)
        return True
    except Exception:
        return False


def env_state(method):
    """env identity (plan §5 环境): pip freeze / conda list against the lock files written when the env was cloned.
    B0/B0b runs: exactly equal and the plugin NOT installed. B1 runs: the lock lines are all present and the only additional
    lines belong to the plugin."""
    pip = sh("python -m pip freeze")
    conda = sh('"$CONDA_EXE" list --explicit --md5 -p "$CONDA_PREFIX"')
    lock_pip, lock_conda = open(LOCK_PIP).read(), open(LOCK_CONDA).read()
    now, ref = set(pip.splitlines()), set(lock_pip.splitlines())
    extra_lines = sorted(now - ref)
    missing_lines = sorted(ref - now)
    inst = plugin_installed()
    pst = plugin_state() if inst else {"installed": False}
    if method == DEPTH_METHOD:
        pip_ok = not missing_lines and set(extra_lines) == PLUGIN_FREEZE_LINES and inst and pst.get("ok") is True
    else:
        pip_ok = pip == lock_pip and not inst
    return {
        "conda_env": os.environ.get("CONDA_DEFAULT_ENV"), "conda_prefix": os.environ.get("CONDA_PREFIX"),
        "torch_extensions_dir": os.environ.get("TORCH_EXTENSIONS_DIR"),
        "pip_freeze_md5": hashlib.md5(pip.encode()).hexdigest(), "pip_freeze_sha256": sha256_text(pip),
        "conda_explicit_sha256": sha256_text(conda), "plugin_installed": inst, "plugin_state": pst,
        "pip_extra_lines_vs_lock": extra_lines, "pip_missing_lines_vs_lock": missing_lines,
        "pip_ok_for_method": bool(pip_ok), "conda_matches_lock": conda == lock_conda,
    }


def gpu_state():
    q = sh("nvidia-smi -i 0 --query-gpu=name,uuid,memory.total,memory.used,driver_version --format=csv,noheader,nounits")
    name, uuid, tot, used, drv = [x.strip() for x in q.strip().split(",")]
    return {"name": name, "uuid": uuid, "total_MiB": int(tot), "idle_used_MiB": int(used), "driver": drv,
            "n_gpus": len(sh("nvidia-smi -L").strip().splitlines()),
            "compute_apps": sh("nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader").strip()}


def versions():
    import importlib.metadata as md
    return {p: md.version(p) for p in ("nerfstudio", "gsplat", "torch", "numpy", "opencv-python", "Pillow")
            if _has(p)}


def _has(p):
    try:
        import importlib.metadata as md
        md.version(p)
        return True
    except Exception:
        return False


# ------------------------------------------------------------------------------------------- pre
def cmd_pre(a):
    extra = json.loads(a.extra_json)
    meta = {"run": a.run, "method": a.method, "host": os.uname().nodename, "cwd": os.getcwd(),
            "extra_train_args": extra, "start_epoch": time.time(),
            "start_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "nvidia_smi_sample_ms": a.sample_ms}
    errs = []
    if os.path.abspath(os.getcwd()) != WS:
        errs.append("cwd %s != workspace root %s (config.yml uses relative paths)" % (os.getcwd(), WS))
    if not stdin_is_devnull():
        errs.append("stdin is not /dev/null")
    if a.method not in METHODS:
        errs.append("method %r not in %s" % (a.method, sorted(METHODS)))
    try:
        meta["extra_parsed"] = parse_extra(extra)
    except ValueError as e:
        errs.append(str(e))
    prof = PROFILES.get(a.run)
    meta["profile"] = prof
    if prof is None:
        errs.append("run %r is not a planned run (%s)" % (a.run, sorted(PROFILES)))
    elif (a.method, meta.get("extra_parsed")) != prof:
        errs.append("run %s must be %s %s, got %s %s" % (a.run, prof[0], prof[1], a.method, meta.get("extra_parsed")))
    if os.environ.get("CONDA_DEFAULT_ENV") != EXPECTED_ENV:
        errs.append("CONDA_DEFAULT_ENV=%r, expected %s" % (os.environ.get("CONDA_DEFAULT_ENV"), EXPECTED_ENV))
    if os.environ.get("TORCH_EXTENSIONS_DIR") != TORCH_EXT_DIR:
        errs.append("TORCH_EXTENSIONS_DIR=%r, expected %s (conda activate sets it)" % (os.environ.get("TORCH_EXTENSIONS_DIR"), TORCH_EXT_DIR))
    meta["env"] = e = env_state(a.method)
    meta["versions"] = versions()
    if not e["pip_ok_for_method"]:
        errs.append("pip state does not match the lock for method %s (extra %s, missing %s, plugin installed %s)" % (
            a.method, e["pip_extra_lines_vs_lock"], e["pip_missing_lines_vs_lock"], e["plugin_installed"]))
    if not e["conda_matches_lock"]:
        errs.append("conda explicit list differs from the lock file")
    if meta["versions"].get("gsplat") != "1.4.0" or meta["versions"].get("nerfstudio") != "1.1.5":
        errs.append("versions %s, expected nerfstudio 1.1.5 / gsplat 1.4.0" % meta["versions"])
    meta["gpu"] = gp = gpu_state()
    if gp["name"] != EXPECTED_GPU or gp["n_gpus"] != 1 or not 15000 <= gp["total_MiB"] <= 17000:
        errs.append("unexpected GPU setup %s x%d" % (gp["name"], gp["n_gpus"]))
    if gp["compute_apps"]:
        errs.append("GPU busy: " + gp["compute_apps"])
    meta["data_manifest_summary"] = {k: (read_json(MANIFEST) or {}).get(k) for k in ("files_digest_sha256", "n_files", "download_date")}
    man, cm = read_json(MANIFEST), read_json(CONVERT_MANIFEST)
    meta["snapshot_pre"] = s = snapshot()
    errs += snapshot_errors(s, man, cm)
    meta["preflight_errors"] = errs
    meta["preflight_ok"] = not errs
    os.makedirs(os.path.join(a.out, "_wrap"), exist_ok=True)
    write_json(os.path.join(a.out, "_wrap", "meta_pre.json"), meta)
    print("preflight: ns=%s gs=%s env=%s gpu=%s idle=%dMiB raw=%s (%d files) derived_ok=%s gsplat_so=%s plugin=%s" % (
        s["git"]["ns_head"][:7], s["git"]["gs_head"][:7], e["conda_env"], gp["name"], gp["idle_used_MiB"],
        s["raw_digest_sha256"][:12], s["raw_n_files"], s["derived"]["ok"], s["gsplat_so"].get("sha256", "-")[:12], e["plugin_installed"]))
    for x in errs:
        print("PREFLIGHT ERROR:", x, file=sys.stderr)
    sys.exit(1 if errs else 0)


# ------------------------------------------------------------------------------------------ post
def stages(logdir):
    out = {}
    p = os.path.join(logdir, "stages.tsv")
    if os.path.exists(p):
        with open(p) as f:
            for r in csv.DictReader(f, delimiter="\t"):
                t0, t1 = float(r["start_epoch"]), float(r["end_epoch"])
                out[r["stage"]] = {"start_epoch": t0, "end_epoch": t1, "wall_s": round(t1 - t0, 2),
                                   "exit_code": int(r["exit_code"]), "tee_exit": int(r["tee_exit"])}
    return out


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def tb_scalars(run_dir):
    files = sorted(glob.glob(os.path.join(run_dir, "events.out.tfevents.*")))
    if not files:
        return None, []
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
    ea = EventAccumulator(run_dir, size_guidance={"scalars": 0, "images": 1, "histograms": 1, "tensors": 1})
    ea.Reload()
    return {t: [(e.step, e.value, e.wall_time) for e in ea.Scalars(t)] for t in ea.Tags()["scalars"]}, files


def recover_step_times(avgs, buf):
    """nerfstudio writer.put_time(avg_over_steps=True) logs, at every step k, the mean of the last <= buf
    durations (writer.py: buffer grows to max_buffer_size, then FIFO). Invert that exactly:
      k <  buf: S_k = (k+1)*avg_k, d_k = S_k - S_{k-1}
      k >= buf: d_k = buf*(avg_k - avg_{k-1}) + d_{k-buf}
    Input is float32 from TB, so the result carries ~1e-6 s rounding noise per step."""
    d = []
    for k, a in enumerate(avgs):
        if k < buf:
            d.append((k + 1) * a - (k * avgs[k - 1] if k else 0.0))
        else:
            d.append(buf * (a - avgs[k - 1]) + d[k - buf])
    return d


def vram(logdir, st, step_wall):
    rows, bad = [], 0
    p = os.path.join(logdir, "vram.csv")
    if os.path.exists(p):
        with open(p) as f:
            for r in csv.DictReader(f):
                try:
                    ts = r["timestamp"].strip()      # "2026/11/18 19:03:58.584", host local time
                    ep = time.mktime(time.strptime(ts[:19], "%Y/%m/%d %H:%M:%S")) + float("0" + ts[19:])
                    rows.append((ep, int(r["memory_used_MiB"].strip()), int(r["util_gpu_pct"].strip())))
                except (ValueError, KeyError, TypeError, AttributeError):
                    bad += 1
    res = {"n_samples": len(rows), "n_unparsed_rows": bad, "per_stage": {}}
    if not rows:
        return res
    res["timestamps_monotonic"] = all(b[0] >= a[0] for a, b in zip(rows, rows[1:]))
    t, m, _ = max(rows, key=lambda r: r[1])
    res.update(peak_MiB=m, peak_epoch=t, first_epoch=rows[0][0], last_epoch=rows[-1][0])
    for name, s in st.items():
        sub = [r for r in rows if s["start_epoch"] <= r[0] <= s["end_epoch"]]
        before = [r for r in rows if r[0] < s["start_epoch"]][-1:]
        after = [r for r in rows if r[0] > s["end_epoch"]][:1]
        d = {"n_samples": len(sub), "bracketed": bool(before and after)}
        seq = before + sub + after
        gaps = [b[0] - a[0] for a, b in zip(seq, seq[1:])]
        d["max_gap_incl_boundaries_s"] = round(max(gaps), 3) if gaps else None
        if sub:
            tt, mm, _ = max(sub, key=lambda r: r[1])
            d.update(peak_MiB=mm, peak_epoch=tt, peak_s_after_stage_start=round(tt - s["start_epoch"], 1))
            if name == "train" and step_wall:
                d["peak_near_step"] = min(step_wall, key=lambda x: abs(x[1] - tt))[0]
        res["per_stage"][name] = d
    return res


def official_results(d, method, metrics_log, n_test):
    """Validate one official metrics.py output dir: exactly one method, n_test per-view entries per metric,
    finite values, aggregate == mean of per-view, and no swallowed failure in the log (bare except)."""
    res, pv = read_json(os.path.join(d, "results.json")), read_json(os.path.join(d, "per_view.json"))
    m = (res or {}).get(method) or {}
    want = ["%05d.png" % i for i in range(n_test)]
    ok = bool(method) and n_test > 0 and list((res or {}).keys()) == [method] and list((pv or {}).keys()) == [method]
    cons = {}
    for k in ("PSNR", "SSIM", "LPIPS"):
        vals = (pv or {}).get(method, {}).get(k, {})
        ok &= finite(m.get(k)) and sorted(vals) == want and all(finite(x) for x in vals.values())
        if vals and finite(m.get(k)):
            cons[k] = abs(sum(vals.values()) / len(vals) - m[k])
            ok &= cons[k] <= 1e-4 * max(1.0, abs(m[k]))
    ok &= os.path.exists(metrics_log) and "Unable to compute metrics" not in open(metrics_log, errors="replace").read()
    return {"ok": bool(ok), "metrics": m, "per_view": (pv or {}).get(method), "cons": cons}


def grep_logs(logdir, names, patterns):
    hits = []
    for n in names:
        p = os.path.join(logdir, n)
        if os.path.exists(p):
            for i, line in enumerate(open(p, errors="replace").read().splitlines()):
                if any(pt in line for pt in patterns):
                    hits.append("%s:%d: %s" % (n, i + 1, line.strip()[:300]))
    return hits


def flatten_config(obj, prefix=""):
    """dataclass / dict tree -> {dotted.key: repr(leaf)} (used for the B1-vs-B0 config difference, plan §7 T1/C19)"""
    import dataclasses
    from pathlib import PurePath
    out = {}
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            out.update(flatten_config(getattr(obj, f.name), prefix + f.name + "."))
    elif isinstance(obj, dict):
        for k in sorted(obj, key=str):
            out.update(flatten_config(obj[k], prefix + str(k) + "."))
    else:
        out[prefix[:-1]] = str(obj) if isinstance(obj, PurePath) else repr(obj)
    return out


def config_diff_keys(a, b):
    fa, fb = flatten_config(a), flatten_config(b)
    return sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))


def load_config_yml(p):
    import yaml
    return yaml.load(open(p).read(), Loader=yaml.Loader)


def png_dir_shas(d):
    return {fn: sha256_file(os.path.join(d, fn)) for fn in sorted(os.listdir(d))} if os.path.isdir(d) else {}


def cmd_post(a):
    W = os.path.join(a.out, "_wrap")
    os.makedirs(W, exist_ok=True)
    checks, notes, errors = {}, [], {}
    meta = read_json(os.path.join(W, "meta_pre.json"), {})
    cm = read_json(CONVERT_MANIFEST) or {}
    ctx = {"st": {}, "cfg": None, "run_dir": None, "exp_iters": None, "ckpt": None, "n_ckpt": None, "tb": None,
           "tb_last_gc": None, "step_wall": [], "ns": {}, "uni": {}, "rex": {}, "dm": {}}
    split_rows = [l.rstrip("\n").split("\t") for l in open(SPLIT_FILE) if l.strip() and not l.startswith("#")] \
        if os.path.exists(SPLIT_FILE) else []
    split_test = [r[2] for r in split_rows if r[0] == "test"]
    split_train = [r[2] for r in split_rows if r[0] == "train"]
    n_test = len(split_test)
    is_b1 = (meta.get("method") or a.method) == DEPTH_METHOD

    def section(name, fn):
        try:
            fn()
        except Exception:
            errors[name] = traceback.format_exc()[-3000:]
            checks.setdefault("section_ok_" + name, False)

    def s_basic():
        st = ctx["st"] = stages(a.logdir)
        meta["stages"] = st
        meta["torch_mem"] = {s: read_json(os.path.join(W, "%s_torch_mem.json" % s)) for s in ("train", "ns_eval")}
        prof = PROFILES.get(a.run) or ("?", {})      # expectations come from the planned profile, not from user args
        ctx["profile"] = prof
        ctx["exp_iters"] = prof[1].get("max-num-iterations", DEFAULT_ITERS)
        meta["expected_iterations"] = ctx["exp_iters"]

    def s_snapshot():   # C04, C05
        sp = meta["snapshot_post"] = snapshot()
        pre = meta.get("snapshot_pre")
        man = read_json(MANIFEST)
        meta["snapshot_post_errors"] = snapshot_errors(sp, man, cm)
        diff = snapshot_diff(pre, sp)
        meta["snapshot_pre_post_diff"] = diff
        dig_ok = bool(pre) and man is not None and pre["raw_digest_sha256"] == sp["raw_digest_sha256"] == man.get("files_digest_sha256")
        checks["C04_data_unchanged_pre_post_manifest"] = dig_ok and not {"raw_digest_sha256", "raw_stat", "derived", "manifest_sha256"} & set(diff) \
            and not meta["snapshot_post_errors"] and not meta.get("preflight_errors")
        g0, g1 = (pre or {}).get("git") or {}, sp["git"]
        checks["C05_git_clean_pre_post_and_versions"] = bool(g0) and g0 == g1 and g1["ns_head"] == EXPECTED_COMMIT and \
            not g1["ns_status_porcelain"].strip() and g1["gs_head"] == GS_COMMIT and not g1["gs_status"].strip() and \
            (meta.get("versions") or {}).get("gsplat") == "1.4.0" and (meta.get("versions") or {}).get("nerfstudio") == "1.1.5"

    def s_config():   # C06 + the run really used the plan's settings
        cands = sorted(glob.glob(os.path.join(a.out, "*", "run", "config.yml")))
        if len(cands) != 1:
            raise RuntimeError("expected exactly one <out>/*/run/config.yml, found %s" % cands)
        run_dir = ctx["run_dir"] = os.path.dirname(cands[0])
        meta["nerfstudio_run_dir"] = run_dir
        copied = []
        for fn in ("config.yml", "dataparser_transforms.json"):
            src = os.path.join(run_dir, fn)
            if os.path.exists(src):
                shutil.copy(src, os.path.join(a.logdir, fn))
                copied.append(fn)
        cfg = ctx["cfg"] = load_config_yml(cands[0])
        dm, dp, mdl = cfg.pipeline.datamanager, cfg.pipeline.datamanager.dataparser, cfg.pipeline.model
        got = {
            "method_name": cfg.method_name, "experiment_name": cfg.experiment_name, "timestamp": cfg.timestamp,
            "output_dir": str(cfg.output_dir), "vis": cfg.vis, "seed": cfg.machine.seed,
            "max_num_iterations": cfg.max_num_iterations, "mixed_precision": cfg.mixed_precision,
            "steps_per_eval_all_images": cfg.steps_per_eval_all_images, "steps_per_eval_image": cfg.steps_per_eval_image,
            "steps_per_save": cfg.steps_per_save, "save_only_latest_checkpoint": cfg.save_only_latest_checkpoint,
            "dataparser": type(dp).__name__, "data": str(dp.data), "datamanager_data": str(dm.data) if dm.data else None,
            "downscale_factor": dp.downscale_factor, "depth_unit_scale_factor": dp.depth_unit_scale_factor,
            "eval_mode": dp.eval_mode, "load_3D_points": dp.load_3D_points, "scale_factor": dp.scale_factor,
            "auto_scale_poses": dp.auto_scale_poses, "orientation_method": dp.orientation_method, "center_method": dp.center_method,
            "cache_images": dm.cache_images, "cache_images_type": dm.cache_images_type,
            "camera_optimizer_mode": mdl.camera_optimizer.mode, "background_color": mdl.background_color,
            "output_depth_during_training": mdl.output_depth_during_training, "depth_lambda": getattr(mdl, "depth_lambda", None),
            "model_class": type(mdl).__name__, "datamanager_target": repr(dm._target),
            "steps_per_log": cfg.logging.steps_per_log, "max_buffer_size": cfg.logging.max_buffer_size,
        }
        meta["config_key_fields"] = got
        from nerfstudio.configs.method_configs import all_methods
        from nerfstudio.data.dataparsers.nerfstudio_dataparser import NerfstudioDataParserConfig
        prof_method = ctx["profile"][0]
        ref = all_methods.get(prof_method)
        rdp = NerfstudioDataParserConfig()
        want = {
            "experiment_name": a.run, "timestamp": "run", "output_dir": "outputs", "vis": "tensorboard",
            "method_name": prof_method, "max_num_iterations": ctx["exp_iters"],
            "dataparser": "NerfstudioDataParserConfig", "data": "data/tum_ns/%s_s%d" % (tl.SEQ_SHORT, tl.STEP),
            "downscale_factor": 1, "depth_unit_scale_factor": tl.DEPTH_UNIT_SCALE_FACTOR,
            "camera_optimizer_mode": "off", "seed": 42, "mixed_precision": False, "cache_images": "gpu", "cache_images_type": "uint8",
            "load_3D_points": True, "steps_per_log": 10, "max_buffer_size": 20,
            "output_depth_during_training": is_b1, "depth_lambda": 0.2 if is_b1 else None,
            "model_class": "SplatfactoDepthModelConfig" if is_b1 else "SplatfactoModelConfig",
            # nerfstudio defaults (plan §3: kept at default)
            "eval_mode": rdp.eval_mode, "scale_factor": rdp.scale_factor, "auto_scale_poses": rdp.auto_scale_poses,
            "orientation_method": rdp.orientation_method, "center_method": rdp.center_method,
        }
        if ref is not None:
            for k, v in (("steps_per_eval_all_images", ref.steps_per_eval_all_images), ("steps_per_eval_image", ref.steps_per_eval_image),
                         ("steps_per_save", ref.steps_per_save), ("save_only_latest_checkpoint", ref.save_only_latest_checkpoint),
                         ("background_color", ref.pipeline.model.background_color)):
                want[k] = v
        else:
            notes.append("method %s not found in nerfstudio all_methods" % prof_method)
        mism = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
        meta["config_mismatches"] = mism
        checks["config_matches_plan"] = not mism
        # C06: copies + depth unit + the PLY the run used == manifest
        tf = read_json(os.path.join(WS, str(dp.data), "transforms.json")) or {}
        ply_used = os.path.join(WS, str(dp.data), tf.get("ply_file_path", "<none>"))
        ply_sha = sha256_file(ply_used) if os.path.exists(ply_used) else None
        meta["ply_used"] = {"path": ply_used, "sha256": ply_sha, "manifest": (cm.get("sha256") or {}).get("ply")}
        checks["C06_config_copied_depth_unit_ply"] = copied == ["config.yml", "dataparser_transforms.json"] and \
            dp.depth_unit_scale_factor == tl.DEPTH_UNIT_SCALE_FACTOR and ply_sha is not None and ply_sha == (cm.get("sha256") or {}).get("ply")

    def s_checkpoint():   # C07 (checkpoint half)
        import torch
        cks = sorted(glob.glob(os.path.join(ctx["run_dir"], "nerfstudio_models", "step-*.ckpt")))
        meta["checkpoints"] = [os.path.relpath(p, a.out) for p in cks]
        want_step = ctx["exp_iters"] - 1
        final = os.path.join(ctx["run_dir"], "nerfstudio_models", "step-%09d.ckpt" % want_step)
        ok = cks == [final]
        if os.path.exists(final):
            ck = torch.load(final, map_location="cpu")
            keys = [k for k in ck["pipeline"] if k.endswith("gauss_params.means")]
            n = int(ck["pipeline"][keys[0]].shape[0]) if len(keys) == 1 else None
            nan_params = [k for k, v in ck["pipeline"].items() if hasattr(v, "is_floating_point") and v.is_floating_point()
                          and not bool(torch.isfinite(v).all())]
            ctx["n_ckpt"], ctx["ckpt"] = n, final
            meta["checkpoint"] = {"path": os.path.relpath(final, WS), "step": int(ck["step"]), "means_key": keys,
                                  "n_gaussians": n, "bytes": os.path.getsize(final), "nonfinite_param_keys": nan_params}
            ok &= int(ck["step"]) == want_step and isinstance(n, int) and n > 0
            ctx["ckpt_nan"] = bool(nan_params)
            del ck
        else:
            ok = False
        ctx["ckpt_ok"] = bool(ok)
        meta["final_checkpoint_valid"] = bool(ok)

    def s_tb():   # C09, TB half of C07, CSV exports, C19 TB part
        sc, files = tb_scalars(ctx["run_dir"])
        ctx["tb"] = sc
        meta["tensorboard_event_files"] = [{"path": os.path.relpath(p, WS), "bytes": os.path.getsize(p)} for p in files]
        if not sc:
            checks["C09_tb_fields_readable"] = False
            return
        cfg, N = ctx["cfg"], ctx["exp_iters"]
        log_every = cfg.logging.steps_per_log if cfg else 10
        eval_all_every = cfg.steps_per_eval_all_images if cfg else 1000
        eval_img_every = cfg.steps_per_eval_image if cfg else 100
        buf = cfg.logging.max_buffer_size if cfg else 20
        meta["tensorboard_scalar_tags"] = sorted(sc)
        col = lambda t: {s: v for s, v, _ in sc.get(t, [])}
        steps = lambda t: [s for s, _, _ in sc.get(t, [])]
        T_LOSS, T_GC, T_IT, T_TOT = "Train Loss", "Train Metrics Dict/gaussian_count", "Train Iter (time)", "Train Total (time)"
        want_log = [s for s in range(N) if s % log_every == 0]
        want_eval_all = [s for s in range(1, N) if s % eval_all_every == 0]
        want_eval_img = [s for s in range(1, N) if s % eval_img_every == 0]
        ok_loss = steps(T_LOSS) == want_log and all(finite(v) for v in col(T_LOSS).values())
        ok_main = steps("Train Loss Dict/main_loss") == want_log and all(finite(v) for v in col("Train Loss Dict/main_loss").values())
        ok_gc = steps(T_GC) == want_log and all(v > 0 and v == int(v) for v in col(T_GC).values())
        it_avg = [v for _, v, _ in sc.get(T_IT, [])]
        ok_it = steps(T_IT) == list(range(N)) and all(finite(v) and v > 0 for v in it_avg)
        ev_all = {k: col("Eval Images Metrics Dict (all images)/" + k) for k in ("psnr", "ssim", "lpips", "fps", "num_rays_per_sec")}
        ok_ev = all(sorted(ev_all[k]) == want_eval_all and all(finite(v) for v in ev_all[k].values()) for k in ev_all)
        ok_tot = steps(T_TOT) == [N] and all(finite(v) and v > 0 for v in col(T_TOT).values())
        checks["C09_tb_fields_readable"] = ok_loss and ok_main and ok_gc and ok_it and ok_ev and ok_tot
        meta["tb_field_checks"] = {"loss": ok_loss, "main_loss": ok_main, "gaussian_count": ok_gc, "iter_time": ok_it, "eval_all": ok_ev,
                                   "train_total_time": ok_tot, "n_eval_all_expected": len(want_eval_all)}
        ctx["tb_loss_finite"] = ok_loss and ok_main
        ctx["step_wall"] = [(s, w) for s, _, w in sc.get(T_IT, [])]
        cols = [T_LOSS, "Train Loss Dict/main_loss", "Train Loss Dict/scale_reg", "Train Loss Dict/depth_loss",
                "Train Metrics Dict/psnr", T_GC, "GPU Memory (MB)"]
        cd = [col(t) for t in cols]
        with open(os.path.join(a.logdir, "loss.csv"), "w") as f:
            f.write("step,train_loss,main_loss,scale_reg,depth_loss,train_psnr,gaussian_count,torch_max_alloc_MB\n")
            for s in sorted(cd[0]):
                f.write("%d,%s\n" % (s, ",".join("%.7g" % c[s] if s in c else "" for c in cd)))
        gc = cd[5]
        with open(os.path.join(a.logdir, "gaussians.csv"), "w") as f:
            f.write("step,gaussian_count\n" + "".join("%d,%d\n" % (s, int(gc[s])) for s in sorted(gc)))
        if gc:
            last = max(gc)
            ctx["tb_last_gc"] = (last, int(gc[last]))
        rec = recover_step_times(it_avg, buf) if ok_it else []
        with open(os.path.join(a.logdir, "iter_time.csv"), "w") as f:
            f.write("step,tb_running_mean_s,recovered_step_s\n")
            for k, v in enumerate(it_avg if ok_it else []):
                f.write("%d,%.7g,%.7g\n" % (k, v, rec[k]))
        with open(os.path.join(a.logdir, "eval_all.csv"), "w") as f:
            ks = ("psnr", "ssim", "lpips", "fps", "num_rays_per_sec")
            f.write("step," + ",".join(ks) + "\n")
            for s in sorted(ev_all["psnr"]):
                f.write("%d,%s\n" % (s, ",".join(repr(ev_all[k].get(s, "")) for k in ks)))
        ev_img = {k: col("Eval Images Metrics/" + k) for k in ("psnr", "ssim", "lpips", "num_rays")}
        with open(os.path.join(a.logdir, "eval_image.csv"), "w") as f:
            f.write("step,psnr,ssim,lpips,num_rays\n")
            for s in sorted(ev_img["psnr"]):
                f.write("%d,%s\n" % (s, ",".join(repr(ev_img[k].get(s, "")) for k in ev_img)))
        tot = col(T_TOT)
        meta["tensorboard"] = {
            "n_loss_points": len(col(T_LOSS)), "eval_image_steps_ok": sorted(ev_img["psnr"]) == want_eval_img,
            "iter_time_running_mean_sum_s": sum(it_avg) if ok_it else None,
            "iter_time_recovered_sum_s": sum(rec) if rec else None,
            "iter_time_recovered_min_s": min(rec) if rec else None,
            "iter_time_note": "TB 'Train Iter (time)' is a running mean over max_buffer_size=%d steps; recovered_sum "
                              "inverts it (writer.put_time). Wall-clock of train_iteration() incl. callbacks, no CUDA sync." % buf,
            "train_total_time_s": tot.get(N) if tot else None,
            "train_total_time_note": "'Train Total (time)' = whole training loop incl. in-loop evals/saves (logged at step=max_iter)",
            "eval_all_images": [(s, {k: ev_all[k].get(s) for k in ev_all}) for s in sorted(ev_all["psnr"])],
            "gpu_memory_MB_last": (lambda c: c[max(c)] if c else None)(col("GPU Memory (MB)")),
            "last_gaussian_count": ctx["tb_last_gc"],
            "main_loss_first": sorted(col("Train Loss Dict/main_loss").items())[:1],
        }
        if rec and min(rec) <= 0:
            notes.append("recovered per-step time has non-positive values (min %.3g s); TB rounding?" % min(rec))

    def s_gauss_consistency():   # C07
        tb = ctx["tb_last_gc"]
        ok = ctx.get("ckpt_ok", False) and tb is not None and tb[1] == ctx["n_ckpt"]
        checks["C07_final_ckpt_valid_and_gaussians_equal_tb_last"] = bool(ok)
        meta["gaussians"] = {"checkpoint": ctx["n_ckpt"], "tb_last": tb,
                             "note": "TB gaussian_count is logged every steps_per_log steps; last logged step < final step."}

    def s_mem():   # C08
        meta["vram_nvidia_smi"] = v = vram(a.logdir, ctx["st"], ctx["step_wall"])
        ps = v.get("per_stage", {})
        checks["C08_vram_sampled_timestamps_ok"] = bool(ps) and v.get("timestamps_monotonic") is True and all(
            d.get("bracketed") and d.get("n_samples", 0) > 0
            and d.get("max_gap_incl_boundaries_s") is not None
            and d["max_gap_incl_boundaries_s"] <= MAX_SAMPLE_GAP_S for d in ps.values())
        checks["torch_peak_recorded"] = all(
            (((meta.get("torch_mem") or {}).get(s) or {}).get("torch") or {}).get("max_memory_reserved_bytes", 0) > 0
            for s in ("train", "ns_eval") if s in ctx["st"])

    def s_ns_eval():   # C10
        ns = ctx["ns"] = read_json(os.path.join(a.logdir, "ns_eval.json")) or {}
        r = ns.get("results") or {}
        ok = all(finite(r.get(k)) for k in ("psnr", "ssim", "lpips", "fps"))
        ok &= bool(ctx["ckpt"]) and os.path.abspath(ns.get("checkpoint", "")) == os.path.abspath(ctx["ckpt"])
        checks["C10_ns_eval_json_valid"] = ok
        meta["ns_eval"] = {k: r.get(k) for k in ("psnr", "psnr_std", "ssim", "ssim_std", "lpips", "lpips_std", "fps", "fps_std")}
        meta["ns_eval"]["checkpoint"] = ns.get("checkpoint")
        meta["ns_eval"]["note"] = "nerfstudio's own metrics (float images, pytorch_msssim SSIM, LPIPS-AlexNet): appendix only, never mixed with unified"

    def s_render():   # C02, C03, C11
        rex = ctx["rex"] = read_json(os.path.join(a.logdir, "render_export.json")) or {}
        meta["render_export"] = {k: v for k, v in rex.items() if k not in ("per_view", "cameras")}
        c = rex.get("checks") or {}
        checks["C02_cameras_640x480_intrinsics_no_distortion"] = all(c.get(k) is True for k in (
            "all_cameras_640x480", "intrinsics_equal_plan", "no_distortion", "single_intrinsics_set"))
        checks["C03_train_test_names_equal_split_file"] = all(c.get(k) is True for k in (
            "test_names_equal_split_file", "train_names_equal_split_file", "train_test_partition_ok", "val_equals_test")) \
            and rex.get("test_names") == split_test
        same_ckpt = bool(ctx["ckpt"]) and os.path.abspath(rex.get("checkpoint", "")) == os.path.abspath(ctx["ckpt"]) \
            and rex.get("checkpoint_step") == ctx["exp_iters"] - 1 and rex.get("method_name") == ctx["profile"][0]
        meta["render_export_same_checkpoint"] = same_ckpt
        names = open(os.path.join(a.logdir, "names.txt")).read().split() if os.path.exists(os.path.join(a.logdir, "names.txt")) else None
        checks["C11_render_export_ok"] = rex.get("ok") is True and not rex.get("errors") and same_ckpt and names == split_test and all(
            c.get(k) is True for k in ("n_renders_gt", "png_sizes_640x480", "gt_bytes_equal_source_manifest", "cache_equals_source_png",
                                       "eval_state_ok", "depth_alpha_saved", "pose_transform_is_none"))

    def s_unified():   # C12, C13
        method = (ctx["rex"] or {}).get("method_dir")
        r = official_results(os.path.join(a.out, "unified"), method, os.path.join(a.logdir, "metrics.log"), n_test)
        ctx["uni"] = m = r["metrics"]
        checks["C12_official_results_json_valid"] = r["ok"]
        meta["unified"] = {
            "method_dir": method, "PSNR": m.get("PSNR"), "SSIM": m.get("SSIM"), "LPIPS": m.get("LPIPS"),
            "source": "official 3DGS metrics.py (gaussian_splatting env) on outputs/<run>/unified; LPIPS-VGG; GT = byte copy of the source PNG — MAIN TABLE",
            "per_view_name_map": "per_view keys 00000.png.. = names.txt order = split file test order",
            "aggregate_vs_per_view_mean_absdiff": r["cons"]}
        nsp = ((ctx["ns"] or {}).get("results") or {}).get("psnr")
        if finite(m.get("PSNR")) and finite(nsp):
            d = m["PSNR"] - nsp
            meta["psnr_unified_minus_ns_eval_dB"] = d
            checks["C13_psnr_unified_vs_ns_eval_within_0.05dB"] = abs(d) <= PSNR_CONSISTENCY_DB
        else:
            checks["C13_psnr_unified_vs_ns_eval_within_0.05dB"] = False

    def s_depth():   # C15, C16
        dm = ctx["dm"] = read_json(os.path.join(a.logdir, "depth_metrics.json")) or {}
        agg = dm.get("aggregate") or {}
        names = [f.get("name") for f in dm.get("per_frame") or []]
        meta["depth_metrics"] = {k: v for k, v in dm.items() if k != "per_frame"}
        checks["C15_depth_metrics_test_only_valid_frac"] = bool(dm) and dm.get("ok") is True and names == split_test \
            and not set(names) & set(split_train) and finite(agg.get("valid_frac_mean")) and agg["valid_frac_mean"] >= MIN_MEAN_VALID_DEPTH_FRAC \
            and dm.get("dataparser_scale_consistent") is True
        ratio = dm.get("median_ratio_pooled")
        meta["depth_median_ratio_pooled"] = ratio
        checks["C16_depth_unit_median_ratio_in_[0.5,2]"] = finite(ratio) and DEPTH_RATIO_RANGE[0] <= ratio <= DEPTH_RATIO_RANGE[1]

    def s_identity():   # C17 (plan §6.3)
        method = (ctx["rex"] or {}).get("method_dir")
        base = os.path.join(a.out, "unified", "test", str(method))
        ide = os.path.join(a.out, "unified_identity", "test", str(method))
        sml = os.path.join(a.out, "unified_small", "test", str(method))
        res = {}
        for sub in ("renders", "depth_m", "alpha"):
            s0, s1 = png_dir_shas(os.path.join(base, sub)), png_dir_shas(os.path.join(ide, sub))
            res[sub + "_identical"] = bool(s0) and len(s0) == n_test and s0 == s1
        r0 = official_results(os.path.join(a.out, "unified"), method, os.path.join(a.logdir, "metrics.log"), n_test)
        r1 = official_results(os.path.join(a.out, "unified_identity"), method, os.path.join(a.logdir, "metrics_identity.log"), n_test)
        nums = {k: (r0["metrics"].get(k), r1["metrics"].get(k)) for k in ("PSNR", "SSIM", "LPIPS")}
        res["results_numbers"] = nums
        res["results_exactly_equal"] = r0["ok"] and r1["ok"] and all(finite(x) and x == y for x, y in nums.values())   # plan §6.3: 数字相同
        rex_i = read_json(os.path.join(a.logdir, "render_export_identity.json")) or {}
        rex_s = read_json(os.path.join(a.logdir, "render_export_small.json")) or {}
        res["identity_export_ok"] = rex_i.get("ok") is True and rex_i.get("pose_transform", {}).get("kind") == "identity"
        res["small_export_ok"] = rex_s.get("ok") is True and rex_s.get("pose_transform", {}).get("kind") == "file"
        from PIL import Image
        import numpy as np
        ps = []
        for i in range(n_test):
            fn = "%05d.png" % i
            p0, p2 = os.path.join(base, "renders", fn), os.path.join(sml, "renders", fn)
            if os.path.exists(p0) and os.path.exists(p2):
                ps.append(tl.psnr_u8(np.array(Image.open(p0)), np.array(Image.open(p2))))
        res["small_transform_psnr_vs_none"] = {"n": len(ps), "mean": float(np.mean(ps)) if ps else None,
                                               "max": float(np.max(ps)) if ps else None, "min": float(np.min(ps)) if ps else None}
        res["small_transform_changes_render"] = len(ps) == n_test and float(np.mean(ps)) < SMALL_TRANSFORM_PSNR_MAX_DB
        meta["identity_check"] = res
        checks["C17_identity_transform_and_interface_effective"] = all(res[k] for k in (
            "renders_identical", "depth_m_identical", "alpha_identical", "results_exactly_equal", "identity_export_ok",
            "small_export_ok", "small_transform_changes_render"))

    def s_ply_sources():   # C18
        srcl = (cm.get("ply") or {}).get("source_frame_timestamps") or []
        src = set(srcl)
        test_ts = {p.split("/")[-1][:-4] for p in split_test}
        train_ts = {p.split("/")[-1][:-4] for p in split_train}
        meta["ply_sources"] = {"n": len(srcl), "n_unique": len(src), "equal_train_set": src == train_ts, "intersect_test": sorted(src & test_ts)}
        checks["C18_ply_sources_equal_train_disjoint_test"] = bool(src) and bool(test_ts) and not src & test_ts \
            and src == train_ts and len(srcl) == len(src) and (cm.get("sha256") or {}).get("ply") == (meta.get("ply_used") or {}).get("sha256")

    def s_logs():   # C01, C14 + completion
        hits = grep_logs(a.logdir, LOG_FILES, FORBIDDEN_LOG_STRINGS)
        meta["forbidden_log_hits"] = hits
        checks["C01_no_forbidden_log_strings"] = not hits and os.path.exists(os.path.join(a.logdir, "train.log"))
        comp = grep_logs(a.logdir, ("train.log",), (GSPLAT_COMPILE_PATTERN,))
        pre_so = ((meta.get("snapshot_pre") or {}).get("gsplat_so") or {})
        post_so = ((meta.get("snapshot_post") or {}).get("gsplat_so") or {})
        meta["gsplat_jit"] = {"compile_message_lines": comp, "so_pre": pre_so, "so_post": post_so}
        checks["C14_gsplat_jit_cache_hit"] = not comp and pre_so.get("exists") is True and pre_so == post_so
        tl_ = os.path.join(a.logdir, "train.log")
        txt = open(tl_, errors="replace").read() if os.path.exists(tl_) else ""
        checks["training_complete"] = "Training Finished" in txt
        alltxt = "".join(open(os.path.join(a.logdir, n), errors="replace").read() for n in LOG_FILES if os.path.exists(os.path.join(a.logdir, n)))
        meta["oom_lines"] = [l.strip()[:300] for l in alltxt.splitlines() if "out of memory" in l.lower()][:5]
        meta["nan_lines"] = [l.strip()[:300] for l in alltxt.splitlines() if re.search(r"\bnan\b", l, re.I) and "loss" in l.lower()][:5]

    def s_b1():   # C19 (B1 only)
        sc = ctx["tb"] or {}
        dl = [(s, v) for s, v, _ in sc.get("Train Loss Dict/depth_loss", [])]
        res = {"n_points": len(dl)}
        log_every = ctx["cfg"].logging.steps_per_log if ctx["cfg"] is not None else 10
        res["steps_complete"] = [s for s, _ in dl] == list(range(0, ctx["exp_iters"], log_every))   # every logged step present
        res["finite_positive"] = bool(dl) and res["steps_complete"] and all(finite(v) and v > 0 for _, v in dl)
        if dl:
            res["first_point_record_only"] = dl[0]
            near = [x for x in dl if x[0] <= 1000]
            res["last_point_near_1000_record_only"] = near[-1] if near else None
        # plan §15 R2: window means, smoke runs only (the 30k run is not judged on a trend)
        if ctx["exp_iters"] == 1000:
            res["window_means"] = depth_loss_window_check(dl, ctx["exp_iters"])
            res["decreases_window_means"] = res["window_means"]["ok"]
        else:
            res["window_means"] = depth_loss_window_check(dl, ctx["exp_iters"]) if dl else None   # recorded only
            res["decreases_window_means"] = True
        ref_run = B1_REFERENCE.get(a.run)
        ref_cfg_p = os.path.join(WS, "logs/train", str(ref_run), "config.yml")
        res["reference_run"] = ref_run
        if ref_run and os.path.exists(ref_cfg_p) and ctx["cfg"] is not None:
            diff = config_diff_keys(load_config_yml(ref_cfg_p), ctx["cfg"])
            res["config_diff_keys"] = diff
            res["config_diff_ok"] = set(diff) - RUN_IDENTITY_KEYS == B1_T1_ALLOWED_DIFF
            # G1 (plan §7): first logged main_loss equals the reference run's
            ref_csv = os.path.join(WS, "logs/train", ref_run, "loss.csv")
            mine = (meta.get("tensorboard") or {}).get("main_loss_first") or []
            ref_first = None
            if os.path.exists(ref_csv):
                r0 = next(csv.DictReader(open(ref_csv)), None)
                if r0 and r0.get("main_loss"):
                    ref_first = (int(r0["step"]), float(r0["main_loss"]))
            res["g1"] = {"mine": mine[0] if mine else None, "reference": ref_first}
            if mine and ref_first and mine[0][0] == ref_first[0]:
                d = abs(mine[0][1] - ref_first[1])
                tol_ok = d <= G1_ABS_TOL if ref_first[0] == 0 else d <= G1_REL_TOL_IF_NOT_STEP0 * abs(ref_first[1])
                res["g1"].update(abs_diff=d, ok=tol_ok)
            else:
                res["g1"]["ok"] = False
        else:
            res["config_diff_ok"] = False
            res["g1"] = {"ok": False, "reason": "reference run config missing"}
        meta["b1_checks"] = res
        checks["C19_b1_depth_loss_config_g1"] = res["finite_positive"] and res.get("decreases_window_means") is True \
            and res["config_diff_ok"] and res["g1"].get("ok") is True

    meta["snapshot_post"] = None
    secs = [("basic", s_basic), ("snapshot", s_snapshot), ("config", s_config), ("checkpoint", s_checkpoint), ("tb", s_tb),
            ("gauss", s_gauss_consistency), ("mem", s_mem), ("ns_eval", s_ns_eval), ("render", s_render), ("unified", s_unified),
            ("depth", s_depth), ("identity", s_identity), ("ply_sources", s_ply_sources), ("logs", s_logs)]
    if is_b1:
        secs.append(("b1", s_b1))
    for name, fn in secs:
        section(name, fn)

    # ---- verdict ---------------------------------------------------------------------------
    st = ctx["st"]
    checks["preflight_clean"] = meta.get("preflight_ok") is True and meta.get("preflight_errors") == []
    # C20: no OOM (log lines AND the torch allocator's num_ooms of every recorded CUDA process), no NaN/Inf anywhere we
    # can see it (TB losses, checkpoint parameters, every exported render/depth/alpha array, depth metric aggregates)
    tm = meta.get("torch_mem") or {}
    n_ooms = {s: ((tm.get(s) or {}).get("torch") or {}).get("num_ooms") for s in ("train", "ns_eval")}
    nonfin = {}
    for suf in ("", "_identity", "_small"):
        rx = read_json(os.path.join(a.logdir, "render_export%s.json" % suf)) or {}
        nonfin["render_export" + suf] = rx.get("nonfinite_counts")
    dagg = ((ctx["dm"] or {}).get("aggregate") or {})
    agg_finite = all(finite(dagg.get(k)) for k in ("frame_mean_L1", "frame_mean_AbsRel", "frame_mean_RMSE", "frame_mean_delta125",
                                                    "pooled_L1", "pooled_AbsRel", "pooled_RMSE", "pooled_delta125"))
    meta["c20"] = {"num_ooms": n_ooms, "nonfinite_counts": nonfin, "depth_aggregate_finite": agg_finite,
                   "n_frames_all_invalid_record_only": dagg.get("n_frames_all_invalid")}
    checks["C20_no_oom_no_nan_all_stages_exit_zero"] = a.pipeline_exit == 0 and set(st) == set(STAGES) and \
        all(s["exit_code"] == 0 and s["tee_exit"] == 0 for s in st.values()) and not meta.get("oom_lines") and \
        ctx.get("tb_loss_finite") is True and ctx.get("ckpt_nan") is False and \
        all(v == 0 for v in n_ooms.values()) and \
        all(isinstance(v, dict) and set(v) == {"rgb", "depth", "alpha"} and all(x == 0 for x in v.values()) for v in nonfin.values()) and \
        agg_finite
    meta["checks"], meta["notes"], meta["collector_errors"] = checks, notes, errors
    meta["all_checks_pass"] = all(checks.values()) and not errors
    failed = [s for s in STAGES
              if (meta.get("torch_mem", {}).get(s) or {}).get("status") not in (None, "ok")
              or st.get(s, {}).get("exit_code", 0) != 0]
    tr = (meta.get("torch_mem", {}).get(failed[0]) or {}) if failed else {}
    meta["failure"] = None if not failed else {
        "stage": failed[0], "stage_status": tr.get("status"), "is_oom": tr.get("is_oom"),
        "failing_step": tr.get("failing_step"), "oom_lines": meta.get("oom_lines"),
        "exception_tail": (tr.get("exception") or "")[-3000:], "torch_at_failure": tr.get("torch")}
    meta["end_iso"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    meta["pipeline_exit"] = a.pipeline_exit

    v = (meta.get("vram_nvidia_smi") or {}).get("per_stage", {})
    tb = meta.get("tensorboard") or {}
    tmem = meta.get("torch_mem") or {}
    uni = ctx["uni"] or {}
    dagg = (ctx["dm"] or {}).get("aggregate") or {}
    summary = {
        "run": a.run, "method": meta.get("method"), "all_checks_pass": meta["all_checks_pass"],
        "plan_checks": {k: v_ for k, v_ in checks.items() if re.match(r"C\d\d", k)},
        "failed_checks": [k for k, ok in checks.items() if not ok], "collector_errors": list(errors),
        "iterations": ctx["exp_iters"], "extra_train_args": meta.get("extra_train_args"),
        "unified_PSNR": uni.get("PSNR"), "unified_SSIM": uni.get("SSIM"), "unified_LPIPS_VGG": uni.get("LPIPS"),
        "ns_eval": {k: (meta.get("ns_eval") or {}).get(k) for k in ("psnr", "ssim", "lpips", "fps")},
        "psnr_unified_minus_ns_eval_dB": meta.get("psnr_unified_minus_ns_eval_dB"),
        "depth": {k: dagg.get(k) for k in ("frame_mean_L1", "frame_mean_AbsRel", "frame_mean_RMSE", "frame_mean_delta125",
                                           "valid_frac_mean", "valid_frac_min", "median_gt_valid_m_over_frames",
                                           "median_pred_valid_m_over_frames", "n_frames_all_invalid")},
        "depth_median_ratio_pooled": meta.get("depth_median_ratio_pooled"),
        "depth_note": "rendered depth = expected z-depth (sum w z / sum w), metres; consistency with sensor depth, not geometric error",
        "identity_check": meta.get("identity_check"),
        "stage_wall_s": {s: d.get("wall_s") for s, d in st.items()},
        "iter_time_recovered_sum_s": tb.get("iter_time_recovered_sum_s"),
        "train_total_time_tb_s": tb.get("train_total_time_s"),
        "vram_peak_nvidia_smi_MiB": {s: d.get("peak_MiB") for s, d in v.items()},
        "vram_train_peak_near_step": v.get("train", {}).get("peak_near_step"),
        "vram_idle_baseline_MiB": (meta.get("gpu") or {}).get("idle_used_MiB"),
        "torch_max_allocated_MiB": {s: ((tmem.get(s) or {}).get("torch") or {}).get("max_memory_allocated_MiB") for s in tmem},
        "torch_max_reserved_MiB": {s: ((tmem.get(s) or {}).get("torch") or {}).get("max_memory_reserved_MiB") for s in tmem},
        "render_export_torch": (ctx["rex"] or {}).get("torch"),
        "final_gaussians_checkpoint": ctx["n_ckpt"], "tb_last_gaussian_count": ctx["tb_last_gc"],
        "n_test_views": len((ctx["rex"] or {}).get("test_names") or []),
        "dataparser_scale": (ctx["rex"] or {}).get("dataparser_scale"),
        "b1_checks": meta.get("b1_checks"),
        "failure": meta["failure"],
    }
    for name, obj in (("run_meta.json", meta), ("summary.json", summary)):
        write_json(os.path.join(a.logdir, name), obj)
        shutil.copy(os.path.join(a.logdir, name), os.path.join(W, name))
    print(json.dumps(summary, indent=2))
    sys.exit(0 if meta["all_checks_pass"] else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["pre", "post"])
    ap.add_argument("--run", required=True)
    ap.add_argument("--method", default="splatfacto")
    ap.add_argument("--out", required=True, help="outputs/<run> (nerfstudio writes <out>/<method_name>/run/)")
    ap.add_argument("--logdir", required=True, help="logs/train/<run>")
    ap.add_argument("--sample-ms", type=int, default=500)
    ap.add_argument("--extra-json", default="[]")
    ap.add_argument("--pipeline-exit", type=int)
    a = ap.parse_args()
    cmd_pre(a) if a.mode == "pre" else cmd_post(a)


if __name__ == "__main__":
    main()
