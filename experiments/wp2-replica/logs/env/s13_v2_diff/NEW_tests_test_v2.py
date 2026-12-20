#!/usr/bin/env python
"""wp2-replica s13 (2026-12-07): offline tests and negative controls of plan revision V2 (refine-logs/EXPERIMENT_PLAN_V2.md
§3-§6, §8). CPU only (CUDA hidden), synthetic workspaces under the system temp folder; the real workspace is only read
(data/<scene>/levels*.json, split/views, report_val_frozen/onset_collapse.csv).
  python scripts/tests/test_v2.py [--out FILE]      exit 0 iff every test passes and every negative control is detected
Tests: v01 level table + rule recompute + lock (negatives: changed table value, changed levels_v2.json byte, wrong values
under a matching lock); v02 C5 whitelist matrix (V2 levels fixed k 0/1 only; ctl_v2 only clean k0 fixed; so3 / k2 /
non-table levels refused); v03 run lists (s14 = 60, s14_ctl = 2, s05 still 164) and the ctl gate (missing / not ok /
changed metrics -> refused); v04 static-queue simulation of the 62 V2 runs (controls first; failing control -> s14 refused;
passing control -> 60 ok); v05 V2 freeze -> lock -> open -> extract -> test tables chain (refusals before each step,
coarse report folders never written, tampered copy detected, V2 sealed read refused before the V2 opening while the
coarse read stays allowed); v06 sealed scan (deployed scripts clean; traversal / sealed read / sealed path added to a V2
script detected); v07 control tolerance rule (range branch, SSIM-only shift, boundary).
s13 code review fixes (C1-C3): gate record negatives (one scene not ok, truncated file list, other calibration, control
attempt no longer final), coarse s04_60_report CLI refused with V2 runs present, pre-existing coarse report folders
byte-unchanged, run-set / run-list negatives, open-v2 after val_frozen_v2 changed, stale test_opened_v2, ctl_v2 and
unrecognised-path sealed reads, path names with '/', extract-v2 after the lock / outside a host workspace, V2 val tables not
rewritten after the freeze.
"""
import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_queue as Q  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402

TESTS = []
NEG = []                                              # (test, negative control, detected)
PY = sys.executable


def test(fn):
    TESTS.append(fn)
    return fn


def neg(name, detected):
    NEG.append((name, bool(detected)))
    assert detected, "negative control not detected: %s" % name


def refused(fn, exc=(ValueError,)):
    try:
        fn()
    except exc:
        return True
    return False


def run_py(args, ws=None):
    cmd = [PY] + args + (["--ws", ws] if ws else [])
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                          stdin=subprocess.DEVNULL)


# ======================================================================================== v01 levels
@test
def v01_levels_table_rule_and_lock():
    import s13_10_levels_v2 as LV
    T = V.REPLICA_LEVELS_V2
    assert sorted(T) == sorted(V.REPLICA_KINDS) and sum(len(v) for v in T.values()) == 15
    for kind, lv in T.items():
        assert list(lv) == sorted(lv) and len(set(lv)) == len(lv) and not set(lv) & set(V.REPLICA_LEVELS[kind]), kind
        assert all(V.round3(x) == x for x in lv), kind
    kinds, inputs = LV.compute()
    assert LV.gate_table(kinds) == [], LV.gate_table(kinds)
    assert {k: kinds[k]["u"] for k in kinds} == {"pose_rot": 1, "pose_trans": 1, "blur": 3, "exposure": 2}
    for sc in R.SCENE_SHORT:                              # the written, locked files equal the table
        L = V.load_levels_v2(sc)
        assert {k: L["kinds"][k]["levels"] for k in V.REPLICA_KINDS} == {k: list(T[k]) for k in V.REPLICA_KINDS}
        assert L["inputs_sha256"] == inputs
    r = run_py([os.path.join(SCRIPTS, "s13_10_levels_v2.py"), "check"])
    assert r.returncode == 0, r.stdout[-1500:]
    # negative 1: a changed table value is caught by the rule gate
    bad = {k: list(v) for k, v in T.items()}
    bad["blur"][2] = 0.00191
    saved = V.REPLICA_LEVELS_V2
    try:
        V.REPLICA_LEVELS_V2 = bad
        neg("v01 table value changed -> rule gate", LV.gate_table(kinds) != [])
    finally:
        V.REPLICA_LEVELS_V2 = saved
    # negatives 2, 3: a changed levels_v2.json (lock mismatch) and wrong values under a matching lock
    td = tempfile.mkdtemp(prefix="v2l_")
    orig_P = V.P
    try:
        V.P = lambda scene, name: os.path.join(td, name)
        shutil.copy(orig_P("room0", V.LEVELS_V2_JSON), td)
        shutil.copy(orig_P("room0", V.LEVELS_V2_LOCK), td)
        os.chmod(os.path.join(td, V.LEVELS_V2_JSON), 0o644)
        os.chmod(os.path.join(td, V.LEVELS_V2_LOCK), 0o644)
        V.load_levels_v2("room0")                           # the copy itself loads
        d = V.read_json(os.path.join(td, V.LEVELS_V2_JSON))
        d["kinds"]["exposure"]["levels"][0] = 0.00277
        V.write_json(os.path.join(td, V.LEVELS_V2_JSON), d)
        neg("v01 levels_v2.json changed -> lock mismatch", refused(lambda: V.load_levels_v2("room0"), (RuntimeError,)))
        lk = V.read_json(os.path.join(td, V.LEVELS_V2_LOCK))
        lk["files"][V.LEVELS_V2_JSON] = V.sha256_file(os.path.join(td, V.LEVELS_V2_JSON))
        V.write_json(os.path.join(td, V.LEVELS_V2_LOCK), lk)
        neg("v01 wrong values under a matching lock -> table mismatch",
            refused(lambda: V.load_levels_v2("room0"), (RuntimeError,)))
    finally:
        V.P = orig_P
        shutil.rmtree(td)
    return {"levels": {k: list(v) for k, v in T.items()}, "u": {k: kinds[k]["u"] for k in kinds}}


