#!/usr/bin/env python
"""Preflight + post-run collection/validation for one nerfstudio run (called by 20_run_ns.sh).
Adapted (copied, then changed) from /home/ryan/ws/vamr/3dgs/scripts/collect_run.py; the 3dgs file is
not touched. Runs in the `nerfstudio` env with cwd = workspace root.

  collect_run.py pre  ...  -> identity checks (git, env, GPU, data digest, symlinks, gsplat JIT cache),
                              validates the whitelisted extra args, writes <out>/_wrap/meta_pre.json
  collect_run.py post ...  -> collects + validates, writes run_meta.json / summary.json / CSVs

Never re-computes quality metrics: unified PSNR/SSIM/LPIPS come verbatim from the official 3DGS
metrics.py results.json, ns-eval numbers verbatim from ns_eval.json. TensorBoard scalars are exported
to CSV (the event file holds eval images every 100 steps and can be > 50 MB, so it is not synced).

Post outputs (in <logdir>, the two JSONs also copied to <out>/_wrap):
  run_meta.json   full record            summary.json   headline numbers + the plan §7 B0 checks
  loss.csv        Train Loss / main_loss / scale_reg / train psnr / gaussian_count / GPU Memory (MB), every 10 steps
  gaussians.csv   gaussian_count curve (TB, every 10 steps)
  iter_time.csv   'Train Iter (time)' TB value (running mean over max_buffer_size steps) + recovered per-step time
  eval_all.csv    'Eval Images Metrics Dict (all images)/*' (full test set, every steps_per_eval_all_images)
  eval_image.csv  'Eval Images Metrics/*' (one random test image, every steps_per_eval_image)
  config.yml, dataparser_transforms.json (copied from the nerfstudio run dir)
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

WS = "/home/ryan/ws/vamr/nerfstudio"
REPO = WS + "/nerfstudio"
EXPECTED_COMMIT = "6b60855003011b2ca23c2fe3f8e2ca6314c69924"   # tag v1.1.5
EXPECTED_ENV_HASH = "37fe5e5f"
EXPECTED_GPU = "NVIDIA GeForce RTX 4060 Ti"
GS_WS = "/home/ryan/ws/vamr/3dgs"
GS_REPO = GS_WS + "/gaussian-splatting"
GS_COMMIT = "54c035f7834b564019656c3e3fcc3646292f727d"
TRUCK = GS_WS + "/data/tandt_db/tandt/truck"                   # real data (read-only, shared)
MANIFEST = GS_WS + "/data/tandt_db/DATA_MANIFEST.json"
TRUCK_NS = WS + "/data/truck_ns"                               # D2-A symlink dir (05_make_truck_ns.sh)
TRUCK_NS_LINKS = {"images": TRUCK + "/images", "images_2": TRUCK + "/images", "sparse": TRUCK + "/sparse"}
SPLIT_REF = GS_WS + "/outputs/SPLIT_truck_llffhold8.txt"
E0_GT_DIR = GS_WS + "/outputs/E0_truck_default/test/ours_30000/gt"
IMG_W, IMG_H, N_IMAGES, N_TEST = 979, 546, 251, 32
DERIVED_DATA_FILES = {"sparse/0/points3D.ply"}   # written by official 3DGS earlier; excluded from the manifest digest
PROMPT_PATTERNS = ("Would you like to downscale", "Downscaled images do not exist")
GSPLAT_COMPILE_PATTERN = "gsplat: Setting up CUDA"
EXPECTED_TRUCK_DIGEST = "2a4b69404447089405185a6f3ded714e940416e2004f0d1e1418d78ea2424c90"   # plan §4 (fixed)
METHODS = ("splatfacto", "splatfacto-big")
# the only extra ns-train options a run may add (plan §11); exact "--opt value" form, placed before `colmap`
ALLOWED_EXTRA = {"--max-num-iterations": int, "--pipeline.model.camera-optimizer.mode": ("off", "SO3xR3")}
# planned runs only (plan §7/§8): run name -> (method, parsed extras). Anything else is refused in preflight.
PROFILES = {
    "M0_smoke": ("splatfacto", {"max-num-iterations": 1000}),
    "M0_doccheck": ("splatfacto", {"max-num-iterations": 1000}),
    "N0_truck_default": ("splatfacto", {}),
    "N0b_truck_rerun": ("splatfacto", {}),
    "N2_truck_camopt": ("splatfacto", {"pipeline.model.camera-optimizer.mode": "SO3xR3"}),
    "N1_truck_big": ("splatfacto-big", {}),
}
DEFAULT_ITERS = 30000
PSNR_CONSISTENCY_DB = 0.05                       # plan §5.3
MAX_SAMPLE_GAP_S = 2.0


def stdin_is_devnull():
    try:
        return os.path.samestat(os.fstat(0), os.stat(os.devnull))
    except OSError:
        return False


def require_root_and_devnull():
    """Hard guard for every entry point that runs nerfstudio code: cwd = workspace root (config.yml uses
    relative paths) and stdin = /dev/null (a non-tty pipe could still answer the downscale prompt)."""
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
        if isinstance(spec, tuple):
            if v not in spec:
                raise ValueError("%s must be one of %s" % (k, spec))
        else:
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


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def data_digest_sorted(data):
    """Same algorithm as 3dgs collect_run.data_digest_sorted / DATA_MANIFEST.json (copied)."""
    items = []
    for sub in ("images", "sparse/0"):
        for root, _, files in os.walk(os.path.join(data, sub)):
            for fn in files:
                p = os.path.join(root, fn)
                if os.path.relpath(p, data) in DERIVED_DATA_FILES:
                    continue
                items.append((os.path.relpath(p, data), sha256_file(p)))
    items.sort()
    h = hashlib.sha256()
    for rel, d in items:
        h.update(("%s\0%s\n" % (rel, d)).encode())
    return h.hexdigest(), len(items)


def dir_stat_digest(d):
    """(count, sha256 over sorted name/size/mtime_ns) of the regular files under d (recursive):
    catches any added/removed/rewritten file even if contents were restored."""
    rows = []
    for root, dirs, files in os.walk(d):
        dirs.sort()
        for fn in files:
            p = os.path.join(root, fn)
            st = os.lstat(p)
            rows.append("%s\0%d\0%d" % (os.path.relpath(p, d), st.st_size, st.st_mtime_ns))
    rows.sort()
    return {"n_files": len(rows), "stat_sha256": sha256_text("\n".join(rows))}


def truck_ns_state():
    ent = {}
    if os.path.islink(TRUCK_NS):          # the dir itself must be real, not a link to somewhere else
        return {"entries": {"<self>": "link:" + os.readlink(TRUCK_NS)}, "ok": False}
    if os.path.isdir(TRUCK_NS):
        for n in sorted(os.listdir(TRUCK_NS)):
            p = os.path.join(TRUCK_NS, n)
            ent[n] = ("link:" + os.readlink(p)) if os.path.islink(p) else ("dir" if os.path.isdir(p) else "file")
    ok = ent == {k: "link:" + v for k, v in TRUCK_NS_LINKS.items()}
    return {"entries": ent, "ok": ok}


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
        "gs_status_tracked": sh("git -C %s status --porcelain --untracked-files=no" % GS_REPO),
    }


def snapshot():
    """Everything that must be identical before and after a run (also used by 10_check_ns_dataparser.py)."""
    dg, n = data_digest_sorted(TRUCK)
    return {
        "epoch": time.time(),
        "git": git_state(),
        "data_digest_sha256": dg, "data_n_files": n,
        "images_stat": dir_stat_digest(TRUCK + "/images"),
        "sparse_stat": dir_stat_digest(TRUCK + "/sparse"),
        "truck_ns": truck_ns_state(),
        "gsplat_so": gsplat_so(),
    }


def snapshot_errors(s, man):
    errs = []
    g = s["git"]
    if g["ns_head"] != EXPECTED_COMMIT:
        errs.append("nerfstudio HEAD %s != %s" % (g["ns_head"], EXPECTED_COMMIT))
    if g["ns_status_porcelain"].strip():
        errs.append("nerfstudio clone not clean:\n" + g["ns_status_porcelain"])
    if g["gs_head"] != GS_COMMIT:
        errs.append("3dgs HEAD %s != %s" % (g["gs_head"], GS_COMMIT))
    if g["gs_status_tracked"].strip():
        errs.append("3dgs repo has tracked modifications:\n" + g["gs_status_tracked"])
    if not (man and man.get("truck_files_digest_sha256")):
        errs.append("data manifest missing or lacks truck_files_digest_sha256: " + MANIFEST)
    elif not (man["truck_files_digest_sha256"] == s["data_digest_sha256"] == EXPECTED_TRUCK_DIGEST):
        errs.append("data digest %s / manifest %s / fixed %s differ" % (
            s["data_digest_sha256"], man["truck_files_digest_sha256"], EXPECTED_TRUCK_DIGEST))
    if s["images_stat"]["n_files"] != N_IMAGES:
        errs.append("truck/images has %d files, expected %d" % (s["images_stat"]["n_files"], N_IMAGES))
    if not s["truck_ns"]["ok"]:
        errs.append("data/truck_ns is not exactly the 3 expected symlinks: %s" % s["truck_ns"]["entries"])
    if not s["gsplat_so"]["exists"]:
        errs.append("gsplat JIT cache missing (%s): training would compile for ~3 min" % s["gsplat_so"]["path"])
    return errs


def snapshot_diff(a, b):
    """keys whose values differ between two snapshots (epoch excluded)"""
    if not (a and b):
        return ["<missing snapshot>"]
    return [k for k in a if k != "epoch" and a.get(k) != b.get(k)]


def env_state():
    pip = sh("python -m pip freeze --exclude-editable")          # same commands as 01_setup_env.sh lock step
    conda = sh('"$CONDA_EXE" list --explicit -p "$CONDA_PREFIX"')
    lock_pip = open(WS + "/logs/env/lock_nerfstudio_pip_freeze.txt").read()
    lock_conda = open(WS + "/logs/env/lock_nerfstudio_conda_explicit.txt").read()
    return {
        "spec_hash": open(WS + "/scripts/env/env-spec.hash").read().strip(),
        "conda_prefix": os.environ.get("CONDA_PREFIX"),
        "pip_freeze_sha256": sha256_text(pip), "conda_explicit_sha256": sha256_text(conda),
        "pip_matches_lock": pip == lock_pip, "conda_matches_lock": conda == lock_conda,
    }


def gpu_state():
    q = sh("nvidia-smi -i 0 --query-gpu=name,uuid,memory.total,memory.used,driver_version --format=csv,noheader,nounits")
    name, uuid, tot, used, drv = [x.strip() for x in q.strip().split(",")]
    return {"name": name, "uuid": uuid, "total_MiB": int(tot), "idle_used_MiB": int(used), "driver": drv,
            "n_gpus": len(sh("nvidia-smi -L").strip().splitlines()),
            "compute_apps": sh("nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader").strip()}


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
    meta["env"] = e = env_state()
    if e["spec_hash"] != EXPECTED_ENV_HASH:
        errs.append("env spec hash %s != %s" % (e["spec_hash"], EXPECTED_ENV_HASH))
    if not (e["pip_matches_lock"] and e["conda_matches_lock"]):
        errs.append("active env differs from lock files (pip=%s conda=%s)" % (e["pip_matches_lock"], e["conda_matches_lock"]))
    meta["gpu"] = gp = gpu_state()
    if gp["name"] != EXPECTED_GPU or gp["n_gpus"] != 1 or not 15000 <= gp["total_MiB"] <= 17000:
        errs.append("unexpected GPU setup %s x%d" % (gp["name"], gp["n_gpus"]))
    if gp["compute_apps"]:
        errs.append("GPU busy: " + gp["compute_apps"])
    meta["data_manifest"] = man = read_json(MANIFEST)
    meta["snapshot_pre"] = s = snapshot()
    errs += snapshot_errors(s, man)
    from PIL import Image
    sizes = {}
    for fn in sorted(os.listdir(TRUCK + "/images")):
        sz = Image.open(os.path.join(TRUCK, "images", fn)).size
        sizes["%dx%d" % sz] = sizes.get("%dx%d" % sz, 0) + 1
    meta["data_image_sizes"] = sizes
    if sizes != {"%dx%d" % (IMG_W, IMG_H): N_IMAGES}:
        errs.append("unexpected image sizes %s" % sizes)
    if not os.path.isfile(SPLIT_REF) or len(open(SPLIT_REF).read().split()) != N_TEST:
        errs.append("split reference missing or not %d names: %s" % (N_TEST, SPLIT_REF))
    meta["preflight_errors"] = errs
    meta["preflight_ok"] = not errs
    os.makedirs(os.path.join(a.out, "_wrap"), exist_ok=True)
    write_json(os.path.join(a.out, "_wrap", "meta_pre.json"), meta)
    print("preflight: ns=%s gs=%s env=%s gpu=%s idle=%dMiB data=%s (%d files) truck_ns=%s gsplat_so=%s" % (
        s["git"]["ns_head"][:7], s["git"]["gs_head"][:7], e["spec_hash"], gp["name"], gp["idle_used_MiB"],
        s["data_digest_sha256"][:12], s["data_n_files"], s["truck_ns"]["ok"], s["gsplat_so"].get("sha256", "-")[:12]))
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
                # nearest training step by TB wall_time of 'Train Iter (time)' (written every step)
                d["peak_near_step"] = min(step_wall, key=lambda x: abs(x[1] - tt))[0]
        res["per_stage"][name] = d
    return res


def official_results(d, method, metrics_log):
    """Validate one official metrics.py output dir: exactly one method, 32 per-view entries per metric,
    finite values, aggregate == mean of per-view, and no swallowed failure in the log (bare except)."""
    res, pv = read_json(os.path.join(d, "results.json")), read_json(os.path.join(d, "per_view.json"))
    m = (res or {}).get(method) or {}
    want = ["%05d.png" % i for i in range(N_TEST)]
    ok = bool(method) and list((res or {}).keys()) == [method] and list((pv or {}).keys()) == [method]
    cons = {}
    for k in ("PSNR", "SSIM", "LPIPS"):
        vals = (pv or {}).get(method, {}).get(k, {})
        ok &= finite(m.get(k)) and sorted(vals) == want and all(finite(x) for x in vals.values())
        if vals and finite(m.get(k)):
            cons[k] = abs(sum(vals.values()) / len(vals) - m[k])
            ok &= cons[k] <= 1e-4 * max(1.0, abs(m[k]))
    ok &= os.path.exists(metrics_log) and "Unable to compute metrics" not in open(metrics_log, errors="replace").read()
    return {"ok": bool(ok), "metrics": m, "cons": cons}


def pose_adjustment_stats(state, run_dir):
    """N2 only (plan §7 B2, informational, not a check): per-training-camera pose correction from the final
    checkpoint, via nerfstudio's own SO3xR3 exponential map (read-only). Translation is reported in nerfstudio's
    normalised world units and divided by dataparser_transforms.json 'scale' (back to COLMAP units)."""
    keys = [k for k in state if k.endswith("camera_optimizer.pose_adjustment")]
    if len(keys) != 1:
        return {"available": False, "reason": "no unique camera_optimizer.pose_adjustment key (%d found)" % len(keys)}
    import torch
    from nerfstudio.cameras.lie_groups import exp_map_SO3xR3
    pa = state[keys[0]].float()
    if pa.ndim != 2 or pa.shape[1] != 6 or float(pa.abs().max()) == 0.0:
        return {"available": False, "reason": "pose_adjustment shape %s, max |x| %.3g (mode off?)" % (
            tuple(pa.shape), float(pa.abs().max()) if pa.numel() else 0.0)}
    m = exp_map_SO3xR3(pa)                                    # [N, 3, 4]
    t = m[:, :, 3].norm(dim=1)
    cosang = ((m[:, 0, 0] + m[:, 1, 1] + m[:, 2, 2] - 1) / 2).clamp(-1, 1)
    ang = torch.rad2deg(torch.acos(cosang))
    tr = read_json(os.path.join(run_dir, "dataparser_transforms.json")) or {}
    sc = tr.get("scale")
    st = lambda x: {"min": float(x.min()), "mean": float(x.mean()), "median": float(x.median()), "max": float(x.max())}
    out = {"available": True, "key": keys[0], "n_cameras": int(pa.shape[0]), "rotation_deg": st(ang),
           "translation_ns_units": st(t), "dataparser_scale": sc}
    if sc:
        out["translation_colmap_units"] = st(t / float(sc))
    return out


def grep_logs(logdir, names, patterns):
    hits = []
    for n in names:
        p = os.path.join(logdir, n)
        if os.path.exists(p):
            for i, line in enumerate(open(p, errors="replace").read().splitlines()):
                if any(pt in line for pt in patterns):
                    hits.append("%s:%d: %s" % (n, i + 1, line.strip()[:300]))
    return hits


def cmd_post(a):
    W = os.path.join(a.out, "_wrap")
    os.makedirs(W, exist_ok=True)
    checks, notes, errors = {}, [], {}
    meta = read_json(os.path.join(W, "meta_pre.json"), {})
    ctx = {"st": {}, "cfg": None, "run_dir": None, "exp_iters": None, "ckpt": None, "n_ckpt": None,
           "tb_last_gc": None, "step_wall": [], "ns": {}, "uni": {}, "rex": {}}
    LOGS = ("train.log", "ns_eval.log", "render.log", "metrics.log", "metrics_gt_turbo.log", "wrapper.log")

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

    def s_config():   # check 6 + the run really used the plan's settings
        method = meta.get("method", "splatfacto")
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
        checks["06_config_and_transforms_copied"] = copied == ["config.yml", "dataparser_transforms.json"]
        import yaml
        from pathlib import Path
        cfg = ctx["cfg"] = yaml.load(open(cands[0]).read(), Loader=yaml.Loader)
        dm, dp, mdl = cfg.pipeline.datamanager, cfg.pipeline.datamanager.dataparser, cfg.pipeline.model
        ex = meta.get("extra_parsed") or {}
        got = {
            "method_name": cfg.method_name, "experiment_name": cfg.experiment_name, "timestamp": cfg.timestamp,
            "output_dir": str(cfg.output_dir), "vis": cfg.vis, "seed": cfg.machine.seed,
            "max_num_iterations": cfg.max_num_iterations, "mixed_precision": cfg.mixed_precision,
            "steps_per_eval_all_images": cfg.steps_per_eval_all_images, "steps_per_eval_image": cfg.steps_per_eval_image,
            "steps_per_save": cfg.steps_per_save, "save_only_latest_checkpoint": cfg.save_only_latest_checkpoint,
            "dataparser": type(dp).__name__, "data": str(dp.data), "datamanager_data": str(dm.data) if dm.data else None,
            "colmap_path": str(dp.colmap_path), "images_path": str(dp.images_path),
            "downscale_factor": dp.downscale_factor, "downscale_rounding_mode": dp.downscale_rounding_mode,
            "eval_mode": dp.eval_mode, "eval_interval": dp.eval_interval, "load_3D_points": dp.load_3D_points,
            "auto_scale_poses": dp.auto_scale_poses, "orientation_method": dp.orientation_method,
            "center_method": dp.center_method,
            "cache_images": dm.cache_images, "cache_images_type": dm.cache_images_type,
            "camera_optimizer_mode": mdl.camera_optimizer.mode, "background_color": mdl.background_color,
            "cull_alpha_thresh": mdl.cull_alpha_thresh, "densify_grad_thresh": mdl.densify_grad_thresh,
            "num_downscales": mdl.num_downscales, "resolution_schedule": mdl.resolution_schedule,
            "sh_degree": mdl.sh_degree, "use_bilateral_grid": mdl.use_bilateral_grid,
            "steps_per_log": cfg.logging.steps_per_log, "max_buffer_size": cfg.logging.max_buffer_size,
        }
        meta["config_key_fields"] = got
        # reference = nerfstudio's own defaults for this method / the colmap dataparser (read, not modified)
        from nerfstudio.configs.method_configs import method_configs
        from nerfstudio.data.dataparsers.colmap_dataparser import ColmapDataParserConfig
        prof_method, prof_extra = ctx["profile"]
        ref = method_configs.get(prof_method)
        rm, rdp = (ref.pipeline.model if ref else None), ColmapDataParserConfig()
        want = {
            # wrapper-set (plan §4 template) and D2-A
            "experiment_name": a.run, "timestamp": "run", "output_dir": "outputs", "vis": "tensorboard",
            "method_name": "splatfacto", "max_num_iterations": ctx["exp_iters"],
            "dataparser": "ColmapDataParserConfig", "data": "data/truck_ns", "colmap_path": "sparse/0",
            "images_path": "images", "downscale_factor": 2, "downscale_rounding_mode": "ceil",
            "camera_optimizer_mode": prof_extra.get("pipeline.model.camera-optimizer.mode", "off"),
            # plan-stated defaults (literal) — must also equal nerfstudio's defaults below
            "seed": 42, "mixed_precision": False, "eval_mode": "interval", "eval_interval": 8,
            "cache_images": "gpu", "cache_images_type": "uint8", "steps_per_eval_all_images": 1000,
            "steps_per_eval_image": 100, "steps_per_save": 2000, "save_only_latest_checkpoint": True,
            "steps_per_log": 10, "max_buffer_size": 20, "num_downscales": 2, "resolution_schedule": 3000,
            "sh_degree": 3, "background_color": "random", "use_bilateral_grid": False,
            # nerfstudio defaults (no literal in the plan)
            "load_3D_points": rdp.load_3D_points, "auto_scale_poses": rdp.auto_scale_poses,
            "orientation_method": rdp.orientation_method, "center_method": rdp.center_method,
            "cull_alpha_thresh": rm.cull_alpha_thresh if rm else None,
            "densify_grad_thresh": rm.densify_grad_thresh if rm else None,
        }
        if ref is not None:   # the literals above must agree with the method preset itself
            for k, v in (("mixed_precision", ref.mixed_precision), ("steps_per_eval_all_images", ref.steps_per_eval_all_images),
                         ("steps_per_eval_image", ref.steps_per_eval_image), ("steps_per_save", ref.steps_per_save),
                         ("num_downscales", rm.num_downscales), ("resolution_schedule", rm.resolution_schedule),
                         ("sh_degree", rm.sh_degree), ("background_color", rm.background_color),
                         ("use_bilateral_grid", rm.use_bilateral_grid),
                         ("cache_images_type", ref.pipeline.datamanager.cache_images_type)):
                if want[k] != v:
                    notes.append("plan literal %s=%r differs from nerfstudio preset %r" % (k, want[k], v))
                    want[k] = ("<plan/preset conflict>", want[k], v)
        mism = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
        meta["config_mismatches"] = mism
        checks["config_matches_plan"] = not mism

    def s_checkpoint():   # check 7 (checkpoint half) + N2 pose-adjustment stats (informational)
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
            ctx["n_ckpt"], ctx["ckpt"] = n, final
            meta["checkpoint"] = {"path": os.path.relpath(final, WS), "step": int(ck["step"]), "means_key": keys,
                                  "n_gaussians": n, "bytes": os.path.getsize(final)}
            ok &= int(ck["step"]) == want_step and isinstance(n, int) and n > 0
            meta["camera_pose_adjustment"] = pose_adjustment_stats(ck["pipeline"], ctx["run_dir"])
            del ck
        else:
            ok = False
        ctx["ckpt_ok"] = bool(ok)
        meta["final_checkpoint_valid"] = bool(ok)

    def s_tb():   # checks 9 and 7 (TB half) + CSV exports
        sc, files = tb_scalars(ctx["run_dir"])
        meta["tensorboard_event_files"] = [{"path": os.path.relpath(p, WS), "bytes": os.path.getsize(p)} for p in files]
        if not sc:
            checks["09_tb_fields_readable"] = False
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
        ok_gc = steps(T_GC) == want_log and all(v > 0 and v == int(v) for v in col(T_GC).values())
        it_avg = [v for _, v, _ in sc.get(T_IT, [])]
        ok_it = steps(T_IT) == list(range(N)) and all(finite(v) and v > 0 for v in it_avg)
        ev_all = {k: col("Eval Images Metrics Dict (all images)/" + k) for k in ("psnr", "ssim", "lpips", "fps", "num_rays_per_sec")}
        ok_ev = all(sorted(ev_all[k]) == want_eval_all and all(finite(v) for v in ev_all[k].values()) for k in ev_all)
        ok_tot = steps(T_TOT) == [N] and all(finite(v) and v > 0 for v in col(T_TOT).values())
        checks["09_tb_fields_readable"] = ok_loss and ok_gc and ok_it and ok_ev and ok_tot
        meta["tb_field_checks"] = {"loss": ok_loss, "gaussian_count": ok_gc, "iter_time": ok_it, "eval_all": ok_ev,
                                   "train_total_time": ok_tot, "n_eval_all_expected": len(want_eval_all)}
        ctx["step_wall"] = [(s, w) for s, _, w in sc.get(T_IT, [])]
        # loss.csv / gaussians.csv
        cols = [T_LOSS, "Train Loss Dict/main_loss", "Train Loss Dict/scale_reg", "Train Metrics Dict/psnr", T_GC, "GPU Memory (MB)"]
        cd = [col(t) for t in cols]
        with open(os.path.join(a.logdir, "loss.csv"), "w") as f:
            f.write("step,train_loss,main_loss,scale_reg,train_psnr,gaussian_count,torch_max_alloc_MB\n")
            for s in sorted(cd[0]):
                f.write("%d,%s\n" % (s, ",".join("%.7g" % c[s] if s in c else "" for c in cd)))
        gc = cd[4]
        with open(os.path.join(a.logdir, "gaussians.csv"), "w") as f:
            f.write("step,gaussian_count\n" + "".join("%d,%d\n" % (s, int(gc[s])) for s in sorted(gc)))
        if gc:
            last = max(gc)
            ctx["tb_last_gc"] = (last, int(gc[last]))
        # iter_time.csv: TB value is a running mean over the last <= buf steps; recover per-step durations
        rec = recover_step_times(it_avg, buf) if ok_it else []
        with open(os.path.join(a.logdir, "iter_time.csv"), "w") as f:
            f.write("step,tb_running_mean_s,recovered_step_s\n")
            for k, v in enumerate(it_avg if ok_it else []):
                f.write("%d,%.7g,%.7g\n" % (k, v, rec[k]))
        # eval csvs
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
        }
        if rec and min(rec) <= 0:
            notes.append("recovered per-step time has non-positive values (min %.3g s); TB rounding?" % min(rec))

    def s_gauss_consistency():   # check 7
        tb = ctx["tb_last_gc"]
        ok = ctx.get("ckpt_ok", False) and tb is not None and tb[1] == ctx["n_ckpt"]
        checks["07_final_ckpt_valid_and_gaussians_equal_tb_last"] = bool(ok)
        meta["gaussians"] = {"checkpoint": ctx["n_ckpt"], "tb_last": tb,
                             "note": "TB gaussian_count is logged every steps_per_log steps; last logged step < final step. "
                                     "No refinement happens between them for these runs (refine_every=100, stop_split_at=15000)."}

    def s_mem():   # check 8
        meta["vram_nvidia_smi"] = v = vram(a.logdir, ctx["st"], ctx["step_wall"])
        ps = v.get("per_stage", {})
        checks["08_vram_sampled_timestamps_ok"] = bool(ps) and v.get("timestamps_monotonic") is True and all(
            d.get("bracketed") and d.get("n_samples", 0) > 0
            and d.get("max_gap_incl_boundaries_s") is not None
            and d["max_gap_incl_boundaries_s"] <= MAX_SAMPLE_GAP_S for d in ps.values())
        checks["torch_peak_recorded"] = all(
            (((meta.get("torch_mem") or {}).get(s) or {}).get("torch") or {}).get("max_memory_reserved_bytes", 0) > 0
            for s in ("train", "ns_eval") if s in ctx["st"])

    def s_ns_eval():   # check 10
        ns = ctx["ns"] = read_json(os.path.join(a.logdir, "ns_eval.json")) or {}
        r = ns.get("results") or {}
        ok = all(finite(r.get(k)) for k in ("psnr", "ssim", "lpips", "fps"))
        ok &= bool(ctx["ckpt"]) and os.path.abspath(ns.get("checkpoint", "")) == os.path.abspath(ctx["ckpt"])
        checks["10_ns_eval_json_valid"] = ok
        meta["ns_eval"] = {k: r.get(k) for k in ("psnr", "psnr_std", "ssim", "ssim_std", "lpips", "lpips_std", "fps", "fps_std")}
        meta["ns_eval"]["checkpoint"] = ns.get("checkpoint")
        meta["ns_eval"]["note"] = "nerfstudio's own metrics (float images, pytorch_msssim SSIM, LPIPS-AlexNet): appendix only, never mixed with unified"

    def s_render():   # checks 2, 3, 11
        rex = ctx["rex"] = read_json(os.path.join(a.logdir, "render_export.json")) or {}
        meta["render_export"] = {k: v for k, v in rex.items() if k not in ("per_view", "cameras")}
        c = rex.get("checks") or {}
        checks["02_cameras_979x546"] = all(c.get(k) is True for k in (
            "all_cameras_979x546", "no_distortion", "single_intrinsics_set"))
        checks["03_test_names_equal_split_file"] = c.get("test_names_equal_split_ref") is True and \
            c.get("train_test_partition_ok") is True
        # the export must have used the checkpoint validated in check 7, in eval state
        same_ckpt = bool(ctx["ckpt"]) and os.path.abspath(rex.get("checkpoint", "")) == os.path.abspath(ctx["ckpt"]) \
            and rex.get("checkpoint_step") == ctx["exp_iters"] - 1 and rex.get("method_name") == "splatfacto"
        meta["render_export_same_checkpoint"] = same_ckpt
        checks["11_render_export_ok"] = rex.get("ok") is True and not rex.get("errors") and same_ckpt and all(
            c.get(k) is True for k in ("n_renders_gt_32", "png_sizes_979x546", "render_bytes_identical_in_both_dirs",
                                       "main_gt_bytes_equal_e0_gt", "turbo_gt_equals_nerfstudio_cache", "eval_state_ok"))
        if os.path.exists(os.path.join(a.logdir, "names.txt")):
            meta["test_names_file"] = "names.txt"

    def s_unified():   # checks 12, 13 (plan revision R1: two GT sets, see 30_render_test_png.py)
        method = (ctx["rex"] or {}).get("method_dir")
        res_all = {}
        for key, sub, log in (("main_e0_gt", "unified", "metrics.log"), ("turbo_gt", "unified_gt_turbo", "metrics_gt_turbo.log")):
            r = res_all[key] = official_results(os.path.join(a.out, sub), method, os.path.join(a.logdir, log))
            r["dir"] = os.path.join(a.out, sub)
        checks["12_official_results_json_valid"] = all(r["ok"] for r in res_all.values())
        m, mt = res_all["main_e0_gt"]["metrics"], res_all["turbo_gt"]["metrics"]
        ctx["uni"], ctx["uni_turbo"] = m, mt
        meta["unified"] = {
            "method_dir": method, "PSNR": m.get("PSNR"), "SSIM": m.get("SSIM"), "LPIPS": m.get("LPIPS"),
            "source": "official 3DGS metrics.py (gaussian_splatting env) on outputs/<run>/unified; LPIPS-VGG; "
                      "GT = byte copy of E0's GT PNGs (IJG libjpeg 9 decode) — MAIN TABLE",
            "per_view_name_map": "per_view keys 00000.png.. = names.txt order = SPLIT file order (= E0 order)",
            "aggregate_vs_per_view_mean_absdiff": res_all["main_e0_gt"]["cons"]}
        meta["unified_gt_turbo"] = {
            "PSNR": mt.get("PSNR"), "SSIM": mt.get("SSIM"), "LPIPS": mt.get("LPIPS"),
            "source": "same renders, GT = libjpeg-turbo decode (= nerfstudio's training/eval input) — SENSITIVITY ONLY",
            "aggregate_vs_per_view_mean_absdiff": res_all["turbo_gt"]["cons"]}
        if finite(m.get("PSNR")) and finite(mt.get("PSNR")):
            meta["gt_swap_delta_turbo_minus_e0gt"] = {k: mt[k] - m[k] for k in ("PSNR", "SSIM", "LPIPS")
                                                     if finite(m.get(k)) and finite(mt.get(k))}
        # §5.3: ns-eval scores against nerfstudio's cache (turbo decode), so the quantisation-only comparison is
        # against the turbo-GT result; the main (E0-GT) difference is recorded too.
        nsp = ((ctx["ns"] or {}).get("results") or {}).get("psnr")
        if finite(mt.get("PSNR")) and finite(nsp):
            d = mt["PSNR"] - nsp
            meta["psnr_unified_turbo_minus_ns_eval_dB"] = d
            checks["13_psnr_unified_vs_ns_eval_within_0.05dB"] = abs(d) <= PSNR_CONSISTENCY_DB
        else:
            checks["13_psnr_unified_vs_ns_eval_within_0.05dB"] = False
        if finite(m.get("PSNR")) and finite(nsp):
            meta["psnr_unified_main_minus_ns_eval_dB"] = m["PSNR"] - nsp

    def s_logs():   # checks 1, 14 + completion
        hits = grep_logs(a.logdir, LOGS, PROMPT_PATTERNS)
        meta["downscale_prompt_hits"] = hits
        checks["01_no_downscale_prompt"] = not hits and os.path.exists(os.path.join(a.logdir, "train.log"))
        comp = grep_logs(a.logdir, ("train.log",), (GSPLAT_COMPILE_PATTERN,))
        pre_so = ((meta.get("snapshot_pre") or {}).get("gsplat_so") or {})
        post_so = ((meta.get("snapshot_post") or {}).get("gsplat_so") or {})
        meta["gsplat_jit"] = {"compile_message_lines": comp, "so_pre": pre_so, "so_post": post_so}
        checks["14_gsplat_jit_cache_hit"] = not comp and pre_so.get("exists") is True and pre_so == post_so
        tl = os.path.join(a.logdir, "train.log")
        txt = open(tl, errors="replace").read() if os.path.exists(tl) else ""
        checks["training_complete"] = "Training Finished" in txt
        meta["oom_lines"] = [l.strip()[:300] for l in txt.splitlines() if "out of memory" in l.lower()][:5]

    meta["snapshot_post"] = None

    def s_snapshot():   # checks 4, 5
        sp = meta["snapshot_post"] = snapshot()
        pre = meta.get("snapshot_pre")
        man = read_json(MANIFEST)
        meta["snapshot_post_errors"] = snapshot_errors(sp, man)
        diff = snapshot_diff(pre, sp)
        meta["snapshot_pre_post_diff"] = diff
        dig_ok = bool(pre) and man is not None and \
            pre["data_digest_sha256"] == sp["data_digest_sha256"] == man.get("truck_files_digest_sha256") \
            == EXPECTED_TRUCK_DIGEST
        checks["04_data_digest_unchanged"] = dig_ok and not {"data_digest_sha256", "images_stat", "sparse_stat", "truck_ns"} & set(diff) \
            and sp["truck_ns"]["ok"]
        g0, g1 = (pre or {}).get("git") or {}, sp["git"]
        checks["05_git_clean_pre_post"] = bool(g0) and g0 == g1 and g1["ns_head"] == EXPECTED_COMMIT and \
            not g1["ns_status_porcelain"].strip() and g1["gs_head"] == GS_COMMIT and not g1["gs_status_tracked"].strip()

    for name, fn in (("basic", s_basic), ("snapshot", s_snapshot), ("config", s_config), ("checkpoint", s_checkpoint),
                     ("tb", s_tb), ("gauss", s_gauss_consistency), ("mem", s_mem), ("ns_eval", s_ns_eval),
                     ("render", s_render), ("unified", s_unified), ("logs", s_logs)):
        section(name, fn)

    # ---- verdict ---------------------------------------------------------------------------
    st = ctx["st"]
    checks["preflight_clean"] = meta.get("preflight_ok") is True and meta.get("preflight_errors") == []
    checks["pipeline_exit_zero"] = a.pipeline_exit == 0 and set(st) == set(("train", "ns_eval", "render", "metrics", "metrics_gt_turbo")) and \
        all(s["exit_code"] == 0 and s["tee_exit"] == 0 for s in st.values())
    meta["checks"], meta["notes"], meta["collector_errors"] = checks, notes, errors
    meta["all_checks_pass"] = all(checks.values()) and not errors
    failed = [s for s in ("train", "ns_eval", "render", "metrics", "metrics_gt_turbo")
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
    summary = {
        "run": a.run, "method": meta.get("method"), "all_checks_pass": meta["all_checks_pass"],
        "plan_B0_checks": {k: v_ for k, v_ in checks.items() if re.match(r"\d\d", k)},
        "failed_checks": [k for k, ok in checks.items() if not ok], "collector_errors": list(errors),
        "iterations": ctx["exp_iters"], "extra_train_args": meta.get("extra_train_args"),
        "unified_PSNR": uni.get("PSNR"), "unified_SSIM": uni.get("SSIM"), "unified_LPIPS_VGG": uni.get("LPIPS"),
        "unified_gt": "E0 GT PNG (libjpeg 9 decode), main table",
        "sensitivity_gt_turbo": {k: (ctx.get("uni_turbo") or {}).get(k) for k in ("PSNR", "SSIM", "LPIPS")},
        "gt_swap_delta_turbo_minus_e0gt": meta.get("gt_swap_delta_turbo_minus_e0gt"),
        "turbo_vs_e0_gt_pixels": (ctx["rex"] or {}).get("turbo_vs_e0_gt_summary"),
        "ns_eval": {k: (meta.get("ns_eval") or {}).get(k) for k in ("psnr", "ssim", "lpips", "fps")},
        "psnr_unified_turbo_minus_ns_eval_dB": meta.get("psnr_unified_turbo_minus_ns_eval_dB"),
        "psnr_unified_main_minus_ns_eval_dB": meta.get("psnr_unified_main_minus_ns_eval_dB"),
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
