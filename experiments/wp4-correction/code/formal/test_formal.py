#!/usr/bin/env python
"""Offline tests of formal/ (tool bundle 20261212).  No GPU; everything is written inside --tmp.

    CUDA_VISIBLE_DEVICES= python test_formal.py --tmp <empty folder>
    (on tool, env nerfstudio_wp2 for numpy; reads WP2 + the va archive, paths from env.sh; OUT is replaced by --tmp/out)

 1 plan: rows per stage (A 4, B0 72, C1 34, C2 26, B1 48, D 56, E 0) = an independent expansion of 实验计划.md §3-4;
   order (clean, then each kind's critical level, then the neighbours); condition names = WP2's; conditions complete
 2 re-score rows = wp2_needed_runs.tsv, one to one; each found through WP2's manifest lock (host -> root, attempt)
 3 dry-run of A, B0, C1: commands, nothing written
 4 start.sh with stubs: phase sequence for UNTIL=controls / v1 / v2, failure behaviour (STOPPED, FAIL lines, exit codes)
 5 analyze.py: decision numbers, intervals, WP2's critical points, end-to-end on synthetic runs, --seeds
Prints PASS / FAIL per check and "TESTS: n passed, m failed"; exit 1 if any failed.
"""
import argparse
import csv
import json
import os
import re
import shutil
import stat
import subprocess
import sys

sys.dont_write_bytecode = True                             # nothing written into the bundle
HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = []


def check(name, cond, info=""):
    RESULTS.append(bool(cond))
    print("%s  %s%s" % ("PASS" if cond else "FAIL", name, ("  -- " + str(info)) if info and not cond else ""), flush=True)
    return cond


def env_from_sh(out):
    """environment of env.sh (tool defaults), OUT replaced"""
    o = subprocess.run(["bash", "-c", "source '%s/env.sh' && env -0" % HERE], stdout=subprocess.PIPE, check=True).stdout
    e = dict(x.split("=", 1) for x in o.decode().split("\0") if "=" in x)
    e["OUT"] = out
    e["PYTHONDONTWRITEBYTECODE"] = "1"                       # subprocesses too (analyze.py imports formal)
    return e


# ------------------------------------------------------------------------------------------------ 1, 2: plan
RANK = {"pose_rot": [4, 3, 5], "pose_trans": [4, 3, 5], "drift_scale": [4, 3], "drift_yaw": [4, 3], "exposure": [5, 4],
        "blur": [6, 5], "noise": [5], "stride": [2]}          # 实验计划.md §4: critical level first, then the neighbours
CRIT = {"pose_rot": 4, "pose_trans": 4, "drift_scale": 4, "drift_yaw": 4, "exposure": 5, "blur": 6, "noise": 5, "stride": 2}
WINDOW = {"pose_rot": [3, 4, 5], "pose_trans": [3, 4, 5], "drift_scale": [3, 4], "drift_yaw": [3, 4], "exposure": [4, 5],
          "blur": [5, 6], "noise": [5], "stride": [2]}


def expected_plan():
    """实验计划.md §3 (method per cell) and §4 (stages), written out independently of formal.py"""
    pose_wp2 = ["pose_rot", "pose_trans", "drift_scale", "drift_yaw"]
    cells = [("clean", 0)] + [(kd, l) for kd, ls in WINDOW.items() for l in ls]
    main = "so3hi_exp_linear"
    abl = {"clean": ["so3hi", "exp_linear", "so3hi_exp_blur"], "pose_rot": ["so3hi"], "pose_trans": ["so3hi"],
           "exposure": ["exp_linear"], "blur": ["so3hi_exp_blur"]}
    E = []
    for sc in ("fr1", "fr3"):
        E += [("A", "train", sc, "clean", 0, 0, m) for m in ("fixed", "so3")]
        E += [("B0", "rescore", sc, "clean", 0, k, m) for k in range(5) for m in ("fixed", "so3")]
        for kd, l in cells[1:]:
            E += [("B0", "rescore", sc, kd, l, 0, m) for m in (["fixed", "so3"] if kd in pose_wp2 else ["fixed"])]
            if kd not in ("noise", "stride"):
                E += [("B1", "rescore", sc, kd, l, 1, m) for m in (["fixed", "so3"] if kd in pose_wp2 else ["fixed"])]
        for kd, l in cells:
            E += [("C1", "train", sc, kd, l, 0, main)]
            E += [("C2", "train", sc, kd, l, 0, m) for m in abl.get(kd, [])]
            if kd not in ("noise", "stride"):
                E += [("D", "train", sc, kd, l, 1, m) for m in [main] + abl.get(kd, [])]
    return E