# ======================================================================================== v02 whitelist
@test
def v02_whitelist_matrix():
    n_ok = 0
    for sc in R.SCENE_SHORT:
        for kind, lvs in V.REPLICA_LEVELS_V2.items():
            for lv in lvs:
                for k in (0, 1):
                    sp = R.make_spec(sc, [(kind, lv)], k, "fixed")
                    assert R.parse_run_id(sp["run_id"])["comps"] == [(kind, float(lv))] and R.is_v2_spec(sp)
                    n_ok += 1
                if kind in V.SO3_KINDS:                         # image kinds are refused by the older SO3_KINDS rule
                    neg("v02 %s %s %r so3 refused" % (sc, kind, lv),
                        refused(lambda: R.make_spec(sc, [(kind, lv)], 0, "so3")))
                neg("v02 %s %s %r k2 refused" % (sc, kind, lv), refused(lambda: R.make_spec(sc, [(kind, lv)], 2, "fixed")))
        neg("v02 %s level outside both tables refused" % sc,
            refused(lambda: R.make_spec(sc, [("pose_rot", 0.00309)], 0, "fixed")))
        sp = R.make_spec(sc, [], 0, "fixed", V.CTL_V2_ROLE)
        assert sp["run_id"] == "%s_clean_k0_fixed__ctl_v2" % sc and R.parse_run_id(sp["run_id"])["role"] == V.CTL_V2_ROLE
        assert R.is_v2_spec(sp) and sp["max_iters"] == R.MAX_ITERS and sp["cond_name"] == "%s_clean" % sc
        assert R.ROLE_HOST[V.CTL_V2_ROLE] == "va"
        n_ok += 1
        neg("v02 %s ctl_v2 so3 refused" % sc, refused(lambda: R.make_spec(sc, [], 0, "so3", V.CTL_V2_ROLE)))
        neg("v02 %s ctl_v2 k1 refused" % sc, refused(lambda: R.make_spec(sc, [], 1, "fixed", V.CTL_V2_ROLE)))
        neg("v02 %s ctl_v2 perturbed refused" % sc,
            refused(lambda: R.make_spec(sc, [("pose_rot", 0.00308)], 0, "fixed", V.CTL_V2_ROLE)))
    neg("v02 office0 smoke still refused", refused(lambda: R.parse_run_id("office0_clean_k0_fixed__smoke_va")))
    neg("v02 unknown role refused", refused(lambda: R.parse_run_id("room0_clean_k0_fixed__ctl_v3")))
    # coarse runs are not V2 runs; the coarse set is unchanged
    for rid in Q.runlist("s05") + Q.runlist("s04_smoke") + Q.runlist("s04_timing"):
        assert not R.is_v2_spec(R.parse_run_id(rid)), rid
    return {"accepted": n_ok}


# ======================================================================================== v03 run lists + gate
def expected_fine():
    out = []
    for sc in ("room0", "office0"):
        for kind in ("pose_rot", "pose_trans", "blur", "exposure"):
            for lv in V.REPLICA_LEVELS_V2[kind]:
                for k in (0, 1):
                    out.append(R.make_run_id(sc, [(kind, lv)], k, "fixed"))
    return sorted(out)


def write_ctl_record(ws, ok=True, files_sha=None):
    rec = {"ok": ok, "why": "synthetic", "scenes": {}}
    for sc in R.SCENE_SHORT:
        sp = R.make_spec(sc, [], 0, "fixed", V.CTL_V2_ROLE)
        f = os.path.join(R.run_dir(sp, 1, ws), "eval", "val_metrics.json")
        sha = files_sha or (V.sha256_file(f) if os.path.exists(f) else "none")
        rec["scenes"][sc] = {"ok": ok, "files": [[sp["run_id"], 1, sha]]}
    p = RS.outp(ws, V.CTL_CHECK_V2)
    if os.path.exists(p):
        os.chmod(p, 0o644)
    V.write_json(p, rec)


