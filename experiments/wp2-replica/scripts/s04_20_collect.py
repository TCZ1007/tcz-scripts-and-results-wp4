#!/usr/bin/env python
"""WP2 v2 run collector (EXPERIMENT_PLAN §3.1, §3.2, §3.5, §3.6, §7.3, §8.1; s04, 2026-12-02). Called by s04_10_run.sh.
  paths        --run R --attempt N                      print run dir and log dir (relative to the workspace)
  sampler-argv --slot S                                 NUL-separated nvidia-smi argv (physical GPU of the slot, checked)
  pre          --run R --attempt N --slot S             preflight checks + run_meta.json (pre part) + train argv file
  slim         --run R --attempt N                      slim.ckpt = {step, pipeline} of the final checkpoint (plan §3.6)
  drop-full    --run R --attempt N                      delete the full checkpoint(s) after the evaluator loaded slim.ckpt
  post         --run R --attempt N --slot S --pipeline-exit E    post checks, status.json, run_meta.json completed
  set-reference --run R --attempt N                     copy the run's config.yml to outputs/reference/ (s05, once)
Every check failure is written into status.json with a failure category (OOM, data_load, nan, check, eval, other) that the
queue uses for the retry rule (plan §8.5). cwd must be the workspace root; stdin /dev/null.
"""
import argparse
import glob
import json
import math
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_runs as R  # noqa: E402

NS_REPO = os.path.join(V.VAMR, "nerfstudio", "nerfstudio")
GSPLAT_COMPILE_PATTERN = "gsplat: Setting up CUDA"           # SP:gsplat/cuda/_backend.py cold build message (fact F8)
RUN_GATE_FREE_GB = 30.0                                      # plan §8.4 running gate
TB_TOTAL = "Train Total (time)"
TB_LOSS = "Train Loss"
TB_GC = "Train Metrics Dict/gaussian_count"


def sh(cmd, cwd=None):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       stdin=subprocess.DEVNULL, universal_newlines=True)
    return r.returncode, r.stdout


def git_state():
    rc1, head = sh(["git", "-C", NS_REPO, "rev-parse", "HEAD"])
    rc2, por = sh(["git", "-C", NS_REPO, "status", "--porcelain"])
    return {"head": head.strip(), "porcelain_lines": len([x for x in por.splitlines() if x.strip()]), "rc": [rc1, rc2]}


def gpu_info(phys):
    rc, out = sh(["nvidia-smi", "-i", str(phys), "--query-gpu=index,uuid,name,memory.total,driver_version",
                  "--format=csv,noheader"])
    rc2, apps = sh(["nvidia-smi", "-i", str(phys), "--query-compute-apps=pid,process_name,used_memory",
                    "--format=csv,noheader"])
    parts = [p.strip() for p in out.strip().split(",")] if rc == 0 else []
    return {"rc": rc, "raw": out.strip(), "index": parts[0] if parts else None, "uuid": parts[1] if len(parts) > 1 else None,
            "name": parts[2] if len(parts) > 2 else None, "compute_apps": [a for a in apps.strip().splitlines() if a.strip()],
            "apps_rc": rc2}


def free_gb(path):
    return shutil.disk_usage(path).free / 1e9


def latest_attempt_ok(spec):
    for att in reversed(R.attempts(spec)):
        st = os.path.join(R.run_dir(spec, att), "status.json")
        if os.path.exists(st) and V.read_json(st).get("ok") is True:
            return att
    return None


def cond_check_record(cond_rel):
    return os.path.join(V.WS, "logs", "data", "cond_checks", R.host_key(), os.path.basename(cond_rel) + ".json")


def realized(cond_dir):
    ps = V.read_json(os.path.join(cond_dir, "pert_stats.json"))
    return {k: {"request": v.get("request"), "l_hat": v.get("l_hat")} for k, v in ps.get("components", {}).items()}, ps