def test_plan(F, c, rows):
    n = {}
    for r in rows:
        n[r["stage"]] = n.get(r["stage"], 0) + 1
    want = {"A": 4, "B0": 72, "C1": 34, "C2": 26, "B1": 48, "D": 56}
    check("1.1 rows per stage %s" % want, n == want, n)
    check("1.2 PLAN_COUNTS in formal.py = the plan's numbers", F.PLAN_COUNTS == dict(want, E=0), F.PLAN_COUNTS)
    got = [(r["stage"], r["action"], r["scene"], r["kind"], int(r["level"]), int(r["k"]), r["method"]) for r in rows]
    exp = expected_plan()
    check("1.3 no duplicate rows", len(set(got)) == len(got))
    check("1.4 rows = independent expansion of 实验计划.md §3-4", sorted(got) == sorted(exp),
          "missing %s, extra %s" % (sorted(set(exp) - set(got))[:5], sorted(set(got) - set(exp))[:5]))
    good = True
    for st in want:
        sr = [r for r in rows if r["stage"] == st]
        rk = [-1 if r["kind"] == "clean" else RANK[r["kind"]].index(int(r["level"])) for r in sr]
        if st == "B0":                                     # clean k0-k4 first, then the window k0
            rk = [x for x, r in zip(rk, sr) if r["k"] == "0" and r["kind"] != "clean"]
        good &= rk == sorted(rk)
        first = {}
        for r in sr:
            first.setdefault(r["kind"], int(r["level"]))
        good &= all(first[kd] == CRIT[kd] for kd in first if kd != "clean")
    check("1.5 order in every stage: clean, critical levels (L4; exposure/noise L5; blur L6; stride L2), neighbours", good)
    names, seen = True, 0
    for sc in F.SCENES:
        L = F.read_json(os.path.join(c.wp2, "data", F.SCENES[sc], "levels.json"))["kinds"]
        for r in rows:
            if r["scene"] == sc and r["kind"] != "clean":
                seen += 1
                lv = int(r["level"])
                names &= float(r["value"]) == float(L[r["kind"]]["levels"][lv - 1])
                if r["k"] == "0":
                    names &= F.cond_name(r) == os.path.basename(L[r["kind"]]["k0_condition_dirs"][lv - 1])
    nonclean = sum(r["kind"] != "clean" for r in rows)
    check("1.6 level values and k0 condition names = WP2's levels.json (%d rows)" % seen, names and seen == nonclean > 0)
    conds = {(r["scene"], F.cond_name(r)): r for r in rows}
    where = {}
    for key, r in conds.items():
        src = [s for s in F.cond_sources(c, r) if F.condition_complete(s)]
        where[key] = "tool" if src and src[0].startswith(c.wp2 + "/") else ("archive" if src else "MISSING")
    cnt = {w: sum(v == w for v in where.values()) for w in ("tool", "archive", "MISSING")}
    check("1.7 every condition complete on tool or in the archive (50)", len(conds) == 50 and cnt["MISSING"] == 0,
          "%d conditions %s; missing %s" % (len(conds), cnt, [k for k, v in where.items() if v == "MISSING"][:5]))
    print("      conditions: %s" % cnt)
    names_tsv = set()
    with open(F.NEEDED, newline="") as fh:
        for t in csv.DictReader(fh, delimiter="\t"):
            names_tsv.add(t["run_id"].rsplit("_", 1)[0])
    check("1.8 condition of every re-score row = the WP2 run's condition (run id prefix)",
          len(names_tsv) > 0 and sum(r["action"] == "rescore" for r in rows) == 120 and all("%s_k%s" % (r["cond"], r["k"]) in names_tsv for r in rows if r["action"] == "rescore"))