@test
def v03_run_lists_and_ctl_gate():
    f = Q.runlist("s14")
    assert len(f) == len(set(f)) == 60 and sorted(f) == expected_fine()
    assert Q.runlist("s14_ctl") == ["room0_clean_k0_fixed__ctl_v2", "office0_clean_k0_fixed__ctl_v2"]
    for sc in R.SCENE_SHORT:
        assert sum(1 for r in f if r.startswith(sc + "_")) == 30
    specs = [R.parse_run_id(r) for r in f]
    assert all(s["arm"] == "fixed" and s["role"] == "main" and s["k"] in (0, 1) and R.is_v2_spec(s) for s in specs)
    assert not any(Q.is_pair_partner(s) for s in specs)
    assert len({s["cond_rel"] for s in specs}) == 50
    c = Q.campaign_runs()                                     # coarse lists unchanged
    assert {k: len(v) for k, v in c.items()} == {"clean": 20, "coarse": 96, "so3": 48} and len(Q.runlist("s05")) == 164
    assert not set(f) & set(Q.runlist("s05"))
    ws = tempfile.mkdtemp(prefix="v2g_")
    os.makedirs(os.path.join(ws, "outputs"))
    try:
        neg("v03 s14 build without ctl record", refused(lambda: Q.build_queue("s14", ws), (RuntimeError,)))
        neg("v03 s14 run_host without ctl record",
            refused(lambda: Q.run_host({"step": "s14", "assignment": {}}, "va", {}, print, ws), (RuntimeError,)))
        for sc in R.SCENE_SHORT:                              # control val metrics present
            sp = R.make_spec(sc, [], 0, "fixed", V.CTL_V2_ROLE)
            V.write_json(os.path.join(R.run_dir(sp, 1, ws), "eval", "val_metrics.json"), {"x": sc})
        write_ctl_record(ws, ok=False)
        neg("v03 s14 build with a failing ctl record", refused(lambda: Q.build_queue("s14", ws), (RuntimeError,)))
        write_ctl_record(ws, ok=True)
        neg("v03 s14 build with an ok record but no calibration", refused(lambda: Q.build_queue("s14", ws), (RuntimeError,)))
        q2 = Q.build_queue("s14_ctl", ws)
        assert q2["n_runs"] == 2
    finally:
        shutil.rmtree(ws)
    return {}


# ======================================================================================== synthetic runs
def views_of(sc, split="val"):
    return [x["rgb"] for x in V.load_scene(sc)["by_split"][split]]


def synth(sc, fn, split="val", shift=0.0):
    t = {}
    for i, v in enumerate(views_of(sc, split)):
        s = fn(i)
        t[v] = {"ssim": s, "psnr": 10 + 20 * s - shift, "lpips": 1 - s, "mae": 0.1 + (0.9 - s), "rmse": 0.15,
                "absrel": 0.05, "cov": 0.9, "n_ref": 100, "n_sup": 90}
    return t


def write_run(ws, rid, fn, att=1, shift=0.0, realized_factor=1.0):
    """synthetic run attempt: val metrics (+ summary with PSNR/SSIM/LPIPS means), a test-metrics file in the run's test
    store with its hash in the evaluator record, status ok, run_meta"""
    sp = R.parse_run_id(rid)
    d = R.run_dir(sp, att, ws)
    os.makedirs(os.path.join(d, "eval"), exist_ok=True)
    out = {}
    for split in ("val", "test"):
        tb = synth(sp["scene"], fn, split, shift)
        vs = list(tb)
        summ = {"psnr_mean": float(np.mean([tb[v]["psnr"] for v in vs])), "ssim_mean": float(np.mean([tb[v]["ssim"] for v in vs])),
                "lpips_mean": float(np.mean([tb[v]["lpips"] for v in vs])), "cov_mean": 0.9, "rgb_shift_median_px": 0.5,
                "depth_ratio_median_pooled": 1.01, "nonfinite": {"ssim": 0, "psnr": 0, "lpips": 0}}
        out[split] = {"views": vs, "score_types": {"aligned": tb, "unaligned": "same as aligned (A = I exactly)"},
                      "aligned_is_unaligned": True, "summary": {"aligned": summ}}
    V.write_json(os.path.join(d, "eval", "val_metrics.json"), out["val"])
    tdir = R.sealed_dir(d)
    tsha = V.write_json(os.path.join(tdir, "test_metrics.json"), out["test"])
    V.write_json(os.path.join(d, "eval", "eval_record.json"), {"ok": True, "sealed_sha256": {R.TEST_METRICS_KEY: tsha}})
    V.write_json(os.path.join(d, "checkpoints.json"), {"slim": {"sha256": "s_" + rid, "path": "p"}})
    V.write_json(os.path.join(d, "status.json"), {"ok": True})
    real = {k: {"request": lv, "l_hat": lv * realized_factor} for k, lv in sp["comps"]}
    V.write_json(os.path.join(d, "run_meta.json"), {"seeds": sp["seeds"], "host_key": "va", "slot": "va_gpu6",
                                                    "levels_realized": real, "input_hash": "h_" + sp["cond_name"] + "_%d" % sp["k"]})
    return d