# ===================================================================================== pre
def cmd_pre(a):
    R.require_ws_and_devnull()
    spec = R.parse_run_id(a.run)
    host = R.host_key()
    rdir, ldir = R.run_dir(spec, a.attempt), R.log_dir(spec, a.attempt)
    errs = []
    errs += R.slot_violations(a.slot, host)
    if spec["role"] in R.ROLE_HOST and R.ROLE_HOST[spec["role"]] != host:
        errs.append("role %s must run on %s" % (spec["role"], R.ROLE_HOST[spec["role"]]))
    phys = R.SLOTS.get(a.slot, {}).get("phys")
    cvd = os.environ.get("CUDA_VISIBLE_DEVICES")
    if cvd != str(phys):
        errs.append("CUDA_VISIBLE_DEVICES=%r != physical GPU %r of slot %s" % (cvd, phys, a.slot))
    ted = os.environ.get("TORCH_EXTENSIONS_DIR")
    if ted != R.jit_dir(a.slot):
        errs.append("TORCH_EXTENSIONS_DIR=%r != %s (plan §3.5)" % (ted, R.jit_dir(a.slot)))
    jit = V.read_json(R.jit_record(a.slot)) if os.path.exists(R.jit_record(a.slot)) else None
    if not jit or not jit.get("ok"):
        errs.append("no successful JIT cold-compile record for slot %s (s05 step)" % a.slot)
    S = V.load_scene(spec["scene"])
    N = V.load_norm(spec["scene"], S)
    cond = os.path.join(V.WS, spec["cond_rel"])
    man_p = os.path.join(cond, "CONDITION_MANIFEST.json")
    if not os.path.exists(man_p):
        raise SystemExit("REFUSED: condition %s missing (queue make stage)" % spec["cond_rel"])
    man = V.read_json(man_p)
    man_sha = V.sha256_file(man_p)
    if man.get("selftest") or man.get("hooks"):
        errs.append("condition is a selftest / negative-control condition")
    if man.get("name") != spec["cond_name"]:
        errs.append("manifest name %r != %r" % (man.get("name"), spec["cond_name"]))
    ccr = cond_check_record(spec["cond_rel"])
    cc = V.read_json(ccr) if os.path.exists(ccr) else None
    if not cc or not cc.get("ok") or cc.get("manifest_sha256") != man_sha:
        errs.append("no passing condition check (s03_70) for the current manifest on this host: %s" % ccr)
    ih, ih_rec = V.input_hash(cond, spec["arm"], spec["k"], spec["k"])
    argv = R.train_argv(spec, a.attempt, N["scale"])
    errs += R.argv_violations(argv, spec, a.attempt, N["scale"])
    partner = None
    if spec["arm"] == "so3" and not spec["is_clean"] and spec["role"] == "main":
        if host != "va":
            errs.append("so3 pair runs only on va (plan §8.1)")
        pspec = R.make_spec(spec["scene"], spec["comps"], spec["k"], "fixed")
        patt = latest_attempt_ok(pspec)
        if patt is None:
            errs.append("fixed partner %s has no successful attempt (plan §7.3)" % pspec["run_id"])
        else:
            pm = V.read_json(os.path.join(R.run_dir(pspec, patt), "run_meta.json"))
            pv = R.pair_input_violations(pm["input_hash_record"], ih_rec, pm["host_key"], host)
            same = not pv
            partner = {"run_id": pspec["run_id"], "attempt": patt, "input_files_identical": same,
                       "input_hash_fixed": pm["input_hash"], "violations": pv}
            errs += pv
    if spec["arm"] == "fixed" and spec["pose_kind"] and spec["role"] == "main" and len(spec["kinds"]) == 1 and host != "va":
        lv = V.load_levels(spec["scene"])["kinds"][spec["kinds"][0]]["levels"]
        if float(spec["comps"][0][1]) in [float(x) for x in lv] and spec["k"] in (0, 1):
            errs.append("fixed partners of so3 pairs (coarse pose-kind runs k 0/1) run only on va (plan §8.1)")
    if spec["is_clean"] and spec["role"] == "main" and host != "va":
        errs.append("calibration clean refs run only on va (plan §8.1)")
    gi = gpu_info(phys)
    if gi["compute_apps"]:
        errs.append("GPU %s busy: %s" % (phys, gi["compute_apps"]))
    if host == "va" and str(gi.get("index")) not in ("6", "7"):
        errs.append("va physical GPU index %r not 6/7" % gi.get("index"))
    fg = free_gb(V.WS)
    if fg < RUN_GATE_FREE_GB:
        errs.append("free disk %.1f GB < %.0f GB (plan §8.4 running gate)" % (fg, RUN_GATE_FREE_GB))
    gs = git_state()
    if gs["head"] != R.NS_COMMIT or gs["porcelain_lines"] != 0:
        errs.append("nerfstudio repo not at %s or not clean: %s" % (R.NS_COMMIT, gs))
    rc, freeze = sh([sys.executable, "-m", "pip", "freeze"])
    locks = sorted(glob.glob(os.path.join(V.WS, "logs", "env", "s00_lock_nerfstudio_wp2_*_%s.txt" % host)))
    lock_sha = {os.path.basename(p): V.sha256_file(p) for p in locks}
    if len(lock_sha) != 3:
        errs.append("env lock files (s00) missing: %s" % sorted(lock_sha))
    real, pstats = realized(cond)
    meta = {"run_id": spec["run_id"], "attempt": a.attempt, "spec": spec, "host_key": host, "hostname": V.host(),
            "slot": a.slot, "cuda_visible_devices": cvd, "physical_gpu": phys, "gpu": gi,
            "torch_extensions_dir": ted, "jit_record": jit, "condition": {
                "dir": spec["cond_rel"], "manifest_sha256": man_sha, "generated_on_host": man.get("host"),
                "generator_sha256": man.get("generator_sha256"), "check_record": os.path.relpath(ccr, V.WS),
                "check_record_sha256": V.sha256_file(ccr) if os.path.exists(ccr) else None},
            "levels_requested": {c[0]: c[1] for c in spec["comps"]}, "levels_realized": real,
            "pert_stats": pstats, "input_hash": ih, "input_hash_record": ih_rec, "seeds": spec["seeds"],
            "argv": argv, "scale": N["scale"], "norm_json_sha256": V.sha256_file(V.P(spec["scene"], "norm.json")),
            "split_lock_sha256": S["split_lock_sha256"], "scripts_sha256": V.script_hashes(),
            "nerfstudio_git_before": gs, "env_lock_sha256": lock_sha,
            "pip_freeze_live_sha256": V.sha256_bytes(freeze.encode()) if rc == 0 else None,
            "env": {"CONDA_DEFAULT_ENV": os.environ.get("CONDA_DEFAULT_ENV"), "python": sys.executable,
                    # S05-9 (O14): thread pools and node-local nerfstudio output of this run (environment only)
                    "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS"), "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS"),
                    "OPENBLAS_NUM_THREADS": os.environ.get("OPENBLAS_NUM_THREADS"),
                    "V2_THREAD_LIMIT": os.environ.get("V2_THREAD_LIMIT"), "V2_LOCAL_NS_DIR": os.environ.get("V2_LOCAL_NS_DIR")},
            "free_disk_gb_before": round(fg, 1), "partner": partner, "pre_errors": errs, "pre_time": V.now_iso()}
    os.makedirs(rdir, exist_ok=True)
    V.write_json(os.path.join(rdir, "run_meta.json"), meta)
    with open(os.path.join(ldir, "train_argv.nul"), "wb") as f:
        f.write(b"\0".join(x.encode() for x in argv) + b"\0")
    if errs:
        print("PRE FAILED:\n  " + "\n  ".join(errs))
        sys.exit(3)
    print("PRE OK %s input_hash=%s" % (spec["run_id"], ih))