def test_rescore(F, c, rows):
    with open(F.NEEDED, newline="") as fh:
        T = list(csv.DictReader(fh, delimiter="\t"))
    rs = [r for r in rows if r["action"] == "rescore"]
    a = sorted((r["scene"], r["kind"], int(r["level"]), int(r["k"]), r["method"], F.run_id(r)) for r in rs)
    b = sorted((t["scene"], t["kind"], int(t["level"]), int(t["k"]), t["arm"], t["run_id"]) for t in T)
    check("2.1 re-score rows (B0 + B1 = %d) = wp2_needed_runs.tsv (%d), one to one" % (len(a), len(b)), a == b)
    lock = c.lock()
    good, hosts, bad = True, {}, []
    for r in rs:
        rid = F.run_id(r)
        m = lock[rid]
        root = c.wp2 if m["host"] == "tool" else c.arch
        want = os.path.join(root, "outputs", r["scene"], "runs", rid, "a%d" % m["attempt"])
        got = F.wp2_attempt(c, r)
        if got != want:
            good = False
            bad.append((rid, got, want))
        hosts[m["host"]] = hosts.get(m["host"], 0) + 1
    tsvw = {}
    for t in T:
        tsvw[t["where"]] = tsvw.get(t["where"], 0) + 1
    check("2.2 every re-score run found through the manifest lock (host -> root, a<attempt>) (%d)" % len(rs), good and len(rs) == 120, bad[:3])
    check("2.3 hosts from the lock = 'where' of the tsv (va 113, tool 7)", hosts == tsvw == {"va": 113, "tool": 7}, (hosts, tsvw))
    r0 = dict(rs[0], scene="fr1", cond="fr1_clean", k="9", method="fixed")
    check("2.4 a run that is not in the lock gives None (re-score then FAILs, never retrains)", F.wp2_attempt(c, r0) is None)