def clean_fn(k):
    return lambda i, k=k: 0.85 + 0.002 * ((i + k) % 3)


def setup_calibrated_ws():
    """synthetic workspace with 5 clean refs per (scene, arm), checked + calibrated by the reviewed s04_50_calibrate.py"""
    ws = tempfile.mkdtemp(prefix="v2w_")
    os.makedirs(os.path.join(ws, "outputs"))
    for sc in R.SCENE_SHORT:
        for k in range(5):
            for arm in R.ARMS:
                write_run(ws, R.make_run_id(sc, [], k, arm), clean_fn(k))
    for sub in ("check-clean", "calibrate"):
        r = run_py([os.path.join(SCRIPTS, "s04_50_calibrate.py"), sub], ws)
        assert r.returncode == 0, r.stdout[-2000:]
    return ws


def fake_hooks(ws, fine_fn, made):
    def run(spec, slot, att):
        made.append((spec["run_id"], slot, att, time.time()))
        if spec["role"] == V.CTL_V2_ROLE:
            write_run(ws, spec["run_id"], clean_fn(0), att)
        else:
            write_run(ws, spec["run_id"], fine_fn(spec), att, realized_factor=0.97)
        return {"ok": True}
    return {"make": lambda spec: (True, "stub"), "input_hash": lambda spec: "h_" + spec["run_id"],
            "known_hashes": lambda spec: {}, "free": lambda: 1e6, "run": run, "partner_ok": lambda spec: True}


def fine_quality(spec):
    (kind, lv), = spec["comps"]
    j = V.REPLICA_LEVELS_V2[kind].index(lv)
    return (lambda i, k=spec["k"]: 0.85 + 0.002 * ((i + k) % 3)) if j < 2 else (lambda i, j=j: 0.84 - 0.01 * j)


def write_runlists(ws):
    os.makedirs(RS.outp(ws, "queue"), exist_ok=True)
    for st in ("s05", "s14_ctl", "s14"):
        V.write_json(RS.outp(ws, "queue", "runlist_%s.json" % st),
                     {"step": st, "runs": [{"run_id": r} for r in Q.runlist(st, ws)]})


def simulate_queue(ws):
    """controls first (s14_ctl), check, then s14 (60) through Q.run_host with injected run hooks"""
    made, logs = [], []
    hooks = fake_hooks(ws, fine_quality, made)
    log = logs.append
    res, stopped = Q.run_host(Q.build_queue("s14_ctl", ws), "va", hooks, log, ws)
    assert not stopped and sorted(x[1] for s in res.values() for x in s) == ["ok", "ok"], res
    return made, hooks, log


