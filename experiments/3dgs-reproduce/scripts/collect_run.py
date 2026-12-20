#!/usr/bin/env python
"""Preflight + post-run collection/validation for one official-3DGS run (called by 20_run_3dgs.sh).

  collect_run.py pre  ...  -> verifies git/env/data identity, writes <out>/_wrap/meta_pre.json
  collect_run.py post ...  -> collects + validates, writes run_meta.json / summary.json / CSVs

Reads only files the official code / our wrapper wrote; never re-computes quality metrics
(PSNR/SSIM/LPIPS come verbatim from the official results.json; we only check that the official
aggregate equals the mean of the official per-view values). Post outputs (in <logdir>, copied to <out>/_wrap):
  run_meta.json   full record      summary.json  headline numbers
  loss.csv        per-iteration l1/total loss + iter_time from the official TensorBoard events
  loss_ema.csv    official tqdm EMA loss (every 10 it), cross-check only
  eval.csv        official "[ITER N] Evaluating test/train: L1 .. PSNR .." lines
  test_views.txt  test view names (llffhold=8), verified against the official cameras.json
  <out>/_wrap/compare_*.png  render | GT side by side for 3 test views
post exits 0 only if every required check passes; it always writes run_meta.json (also after an OOM).
"""
import argparse
import ast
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
from argparse import Namespace

WS = "/home/ryan/ws/vamr/3dgs"
REPO = WS + "/gaussian-splatting"
EXPECTED_COMMIT = "54c035f7834b564019656c3e3fcc3646292f727d"
EXPECTED_ENV_HASH = "e175637c"
EXPECTED_GPU = "NVIDIA GeForce RTX 4060 Ti"
LLFFHOLD = 8
DEFAULT_TEST_ITERS = (7000, 30000)        # official train.py --test_iterations default
# the only train.py options a run may add (plan: M0 --iterations, E1 -r, E2 densification); exact "--opt value" form
ALLOWED_EXTRA = {"--iterations": int, "-r": int, "--resolution": int,
                 "--densify_grad_threshold": float, "--densify_until_iter": int}
DERIVED_DATA_FILES = {"sparse/0/points3D.ply"}   # written by official readColmapSceneInfo on first load


MULTI_EXTRA = {"--test_iterations": int}       # nargs="+" in official train.py (E0b: evaluation curve)


def parse_extra(extra):
    """-> dict of whitelisted options (last value wins); raises on anything else.
    Single-value options: '--opt value'. --test_iterations takes one or more ints (official nargs="+")."""
    out, i = {}, 0
    while i < len(extra):
        k = extra[i]
        if k in MULTI_EXTRA:
            vals = []
            i += 1
            while i < len(extra) and not extra[i].startswith("-"):
                vals.append(MULTI_EXTRA[k](extra[i]))
                i += 1
            if not vals:
                raise ValueError("%s needs at least one value" % k)
            out[k.lstrip("-")] = vals
            continue
        if k not in ALLOWED_EXTRA:
            raise ValueError("train.py option %r not allowed (whitelist %s)"
                             % (k, sorted(list(ALLOWED_EXTRA) + list(MULTI_EXTRA))))
        if i + 1 >= len(extra):
            raise ValueError("%s needs a value" % k)
        out["resolution" if k in ("-r", "--resolution") else k.lstrip("-")] = ALLOWED_EXTRA[k](extra[i + 1])
        i += 2
    return out
MAX_SAMPLE_GAP_S = 2.0


# ------------------------------------------------------------------------------------------ utils
def read_json(p, default=None):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return default


def sh(cmd):
    return subprocess.run(cmd, shell=True, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, universal_newlines=True).stdout


def sha256_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def data_digest_sorted(data):
    items = []
    for sub in ("images", "sparse/0"):
        for root, _, files in os.walk(os.path.join(data, sub)):
            for fn in files:
                p = os.path.join(root, fn)
                if os.path.relpath(p, data) in DERIVED_DATA_FILES:
                    continue
                fh = hashlib.sha256()
                with open(p, "rb") as f:
                    for b in iter(lambda: f.read(1 << 20), b""):
                        fh.update(b)
                items.append((os.path.relpath(p, data), fh.hexdigest()))
    items.sort()
    h = hashlib.sha256()
    for rel, d in items:
        h.update(("%s\0%s\n" % (rel, d)).encode())
    return h.hexdigest(), len(items)