# --------------------------------------------------------------------------------------------------- 3: dry-run
def test_dry(env, out):
    for st, n, kind in (("A", 4, "train"), ("B0", 72, "rescore"), ("C1", 34, "train")):
        p = subprocess.run([sys.executable, os.path.join(HERE, "formal.py"), "run", "--stage", st, "--gpu", "0", "--dry-run"],
                           env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        lines = p.stdout.splitlines()
        heads = [x for x in lines if x.startswith("# %s " % st)]
        tr = [x for x in lines if "robust3dgs.wp2.train" in x]
        ev = [x for x in lines if "robust3dgs.wp2.evaluate" in x]
        ok = p.returncode == 0 and len(heads) == n and len(ev) == n and len(tr) == (n if kind == "train" else 0)
        if kind == "rescore":
            ok &= all("--out-dir %s/wp2_rescore/" % out in x and re.search(r"--run-dir /\S+/outputs/fr[13]/runs/\S+/a\d+ ", x)
                      for x in ev)
        else:
            ok &= all("--wp2-root %s/vamr/wp2v2" % out in x and "--skip-existing" in x for x in tr)
        if st == "C1":
            ok &= all("--method so3hi_exp_linear" in x and "--k 0" in x for x in tr)
        check("3.%s dry-run %s: %d runs, %s commands" % (st, st, n, kind), ok, p.stdout[-300:])
        with open(os.path.join(out, "..", "dryrun_%s.txt" % st), "w") as fh:
            fh.write(p.stdout)
    check("3.x dry-run wrote no logs/ and no claims/", not os.path.exists(os.path.join(out, "logs"))
          and not os.path.exists(os.path.join(out, "claims")))


# ----------------------------------------------------------------------------------------------- 4: start.sh
STUB_PY = """#!/bin/bash
echo "PY $*" >> "$TRACE"
if [ "$1" = analyze.py ]; then k=analyze; else k=$2; fi
v="STUB_RC_$k"; exit ${!v:-0}
"""
STUB_RUN = """#!/bin/bash
echo "RUN $*" >> "$TRACE"
k=${1//,/_}; v="STUB_RC_RUN_$k"; exit ${!v:-0}
"""


def stub_tree(tmp):
    d = os.path.join(tmp, "stub")
    shutil.rmtree(d, ignore_errors=True)
    for x in ("formal", "bin", "home/miniforge3/etc/profile.d"):
        os.makedirs(os.path.join(d, x))
    shutil.copy(os.path.join(HERE, "start.sh"), os.path.join(d, "formal", "start.sh"))
    files = {"formal/env.sh": "export OUT=${STUB_OUT:-%s/out} GPUS=0 CONDA_ENV=stub THREADS=1\n" % d,
             "formal/run.sh": STUB_RUN, "bin/python": STUB_PY,
             "bin/nvidia-smi": "#!/bin/bash\necho ${STUB_GPU_MB:-3}\n",
             "bin/tee": "#!/bin/bash\nif [ -n \"$STUB_TEE_DIE\" ]; then head -n 3 > /dev/null; exit 1; fi\nexec /usr/bin/tee \"$@\"\n",
             "home/miniforge3/etc/profile.d/conda.sh": "conda() { return ${STUB_CONDA_RC:-0}; }\n"}
    for p, text in files.items():
        with open(os.path.join(d, p), "w") as fh:
            fh.write(text)
        os.chmod(os.path.join(d, p), 0o755)
    return d


def start(tmp, until=None, args=(), **rc):
    d = stub_tree(tmp)
    trace = os.path.join(d, "trace")
    e = dict(os.environ, HOME=os.path.join(d, "home"), PATH=os.path.join(d, "bin") + ":" + os.environ["PATH"], TRACE=trace)
    e.pop("UNTIL", None)
    e.pop("TEST_ITERS", None)
    if until is not None:
        e["UNTIL"] = until
    e.pop("WP4_START_LOGGED", None)
    e.update({k: str(v) for k, v in rc.items()})
    if rc.pop("NO_ENV_SH", None):
        os.remove(os.path.join(d, "formal", "env.sh"))
    p = subprocess.run(["bash", os.path.join(d, "formal", "start.sh")] + list(args), env=e, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True, timeout=60)
    t = open(trace).read().splitlines() if os.path.exists(trace) else []
    log = os.path.join(d, "out", "start.log")
    return p.returncode, t, p.stdout, (open(log).read() if os.path.exists(log) else "")


def test_start(tmp):
    pre = ["PY formal.py preflight --gpu 0", "PY formal.py plan", "PY formal.py prepare --stages A,B0,C1,C2,B1,D",
           "RUN smoke 0", "RUN A,B0 0 --kind clean", "PY formal.py controls"]
    st = "PY formal.py status"
    v1 = ["RUN B0 0", st, "RUN C1 0", st, "RUN C2 0", st]
    rep = lambda n, s: ["PY analyze.py --out %s/stub/out/report_%s --seeds %s" % (tmp, n, s),
                        "PY analyze.py --out %s/stub/out/report_%s_localw --score localw --seeds %s" % (tmp, n, s)]
    v2 = ["RUN B1 0", st, "RUN D 0", st]
    cases = [
        ("controls", dict(), 0, pre + [st], "DONE: the controls"),
        ("v1", dict(), 0, pre + v1 + rep("v1", "0") + [st], "DONE: report v1"),
        (None, dict(), 0, pre + v1 + rep("v1", "0") + v2 + rep("v2", "0,1") + [st], "DONE: report v2"),
        ("v2", dict(), 0, pre + v1 + rep("v1", "0") + v2 + rep("v2", "0,1") + [st], "DONE: report v2"),
        ("v2", dict(STUB_RC_controls=1), 1, pre, "STOPPED: FAIL: the controls do not reproduce WP2"),
        ("v2", dict(STUB_RC_RUN_smoke=1), 1, pre[:4], "STOPPED: FAIL: the trial run failed"),
        ("v2", dict(STUB_RC_preflight=1), 1, pre[:1], "STOPPED: FAIL: preflight failed"),
        ("v2", dict(STUB_RC_prepare=1), 1, pre[:3], "STOPPED: FAIL: conditions could not be prepared"),
        ("controls", dict(STUB_RC_RUN_A_B0=1), 1, pre[:5], "STOPPED: FAIL: a control run failed"),
        ("v1", dict(STUB_RC_RUN_C1=1), 1, pre + v1 + rep("v1", "0") + [st], "had failures: C1"),
        ("v1", dict(STUB_RC_RUN_C1=3), 1, pre + v1[:3], "STOPPED: FAIL: stage C1 stopped (exit 3)"),
        ("v1", dict(STUB_RC_analyze=1), 1, pre + v1 + rep("v1", "0") + [st], "had failures: report_v1 report_v1_localw"),
        ("v2", dict(STUB_GPU_MB=5000), 1, [], "STOPPED: FAIL: GPU 0 is in use"),
        ("foo", dict(), 2, [], "STOPPED: FAIL: UNTIL must be controls, v1 or v2"),
        ("v2", dict(args=["E"]), 2, [], "STOPPED: FAIL: start.sh takes no arguments"),
        ("v2", dict(STUB_RC_plan=1), 1, pre[:2], "STOPPED: FAIL: the plan could not be written"),
        ("controls", dict(STUB_RC_status=1), 1, pre + [st], "had failures: status"),
        ("v2", dict(STUB_CONDA_RC=1), 1, [], "STOPPED: FAIL: conda environment stub"),
        ("v2", dict(STUB_OUT="/proc/no_such_dir/out"), 2, [], "FAIL: cannot write /proc/no_such_dir/out/start.log"),
        ("v2", dict(NO_ENV_SH=1), 2, [], "FAIL: env.sh"),
        ("controls", dict(WP4_START_LOGGED=1), 0, pre + [st], "DONE: the controls"),  # a marker from outside is ignored
        ("v2", dict(STUB_TEE_DIE=1), 141, [], "STOPPED: FAIL: writing"),             # killed at its next write
    ]
    for i, (until, rc, code, seq, text) in enumerate(cases, 1):
        got, t, so, log = start(tmp, until, **rc)
        ok = got == code and t[:len(seq)] == seq and (t == seq or "STUB_TEE_DIE" in rc) and ("FAIL" in so) == (code != 0)
        ok &= bool(so.strip()) and text in so.strip().splitlines()[-1]               # the last line says why
        if not set(rc) & {"STUB_OUT", "NO_ENV_SH", "STUB_TEE_DIE"}:                  # logged in start.log as well
            ok &= text in log and log.strip().splitlines()[-1] == so.strip().splitlines()[-1]
        check("4.%d start.sh UNTIL=%s %s -> exit %d, %d steps, '%s'" % (i, until, rc or "", code, len(seq), text), ok,
              "exit %s, trace %s, tail %s" % (got, t[len(seq) - 2:] if t else t, so.strip().splitlines()[-2:]))


# ----------------------------------------------------------------------------------------------- 5: analyze.py
def fake_eval(d, views, psnr, ate=1.0, ng=300000):
    os.makedirs(d, exist_ok=True)
    st = {s: {v: {"psnr": psnr + (0.0 if s != "tto" else 1.0), "ssim": 0.8, "lpips": 0.2} for v in views}
          for s in ("aligned", "local", "localw", "tto")}
    summ = {s: {"psnr_mean": psnr, "lpips_mean": 0.2} for s in st}
    with open(os.path.join(d, "val_metrics.json"), "w") as fh:
        json.dump({"split": "val", "score_types": st, "summary": summ}, fh)
    with open(os.path.join(d, "val_record.json"), "w") as fh:
        json.dump({"trajectory": {"after": {"ate_trans_cm": ate}}, "n_gaussians": ng}, fh)


def test_analyze(F, c, rows, env, tmp):
    import analyze as A
    va = "MIN_ADV, SIDE, COLLAPSE, ATE_MARGIN, N_BOOT = 0.2, -0.1, 1.0, 0.2, 2000"
    check("5.1 decision numbers line unchanged", va in open(os.path.join(HERE, "analyze.py")).read().splitlines())
    iv = A.interval
    check("5.2 interval()", iv([(3, .5), (4, 1.5), (5, 3)]) == "L3-L4" and iv([(3, 1.2), (4, 2)]) == "<= L3"
          and iv([(3, .1), (4, .2), (5, .9)]) == "> L5" and iv([(3, .5), (5, 2)]) == "L3-L5" and iv([(2, 1.0)]) == "> L2")
    W = A.wp2_critical(c)
    exp = {}
    for kd in ("pose_rot", "pose_trans", "drift_scale", "drift_yaw"):
        exp.update({("fr1", kd, "fixed"): "L3-L4", ("fr3", kd, "fixed"): "L3-L4"})
    exp.update({("fr1", "exposure", "fixed"): "L4-L5", ("fr3", "exposure", "fixed"): "L4-L5",
                ("fr1", "noise", "fixed"): "L4-L5", ("fr3", "noise", "fixed"): "L4-L5",
                ("fr1", "blur", "fixed"): "> L6", ("fr3", "blur", "fixed"): "> L6",
                ("fr1", "stride", "fixed"): "L1-L2", ("fr3", "stride", "fixed"): "<= L1",
                ("fr1", "pose_rot", "so3"): "L4-L5", ("fr3", "pose_rot", "so3"): "L4-L5",
                ("fr1", "pose_trans", "so3"): "L4-L5",        # WP2 table: so3 fr1 L5 = 1.01 dB (just above 1)
                ("fr3", "pose_trans", "so3"): "L4-L5",
                ("fr1", "drift_scale", "so3"): "L3-L4", ("fr3", "drift_scale", "so3"): "L3-L4",
                ("fr1", "drift_yaw", "so3"): "L3-L4", ("fr3", "drift_yaw", "so3"): "L4-L5"})
    diff = {k: (W.get(k), v) for k, v in exp.items() if W.get(k) != v}
    diff.update({k: (v, None) for k, v in W.items() if k not in exp})            # nothing unexpected either
    check("5.3 WP2's fixed / so3 intervals from levels.csv = data/wp2_window_table.md (实验计划.md §1)", not diff, diff)

    # synthetic finished runs: fixed and main on clean + pose_rot, k0 and k1 (k1 = 0 dB, must not count with --seeds 0)
    out = env["OUT"]
    views = {sc: [f["rgb"] for f in F.read_json(os.path.join(c.wp2, "data", long, "split.json"))["frames"] if f["split"] == "val"]
             for sc, long in F.SCENES.items()}
    psnr = {("fixed", 0): 25.0, ("fixed", 3): 24.5, ("fixed", 4): 21.0, ("fixed", 5): 16.0,
            (F.MAIN, 0): 26.0, (F.MAIN, 3): 25.9, (F.MAIN, 4): 25.5, (F.MAIN, 5): 24.0,
            ("so3", 0): 25.0, ("so3", 3): 25.0, ("so3", 4): 24.8, ("so3", 5): 19.0}
    n = 0
    for r in rows:
        key = (r["method"], int(r["level"]))
        if r["kind"] in ("clean", "pose_rot") and key in psnr and r["stage"] in ("A", "B0", "B1", "C1", "D"):
            fake_eval(F.eval_dir(c, r), views[r["scene"]], psnr[key] if r["k"] == "0" else 0.0,
                      ng=300000 if r["k"] == "0" else 500000)
            n += 1
            if r["action"] == "train":
                with open(os.path.join(F.train_dir(c, r), "cost.json"), "w") as fh:
                    json.dump({"process_time_s": 600.0 if r["k"] == "0" else 1200.0, "peak_gpu_mem_allocated_mb": 2048.0
                               if r["k"] == "0" else 4096.0, "peak_gpu_mem_reserved_mb": 5000.0}, fh)
    rep = os.path.join(tmp, "report")
    p = subprocess.run([sys.executable, os.path.join(HERE, "analyze.py"), "--out", rep, "--score", "localw", "--seeds", "0"],
                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    md = open(os.path.join(rep, "report.md")).read() if p.returncode == 0 else p.stdout[-800:]
    check("5.4 analyze.py runs on synthetic runs (%d fake runs)" % n, p.returncode == 0, md)
    k0 = sum(1 for r in rows if r["k"] == "0" and r["kind"] in ("clean", "pose_rot") and (r["method"], int(r["level"])) in psnr
             and r["stage"] in ("A", "B0", "C1"))
    check("5.5 --seeds 0 uses k0 only", "repeats k = 0." in md and "%d finished runs" % (k0 - 4) in md, md[:200])
    check("5.6 critical point: main L4-L5, fixed L3-L4, so3 L4-L5; WP2 columns filled",
          re.search(r"\| pose_rot \| so3hi\+exp \| L3 0\.10, L4 0\.50, L5 2\.00 \| L4-L5 \| L3-L4 / L3-L4 \| L4-L5 / L4-L5 \|", md)
          and re.search(r"\| pose_rot \| fixed \| L3 0\.50, L4 4\.00, L5 9\.00 \| L3-L4 \|", md)
          and re.search(r"\| pose_rot \| so3 \| L3 0\.00, L4 0\.20, L5 6\.00 \| L4-L5 \|", md), md[md.find("## Critical"):][:900])
    check("5.7 cost table: fixed / so3 from stage A, main from C1 (10.0 min, 2.00 GiB, 0.30 M)",
          re.search(r"\| fixed \| 2 \| 10\.0 \| 2\.00 \| 0\.30 \| 0 \|", md) and re.search(r"\| so3hi\+exp \| 2 \| 10\.0 \| 2\.00 \| 0\.30 \| 7 \|", md),
          md[md.find("## Cost"):][:500])
    check("5.8 winner table: main wins pose_rot L3 / L4 / L5 (+1.40 / +4.50 / +8.00 over fixed)",
          re.search(r"\| pose_rot \| – \| – \| \*\*so3hi\+exp \+1\.40\*\* \| \*\*so3hi\+exp \+4\.50\*\* \| \*\*so3hi\+exp \+8\.00\*\* \| – \|", md),
          md[md.find("| kind | L1"):][:400])
    p2 = subprocess.run([sys.executable, os.path.join(HERE, "analyze.py"), "--out", rep + "_v2", "--seeds", "0,1"],
                        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    md2 = open(os.path.join(rep + "_v2", "report.md")).read() if p2.returncode == 0 else p2.stdout[-800:]
    p3 = subprocess.run([sys.executable, os.path.join(HERE, "formal.py"), "run", "--stage", "C1,D", "--gpu", "0", "--dry-run"],
                        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    left = [x for x in p3.stdout.splitlines() if x.startswith("# ")]
    done = [r for r in rows if r["stage"] in ("C1", "D") and r["kind"] in ("clean", "pose_rot") and r["method"] == F.MAIN]
    check("5.10 re-run: finished runs are skipped (C1 + D: %d of 90 finished -> %d listed)" % (len(done), 90 - len(done)),
          p3.returncode == 0 and len(done) == 16 and len(left) == 90 - 16
          and not any(F.run_id(r) in " ".join(left).split() for r in done), p3.stdout[-300:])
    check("5.9 --seeds 0,1 adds the k1 runs", p2.returncode == 0 and "repeats k = 0,1." in md2 and "%d finished runs" % (k0 - 4 + 24) in md2, md2[:300])
    check("5.11 cost with --seeds 0,1: main = mean of C1 k0 and D k1 (15.0 min, 3.00 GiB, 0.40 M); fixed only stage A k0",
          re.search(r"\| so3hi\+exp \| 4 \| 15\.0 \| 3\.00 \| 0\.40 \| 7 \|", md2) and re.search(r"\| fixed \| 2 \| 10\.0 \| 2\.00 \| 0\.30 \| 0 \|", md2),
          md2[md2.find("## Cost"):][:500])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tmp", required=True, help="empty folder for every file the tests write")
    ap.add_argument("--only", default="12345")
    a = ap.parse_args()
    if not a.only or set(a.only) - set("12345"):
        sys.exit("--only: digits out of 12345")
    tmp = os.path.realpath(a.tmp)
    os.makedirs(tmp, exist_ok=True)
    if os.listdir(tmp):
        sys.exit("--tmp must be empty: %s" % tmp)
    out = os.path.join(tmp, "out")
    env = env_from_sh(out)
    os.environ.update({k: env[k] for k in ("WP2", "WP2_ARCHIVE", "OUT", "REPO")})
    sys.path.insert(0, HERE)
    import formal as F
    c = F.Ctx()
    if set(a.only) & set("1235"):
        F.write_plan(c)
        rows = F.load_plan(c)                              # as every command reads it: values are strings
    else:
        rows = []
    if "1" in a.only:
        test_plan(F, c, rows)
    if "2" in a.only:
        test_rescore(F, c, rows)
    if "3" in a.only:
        test_dry(env, c.out)
    if "4" in a.only:
        test_start(tmp)
    if "5" in a.only:
        test_analyze(F, c, rows, env, tmp)
    print("TESTS: %d passed, %d failed" % (sum(RESULTS), len(RESULTS) - sum(RESULTS)))
    return 0 if RESULTS and all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
