#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2, EXPERIMENT_PLAN §9 "Replica scenes, no tool cases, other negative
controls kept"; §4.5 keeps the RB issue-4 controls N1-N3 unchanged): scene names room0/office0 (scores/calibration files,
run ids, the sealed-reader fixture path); REMOVED (plan §8, X13: no tool host, no second host): N8d (wrapper refuses the
other host's slot) and N8f (tool: another sub-experiment's GPU lock held); N8e (busy slot) runs with the va slot va_gpu6
and a smoke_va run id; the wrapper derives its host from the workspace path, so on a workspace that is not the va
workspace (e.g. the tool dev copy) N8e cannot reach the slot lock: it is then recorded as skipped (not counted, reported
in the summary line) and replaced by N8g, the wrapper's refusal of a non-host workspace before any env/GPU use.
Original docstring:
WP2 v2 s04 negative controls (EXPERIMENT_PLAN §4.7 #4 (i)(ii)(iii), §10 s04 row, brief s04 criterion 3). CPU only.
  python scripts/tests/negctl_b.py [--out FILE]
Each control runs the REAL checker command line on a known-bad input and expects a detection (exit code 1, or exit 2 for
the wrapper's slot guard), paired with the same command on the matching good input (exit 0):
  N1 §4.7#4(i)   test scored with thresholds recomputed on test (q_min 0.4) instead of val (0.6) -> s04_62_verify scores
  N2 §4.7#4(ii)  known bad input (per-view SSIM = clean min - 0.05, val and test) judged degraded AND poor with the val
                 thresholds; a scores file claiming 'stable' for it (a), or keeping 'degraded' but dropping the poor
                 flag (b) -> s04_62_verify scores
  N3 §4.7#4(iii) quartet whose clean run has seed != k -> s04_62_verify quartet
  N4 config whitelist: one extra --pipeline.model.* option -> s04_62_verify argv; one model key changed in config.yml vs
                 the reference -> s04_62_verify config --reference
  N5 seeds: --machine.seed / --pipeline.datamanager.train-cameras-sampling-seed != k on the command line -> verify argv;
                 machine.seed / train_cameras_sampling_seed 42 in config.yml -> verify config
  N6 sealed: scripts reading sealed/ (python, shell) and one walking outputs/ generically, added to a copy of scripts/
                 -> s04_80_scan_sealed.py; runtime reader before
                 test_opened -> PermissionError
  N7 calibration.json with one flipped bit -> s04_62_verify calibration
  N8 VRAM sampling on va with -i 0 -> s04_62_verify sampler; vram.csv rows of GPU 0 for slot va_gpu6 -> post check fails;
                 s04_10_run.sh with a va slot other than GPU 6/7, or with the other host's slot -> refused before any
                 env/GPU access; with its slot lock held (busy) and, on tool, with another sub-experiment's GPU lock held
                 -> refused after activation, before any GPU access
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
import v2_common as V  # noqa: E402
import v2_runs as R  # noqa: E402
import v2_score as SC  # noqa: E402
import test_offline_b as TB  # noqa: E402

PY = sys.executable


def run(args, stdin_devnull=True):
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                       stdin=subprocess.DEVNULL if stdin_devnull else None, cwd=V.WS)
    return r.returncode, r.stdout[-1500:]


def verify(*a):
    return run([PY, os.path.join(SCRIPTS, "s04_62_verify.py")] + list(a))


def write_cal(td, cal):
    cp, lp = os.path.join(td, "calibration.json"), os.path.join(td, "calibration.lock.json")
    sha = V.write_json(cp, {"scenes": {"office0": {"fixed": {"aligned": {"calibration": cal}}}}})
    V.write_json(lp, {"calibration_sha256": sha})
    return cp, lp, sha


def scores_file(td, name, sha, run_verdict, thr):
    p = os.path.join(td, name)
    V.write_json(p, {"scene": "office0", "split": "test", "calibration_sha256": sha,
                     "thresholds_used": {"fixed/aligned": {k: thr.get(k) for k in SC.GLOBAL_THRESHOLDS}},
                     "runs": {"x": {"arm": "fixed", "verdict": {"aligned": run_verdict}}}})
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    res, skipped = {}, {}

    def rec(name, bad, good, expect_bad=1, extra=None):
        ok = bad[0] == expect_bad and good[0] == 0
        res[name] = {"bad_exit": bad[0], "good_exit": good[0], "expected_bad_exit": expect_bad, "as_expected": ok,
                     "bad_tail": bad[1][-400:], "good_tail": good[1][-300:], **(extra or {})}
        print("%s %-34s bad exit %d (want %d), good exit %d" % ("OK  " if ok else "MISS", name, bad[0], expect_bad, good[0]))

    td = tempfile.mkdtemp(prefix="negctl_b_")
    try:
        V10, val, test_, x = TB.fix47()
        cv = SC.calibrate(val, V10)
        ct = SC.calibrate(test_, V10)
        cp, lp, sha = write_cal(td, cv)
        right = SC.run_verdict(x, test_, V10, cv)
        wrong = SC.run_verdict(x, test_, V10, ct)
        good = scores_file(td, "scores_right.json", sha, right, cv)
        bad = scores_file(td, "scores_recomputed.json", sha, wrong, ct)
        rec("N1_rb4_i_recompute_on_test", verify("scores", bad, "--calibration", cp, "--lock", lp),
            verify("scores", good, "--calibration", cp, "--lock", lp),
            extra={"q_test": right["q"], "right_class": right["class"], "recomputed_class": wrong["class"],
                   "q_min_val": cv["q_min"], "q_min_test_recomputed": ct["q_min"]})
        verd = []
        for split, refs in (("val", val), ("test", test_)):
            mins = {v: min(t[v]["ssim"] for t in refs) - 0.05 for v in V10}
            b = SC.run_verdict(TB.tab([mins[v] for v in V10], names=V10), refs, V10, cv, q_low=0.0)
            verd.append((split, b["class"], b["poor"]))
        claim = dict(b, **{"class": "stable", "poor": False})
        claim_np = dict(b, **{"poor": False})                         # class right, poor flag wrong (isolated)
        gp = scores_file(td, "scores_bad_input_right.json", sha, b, cv)
        bp = scores_file(td, "scores_bad_input_claimed_stable.json", sha, claim, cv)
        bp2 = scores_file(td, "scores_bad_input_not_poor.json", sha, claim_np, cv)
        r_good = verify("scores", gp, "--calibration", cp, "--lock", lp)
        ok_ii = all(c == "degraded" and p is True for _, c, p in verd)
        rec("N2a_rb4_ii_known_bad_input_claimed_stable", verify("scores", bp, "--calibration", cp, "--lock", lp),
            r_good if ok_ii else (1, "known bad input not degraded+poor: %s" % verd), extra={"verdicts": verd})
        b2 = verify("scores", bp2, "--calibration", cp, "--lock", lp)
        rec("N2b_rb4_ii_known_bad_input_poor_flag_dropped", b2 if "poor False, rule gives True" in b2[1] else (0, b2[1]),
            r_good if ok_ii else (1, ""))
        q_bad = os.path.join(td, "quartet_bad.json")
        q_good = os.path.join(td, "quartet_good.json")
        V.write_json(q_bad, {"cell": {"0": {"clean": [1, 0.8], "A": 0.7, "B": 0.7, "AB": 0.6},
                                      "1": {"clean": [1, 0.8], "A": 0.7, "B": 0.7, "AB": 0.6}}})
        V.write_json(q_good, {"cell": {"0": {"clean": [0, 0.8], "A": 0.7, "B": 0.7, "AB": 0.6},
                                       "1": {"clean": [1, 0.8], "A": 0.7, "B": 0.7, "AB": 0.6}}})
        rec("N3_rb4_iii_quartet_seed_mismatch", verify("quartet", q_bad, "--m-range", "0.01"),
            verify("quartet", q_good, "--m-range", "0.01"))
        spec = R.parse_run_id("office0_pose_rot_0p241deg_k1_so3")
        s = 0.37338231640317704
        argv = R.train_argv(spec, 1, s)
        i = argv.index("nerfstudio-data")
        extra = argv[:i] + ["--pipeline.model.cull-alpha-thresh", "0.2"] + argv[i:]
        base = ["argv", "--run", spec["run_id"], "--attempt", "1", "--scale", repr(s), "--"]
        rec("N4a_whitelist_extra_model_option", verify(*(base + extra)), verify(*(base + argv)))
        ref_spec = R.parse_run_id("room0_clean_k0_fixed__timing_va")
        refp = os.path.join(td, "ref.yml")
        open(refp, "w").write(TB.cfg_text(ref_spec, 1, 0.7716238155816608))
        c_ok, c_cull, c_seed = (os.path.join(td, n) for n in ("ok.yml", "cull.yml", "seed.yml"))
        open(c_ok, "w").write(TB.cfg_text(spec, 1, s))
        open(c_cull, "w").write(TB.cfg_text(spec, 1, s, cull=0.2))
        open(c_seed, "w").write(TB.cfg_text(spec, 1, s, seed=42))
        cbase = ["config", "--run", spec["run_id"], "--attempt", "1", "--scale", repr(s)]
        rec("N4b_config_model_key_vs_reference", verify(*(cbase + [c_cull, "--reference", refp])),
            verify(*(cbase + [c_ok, "--reference", refp])))
        sd = list(argv)
        sd[sd.index("--machine.seed") + 1] = "0"
        rec("N5a_seed_mismatch_argv", verify(*(base + sd)), verify(*(base + argv)))
        rec("N5b_seed_mismatch_config", verify(*(cbase + [c_seed])), verify(*(cbase + [c_ok])))
        sd2 = list(argv)
        sd2[sd2.index("--pipeline.datamanager.train-cameras-sampling-seed") + 1] = "42"
        rec("N5c_sampling_seed_mismatch_argv", verify(*(base + sd2)), verify(*(base + argv)))
        c_ss = os.path.join(td, "sampling_seed.yml")
        open(c_ss, "w").write(TB.cfg_text(spec, 1, s).replace("train_cameras_sampling_seed: 1", "train_cameras_sampling_seed: 42"))
        rec("N5d_sampling_seed_mismatch_config", verify(*(cbase + [c_ss])), verify(*(cbase + [c_ok])))
        sdir = os.path.join(td, "scripts")
        shutil.copytree(SCRIPTS, sdir, ignore=shutil.ignore_patterns("__pycache__", "fixtures"))
        with open(os.path.join(sdir, "peek_test_metrics.py"), "w") as f:
            f.write("import json, os\nd = json.load(open(os.path.join('outputs', 'office0', 'runs', 'r', 'a1', 'sealed', "
                    "'test_metrics.json')))\n")
        with open(os.path.join(sdir, "peek.sh"), "w") as f:
            f.write("#!/usr/bin/env bash\ncat outputs/*/runs/*/a1/sealed/test_metrics.json\n")
        with open(os.path.join(sdir, "walk_outputs.py"), "w") as f:
            f.write("import os\nfor dp, dns, fns in os.walk('outputs'):\n    print(dp, fns)\n")
        scan = [PY, os.path.join(SCRIPTS, "s04_80_scan_sealed.py"), "--scripts"]
        b6 = run(scan + [sdir])
        try:
            R.read_sealed_bytes(td, "test_metrics.json", ws=td)
            rt = "read allowed"
        except PermissionError:
            rt = "PermissionError"
        rec("N6_sealed_reader_scan", b6 if ("peek_test_metrics.py" in b6[1] and "peek.sh" in b6[1] and "walk_outputs.py" in b6[1]) else (0, b6[1]),
            run(scan + [SCRIPTS]), extra={"runtime_guard": rt})
        if rt != "PermissionError":
            res["N6_sealed_reader_scan"]["as_expected"] = False
        bb = bytearray(open(cp, "rb").read())
        bb[len(bb) // 3] ^= 0x01
        tp = os.path.join(td, "calibration_flipped.json")
        open(tp, "wb").write(bytes(bb))
        rec("N7_calibration_bit_flip", verify("calibration", "--calibration", tp, "--lock", lp),
            verify("calibration", "--calibration", cp, "--lock", lp))
        sa = R.vram_sampler_argv("va_gpu6")
        sb = list(sa)
        sb[sb.index("-i") + 1] = "0"
        rec("N8a_va_vram_sampling_i0", verify("sampler", "--slot", "va_gpu6", "--", *sb),
            verify("sampler", "--slot", "va_gpu6", "--", *sa))
        import importlib
        col = importlib.import_module("s04_20_collect")
        ld = os.path.join(td, "logs")
        os.makedirs(ld)
        open(os.path.join(ld, "vram.csv"), "w").write("2026/12/02 10:00:00.000, 0, GPU-x, 100, 5\n")
        v0 = col.vram_summary(ld, 6)
        open(os.path.join(ld, "vram.csv"), "w").write("2026/12/02 10:00:00.000, 6, GPU-y, 100, 5\n")
        v6 = col.vram_summary(ld, 6)
        rec("N8b_vram_csv_wrong_gpu", (1 if not v0["only_physical_index"] else 0, json.dumps(v0)),
            (0 if v6["only_physical_index"] else 1, json.dumps(v6)))
        # the REAL wrapper: an unknown va slot (GPU 0-5) is refused before any env/GPU use; the accepted-slot path is
        # exercised end to end by the s04 smoke runs (runbook)
        b8 = run(["bash", os.path.join(SCRIPTS, "s04_10_run.sh"), "room0_clean_k0_fixed", "va_gpu3", "1"])
        g8 = (0, "slot table accepts only %s" % sorted(R.SLOTS)) if (R.slot_violations("va_gpu6", "va") == [] and all(
            R.SLOTS[x]["phys"] in (6, 7) for x in R.SLOTS if R.SLOTS[x]["host"] == "va")) else (1, "")
        rec("N8c_wrapper_refuses_va_gpu0_5", b8 if "unknown slot" in b8[1] else (0, b8[1]), g8, expect_bad=2)
        # the REAL wrapper refuses a busy slot (one job per GPU) — it dies at flock, after activation, before any GPU use;
        # reachable only on the va workspace (the wrapper refuses any other workspace before the slot lock)
        import v2_queue as Q
        try:
            host = R.host_key()
        except RuntimeError:
            host = None
        if host == "va":
            mine = [x for x in R.SLOT_ORDER if R.SLOTS[x]["host"] == host][0]
            sl = Q.FileLock(Q.slot_lock_path(mine))
            assert sl.acquire()
            try:
                b8e = run(["bash", os.path.join(SCRIPTS, "s04_10_run.sh"), "room0_clean_k0_fixed__smoke_va", mine, "1"])
            finally:
                sl.release()
            rec("N8e_wrapper_refuses_busy_slot", b8e if "busy" in b8e[1] else (0, b8e[1]), g8, expect_bad=2)
        else:
            skipped["N8e_wrapper_refuses_busy_slot"] = ("not run: %s is not the va workspace %s (the wrapper refuses it "
                                                        "before the slot lock; run negctl_b on va)" % (V.WS, R.HOSTS["va"]["ws"]))
            print("SKIP N8e_wrapper_refuses_busy_slot (%s)" % skipped["N8e_wrapper_refuses_busy_slot"])
            b8g = run(["bash", os.path.join(SCRIPTS, "s04_10_run.sh"), "room0_clean_k0_fixed__smoke_va", "va_gpu6", "1"])
            rec("N8g_wrapper_refuses_non_host_workspace", b8g if "unknown workspace" in b8g[1] else (0, b8g[1]), g8,
                expect_bad=2)
    finally:
        V.make_writable_tree(td)
        shutil.rmtree(td)
    out = {"controls": res, "n": len(res), "all_as_expected": all(r["as_expected"] for r in res.values()),
           "skipped": skipped, "host": V.host(), "ws": V.WS, "created": V.now_iso(), "scripts_sha256": V.script_hashes()}
    p = a.out or os.path.join(V.LOGS_DATA, "negctl", "negctl_b_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    V.write_json(p, out)
    print("negative controls B: %d/%d as expected, %d skipped %s -> %s" % (
        sum(r["as_expected"] for r in res.values()), len(res), len(skipped), sorted(skipped), os.path.relpath(p, V.WS)))
    sys.exit(0 if out["all_as_expected"] else 1)


if __name__ == "__main__":
    main()