# ===================================================================================== slim / drop
def ckpts(spec, att):
    return sorted(glob.glob(os.path.join(R.ns_run_dir(spec, att), "nerfstudio_models", "step-*.ckpt")))


def cmd_slim(a):
    R.require_ws_and_devnull()
    import torch
    spec = R.parse_run_id(a.run)
    rdir = R.run_dir(spec, a.attempt)
    cks = ckpts(spec, a.attempt)
    if not cks:
        raise SystemExit("no checkpoint")
    final = cks[-1]
    st = torch.load(final, map_location="cpu")
    if int(st["step"]) != spec["max_iters"] - 1:
        raise SystemExit("final checkpoint step %s != %d" % (st["step"], spec["max_iters"] - 1))
    nonfin = [k for k, v in st["pipeline"].items() if hasattr(v, "dtype") and v.dtype.is_floating_point and
              not bool(torch.isfinite(v).all())]
    out = os.path.join(rdir, "slim.ckpt")
    if os.path.exists(out):
        raise SystemExit("slim.ckpt exists")
    torch.save({"step": st["step"], "pipeline": st["pipeline"]}, out)
    n_g = int(st["pipeline"]["_model.gauss_params.means"].shape[0]) if "_model.gauss_params.means" in st["pipeline"] else None
    rec = {"full": [{"path": os.path.relpath(c, V.WS), "sha256": V.sha256_file(c), "bytes": os.path.getsize(c)} for c in cks],
           "slim": {"path": os.path.relpath(out, V.WS), "sha256": V.sha256_file(out), "bytes": os.path.getsize(out)},
           "step": int(st["step"]), "n_gaussians": n_g, "nonfinite_param_keys": nonfin, "created": V.now_iso()}
    V.write_json(os.path.join(rdir, "checkpoints.json"), rec)
    print("SLIM OK step=%d gaussians=%s nonfinite=%s" % (rec["step"], n_g, nonfin))
    sys.exit(0 if not nonfin else 4)