def stem(n):
    return os.path.splitext(os.path.basename(n))[0]


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def git_state():
    st = {
        "head": sh("git -C %s rev-parse HEAD" % REPO).strip(),
        "status_tracked": sh("git -C %s status --porcelain --untracked-files=no --ignore-submodules=all" % REPO),
        "status_all": sh("git -C %s status --porcelain --untracked-files=all" % REPO),
        "submodule_status": sh("git -C %s submodule status --recursive" % REPO),
    }
    # submodule *commits* must match the superproject; build artifacts inside them are expected
    st["submodules_at_recorded_commit"] = all(l[:1] in (" ",) for l in st["submodule_status"].splitlines() if l)
    for s in ("diff-gaussian-rasterization", "simple-knn", "fused-ssim"):
        st["submodule_tracked_changes_" + s] = sh(
            "git -C %s/submodules/%s status --porcelain --untracked-files=no" % (REPO, s))
    return st


def env_state():
    pip = sh("python -m pip freeze")
    conda = sh('"$CONDA_EXE" list --explicit -p "$CONDA_PREFIX"')
    lock_pip = open(WS + "/logs/env/lock_gaussian_splatting_pip_freeze.txt").read()
    lock_conda = open(WS + "/logs/env/lock_gaussian_splatting_conda_explicit.txt").read()
    return {
        "spec_hash": open(WS + "/scripts/env/env-spec.hash").read().strip(),
        "conda_prefix": os.environ.get("CONDA_PREFIX"),
        "pip_freeze_sha256": sha256_text(pip), "conda_explicit_sha256": sha256_text(conda),
        "pip_matches_lock": pip == lock_pip, "conda_matches_lock": conda == lock_conda,
        "lock_pip_sha256": sha256_text(lock_pip), "lock_conda_sha256": sha256_text(lock_conda),
        "extension_so_sha256": {
            os.path.relpath(p, os.environ.get("CONDA_PREFIX", "/")): hashlib.sha256(open(p, "rb").read()).hexdigest()
            for pat in ("diff_gaussian_rasterization/*.so", "simple_knn/*.so", "fused_ssim*/*.so", "fused_ssim*.so")
            for p in glob.glob(os.path.join(os.environ.get("CONDA_PREFIX", ""), "lib/python3.7/site-packages", pat))},
    }


def gpu_state():
    q = sh("nvidia-smi -i 0 --query-gpu=name,uuid,memory.total,memory.used,driver_version --format=csv,noheader,nounits")
    name, uuid, tot, used, drv = [x.strip() for x in q.strip().split(",")]
    return {"name": name, "uuid": uuid, "total_MiB": int(tot), "idle_used_MiB": int(used), "driver": drv,
            "n_gpus": len(sh("nvidia-smi -L").strip().splitlines())}