# ======================================================================================== v04 queue simulation
@test
def v04_queue_simulation_62():
    ws = setup_calibrated_ws()
    try:
        made, hooks, log = simulate_queue(ws)
        neg("v04 s14 refused before the ctl check", refused(lambda: Q.build_queue("s14", ws), (RuntimeError,)))
        # failing control: shift the control's PSNR by 0.5 dB on room0 -> check FAIL -> s14 refused
        sp = R.make_spec("room0", [], 0, "fixed", V.CTL_V2_ROLE)
        write_run(ws, sp["run_id"], clean_fn(0), 1, shift=0.5)
        r = run_py([os.path.join(SCRIPTS, "s13_40_ctl_check_v2.py")], ws)
        neg("v04 ctl check detects a 0.5 dB shift", r.returncode == 1 and "FAIL" in r.stdout)
        neg("v04 s14 refused after a failing ctl check", refused(lambda: Q.build_queue("s14", ws), (RuntimeError,)))
        r2 = run_py([os.path.join(SCRIPTS, "s13_40_ctl_check_v2.py")], ws)
        neg("v04 ctl record not overwritten", r2.returncode != 0 and "exists" in r2.stdout)
        os.chmod(RS.outp(ws, V.CTL_CHECK_V2), 0o644)
        os.remove(RS.outp(ws, V.CTL_CHECK_V2))
        write_run(ws, sp["run_id"], clean_fn(0), 1)            # passing control
        r = run_py([os.path.join(SCRIPTS, "s13_40_ctl_check_v2.py")], ws)
        assert r.returncode == 0 and "PASS" in r.stdout, r.stdout[-2000:]
        ck = V.read_json(RS.outp(ws, V.CTL_CHECK_V2))
        assert all(abs(ck["scenes"][s]["d_psnr_db"]) < 1e-9 and ck["scenes"][s]["tol_psnr_db"] >= V.CTL_V2_PSNR_TOL_MIN_DB
                   for s in R.SCENE_SHORT)
        # changed control metrics after the check -> gate refuses
        f = os.path.join(R.run_dir(sp, 1, ws), "eval", "val_metrics.json")
        keep = open(f, "rb").read()
        open(f, "ab").write(b" ")
        neg("v04 gate detects control metrics changed after the check", not Q.v2_ctl_gate(ws)[0])
        open(f, "wb").write(keep)
        assert Q.v2_ctl_gate(ws)[0]
        rp = RS.outp(ws, V.CTL_CHECK_V2)
        good = open(rp, "rb").read()
        os.chmod(rp, 0o644)
        for what, mut in (("one scene not ok", lambda d: d["scenes"]["office0"].__setitem__("ok", False)),
                          ("truncated file list", lambda d: d["scenes"]["room0"].__setitem__("files", d["scenes"]["room0"]["files"][:1])),
                          ("empty file list", lambda d: d["scenes"]["room0"].__setitem__("files", [])),
                          ("other calibration", lambda d: d.__setitem__("calibration_sha256", "0" * 64))):
            d = json.loads(good)
            mut(d)
            V.write_json(rp, d)
            neg("v04 gate refuses a record with %s" % what, not Q.v2_ctl_gate(ws)[0])
        open(rp, "wb").write(good)
        assert Q.v2_ctl_gate(ws)[0]
        write_run(ws, sp["run_id"], clean_fn(0), 2)              # a newer control attempt than the judged one
        neg("v04 gate refuses when the judged control attempt is no longer final", not Q.v2_ctl_gate(ws)[0])
        shutil.rmtree(R.run_dir(sp, 2, ws))
        assert Q.v2_ctl_gate(ws)[0]
        q = Q.build_queue("s14", ws)
        res, stopped = Q.run_host(q, "va", hooks, log, ws)
        outc = [x[1] for s in res.values() for x in s]
        assert not stopped and outc.count("ok") == 60 and len(outc) == 60, outc
        ok_all = [r for r in Q.runlist("s14_ctl") + Q.runlist("s14") if RS.final_attempt(R.parse_run_id(r), ws) is not None]
        assert len(ok_all) == 62
        return {"ok_runs": len(ok_all), "slots": {s: len(v) for s, v in q["assignment"].items()}}
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)


# ======================================================================================== v05 lock / open chain
def fake_coarse_lock_and_open(ws):
    """coarse state after s06: val_frozen.json, manifest.lock.json (clean refs), test_opened.json, opened copies"""
    cal = RS.load_calibration(ws)
    vf = {"rule": "synthetic", "q_low": {}, "scenes": {}, "calibration_sha256": cal["_sha256"]}
    vf_sha = V.write_json(RS.outp(ws, "val_frozen.json"), vf, readonly=True)
    rows = []
    for sc in R.SCENE_SHORT:
        for k in range(5):
            for arm in R.ARMS:
                rid = R.make_run_id(sc, [], k, arm)
                er = V.read_json(os.path.join(R.run_dir(R.parse_run_id(rid), 1, ws), "eval", "eval_record.json"))
                rows.append({"run_id": rid, "attempt": 1, "status": "ok", "host": "va", "sealed_sha256": er["sealed_sha256"]})
    man = {"runs": rows, "calibration_sha256": cal["_sha256"], "calibration_lock_sha256": V.sha256_file(RS.cal_paths(ws)[1]),
           "val_frozen_sha256": vf_sha, "created": V.now_iso(), "created_ns": time.time_ns()}
    msha = V.write_json(RS.outp(ws, "manifest.lock.json"), man, readonly=True)
    time.sleep(1.1)
    V.write_json(RS.outp(ws, "test_opened.json"), {"time": V.now_iso(), "time_ns": time.time_ns(), "manifest_lock_sha256": msha,
                                                   "calibration_sha256": cal["_sha256"]}, readonly=True)
    assert R.test_is_open(ws)
    od = RS.outp(ws, "test_opened")
    os.makedirs(od, exist_ok=True)
    for r in rows:
        b = R.read_sealed_bytes(R.run_dir(R.parse_run_id(r["run_id"]), 1, ws), "test_metrics.json", ws)
        with open(os.path.join(od, "%s__a1.json" % r["run_id"]), "wb") as f:
            f.write(b)