def cmd_drop_full(a):
    R.require_ws_and_devnull()
    spec = R.parse_run_id(a.run)
    rdir = R.run_dir(spec, a.attempt)
    er = V.read_json(os.path.join(rdir, "eval", "eval_record.json"))
    rec = V.read_json(os.path.join(rdir, "checkpoints.json"))
    if not er.get("ok") or er.get("slim_sha256") != rec["slim"]["sha256"]:
        raise SystemExit("evaluator did not load slim.ckpt successfully; full checkpoint kept")
    for c in ckpts(spec, a.attempt):
        os.remove(c)
    rec["full_deleted"] = V.now_iso()
    V.write_json(os.path.join(rdir, "checkpoints.json"), rec)
    print("FULL CHECKPOINT DELETED")


# ===================================================================================== post
def tb_scalars(run_dir):
    files = sorted(glob.glob(os.path.join(run_dir, "events.out.tfevents.*")))
    if not files:
        return None
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
    ea = EventAccumulator(run_dir, size_guidance={"scalars": 0, "images": 1, "histograms": 1, "tensors": 1})
    ea.Reload()
    return {t: [(e.step, e.value, e.wall_time) for e in ea.Scalars(t)] for t in ea.Tags()["scalars"]}


def vram_summary(ldir, phys):
    """vram.csv rows: timestamp, index, uuid, memory.used [MiB], utilization.gpu [%] (R.VRAM_FIELDS)"""
    p = os.path.join(ldir, "vram.csv")
    rows, bad, idx = [], 0, set()
    if os.path.exists(p):
        for line in open(p):
            parts = [x.strip() for x in line.split(",")]
            if len(parts) != 5:
                bad += 1
                continue
            try:
                rows.append(int(parts[3]))
                idx.add(parts[1])
            except ValueError:
                bad += 1
    return {"n_samples": len(rows), "peak_MiB": max(rows) if rows else None, "indices_seen": sorted(idx),
            "only_physical_index": idx == {str(phys)}, "n_unparsed": bad}


def stage_table(ldir):
    p = os.path.join(ldir, "stages.tsv")
    out = {}
    if os.path.exists(p):
        for line in open(p).read().splitlines()[1:]:
            f = line.split("\t")
            if len(f) >= 4:
                out[f[0]] = {"start": float(f[1]), "end": float(f[2]), "exit": int(f[3]),
                             "wall_s": round(float(f[2]) - float(f[1]), 1)}
    return out


IMPORT_CLI_ERRORS = ("ModuleNotFoundError", "ImportError", "usage:", "error: unrecognized", "SyntaxError")
DATA_ERRORS = ("FileNotFoundError", "dataparser", "transforms.json", "PIL", "UnidentifiedImageError", "OSError",
               "_load_3D_points", "datamanager")