# ------------------------------------------------------------------------------------------- pre
def cmd_pre(a):
    extra = json.loads(a.extra_json)
    meta = {"run": a.run, "host": os.uname().nodename, "repo": REPO, "data_path": a.data,
            "extra_train_args": extra, "start_epoch": time.time(),
            "start_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "nvidia_smi_sample_ms": a.sample_ms}
    errs = []
    try:
        meta["extra_parsed"] = parse_extra(extra)
    except ValueError as e:
        errs.append(str(e))
    meta["git"] = g = git_state()
    if g["head"] != EXPECTED_COMMIT:
        errs.append("HEAD %s != %s" % (g["head"], EXPECTED_COMMIT))
    if g["status_tracked"].strip():
        errs.append("official repo has tracked modifications:\n" + g["status_tracked"])
    if not g["submodules_at_recorded_commit"]:
        errs.append("submodule commit mismatch:\n" + g["submodule_status"])
    for k, v in g.items():
        if k.startswith("submodule_tracked_changes_") and v.strip():
            errs.append("%s: %s" % (k, v))
    meta["env"] = e = env_state()
    if e["spec_hash"] != EXPECTED_ENV_HASH:
        errs.append("env spec hash %s != %s" % (e["spec_hash"], EXPECTED_ENV_HASH))
    if not (e["pip_matches_lock"] and e["conda_matches_lock"]):
        errs.append("active env differs from lock files (pip=%s conda=%s)" % (e["pip_matches_lock"], e["conda_matches_lock"]))
    meta["gpu"] = gp = gpu_state()
    if gp["name"] != EXPECTED_GPU or gp["n_gpus"] != 1 or not 15000 <= gp["total_MiB"] <= 17000:
        errs.append("unexpected GPU setup %s x%d" % (gp["name"], gp["n_gpus"]))
    man = read_json(a.manifest)
    meta["data_manifest"] = man
    if not man:
        errs.append("data manifest missing: " + a.manifest)
    dg, n = data_digest_sorted(a.data)
    meta["data_digest_sha256"], meta["data_n_files"] = dg, n
    if not (man and man.get("truck_files_digest_sha256") and man.get("zip_sha256")):
        errs.append("manifest lacks zip_sha256 / truck_files_digest_sha256")
    elif man["truck_files_digest_sha256"] != dg:
        errs.append("data digest %s != manifest %s" % (dg, man["truck_files_digest_sha256"]))
    from PIL import Image
    sizes = {}
    for fn in sorted(os.listdir(os.path.join(a.data, "images"))):
        sz = Image.open(os.path.join(a.data, "images", fn)).size
        sizes["%dx%d" % sz] = sizes.get("%dx%d" % sz, 0) + 1
    meta["data_image_sizes"] = sizes
    meta["preflight_errors"] = errs
    meta["preflight_ok"] = not errs
    os.makedirs(os.path.join(a.out, "_wrap"), exist_ok=True)
    with open(os.path.join(a.out, "_wrap", "meta_pre.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("preflight: HEAD=%s env=%s gpu=%s idle=%dMiB data=%s (%d files, sizes %s)" % (
        g["head"][:7], e["spec_hash"], gp["name"], gp["idle_used_MiB"], dg[:12], n, sizes))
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


def expected_split(data):
    """Same rule as official readColmapSceneInfo(eval=True, llffhold=8): sort COLMAP image names,
    idx % 8 == 0 -> test. Uses the official COLMAP reader (import only)."""
    sys.path.insert(0, REPO)
    from scene.colmap_loader import read_extrinsics_binary, read_extrinsics_text
    try:
        ext = read_extrinsics_binary(os.path.join(data, "sparse/0", "images.bin"))
    except Exception:
        ext = read_extrinsics_text(os.path.join(data, "sparse/0", "images.txt"))
    names = sorted(ext[k].name for k in ext)
    test = [n for i, n in enumerate(names) if i % LLFFHOLD == 0]
    train = [n for i, n in enumerate(names) if i % LLFFHOLD != 0]
    return names, test, train


def parse_cfg_args(path):
    txt = open(path).read().strip()
    node = ast.parse(txt, mode="eval").body
    assert isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Namespace"
    return txt, {kw.arg: ast.literal_eval(kw.value) for kw in node.keywords}


def tb_scalars(out):
    files = sorted(glob.glob(os.path.join(out, "events.out.tfevents.*")))
    if not files:
        return None, []
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
    ea = EventAccumulator(out, size_guidance={"scalars": 0, "images": 1, "histograms": 1, "tensors": 0})
    ea.Reload()
    return {t: [(e.step, e.value, e.wall_time) for e in ea.Scalars(t)] for t in ea.Tags()["scalars"]}, files


NUM = r"(nan|[-+]?inf|[-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)"


def parse_train_log(path):
    res = {"ema": [], "evals": [], "oom_lines": [], "last_progress_iter": None,
           "resolution_notice": None, "training_complete": False}
    if not os.path.exists(path):
        return res
    txt = open(path, errors="replace").read()
    seen = set()
    for m in re.finditer(r"(\d+)/(\d+) \[[^\]\r\n]*?Loss=" + NUM, txt):
        it = int(m.group(1))
        if it not in seen:
            seen.add(it)
            res["ema"].append((it, float(m.group(3))))
    for m in re.finditer(r"(\d+)/(\d+) \[", txt):
        res["last_progress_iter"] = int(m.group(1))
    # official prints torch tensors: "L1 tensor(0.05, device='cuda:0', dtype=torch.float64) PSNR tensor(25.1, ...)"
    for m in re.finditer(r"\[ITER (\d+)\] Evaluating (\w+): L1 (?:tensor\()?" + NUM + r"[^\n]*? PSNR (?:tensor\()?" + NUM, txt):
        res["evals"].append((int(m.group(1)), m.group(2), float(m.group(3)), float(m.group(4))))
    res["oom_lines"] = [l.strip() for l in re.split(r"[\r\n]", txt) if "out of memory" in l.lower()][:5]
    m = re.search(r"\[ INFO \] Encountered quite large input images[^\n]*", txt)
    res["resolution_notice"] = m.group(0).strip() if m else None
    res["training_complete"] = "Training complete." in txt
    return res


def vram(logdir, st, iter_wall):
    rows = []
    p = os.path.join(logdir, "vram.csv")
    if os.path.exists(p):
        with open(p) as f:
            for r in csv.DictReader(f):
                try:
                    ts = r["timestamp"].strip()      # "2026/11/15 19:03:58.584", host local time
                    ep = time.mktime(time.strptime(ts[:19], "%Y/%m/%d %H:%M:%S")) + float("0" + ts[19:])
                    rows.append((ep, int(r["memory_used_MiB"].strip()), int(r["util_gpu_pct"].strip())))
                except (ValueError, KeyError, TypeError):
                    pass
    res = {"n_samples": len(rows), "per_stage": {}}
    if not rows:
        return res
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
            if name == "train" and iter_wall:
                # nearest training iteration by TensorBoard wall_time (official per-iteration scalar)
                d["peak_near_iteration"] = min(iter_wall, key=lambda x: abs(x[1] - tt))[0]
        res["per_stage"][name] = d
    return res


def ply_count(path):
    with open(path, "rb") as f:
        if f.readline().strip() != b"ply":
            return None
        for _ in range(200):
            line = f.readline().decode("ascii", "replace").strip()
            if line.startswith("element vertex"):
                return int(line.split()[-1])
            if line == "end_header":
                break
    return None


def compare_images(out, method, test_names, dst):
    from PIL import Image
    rd = os.path.join(out, "test", method, "renders")
    gd = os.path.join(out, "test", method, "gt")
    files = sorted(os.listdir(rd))
    made = []
    for i in sorted({0, len(files) // 2, len(files) - 1}):
        r, g = Image.open(os.path.join(rd, files[i])), Image.open(os.path.join(gd, files[i]))
        canvas = Image.new("RGB", (r.width + g.width, max(r.height, g.height)))
        canvas.paste(r.convert("RGB"), (0, 0))
        canvas.paste(g.convert("RGB"), (r.width, 0))
        p = os.path.join(dst, "compare_%s_%s_render_vs_gt.png" % (files[i][:-4], stem(test_names[i])))
        canvas.save(p)
        made.append(os.path.relpath(p, out))
    return made


def check_render_dir(out, split, method, n):
    """exact file set 00000.png..; renders/gt same names + same image size."""
    from PIL import Image
    want = ["%05d.png" % i for i in range(n)]
    rd, gd = (os.path.join(out, split, method, x) for x in ("renders", "gt"))
    if not (os.path.isdir(rd) and os.path.isdir(gd)):
        return False, "missing dir"
    if sorted(os.listdir(rd)) != want or sorted(os.listdir(gd)) != want:
        return False, "file set mismatch (%d/%d vs %d)" % (len(os.listdir(rd)), len(os.listdir(gd)), n)
    for fn in (want[0], want[-1]):
        if Image.open(os.path.join(rd, fn)).size != Image.open(os.path.join(gd, fn)).size:
            return False, "size mismatch " + fn
    return True, "ok"


def cmd_post(a):
    W = os.path.join(a.out, "_wrap")
    os.makedirs(W, exist_ok=True)
    checks, notes, errors = {}, [], {}
    meta = read_json(os.path.join(W, "meta_pre.json"), {})
    tl, st, test, method, exp_iters, m, tm = {}, {}, [], None, None, {}, {}

    def section(name, fn):
        try:
            fn()
        except Exception:
            errors[name] = traceback.format_exc()[-2000:]
            checks.setdefault("section_ok_" + name, False)

    def s_basic():
        nonlocal st, exp_iters
        st = stages(a.logdir)
        meta["stages"] = st
        meta["torch_mem"] = {s: read_json(os.path.join(W, "%s_torch_mem.json" % s)) for s in ("train", "render", "metrics")}
        meta["argv"] = {s: v["argv"] for s, v in meta["torch_mem"].items() if v}
        ex = meta.get("extra_parsed") or {}
        exp_iters = ex.get("iterations", 30000)
        meta["expected_iterations"] = exp_iters
        txt, cfg = parse_cfg_args(os.path.join(a.out, "cfg_args"))
        meta["cfg_args"], meta["cfg_args_parsed"] = txt, cfg
        checks["cfg_args_match"] = (cfg.get("eval") is True
                                    and cfg.get("images") == "images" and cfg.get("depths") == ""
                                    and cfg.get("resolution") == ex.get("resolution", -1)
                                    # cfg_args holds ModelParams only (no test_iterations); the evaluation
                                    # schedule is verified exactly by official_evals_present (TB + log)
                                    and os.path.abspath(cfg.get("source_path", "")) == os.path.abspath(a.data)
                                    and os.path.abspath(cfg.get("model_path", "")) == os.path.abspath(a.out))

    def s_split():
        names, tst, trn = expected_split(a.data)
        test[:] = tst
        meta["split"] = {"rule": "official readColmapSceneInfo llffhold=8 (sorted names, idx%8==0)",
                         "n_images": len(names), "n_test": len(tst), "n_train": len(trn), "test_views": tst}
        cams = read_json(os.path.join(a.out, "cameras.json")) or []
        checks["split_matches_official_cameras_json"] = \
            [stem(c["img_name"]) for c in cams] == [stem(n) for n in tst + trn]
        split_txt = "\n".join(tst) + "\n"
        with open(os.path.join(a.logdir, "test_views.txt"), "w") as f:
            f.write(split_txt)
        if os.path.exists(a.split_ref):
            checks["split_identical_to_reference"] = open(a.split_ref).read() == split_txt
        elif checks["split_matches_official_cameras_json"]:
            tmp = a.split_ref + ".tmp.%d" % os.getpid()
            with open(tmp, "w") as f:
                f.write(split_txt)
            os.rename(tmp, a.split_ref)          # runs are serialised by the GPU flock
            checks["split_identical_to_reference"] = True
            notes.append("created split reference %s" % a.split_ref)
        else:
            checks["split_identical_to_reference"] = False

    def s_log():
        tl.update(parse_train_log(os.path.join(a.logdir, "train.log")))
        meta["train_log"] = {k: tl[k] for k in ("last_progress_iter", "resolution_notice",
                                                 "training_complete", "oom_lines", "evals")}
        with open(os.path.join(a.logdir, "loss_ema.csv"), "w") as f:
            f.write("iteration,ema_loss\n" + "".join("%d,%.7f\n" % r for r in tl["ema"]))
        with open(os.path.join(a.logdir, "eval.csv"), "w") as f:
            f.write("iteration,split,l1,psnr\n" + "".join("%d,%s,%r,%r\n" % r for r in tl["evals"]))
        checks["ema_loss_finite"] = bool(tl["ema"]) and all(math.isfinite(v) for _, v in tl["ema"])

    iter_wall = []

    def s_tb():
        sc, files = tb_scalars(a.out)
        meta["tensorboard_event_files"] = [os.path.relpath(p, a.out) for p in files]
        if not sc:
            checks["loss_curve_complete"] = False
            return
        want = list(range(1, exp_iters + 1))
        ok = True
        cols = {}
        for tag in ("train_loss_patches/l1_loss", "train_loss_patches/total_loss", "iter_time"):
            ev = sc.get(tag, [])
            steps = [s for s, _, _ in ev]
            ok &= steps == want and all(math.isfinite(v) for _, v, _ in ev)
            cols[tag] = {s: v for s, v, _ in ev}
        checks["loss_curve_complete"] = ok
        iter_wall[:] = [(s, w) for s, _, w in sc.get("train_loss_patches/l1_loss", [])]
        l1, tot, itt = (cols[t] for t in ("train_loss_patches/l1_loss", "train_loss_patches/total_loss", "iter_time"))
        with open(os.path.join(a.logdir, "loss.csv"), "w") as f:
            f.write("iteration,l1_loss,total_loss,iter_time_ms\n")
            for s in sorted(l1):
                f.write("%d,%.7g,%.7g,%.5g\n" % (s, l1[s], tot.get(s, float("nan")), itt.get(s, float("nan"))))
        test_iters = sorted({i for i in (meta.get("extra_parsed") or {}).get("test_iterations", DEFAULT_TEST_ITERS)
                             if 1 <= i <= exp_iters})
        ev_tags = ["test/loss_viewpoint - psnr", "test/loss_viewpoint - l1_loss",
                   "train/loss_viewpoint - psnr", "train/loss_viewpoint - l1_loss", "total_points"]
        ok_ev = all(sorted(s for s, _, _ in sc.get(t, [])) == test_iters for t in ev_tags)
        ok_ev &= sorted(set((i, sp) for i, sp, _, _ in tl.get("evals", []))) == \
            sorted((i, sp) for i in test_iters for sp in ("test", "train"))
        for t in ev_tags:
            ok_ev &= all(math.isfinite(v) for _, v, _ in sc.get(t, []))
        ok_ev &= all(v > 0 and v == int(v) for _, v, _ in sc.get("total_points", []))
        logv = {(i, sp): (l1v, pv) for i, sp, l1v, pv in tl.get("evals", [])}
        for (i, sp), (l1v, pv) in logv.items():
            tbp = {s: v for s, v, _ in sc.get(sp + "/loss_viewpoint - psnr", [])}.get(i)
            ok_ev &= tbp is not None and math.isfinite(pv) and abs(tbp - pv) <= 1e-3
        checks["official_evals_present"] = ok_ev
        tb_at = lambda t: {s: v for s, v, _ in sc.get(t, [])}
        tp, tps, tl1, rps, rl1 = (tb_at(t) for t in ("total_points", "test/loss_viewpoint - psnr",
                                  "test/loss_viewpoint - l1_loss", "train/loss_viewpoint - psnr",
                                  "train/loss_viewpoint - l1_loss"))
        with open(os.path.join(a.logdir, "eval_tb.csv"), "w") as f:   # official TB values at test iterations
            f.write("iteration,total_points,test_psnr,test_l1,train5_psnr,train5_l1\n")
            for it in test_iters:
                f.write("%d,%s,%r,%r,%r,%r\n" % (it, int(tp[it]) if it in tp else "", tps.get(it), tl1.get(it),
                                                  rps.get(it), rl1.get(it)))
        meta["tensorboard"] = {
            "n_loss_points": len(l1), "test_iterations": test_iters,
            "total_points": [(s, int(v)) for s, v, _ in sc.get("total_points", [])],
            "eval_scalars": {t: [(s, v) for s, v, _ in sc[t]] for t in sc if "loss_viewpoint" in t},
            "iter_time_ms_mean": (sum(itt.values()) / len(itt)) if itt else None,
            "iter_time_ms_sum_s": (sum(itt.values()) / 1000.0) if itt else None,
        }

    def s_mem():
        nonlocal tm
        meta["vram_nvidia_smi"] = v = vram(a.logdir, st, iter_wall)
        ps = v.get("per_stage", {})
        checks["vram_sampled"] = bool(ps) and all(
            d.get("bracketed") and d.get("n_samples", 0) > 0
            and d.get("max_gap_incl_boundaries_s") is not None
            and d["max_gap_incl_boundaries_s"] <= MAX_SAMPLE_GAP_S for d in ps.values())
        tm = meta["torch_mem"].get("train") or {}
        checks["torch_peak_recorded"] = bool(st) and all(
            ((meta["torch_mem"].get(s) or {}).get("torch") or {}).get("max_memory_reserved_bytes", 0) > 0 for s in st)

    def s_gauss():
        nonlocal method
        pcs = glob.glob(os.path.join(a.out, "point_cloud", "iteration_*", "point_cloud.ply"))
        pcs = sorted(pcs, key=lambda p: int(re.search(r"iteration_(\d+)", p).group(1)))
        meta["gaussians"] = {re.search(r"iteration_(\d+)", p).group(1): ply_count(p) for p in pcs}
        final_iter = int(re.search(r"iteration_(\d+)", pcs[-1]).group(1)) if pcs else None
        n = meta["gaussians"].get(str(final_iter))
        checks["final_ply_valid"] = final_iter == exp_iters and isinstance(n, int) and n > 0
        meta["final_iteration"] = final_iter
        method = "ours_%s" % final_iter if final_iter else None

    def s_metrics():
        nonlocal m
        nt, ntr = len(test), meta["split"]["n_train"]
        ok_t, why_t = check_render_dir(a.out, "test", method, nt)
        ok_r, why_r = check_render_dir(a.out, "train", method, ntr)
        checks["test_renders_exact"], checks["train_renders_exact"] = ok_t, ok_r
        if not (ok_t and ok_r):
            notes.append("renders: test %s / train %s" % (why_t, why_r))
        res = read_json(os.path.join(a.out, "results.json"))
        pv = read_json(os.path.join(a.out, "per_view.json"))
        m = (res or {}).get(method) or {}
        want = ["%05d.png" % i for i in range(nt)]
        ok = list((res or {}).keys()) == [method] and list((pv or {}).keys()) == [method]
        cons = {}
        for k in ("PSNR", "SSIM", "LPIPS"):
            vals = (pv or {}).get(method, {}).get(k, {})
            ok &= finite(m.get(k)) and sorted(vals) == want and all(finite(x) for x in vals.values())
            if vals and finite(m.get(k)):
                mean = sum(vals.values()) / len(vals)
                cons[k] = abs(mean - m[k])
                ok &= cons[k] <= 1e-4 * max(1.0, abs(m[k]))
        mlog = open(os.path.join(a.logdir, "metrics.log"), errors="replace").read() \
            if os.path.exists(os.path.join(a.logdir, "metrics.log")) else ""
        ok &= "Unable to compute metrics" not in mlog
        checks["results_json_valid"] = ok
        meta["metrics"] = {"method": method, "PSNR": m.get("PSNR"), "SSIM": m.get("SSIM"), "LPIPS": m.get("LPIPS"),
                           "aggregate_vs_per_view_mean_absdiff": cons,
                           "source": "official metrics.py results.json (test split only)",
                           "per_view_name_map": "per_view.json keys 00000.png.. = test_views in sorted order"}
        if ok_t:
            meta["compare_images"] = compare_images(a.out, method, test, W)

    for name, fn in (("basic", s_basic), ("split", s_split), ("log", s_log), ("tb", s_tb),
                     ("mem", s_mem), ("gauss", s_gauss), ("metrics", s_metrics)):
        section(name, fn)

    # ---- verdict ---------------------------------------------------------------------------
    checks["preflight_clean"] = meta.get("preflight_ok") is True and meta.get("preflight_errors") == []
    checks["pipeline_exit_zero"] = a.pipeline_exit == 0 and set(st) == {"train", "render", "metrics"} and \
        all(s["exit_code"] == 0 and s["tee_exit"] == 0 for s in st.values())
    checks["training_complete"] = bool(tl.get("training_complete"))
    meta["checks"], meta["notes"], meta["collector_errors"] = checks, notes, errors
    meta["all_checks_pass"] = all(checks.values()) and not errors
    failed = [s for s in ("train", "render", "metrics")
              if (meta.get("torch_mem", {}).get(s) or {}).get("status") not in (None, "ok")
              or st.get(s, {}).get("exit_code", 0) != 0]
    tr = (meta.get("torch_mem", {}).get(failed[0]) or {}) if failed else {}
    meta["failure"] = None if not failed else {
        "stage": failed[0], "stage_status": tr.get("status"), "is_oom": tr.get("is_oom"),
        "failing_iteration": tr.get("failing_iteration"), "last_progress_iter": tl.get("last_progress_iter"),
        "oom_lines": tl.get("oom_lines"), "exception_tail": (tr.get("exception") or "")[-3000:],
        "torch_at_failure": tr.get("torch")}
    if not failed and not checks.get("results_json_valid", True):
        meta["failure"] = {"stage": "metrics", "stage_status": "invalid results (metrics.py swallows errors)"}
    dp = os.path.join(a.data, "sparse/0/points3D.ply")
    if os.path.exists(dp):
        meta["derived_points3D_ply_sha256"] = hashlib.sha256(open(dp, "rb").read()).hexdigest()
    meta["end_iso"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    meta["pipeline_exit"] = a.pipeline_exit

    v = meta.get("vram_nvidia_smi", {}).get("per_stage", {})
    summary = {
        "run": a.run, "all_checks_pass": meta["all_checks_pass"],
        "failed_checks": [k for k, ok in checks.items() if not ok], "collector_errors": list(errors),
        "iterations": exp_iters, "extra_train_args": meta.get("extra_train_args"),
        "PSNR": m.get("PSNR"), "SSIM": m.get("SSIM"), "LPIPS": m.get("LPIPS"),
        "train_wall_s": st.get("train", {}).get("wall_s"), "render_wall_s": st.get("render", {}).get("wall_s"),
        "metrics_wall_s": st.get("metrics", {}).get("wall_s"),
        "vram_peak_nvidia_smi_MiB": {s: d.get("peak_MiB") for s, d in v.items()},
        "vram_train_peak_near_iteration": v.get("train", {}).get("peak_near_iteration"),
        "vram_idle_baseline_MiB": meta.get("gpu", {}).get("idle_used_MiB"),
        "torch_max_allocated_MiB": {s: ((meta["torch_mem"].get(s) or {}).get("torch") or {}).get("max_memory_allocated_MiB")
                                    for s in ("train", "render", "metrics")} if "torch_mem" in meta else None,
        "torch_max_reserved_MiB": {s: ((meta["torch_mem"].get(s) or {}).get("torch") or {}).get("max_memory_reserved_MiB")
                                   for s in ("train", "render", "metrics")} if "torch_mem" in meta else None,
        "final_gaussians": meta.get("gaussians", {}).get(str(meta.get("final_iteration"))),
        "test_evals_from_log": tl.get("evals"), "n_test_views": len(test),
        "failure": meta["failure"],
    }
    for name, obj in (("run_meta.json", meta), ("summary.json", summary)):
        with open(os.path.join(a.logdir, name), "w") as f:
            json.dump(obj, f, indent=2)
        shutil.copy(os.path.join(a.logdir, name), os.path.join(W, name))
    print(json.dumps(summary, indent=2))
    sys.exit(0 if meta["all_checks_pass"] else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["pre", "post"])
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--logdir", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--sample-ms", type=int, default=500)
    ap.add_argument("--extra-json", default="[]")
    ap.add_argument("--split-ref")
    ap.add_argument("--pipeline-exit", type=int)
    a = ap.parse_args()
    cmd_pre(a) if a.mode == "pre" else cmd_post(a)


if __name__ == "__main__":
    main()