@test
def v05_freeze_lock_open_chain():
    ws = setup_calibrated_ws()
    try:
        made, hooks, log = simulate_queue(ws)
        r = run_py([os.path.join(SCRIPTS, "s13_40_ctl_check_v2.py")], ws)
        assert r.returncode == 0, r.stdout[-1500:]
        Q.run_host(Q.build_queue("s14", ws), "va", hooks, log, ws)
        write_runlists(ws)
        fake_coarse_lock_and_open(ws)
        coarse_dirs = {}
        for sc in R.SCENE_SHORT:                                   # pre-existing coarse report folders with content
            for dd in ("report_val", "report_val_frozen", "report_test"):
                p = RS.outp(ws, sc, dd, "onset_collapse.csv")
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w") as f:
                    f.write("coarse %s %s\n" % (sc, dd))
                coarse_dirs[p] = V.sha256_file(p)
        rep60 = os.path.join(SCRIPTS, "s04_60_report.py")
        for split in ("val", "test"):
            r = run_py([rep60, "--scene", "room0", "--split", split], ws)
            neg("v05 coarse s04_60_report --split %s refused with V2 runs present" % split,
                r.returncode != 0 and "V2 run(s)" in r.stdout)
        import importlib
        RV = importlib.import_module("s13_50_report_v2")
        fake_sc = {"runs": {x: {} for x in Q.runlist("s14") if x.startswith("room0_")}}
        some = sorted(fake_sc["runs"])[0]
        del fake_sc["runs"][some]
        neg("v05 run-set gate: a V2 run missing from the scored set", RV.run_set_errors(fake_sc, "room0", ws)[0] != [])
        fake_sc["runs"][some] = {}
        fake_sc["runs"]["room0_clean_k0_fixed__ctl_v2"] = {}
        neg("v05 run-set gate: an extra non-planned run in the scored set", RV.run_set_errors(fake_sc, "room0", ws)[0] != [])
        del fake_sc["runs"]["room0_clean_k0_fixed__ctl_v2"]
        assert RV.run_set_errors(fake_sc, "room0", ws)[0] == []
        rl = RS.outp(ws, "queue", "runlist_s14.json")
        keep_rl = open(rl, "rb").read()
        d = json.loads(keep_rl)
        d["runs"] = d["runs"][1:]
        V.write_json(rl, d)
        neg("v05 run-set gate: runlist_s14.json not the planned list", RV.run_set_errors(fake_sc, "room0", ws)[0] != [])
        open(rl, "wb").write(keep_rl)
        lockpy, openpy, reppy = (os.path.join(SCRIPTS, x) for x in ("s13_60_lock_v2.py", "open_test.py", "s13_50_report_v2.py"))
        v2rid = Q.runlist("s14")[0]
        v2dir = R.run_dir(R.parse_run_id(v2rid), 1, ws)
        cref = R.run_dir(R.parse_run_id("room0_clean_k0_fixed"), 1, ws)
        assert R.read_sealed_bytes(cref, "test_metrics.json", ws)          # coarse read after the coarse opening: allowed
        neg("v05 V2 sealed read before the V2 opening",
            refused(lambda: R.read_sealed_bytes(v2dir, "test_metrics.json", ws), (PermissionError,)))
        ctldir = R.run_dir(R.parse_run_id("office0_clean_k0_fixed__ctl_v2"), 1, ws)
        neg("v05 ctl_v2 sealed read before the V2 opening",
            refused(lambda: R.read_sealed_bytes(ctldir, "test_metrics.json", ws), (PermissionError,)))
        rel = os.path.join("..", "..", os.path.basename(os.path.dirname(v2dir)), "a1", R.SEALED, "test_metrics.json")
        neg("v05 sealed read with a path name (traversal from a coarse run)",
            refused(lambda: R.read_sealed_bytes(cref, rel, ws), (PermissionError,)))
        neg("v05 sealed read from an unrecognised folder before the V2 opening",
            refused(lambda: R.read_sealed_bytes(os.path.join(ws, "outputs", "x", "a1"), "test_metrics.json", ws),
                    (PermissionError,)))
        r = run_py([lockpy, "lock"], ws)
        neg("v05 lock before freeze-val", r.returncode != 0 and "freeze-val first" in r.stdout)
        r = run_py([openpy, "open-v2"], ws)
        neg("v05 open-v2 before the V2 lock", r.returncode != 0 and "missing" in r.stdout)
        r = run_py([openpy, "extract-v2"], ws)
        neg("v05 extract-v2 before the V2 opening", r.returncode != 0 and "not opened" in r.stdout)
        r = run_py([reppy, "--scene", "room0", "--split", "test"], ws)
        neg("v05 V2 test report before the V2 opening", r.returncode != 0 and "only after" in r.stdout)
        st = os.path.join(v2dir, "status.json")
        V.write_json(st, {"ok": False})
        r = run_py([lockpy, "freeze-val"], ws)
        neg("v05 freeze-val with a planned V2 run missing", r.returncode != 0 and "without a final ok attempt" in r.stdout)
        V.write_json(st, {"ok": True})
        r = run_py([lockpy, "freeze-val"], ws)
        assert r.returncode == 0, r.stdout[-2500:]
        r = run_py([lockpy, "freeze-val"], ws)
        neg("v05 second freeze-val", r.returncode != 0 and "exists" in r.stdout)
        r = run_py([reppy, "--scene", "room0", "--split", "val"], ws)
        neg("v05 V2 val tables not rewritten after the freeze", r.returncode != 0 and "not rewritten" in r.stdout)
        for sc in R.SCENE_SHORT:
            assert os.path.isfile(RS.outp(ws, sc, "report_val_v2", "onset_collapse.csv"))
            oc = [x for x in open(RS.outp(ws, sc, "report_val_v2", "onset_collapse.csv")).read().splitlines()
                  if x.startswith("fixed,pose_rot,aligned")]
            assert oc and "onset in (0.00638, 0.0273]" in oc[0], oc
        lv = RS.outp(ws, "room0", "report_val_v2", "levels.csv")
        keep = open(lv, "rb").read()                            # binary: the CSV files end lines with \r\n
        open(lv, "ab").write(b"x\r\n")
        r = run_py([lockpy, "lock"], ws)
        neg("v05 lock after a V2 report file changed", r.returncode != 0 and "changed since" in r.stdout)
        open(lv, "wb").write(keep)
        r = run_py([lockpy, "lock"], ws)
        assert r.returncode == 0, r.stdout[-2000:]
        man2 = V.read_json(RS.outp(ws, V.MANIFEST_V2_LOCK))
        assert len(man2["runs"]) == 62 and all(x["status"] == "ok" for x in man2["runs"])
        r = run_py([lockpy, "lock"], ws)
        neg("v05 second lock", r.returncode != 0 and "exists" in r.stdout)
        assert man2["scan"]["findings"] == 0
        r = run_py([openpy, "extract-v2"], ws)
        neg("v05 extract-v2 after the lock, before the opening", r.returncode != 0 and "not opened" in r.stdout)
        vfp = RS.outp(ws, V.VAL_FROZEN_V2)
        keep_vf = open(vfp, "rb").read()
        os.chmod(vfp, 0o644)
        open(vfp, "ab").write(b" ")
        r = run_py([openpy, "open-v2"], ws)
        neg("v05 open-v2 refused after val_frozen_v2 changed", r.returncode != 0 and "changed since" in r.stdout)
        open(vfp, "wb").write(keep_vf)
        neg("v05 V2 sealed read after the lock, before the opening",
            refused(lambda: R.read_sealed_bytes(v2dir, "test_metrics.json", ws), (PermissionError,)))
        time.sleep(1.1)
        r = run_py([openpy, "open-v2"], ws)
        assert r.returncode == 0 and R.test_is_open_v2(ws), r.stdout[-1500:]
        r = run_py([openpy, "open-v2"], ws)
        neg("v05 second open-v2", r.returncode != 0)
        r = run_py([openpy, "extract-v2"], ws)
        neg("v05 extract-v2 refused outside a host workspace without the test flag", r.returncode != 0)
        os.environ["WP2R_SYNTHETIC_WS"] = "1"
        try:
            r = run_py([openpy, "extract-v2"], ws)
        finally:
            del os.environ["WP2R_SYNTHETIC_WS"]
        assert r.returncode == 0 and "extracted 62" in r.stdout, r.stdout[-1500:]
        for sc in R.SCENE_SHORT:
            r = run_py([reppy, "--scene", sc, "--split", "test"], ws)
            assert r.returncode == 0, r.stdout[-2000:]
            assert os.path.isfile(RS.outp(ws, sc, "report_test_v2", "onset_collapse.csv"))
            for dd in ("report_val", "report_val_frozen", "report_test"):     # coarse report folders byte-unchanged
                fl = sorted(os.listdir(RS.outp(ws, sc, dd)))
                p = RS.outp(ws, sc, dd, "onset_collapse.csv")
                neg("v05 %s/%s unchanged by the V2 scripts" % (sc, dd),
                    fl == ["onset_collapse.csv"] and V.sha256_file(p) == coarse_dirs[p])
        cp = RS.outp(ws, V.TEST_OPENED_V2_DIR, "%s__a1.json" % v2rid)
        b = open(cp, "rb").read()
        os.chmod(cp, 0o644)
        open(cp, "wb").write(b.replace(b"0.", b"0.0", 1))
        neg("v05 tampered V2 test copy", refused(lambda: RS.opened_test_tables(R.parse_run_id(v2rid), 1, ws), (RuntimeError,)))
        open(cp, "wb").write(b)
        RS.opened_test_tables(R.parse_run_id(v2rid), 1, ws)
        # a coarse run is still read from test_opened/ against manifest.lock.json
        RS.opened_test_tables(R.parse_run_id("office0_clean_k2_so3"), 1, ws)
        mp = RS.outp(ws, V.MANIFEST_V2_LOCK)                          # a rewritten V2 lock makes the opening stale
        keep_m = open(mp, "rb").read()
        os.chmod(mp, 0o644)
        open(mp, "ab").write(b" ")
        neg("v05 test_opened_v2 stale after manifest_v2 changed", not R.test_is_open_v2(ws))
        open(mp, "wb").write(keep_m)
        assert R.test_is_open_v2(ws)
        return {"manifest_v2_rows": len(man2["runs"])}
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)