def classify(stages, tstats, tb, checks_failed):
    """plan §8.5 categories: check (pre/post checks), OOM, nan, data_load (dataset/dataparser/datamanager errors, or a
    failure before the first training step), eval, other"""
    pre = stages.get("pre")
    if pre is None or pre["exit"] != 0:
        return "check"
    tr = stages.get("train")
    if tr is None or tr["exit"] != 0:
        if tstats and tstats.get("is_oom"):
            return "OOM"
        txt = (tstats or {}).get("exception") or ""
        if "nan" in txt.lower() or (tb and any(not math.isfinite(v) for _, v, _ in tb.get(TB_LOSS, []))):
            return "nan"
        if any(x in txt for x in IMPORT_CLI_ERRORS):
            return "other"
        if any(x in txt for x in DATA_ERRORS) or (tstats and tstats.get("failing_step") is None):
            return "data_load"
        return "other"
    if tb and any(not math.isfinite(v) for _, v, _ in tb.get(TB_LOSS, [])):
        return "nan"
    rs = stages.get("ns_restore")                         # S05-9: node-local nerfstudio tree not restored (infrastructure)
    if rs is not None and rs["exit"] != 0:
        return "other"
    ev = stages.get("eval")
    if ev is None or ev["exit"] != 0:
        return "eval"
    if checks_failed:
        return "check"
    return None