# ======================================================================================== v06 sealed scan
@test
def v06_sealed_scan_v2_scripts():
    scan = os.path.join(SCRIPTS, "s04_80_scan_sealed.py")
    r = run_py([scan])
    assert r.returncode == 0, r.stdout[-2000:]
    cases = {"s13_60_lock_v2.py": "x = os.listdir(RS.outp(None))\n",
             "s13_50_report_v2.py": "b = R.read_sealed_bytes(d, 'test_metrics.json')\n",
             "s13_20_conditions_v2.py": "d = json.load(open(os.path.join(rdir, 'sealed', 'test_metrics.json')))\n"}
    for fn, line in cases.items():
        with tempfile.TemporaryDirectory() as td:
            sd = os.path.join(td, "scripts")
            shutil.copytree(SCRIPTS, sd, ignore=shutil.ignore_patterns("__pycache__", "fixtures"))
            with open(os.path.join(sd, fn), "a") as f:
                f.write(line)
            r2 = subprocess.run([PY, scan, "--scripts", sd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                universal_newlines=True, stdin=subprocess.DEVNULL)
            neg("v06 scan detects %s added to %s" % (line.strip()[:30], fn), r2.returncode == 1 and fn in r2.stdout)
    return {}


# ======================================================================================== v07 tolerance rule
@test
def v07_ctl_tolerance_rule():
    import s13_40_ctl_check_v2 as CK
    refs_p = [38.60, 38.70, 38.80, 38.65, 38.75]                 # range 0.20 dB > 0.10
    refs_s = [0.9750, 0.9751, 0.9752, 0.9750, 0.9751]           # range 0.0002 < 0.0005
    ok, dp, tp, ds, ts = CK.ctl_verdict(38.85, 38.70, 0.9751, 0.9751, refs_p, refs_s)
    assert ok and abs(tp - 0.20) < 1e-9 and abs(ts - 0.0005) < 1e-12, (dp, tp, ds, ts)
    neg("v07 0.25 dB above the reference with a 0.20 dB ref range",
        not CK.ctl_verdict(38.95, 38.70, 0.9751, 0.9751, refs_p, refs_s)[0])
    neg("v07 SSIM-only shift 0.0006", not CK.ctl_verdict(38.70, 38.70, 0.9757, 0.9751, refs_p, refs_s)[0])
    neg("v07 0.11 dB with a narrow ref range (tolerance 0.10)",
        not CK.ctl_verdict(38.81, 38.70, 0.9751, 0.9751, [38.70, 38.72, 38.71, 38.70, 38.73], refs_s)[0])
    assert CK.ctl_verdict(38.79, 38.70, 0.9751, 0.9751, [38.70, 38.72, 38.71, 38.70, 38.73], refs_s)[0]
    return {"tol_psnr_wide": tp, "tol_ssim": ts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    res, n_fail = {}, 0
    t0 = time.time()
    for fn in TESTS:
        t = time.time()
        k0 = len(NEG)
        try:
            rec = fn() or {}
            res[fn.__name__] = {"pass": True, "record": rec, "n_negatives": len(NEG) - k0, "s": round(time.time() - t, 2)}
            print("PASS %s (negatives %d) %s" % (fn.__name__, len(NEG) - k0, json.dumps(V._jsonable(rec))[:200]), flush=True)
        except Exception:
            n_fail += 1
            res[fn.__name__] = {"pass": False, "error": traceback.format_exc()[-2500:]}
            print("FAIL %s\n%s" % (fn.__name__, traceback.format_exc()[-2500:]), flush=True)
    out = {"n_tests": len(TESTS), "n_pass": len(TESTS) - n_fail, "n_fail": n_fail, "tests": res,
           "negatives": {"n": len(NEG), "n_detected": sum(1 for _, d in NEG if d), "list": NEG},
           "wall_s": round(time.time() - t0, 1), "host": V.host(), "created": V.now_iso(), "scripts_sha256": V.script_hashes(),
           "gsplat_imported": any(m.startswith("gsplat") for m in sys.modules)}
    path = a.out or os.path.join(V.LOGS_DATA, "tests", "test_v2_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    V.write_json(path, out)
    print("offline tests V2: %d/%d pass, negatives %d/%d detected -> %s" % (
        out["n_pass"], out["n_tests"], out["negatives"]["n_detected"], out["negatives"]["n"], os.path.relpath(path, V.WS)))
    sys.exit(0 if n_fail == 0 and out["negatives"]["n_detected"] == out["negatives"]["n"] and not out["gsplat_imported"] else 1)


if __name__ == "__main__":
    main()