def cmd_post(a):
    R.require_ws_and_devnull()
    spec = R.parse_run_id(a.run)
    host = R.host_key()
    rdir, ldir = R.run_dir(spec, a.attempt), R.log_dir(spec, a.attempt)
    if not os.path.exists(os.path.join(rdir, "run_meta.json")):           # pre stopped before writing the record
        status = {"run_id": spec["run_id"], "attempt": a.attempt, "ok": False, "failure_category": "check",
                  "failed_checks": ["pre_incomplete"], "pipeline_exit": a.pipeline_exit, "host_key": host, "slot": a.slot,
                  "time": V.now_iso()}
        os.makedirs(rdir, exist_ok=True)
        V.write_json(os.path.join(rdir, "status.json"), status)
        print(json.dumps(status, indent=1))
        sys.exit(5)
    meta = V.read_json(os.path.join(rdir, "run_meta.json"))
    checks, info = {}, {}
    phys = R.SLOTS[a.slot]["phys"]
    stages = stage_table(ldir)
    rs = stages.get("ns_restore")                         # S05-9: the nerfstudio tree is not in place -> nothing under ns/
    if rs is not None and rs["exit"] != 0:                # is read; the failure is infrastructure ('other', retried once)
        tr = stages.get("train")
        cat = "other"
        if tr is None or tr["exit"] != 0:                 # training failed too: its own category (OOM/nan/data_load/…)
            tp = os.path.join(ldir, "train_torch_mem.json")   # from the logs only, never from ns/
            cat = classify(stages, V.read_json(tp) if os.path.exists(tp) else None, None, [])
        status = {"run_id": spec["run_id"], "attempt": a.attempt, "ok": False, "failure_category": cat,
                  "failed_checks": ["ns_restore"], "pipeline_exit": a.pipeline_exit, "host_key": host, "slot": a.slot,
                  "time": V.now_iso()}
        V.write_json(os.path.join(rdir, "status.json"), status)
        print(json.dumps(status, indent=1))
        sys.exit(5)
    info["stages"] = stages
    tstats = V.read_json(os.path.join(ldir, "train_torch_mem.json")) if os.path.exists(os.path.join(ldir, "train_torch_mem.json")) else None
    info["train_torch"] = tstats
    trainlog = open(os.path.join(ldir, "train.log"), errors="replace").read() if os.path.exists(os.path.join(ldir, "train.log")) else ""
    checks["training_finished_banner"] = "Training Finished" in trainlog
    # JIT cache hit (plan §3.5)
    so = os.path.join(R.jit_dir(a.slot), "gsplat_cuda", "gsplat_cuda.so")
    jit = meta.get("jit_record") or {}
    info["jit"] = {"so_sha256": V.sha256_file(so) if os.path.exists(so) else None, "record_sha256": jit.get("so_sha256"),
                   "so_mtime_ns": os.stat(so).st_mtime_ns if os.path.exists(so) else None,
                   "record_mtime_ns": jit.get("so_mtime_ns"), "compile_message_in_log": GSPLAT_COMPILE_PATTERN in trainlog}
    checks["jit_cache_hit"] = (info["jit"]["so_sha256"] is not None and info["jit"]["so_sha256"] == jit.get("so_sha256")
                               and info["jit"]["so_mtime_ns"] == jit.get("so_mtime_ns")
                               and not info["jit"]["compile_message_in_log"])
    # config whitelist + seeds (plan §3.1/§3.2, C06v2)
    cfgp = R.config_path(spec, a.attempt)
    if os.path.exists(cfgp):
        cfg = R.load_config_yaml(cfgp)
        ref = R.load_config_yaml(R.REFERENCE_CONFIG) if os.path.exists(R.REFERENCE_CONFIG) else None
        bad, diff = R.config_violations(cfg, spec, a.attempt, meta["scale"], ref)
        if ref is None and spec["role"] in ("main", "xhost"):
            bad.append("reference config %s missing (set in s05 from the va timing run)" % R.REFERENCE_CONFIG)
        info["config"] = {"sha256": V.sha256_file(cfgp), "violations": bad, "diff_vs_reference": diff,
                          "reference_sha256": V.sha256_file(R.REFERENCE_CONFIG) if ref is not None else None}
        checks["config_whitelist_and_seeds"] = not bad
        dpt = os.path.join(R.ns_run_dir(spec, a.attempt), "dataparser_transforms.json")
        info["dataparser_transforms_sha256"] = V.sha256_file(dpt) if os.path.exists(dpt) else None
        checks["dataparser_transforms_present"] = info["dataparser_transforms_sha256"] is not None
        if meta.get("partner"):
            pspec = R.parse_run_id(meta["partner"]["run_id"])
            pc = R.load_config_yaml(R.config_path(pspec, meta["partner"]["attempt"]))
            pbad, pdiff = R.pair_config_violations(cfg, pc)
            info["pair_config"] = {"violations": pbad, "diff": pdiff}
            checks["pair_only_arm_differs"] = not pbad and meta["partner"]["input_files_identical"]
    else:
        checks["config_whitelist_and_seeds"] = False
    # inputs unchanged during the run
    cond = os.path.join(V.WS, spec["cond_rel"])
    ih, _ = V.input_hash(cond, spec["arm"], spec["k"], spec["k"])
    checks["input_hash_unchanged"] = ih == meta["input_hash"]
    checks["condition_manifest_unchanged"] = V.sha256_file(os.path.join(cond, "CONDITION_MANIFEST.json")) == \
        meta["condition"]["manifest_sha256"]
    gs = git_state()
    info["nerfstudio_git_after"] = gs
    checks["nerfstudio_clean_after"] = gs["head"] == R.NS_COMMIT and gs["porcelain_lines"] == 0
    # VRAM sampler on the physical GPU (CLAUDE.md va rule)
    vs = vram_summary(ldir, phys)
    info["vram"] = vs
    checks["vram_sampled_physical_gpu"] = vs["n_samples"] > 0 and vs["only_physical_index"]
    # TB
    tb = tb_scalars(R.ns_run_dir(spec, a.attempt))
    if tb:
        info["tb_train_total_s"] = tb[TB_TOTAL][-1][1] if tb.get(TB_TOTAL) else None
        info["tb_last_gaussian_count"] = tb[TB_GC][-1][1] if tb.get(TB_GC) else None
        info["tb_camera_opt_last"] = {t.split("/")[-1]: v[-1][1] for t, v in tb.items() if "camera_opt" in t and v}
        info["tb_loss_finite"] = all(math.isfinite(v) for _, v, _ in tb.get(TB_LOSS, []))
        info["tb_eval_tags"] = sorted(t for t in tb if t.startswith("Eval"))
    checks["tb_present_and_loss_finite"] = bool(tb) and info.get("tb_loss_finite") is True
    checks["tb_train_total_present"] = info.get("tb_train_total_s") is not None
    if spec["arm"] == "so3":
        checks["tb_camera_opt_stats_present"] = len(info.get("tb_camera_opt_last") or {}) >= 4
    # slim + eval + sealed (existence only)
    ck = os.path.join(rdir, "checkpoints.json")
    ckr = V.read_json(ck) if os.path.exists(ck) else {}
    info["checkpoints"] = ckr
    checks["slim_present_full_deleted"] = bool(ckr.get("full_deleted")) and os.path.exists(os.path.join(rdir, "slim.ckpt")) \
        and not ckpts(spec, a.attempt) and V.sha256_file(os.path.join(rdir, "slim.ckpt")) == ckr["slim"]["sha256"]
    erp = os.path.join(rdir, "eval", "eval_record.json")
    er = V.read_json(erp) if os.path.exists(erp) else {}
    checks["eval_ok"] = er.get("ok") is True
    sealed_names = [os.path.relpath(p, R.SEALED) for p in (er.get("sealed_sha256") or {})]
    ex = R.sealed_exists(rdir, sealed_names) if sealed_names else {}
    checks["sealed_files_exist"] = bool(ex) and all(ex.values()) and len(ex) == 11
    info["n_gaussians"] = er.get("n_gaussians")
    info["trajectory"] = er.get("trajectory")
    info["free_disk_gb_after"] = round(free_gb(V.WS), 1)
    failed = sorted(k for k, v in checks.items() if v is not True)
    cat = classify(stages, tstats, tb, failed)
    if a.pipeline_exit != 0 and cat is None:
        cat = "other"
    ok = a.pipeline_exit == 0 and not failed and cat is None and not meta.get("pre_errors")
    status = {"run_id": spec["run_id"], "attempt": a.attempt, "ok": ok, "failure_category": None if ok else (cat or "check"),
              "failed_checks": failed, "pipeline_exit": a.pipeline_exit, "host_key": host, "slot": a.slot,
              "train_wall_s": (stages.get("train") or {}).get("wall_s"), "time": V.now_iso()}
    meta.update(post=info, post_checks=checks, status=status)
    V.write_json(os.path.join(rdir, "run_meta.json"), meta)
    V.write_json(os.path.join(rdir, "status.json"), status)
    print(json.dumps(status, indent=1))
    sys.exit(0 if ok else 5)


def cmd_set_reference(a):
    spec = R.parse_run_id(a.run)
    st = V.read_json(os.path.join(R.run_dir(spec, a.attempt), "status.json"))
    if not st.get("ok") or spec["role"].startswith("smoke") or spec["arm"] != "fixed" or not spec["is_clean"] or spec["k"] != 0:
        raise SystemExit("reference must be a successful full-length fixed clean seed-0 run")
    if os.path.exists(R.REFERENCE_CONFIG):
        raise SystemExit("reference config exists")
    os.makedirs(R.REFERENCE_DIR, exist_ok=True)
    shutil.copyfile(R.config_path(spec, a.attempt), R.REFERENCE_CONFIG)
    os.chmod(R.REFERENCE_CONFIG, 0o444)
    V.write_json(os.path.join(R.REFERENCE_DIR, "reference_record.json"),
                 {"run_id": spec["run_id"], "attempt": a.attempt, "sha256": V.sha256_file(R.REFERENCE_CONFIG),
                  "host": V.host(), "created": V.now_iso()}, readonly=True)
    print("REFERENCE SET")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("paths", "pre", "slim", "drop-full", "post", "set-reference"):
        p = sub.add_parser(name)
        p.add_argument("--run", required=True)
        p.add_argument("--attempt", type=int, required=True)
        if name in ("pre", "post"):
            p.add_argument("--slot", required=True)
        if name == "post":
            p.add_argument("--pipeline-exit", type=int, required=True)
    p = sub.add_parser("sampler-argv")
    p.add_argument("--slot", required=True)
    a = ap.parse_args()
    if a.cmd == "paths":
        spec = R.parse_run_id(a.run)
        print(os.path.relpath(R.run_dir(spec, a.attempt), V.WS))
        print(os.path.relpath(R.log_dir(spec, a.attempt), V.WS))
    elif a.cmd == "sampler-argv":
        argv = R.vram_sampler_argv(a.slot)
        bad = R.sampler_violations(argv, a.slot) + R.slot_violations(a.slot, R.host_key())
        if bad:
            raise SystemExit("REFUSED sampler: %s" % bad)
        sys.stdout.write("\0".join(argv) + "\0")
    else:
        {"pre": cmd_pre, "slim": cmd_slim, "drop-full": cmd_drop_full, "post": cmd_post,
         "set-reference": cmd_set_reference}[a.cmd](a)


if __name__ == "__main__":
    main()
