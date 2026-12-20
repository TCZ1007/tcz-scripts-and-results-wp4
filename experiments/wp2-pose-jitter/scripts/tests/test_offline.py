#!/usr/bin/env python
"""Offline (CPU) tests for WP2 (EXPERIMENT_PLAN §11 s03 row, §13 item 8). Written for this workspace.
  A  §2 known input -> known output: seeds, z reproducibility, Rodrigues (identity, known axis-angle -> known matrix),
     perturbation (rotation keeps the centre, translation keeps the orientation), CRN scaling, RMS definition, units,
     run naming, d_px on synthetic cameras against hand-computed values
  B  copies of WP1 scripts are byte-identical apart from the added header line; adapted files name their source + sha256
  C  P10 / training command; C06 config whitelist (tyro-built configs and the real B0 config.yml)
  D  condition builds (E0, rot, trn, INIT) pass 11_check_condition.py; P06 / §3.3 positive runs of 12_check_dataparser_wp2.py
  E  §10.2 negative controls (10): each must make its check exit non-zero
  F  §3.3 negative controls n1-n4: each must make 12_check_dataparser_wp2.py --mode full exit non-zero
  G  P07b: zero-perturbation point cloud from the generator == WP1 init_points_A.ply bitwise
  H  50_fixed_views.py on a synthetic export; wrapper consistency; 10_make_condition refuse/skip
Run: conda activate nerfstudio_wp2; cd /home/ryan/ws/vamr/wp2; python scripts/tests/test_offline.py </dev/null
No GPU (CUDA_VISIBLE_DEVICES is cleared; torch.cuda must stay uninitialised). Scratch files go to logs/tests/scratch_<ts>/ and
are deleted at the end (unless --keep). Nothing under data/ or outputs/ or WP1 is written.
"""
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
WS = os.path.dirname(SCRIPTS)
sys.path.insert(0, SCRIPTS)
import numpy as np  # noqa: E402

import collect_run as cr  # noqa: E402
import tum_lib as tl  # noqa: E402
import wp2_noise as wn  # noqa: E402

spec = importlib.util.spec_from_file_location("make_condition", os.path.join(SCRIPTS, "10_make_condition.py"))
mk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mk)

KEEP = "--keep" in sys.argv
TS = time.strftime("%Y%m%d_%H%M%S")
SCR = os.path.join(WS, "logs", "tests", "scratch_" + TS)
os.makedirs(SCR)
RESULTS = []          # (name, ok, info)
NEG = {}              # negative control -> exit code / targeted check value


def ok(name, cond, info=""):
    cond = bool(cond)
    RESULTS.append((name, cond, str(info)[:300]))
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(info)[:300]) if info != "" else ""), flush=True)
    return cond


def raises(fn, exc=Exception):
    try:
        fn()
    except exc as e:
        return True, repr(e)[:160]
    except Exception as e:
        return False, "wrong exception " + repr(e)[:160]
    return False, "no exception"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def run_py(args, out_json=None):
    """run a script with stdin=/dev/null, cwd=WS -> (exit code, parsed JSON report or None, tail)"""
    p = subprocess.run([sys.executable] + args, cwd=WS, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True)
    rep = json.load(open(out_json)) if out_json and os.path.exists(out_json) else None
    return p.returncode, rep, p.stdout[-1500:]


def writable_copy(src, dst):
    shutil.copytree(src, dst, symlinks=True)
    for root, dirs, files in os.walk(dst):
        os.chmod(root, 0o755)
        for f in files:
            if not os.path.islink(os.path.join(root, f)):
                os.chmod(os.path.join(root, f), 0o644)
    return dst


def check11(run, d, extra=()):
    out = os.path.join(SCR, "chk11_%s_%d.json" % (os.path.basename(d), len(RESULTS)))
    rc, rep, tail = run_py([os.path.join(SCRIPTS, "11_check_condition.py"), "--run", run, "--cond-dir", d, "--out", out] + list(extra), out)
    return rc, rep, tail


def check12(run, d, mode, dp_set=()):
    out = os.path.join(SCR, "chk12_%s_%s_%d.json" % (os.path.basename(d), mode, len(RESULTS)))
    args = [os.path.join(SCRIPTS, "12_check_dataparser_wp2.py"), "--run", run, "--mode", mode, "--cond-dir", d, "--out", out]
    for o, v in dp_set:
        args += ["--dp-set=%s=%s" % (o, v)]
    return run_py(args, out)


# ======================================================================================== A. §2 known answers
ok("A01 seed formula rot d0", wn.seed_for("rot", 0) == 20361201)
ok("A02 seed formula trn d2", wn.seed_for("trn", 2) == 20461203)
ok("A03 seed rejects zero family / draw 3", raises(lambda: wn.seed_for("zero", 0))[0] and raises(lambda: wn.seed_for("rot", 3))[0])
z1, z2 = wn.draw_z("rot", 1), wn.draw_z("rot", 1)
ok("A04 z reproducible bitwise", np.array_equal(z1, z2) and z1.dtype == np.float64 and z1.shape == (217, 3))
ok("A05 z = default_rng(seed).standard_normal((217,3))", np.array_equal(z1, np.random.default_rng(20261201 + 100000 + 1).standard_normal((217, 3))))
ok("A06 draws differ, families differ", not np.array_equal(wn.draw_z("rot", 0), wn.draw_z("rot", 1))
   and not np.array_equal(wn.draw_z("rot", 0), wn.draw_z("trn", 0)))
ok("A07 zero family z = 0, vec = 0", not wn.draw_z("zero", 0).any() and not wn.noise_vec("zero", 0.0, wn.draw_z("zero", 0)).any())
ok("A08 Exp(0) == I exactly", np.array_equal(wn.rodrigues([0.0, 0.0, 0.0]), np.eye(3)))
Rz = wn.rodrigues([0.0, 0.0, math.pi / 2])
ok("A09 Exp((0,0,pi/2)) = Rz(90)", np.max(np.abs(Rz - np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]]))) < 1e-15, np.max(np.abs(Rz - np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]]))))
Rx = wn.rodrigues([0.3, 0.0, 0.0])
c, s = math.cos(0.3), math.sin(0.3)
ok("A10 Exp((0.3,0,0)) = Rx(0.3)", np.max(np.abs(Rx - np.array([[1, 0, 0], [0, c, -s], [0, s, c]]))) < 1e-15)
Rp = wn.rodrigues(np.ones(3) / math.sqrt(3) * 2 * math.pi / 3)
ok("A11 Exp(120 deg about (1,1,1)/sqrt3) = cyclic permutation", np.max(np.abs(Rp - np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0.0]]))) < 1e-15,
   np.max(np.abs(Rp - np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0.0]]))))
rng = np.random.default_rng(5)
defs = []
for _ in range(200):
    r = rng.normal(size=3)
    r *= rng.uniform(0, 3.0) / np.linalg.norm(r)
    R = wn.rodrigues(r)
    defs.append(max(tl.rotation_defect(R)[0], abs(wn.rot_angle(R) - np.linalg.norm(r))))
ok("A12 random Exp: orthonormal, rot_angle(Exp(r)) = |r| (< 1e-12)", max(defs) < 1e-12, max(defs))
ok("A13 rot_angle exact for tiny angles (1e-7 rad, rel err < 1e-9)", abs(wn.rot_angle(wn.rodrigues([1e-7, 0, 0])) - 1e-7) < 1e-16)
ok("A14 |r| >= pi refused", raises(lambda: wn.rodrigues([math.pi, 0, 0]), ValueError)[0])
C = np.tile(np.eye(4), (217, 1, 1))
C[:, :3, :3] = np.array([wn.rodrigues(x) for x in rng.normal(size=(217, 3)) * 0.5])
C[:, :3, 3] = rng.normal(size=(217, 3))
vr = wn.noise_vec("rot", 2.0, wn.draw_z("rot", 0))
Pr = wn.perturb(C, "rot", vr)
ok("A15 rotation: centre bitwise unchanged, R' = R Exp(r)", np.array_equal(Pr[:, :3, 3], C[:, :3, 3]) and
   max(np.max(np.abs(Pr[i, :3, :3] - C[i, :3, :3] @ wn.rodrigues(vr[i]))) for i in range(217)) == 0.0)
vt = wn.noise_vec("trn", 4.0, wn.draw_z("trn", 0))
Pt = wn.perturb(C, "trn", vt)
ok("A16 translation: R bitwise unchanged, C' = C + t", np.array_equal(Pt[:, :3, :3], C[:, :3, :3]) and np.array_equal(Pt[:, :3, 3], C[:, :3, 3] + vt))
ok("A17 last row stays (0,0,0,1)", np.array_equal(Pr[:, 3], C[:, 3]) and np.array_equal(Pt[:, 3], C[:, 3]))
ok("A18 zero family: exact copy", np.array_equal(wn.perturb(C, "zero", np.zeros((217, 3))), C))
v1, v2 = wn.noise_vec("rot", 1.0, wn.draw_z("rot", 2)), wn.noise_vec("rot", 4.0, wn.draw_z("rot", 2))
ok("A19 CRN: same z at every level, vec(4)/vec(1) = 4", np.max(np.abs(v2 - 4 * v1)) <= 1e-15 * np.max(np.abs(v2)), np.max(np.abs(v2 - 4 * v1)))
ok("A20 units: rot 1 deg -> sigma pi/180/sqrt3 rad; trn 1 cm -> 0.01/sqrt3 m",
   wn.sigma_per_axis_si("rot", 1.0) == math.pi / 180 / math.sqrt(3) and wn.sigma_per_axis_si("trn", 1.0) == 0.01 / math.sqrt(3))
zb = np.random.default_rng(0).standard_normal((400000, 3))
rms = math.sqrt(np.mean(np.sum(wn.noise_vec("trn", 2.0, zb) ** 2, axis=1))) * 100
ok("A21 nominal level = RMS magnitude (400k samples, trn 2 cm -> %.4f cm)" % rms, abs(rms / 2.0 - 1) < 0.005)
names = {("rot", 0.125, 0): "rot_0p125deg_d0", ("trn", 16, 2): "trn_16cm_d2", ("rot", 0.354, 1): "rot_0p354deg_d1",
         ("trn", 0.5, 0): "trn_0p5cm_d0", ("rot", 1, 0): "rot_1deg_d0", ("trn", 32, 0): "trn_32cm_d0"}
ok("A22 run names (plan §6)", all(wn.run_name(*k) == v and wn.parse_run(v)["level"] == float(k[1]) for k, v in names.items()))
ok("A23 init prefix + E0", wn.run_name("rot", 1, 0, True) == "init_rot_1deg_d0" and wn.parse_run("init_trn_4cm_d0")["init"]
   and wn.parse_run("E0")["family"] == "zero")
bad = ["rot_1cm_d0", "rot_1.0deg_d0", "rot_01deg_d0", "trn_0p50cm_d0", "rot_1deg_d3", "E1", "rot_1deg", "init_E0", "rot_0p1234deg_d0"]
ok("A24 non-canonical names refused", all(raises(lambda b=b: wn.parse_run(b), ValueError)[0] for b in bad))
ok("A25 level not representable in 3 s.f. refused", raises(lambda: wn.run_name("rot", 0.1234, 0), ValueError)[0])
# d_px on synthetic cameras (hand-computed)
intr = dict(tl.INTR)
depth = np.full((480, 640), 2.0)
I4 = np.eye(4)
Tx = np.eye(4)
Tx[0, 3] = 0.01
f = wn.frame_dpx(depth, I4, Tx, intr)
n_grid = len(range(0, 480, 8)) * len(range(0, 640, 8))
ok("A26 d_px: 1 cm sideways at 2 m -> fx*0.01/2 = 2.677 px at every pixel", abs(f["mean"] - 535.4 * 0.01 / 2) < 1e-9
   and abs(f["median"] - 2.677) < 1e-9 and f["n_points"] == n_grid and f["n_dropped"] == 0, f)
intr2 = {"fx": 100.0, "fy": 100.0, "cx": 16.0, "cy": 16.0, "w": 33, "h": 33}
th = 0.01
Rr = np.eye(4)
Rr[:3, :3] = wn.rodrigues([0, 0, th])
f2 = wn.frame_dpx(np.ones((33, 33)), I4, Rr, intr2)
hand = [2 * math.sin(th / 2) * math.hypot(u - 16, v - 16) for v in range(0, 33, 8) for u in range(0, 33, 8)]
ok("A27 d_px: roll 0.01 rad -> 2 rho sin(theta/2) (hand mean %.6f)" % np.mean(hand), abs(f2["mean"] - np.mean(hand)) < 1e-9
   and abs(f2["median"] - np.median(hand)) < 1e-9 and f2["n_points"] == 25, f2)
Tz = np.eye(4)
Tz[2, 3] = 1.95
f3 = wn.frame_dpx(depth, I4, Tz, intr)
ok("A28 d_px: points at projected depth <= 0.1 m dropped and counted", f3["n_points"] == 0 and f3["n_dropped"] == n_grid, f3)
Ty = np.eye(4)
Ty[0, 3] = 3.0
f4 = wn.frame_dpx(depth, I4, Ty, intr)
ok("A29 d_px: points projected outside the image are kept", f4["n_points"] == n_grid and abs(f4["mean"] - 535.4 * 3.0 / 2) < 1e-6, f4)
dep2 = depth.copy()
dep2[:, :320] = 0.0          # invalid GT
dep2[0:8, 320:] = 6.0        # out of range
f5 = wn.frame_dpx(dep2, I4, Tx, intr)
ok("A30 d_px: GT outside [0.1, 5] m excluded", f5["n_points"] == (len(range(0, 480, 8)) - 1) * len(range(320, 640, 8)), f5)
agg = wn.dpx_over_frames([depth, np.full((480, 640), 1.0)], [I4, I4], [Tx, Tx], intr)
ok("A31 d_px over frames = mean of frame means (2.677, 5.354)", abs(agg["d_px_mean"] - (2.677 + 5.354) / 2) < 1e-9
   and abs(agg["d_px_median"] - (2.677 + 5.354) / 2) < 1e-9)

# ======================================================================================== B. copies of WP1 files
for fn in ("tum_lib.py", "30_render_test.py", "40_depth_metrics.py", "ns_runpy.py"):
    mine = open(os.path.join(SCRIPTS, fn), "rb").read().split(b"\n")
    rest = b"\n".join(mine[:1] + mine[2:])
    w = os.path.join(cr.WP1_WS, "scripts", fn)
    ok("B %s = WP1 copy + 1 header line naming source and sha256" % fn,
       hashlib.sha256(rest).hexdigest() == sha(w) and (w.encode() in mine[1]) and sha(w).encode() in mine[1])
ok("B pose_small_transform.json byte-identical to WP1", sha(os.path.join(SCRIPTS, "pose_small_transform.json")) ==
   sha(os.path.join(cr.WP1_WS, "scripts", "pose_small_transform.json")))
for fn, src in (("collect_run.py", "collect_run.py"), ("20_run_ns.sh", "20_run_ns.sh"), ("12_check_dataparser_wp2.py", "12_check_ns_dataparser.py")):
    head = open(os.path.join(SCRIPTS, fn)).read()[:1500]
    w = os.path.join(cr.WP1_WS, "scripts", src)
    ok("B %s header names WP1 source %s + its current sha256" % (fn, src), w in head and sha(w) in head)

# ======================================================================================== C. P10 + C06
b0 = cr.b0_argv()
d = cr.p10_diff(cr.train_cmd("E0"), b0)
ok("C01 P10: planned E0 command vs B0 argv within whitelist", d["ok"] and sorted(x[1] for x in d["changed"]) == ["--data", "--experiment-name"]
   and sorted(x[1] for x in d["added"]) == sorted(cr.P10_ADDED_OK) and not d["removed"], d)
ok("C02 P10: every planned run name gives a whitelisted command",
   all(cr.p10_diff(cr.train_cmd(r), b0)["ok"] for r in ("rot_0p125deg_d0", "trn_32cm_d2", "init_rot_1deg_d0")))
bad_cmd = cr.train_cmd("E0")
bad_cmd = bad_cmd[:10] + ["--pipeline.model.cull-alpha-thresh", "0.2"] + bad_cmd[10:]
ok("C03 P10: extra --pipeline.model.* option detected", not cr.p10_diff(bad_cmd, b0)["ok"])
ok("C04 P10: changed dataparser value (--downscale-factor 2) detected",
   not cr.p10_diff([x if x != "1" else "2" for x in cr.train_cmd("E0")], b0)["ok"])
ok("C05 parse_extra: empty ok, anything else refused", cr.parse_extra([]) == {} and raises(lambda: cr.parse_extra(["--max-num-iterations", "10"]), ValueError)[0])
ok("C06 option-A args are exactly the plan §3.1 four", cr.DP_OPTION_A == ["--orientation-method", "none", "--center-method", "none",
   "--auto-scale-poses", "False", "--scale-factor", "0.3719864320820986"] and float(cr.SCALE_B0_STR) == cr.SCALE_B0 ==
   cr.read_json(cr.B0_DPT)["scale"])


def tyro_config(argv):
    import io
    from contextlib import redirect_stdout, redirect_stderr
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return tyro.cli(AnnotatedBaseConfigUnion, args=argv)


cfg_e0 = tyro_config(cr.train_cmd("E0")[1:])
cfg_b0 = tyro_config(b0[1:])
r = cr.c06_config_diff(cfg_b0, cfg_e0, "E0")
ok("C07 C06: tyro(E0) vs tyro(B0 argv) differs only in whitelisted keys", r["ok"], r["diff_keys"])
b0_yml = cr.load_config_yml(cr.B0_CONFIG)
r2 = cr.c06_config_diff(b0_yml, cfg_e0, "E0")
ok("C08 C06: real B0 config.yml vs tyro(E0) differs only in whitelisted keys", r2["ok"], r2["diff_keys"])
cfg_bad = tyro_config(bad_cmd[1:])
r3 = cr.c06_config_diff(b0_yml, cfg_bad, "E0")
ok("C09 C06: extra model option outside the whitelist detected", not r3["ok"] and r3["disallowed"], r3["disallowed"])
r4 = cr.c06_config_diff(b0_yml, cfg_e0, "rot_1deg_d0")
ok("C10 C06: a data path that is not this run's condition dir is detected", not r4["ok"], r4["disallowed"])
ok("C11 stages: E0 has the C17 stages, other runs not", set(cr.stages_for("E0")) - set(cr.stages_for("rot_1deg_d0")) ==
   {"render_identity", "metrics_identity", "render_small"} and "fixed_views" in cr.stages_for("trn_1cm_d0"))
sh_txt = open(os.path.join(SCRIPTS, "20_run_ns.sh")).read()
ok("C12 20_run_ns.sh takes the ns-train argv from collect_run.py train-cmd and activates nerfstudio_wp2",
   "collect_run.py train-cmd" in sh_txt and "conda activate nerfstudio_wp2" in sh_txt and "nerfstudio_wp1" not in sh_txt
   and "--orientation-method" not in sh_txt)
for shf in ("20_run_ns.sh", "60_queue.sh", "05_guard_now.sh", "71_make_check_conditions.sh", "70_offline_tests.sh"):
    p = subprocess.run(["bash", "-n", os.path.join(SCRIPTS, shf)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    ok("C13 bash -n %s" % shf, p.returncode == 0, p.stdout)
q = subprocess.run([sys.executable, os.path.join(SCRIPTS, "collect_run.py"), "train-cmd", "--run", "trn_2cm_d1"], stdout=subprocess.PIPE,
                   stdin=subprocess.DEVNULL)
ok("C14 train-cmd CLI = train_cmd()", q.stdout.decode().split("\0")[:-1] == cr.train_cmd("trn_2cm_d1"))

# ======================================================================================== D. builds + positive checks
wp1 = mk.load_wp1()
D = {}
t0 = time.time()
for fam, lev, drw, init in (("zero", 0.0, 0, False), ("rot", 1.0, 0, False), ("trn", 4.0, 0, False), ("rot", 0.125, 2, False),
                            ("rot", 1.0, 0, True)):
    run = wn.run_name(fam, lev, drw, init)
    D[run] = os.path.join(SCR, "cond", run)
    os.makedirs(os.path.dirname(D[run]), exist_ok=True)
    mk.build_condition(fam, lev, drw, init, D[run], wp1=wp1, log=lambda *a: None)
ok("D00 built E0, rot_1deg_d0, trn_4cm_d0, rot_0p125deg_d2, init_rot_1deg_d0 in scratch (%.0f s)" % (time.time() - t0), True)
for run, d in D.items():
    rc, rep, tail = check11(run, d)
    ok("D01 11_check_condition %s exit 0, all P checks true" % run, rc == 0 and rep and rep["ok"], tail if rc else "")
    if run == "E0":
        e0rep = rep
nz = np.load(os.path.join(D["rot_1deg_d0"], "noise.npz"))
st = json.load(open(os.path.join(D["rot_1deg_d0"], "noise_stats.json")))
ok("D02 rot 1 deg: measured RMS / nominal within [0.85, 1.15], vec = (pi/180/sqrt3) z exactly",
   0.85 <= st["measured_rms_over_nominal"] <= 1.15 and np.array_equal(nz["vec"], (math.pi / 180.0 / math.sqrt(3)) * nz["z"]), st["measured_rms_over_nominal"])
st0 = json.load(open(os.path.join(D["E0"], "noise_stats.json")))
ok("D03 E0: d_px ~ 0 (< 1e-9 px)", st0["d_px"]["d_px_mean"] < 1e-9, st0["d_px"])
mi = json.load(open(os.path.join(D["init_rot_1deg_d0"], "CONDITION_MANIFEST.json")))["pointcloud"]
ok("D04 INIT: built twice identical, sources = 217 train frames", mi["built_twice_identical"] and len(mi["source_frame_files"]) == 217, {k: mi[k] for k in ("n_final", "cap_applied", "n_minus_wp1")})
rc, rep, tail = check12("E0", D["E0"], "full")
ok("D05 12_check_dataparser E0 --mode full: exit 0, all §3.3 rows", rc == 0 and rep["ok"], tail if rc else rep["max_abs_diff"])
rc, rep, tail = check12("rot_1deg_d0", D["rot_1deg_d0"], "p06")
ok("D06 12_check_dataparser rot_1deg_d0 --mode p06: exit 0", rc == 0 and rep["ok"], tail if rc else rep["max_abs_diff"])
rc, rep, tail = check12("rot_1deg_d0", D["rot_1deg_d0"], "full")
ok("D07 full mode on a perturbed run fails exactly on train cameras (sanity of the full table)",
   rc != 0 and rep["checks"]["train_c2w_within_1e-6"] is False and all(v for k, v in rep["checks"].items() if k != "train_c2w_within_1e-6"),
   {k: v for k, v in (rep or {}).get("checks", {}).items() if not v})

# ======================================================================================== E. §10.2 negative controls
def neg(name, rc, rep, key):
    val = (rep or {}).get("checks", {}).get(key)
    NEG[name] = {"exit_code": rc, "target_check": key, "target_value": val,
                 "failed_checks": sorted(k for k, v in (rep or {}).get("checks", {}).items() if v is not True)}
    ok("E %s -> exit %d, %s = %s" % (name, rc, key, val), rc != 0 and val is False, NEG[name]["failed_checks"])


def mod_json(p, fn):
    j = json.load(open(p))
    fn(j)
    with open(p, "w") as f:
        json.dump(j, f, indent=1)


test0 = wp1["test"][0]
train5, train6 = wp1["train"][5], wp1["train"][6]
# P01: one test-frame pose changed by 1e-6
dd = writable_copy(D["E0"], os.path.join(SCR, "neg", "P01"))
mod_json(os.path.join(dd, "transforms.json"), lambda j: [fr["transform_matrix"][0].__setitem__(3, fr["transform_matrix"][0][3] + 1e-6)
                                                          for fr in j["frames"] if fr["file_path"] == test0])
neg("P01 test pose +1e-6", *check11("E0", dd)[:2], "P01_test_frames_unchanged")
# P02: one training-frame RGB path replaced by another frame's
dd = writable_copy(D["rot_1deg_d0"], os.path.join(SCR, "neg", "P02"))
mod_json(os.path.join(dd, "transforms.json"), lambda j: [fr.__setitem__("file_path", train6) for fr in j["frames"] if fr["file_path"] == train5])
neg("P02 train RGB path swapped", *check11("rot_1deg_d0", dd)[:2], "P02_train_frames_only_pose_changes")


def mod_npz(p, fn):
    z = dict(np.load(p))
    fn(z)
    np.savez(p, **z)


# P03: one element of vec changed
dd = writable_copy(D["rot_1deg_d0"], os.path.join(SCR, "neg", "P03"))
mod_npz(os.path.join(dd, "noise.npz"), lambda z: z["vec"].__setitem__((5, 1), z["vec"][5, 1] + 1e-9))
neg("P03 vec element changed", *check11("rot_1deg_d0", dd)[:2], "P03_noise_file_consistent")
# P04: E0 vec one element non-zero
dd = writable_copy(D["E0"], os.path.join(SCR, "neg", "P04"))
mod_npz(os.path.join(dd, "noise.npz"), lambda z: z["vec"].__setitem__((0, 0), 1e-6))
neg("P04 E0 vec non-zero", *check11("E0", dd)[:2], "P04_zero_level_equals_original")


# P05: translation without the 1/sqrt3 (consistent everywhere else)
def no_sqrt3(family, level, z):
    return wn.level_si(family, level) * np.asarray(z, dtype=np.float64)


dd = os.path.join(SCR, "neg", "P05")
mk.build_condition("trn", 4.0, 0, False, dd, wp1=wp1, noise_override=no_sqrt3, log=lambda *a: None)
neg("P05 translation missing 1/sqrt3", *check11("trn_4cm_d0", dd)[:2], "P05_measured_matches_definition")
# P06: scale-factor 1.0
rc, rep, _ = check12("E0", D["E0"], "p06", [("--scale-factor", "1.0")])
NEG["P06 scale-factor 1.0"] = {"exit_code": rc, "target_check": "scale_bitwise_equal", "target_value": (rep or {}).get("checks", {}).get("scale_bitwise_equal"),
                               "failed_checks": sorted(k for k, v in (rep or {}).get("checks", {}).items() if v is not True)}
ok("E P06 scale-factor 1.0 -> exit %d" % rc, rc != 0 and rep["checks"]["scale_bitwise_equal"] is False, NEG["P06 scale-factor 1.0"]["failed_checks"])
# P07: PLY one point fewer
dd = writable_copy(D["rot_1deg_d0"], os.path.join(SCR, "neg", "P07"))
xyz, rgb = tl.read_ply(os.path.join(dd, cr.COND_PLY))
tl.write_ply(os.path.join(dd, cr.COND_PLY), xyz[:-1], rgb[:-1])
neg("P07 PLY one point fewer", *check11("rot_1deg_d0", dd)[:2], "P07_ply")
# P08: witness on a scratch copy of a small WP1 subtree; one file's mtime changed
wsrc = os.path.join(cr.WP1_WS, "scripts", "ns_wp1_plugin")
wcp = os.path.join(SCR, "neg", "P08_tree")
shutil.copytree(wsrc, wcp)          # copy2: sizes + mtimes preserved
w0 = cr.dir_witness(wcp)[0]
p_ok = subprocess.run([sys.executable, os.path.join(SCRIPTS, "collect_run.py"), "witness", "--root", wcp, "--expect", w0],
                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE).returncode
w_bash = subprocess.run('cd "%s" && find . -printf "%%p %%s %%T@\\n" | LC_ALL=C sort | sha256sum' % wcp, shell=True, executable="/bin/bash",
                        stdout=subprocess.PIPE, universal_newlines=True).stdout.split()[0]
ok("E P08 dir_witness() = the s00 bash command on the copy", w0 == w_bash, (w0[:12], w_bash[:12]))
wreal = cr.witness_compare(cr.WP1_WS, cr.WP1_WITNESS_EXPECTED)
ok("E P08 positive: real WP1 directory witness == s00 value (read-only)", wreal["equal"] and wreal["n_entries"] == 7508, wreal)
victim = os.path.join(wcp, "pyproject.toml")
stt = os.stat(victim)
os.utime(victim, ns=(stt.st_atime_ns, stt.st_mtime_ns + 1_000_000_000))
p_bad = subprocess.run([sys.executable, os.path.join(SCRIPTS, "collect_run.py"), "witness", "--root", wcp, "--expect", w0],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE).returncode
NEG["P08 witness copy, mtime changed"] = {"exit_code": p_bad, "exit_code_unchanged_copy": p_ok, "target_check": "witness equal",
                                          "target_value": cr.witness_compare(wcp, w0)["equal"]}
ok("E P08 witness: unchanged copy exit 0, mtime changed -> exit %d, equal = %s" % (p_bad, NEG["P08 witness copy, mtime changed"]["target_value"]),
   p_ok == 0 and p_bad != 0 and NEG["P08 witness copy, mtime changed"]["target_value"] is False)
# P09: a sha256 in CONDITION_MANIFEST changed by one hex digit
dd = writable_copy(D["E0"], os.path.join(SCR, "neg", "P09"))


def flip(j):
    s = j["sha256"]["transforms.json"]
    j["sha256"]["transforms.json"] = ("0" if s[0] != "0" else "1") + s[1:]


mod_json(os.path.join(dd, "CONDITION_MANIFEST.json"), flip)
neg("P09 manifest sha256 one digit", *check11("E0", dd)[:2], "P09_manifest_complete_and_sha256")
# P10: training command with one more --pipeline.model.* option
neg("P10 extra --pipeline.model option", *check11("E0", D["E0"], ["--train-cmd-json", json.dumps(bad_cmd)])[:2], "P10_train_cmd_within_whitelist")

# ======================================================================================== F. §3.3 negatives n1-n4 (mode full)
def neg33(name, rc, rep):
    failed = sorted(k for k, v in (rep or {}).get("checks", {}).items() if v is not True)
    NEG["3.3 " + name] = {"exit_code": rc, "failed_checks": failed, "max_abs_diff": (rep or {}).get("max_abs_diff")}
    ok("F %s -> exit %d, failed %s" % (name, rc, failed), rc != 0 and bool(failed))


neg33("n1 scale-factor 1.0", *check12("E0", D["E0"], "full", [("--scale-factor", "1.0")])[:2])
dd = writable_copy(D["E0"], os.path.join(SCR, "neg", "n2"))
mod_json(os.path.join(dd, "transforms.json"), lambda j: [fr["transform_matrix"][0].__setitem__(3, fr["transform_matrix"][0][3] + 1e-4)
                                                          for fr in j["frames"] if fr["file_path"] == test0])
neg33("n2 test pose +1e-4 m", *check12("E0", dd, "full")[:2])
neg33("n3 auto-scale-poses True", *check12("E0", D["E0"], "full", [("--auto-scale-poses", "True")])[:2])
dd = writable_copy(D["E0"], os.path.join(SCR, "neg", "n4"))
raw_by = {fr["file_path"]: fr["transform_matrix"] for fr in wp1["tf"]["frames"]}
mod_json(os.path.join(dd, "transforms.json"), lambda j: [fr.__setitem__("transform_matrix", raw_by[fr["file_path"]]) for fr in j["frames"]])
wx, wr = tl.read_ply(cr.WP1_PLY)
tl.write_ply(os.path.join(dd, cr.COND_PLY), wx, wr)
neg33("n4 data not multiplied by T_B0", *check12("E0", dd, "full")[:2])
ok("F n2: detected on test cameras", "test_c2w_within_1e-6" in NEG["3.3 n2 test pose +1e-4 m"]["failed_checks"])

# ======================================================================================== G. P07b
cm = wp1["cm"]
clean = mk.clean_c2w_cv(cm, wp1["train"])
gx, grgb, grec = mk.build_points_from_poses(cm, wp1["train"], wn.perturb(clean, "zero", np.zeros((217, 3))))
wx, wr = tl.read_ply(cr.WP1_PLY)
ok("G P07b zero-perturbation generator points == WP1 init_points_A.ply (bitwise xyz, rgb)", gx.shape == wx.shape and np.array_equal(gx, wx)
   and np.array_equal(grgb, wr) and gx.tobytes() == wx.tobytes(), grec)
pp = os.path.join(SCR, "p07b.ply")
tl.write_ply(pp, gx, grgb)
ok("G P07b rewritten PLY sha256 == WP1 CONVERT_MANIFEST ply sha256", sha(pp) == cm["sha256"]["ply"] == sha(cr.WP1_PLY))
ok("G clean poses from groundtruth == WP1 transforms.json (OpenCV), max abs diff 0",
   float(np.max(np.abs(clean - np.array([tl.gl_to_cv(np.array(raw_by[n])) for n in wp1["train"]])))) == 0.0)

# ======================================================================================== H. fixed views, refuse/skip
fv = os.path.join(SCR, "fv")
exp = os.path.join(fv, "export")
base = os.path.join(exp, "test", "ours_29999")
for sub in ("renders", "depth_m", "alpha"):
    os.makedirs(os.path.join(base, sub))
split_test = [l.split("\t")[2].strip() for l in open(cr.SPLIT_FILE) if l.startswith("test")]
with open(os.path.join(exp, "names.txt"), "w") as f_:
    f_.write("\n".join(split_test) + "\n")
from PIL import Image  # noqa: E402
import cv2  # noqa: E402
rawd = os.path.join(fv, "raw")
os.makedirs(os.path.join(rawd, "depth"))
dmap, per_frame, pv = {}, [], {"PSNR": {}, "SSIM": {}, "LPIPS": {}}
for i, n in enumerate(split_test):
    gt = np.full((480, 640), 10000, np.uint16)       # 2 m
    gt[:40, :] = 0                                    # invalid
    cv2.imwrite(os.path.join(rawd, "depth", "%d.png" % i), gt)
    dmap[n] = "depth/%d.png" % i
    pred = np.full((480, 640), 2.1, np.float32)
    alp = np.ones((480, 640), np.float32)
    alp[100:140, :] = 0.2
    np.save(os.path.join(base, "depth_m", "%05d.npy" % i), pred)
    np.save(os.path.join(base, "alpha", "%05d.npy" % i), alp)
    Image.fromarray(np.full((480, 640, 3), i, np.uint8)).save(os.path.join(base, "renders", "%05d.png" % i))
    m = tl.depth_frame_metrics(pred, gt.astype(np.float64) / 5000.0, alp)
    m.update(i=i, name=n)
    per_frame.append(m)
    for k, v in (("PSNR", 20.0 + i), ("SSIM", 0.5), ("LPIPS", 0.3)):
        pv[k]["%05d.png" % i] = v
json.dump({"ours_29999": pv}, open(os.path.join(exp, "per_view.json"), "w"))
json.dump(dmap, open(os.path.join(fv, "dmap.json"), "w"))
json.dump({"method_dir": "ours_29999"}, open(os.path.join(fv, "rex.json"), "w"))
json.dump({"per_frame": per_frame}, open(os.path.join(fv, "dm.json"), "w"))
args50 = [os.path.join(SCRIPTS, "50_fixed_views.py"), "--export", exp, "--render-report", os.path.join(fv, "rex.json"),
          "--depth-report", os.path.join(fv, "dm.json"), "--out", os.path.join(fv, "out"), "--report", os.path.join(fv, "fv.json"),
          "--raw", rawd, "--depth-map-json", os.path.join(fv, "dmap.json")]
rc, rep, tail = run_py(args50, os.path.join(fv, "fv.json"))
ok("H01 50_fixed_views synthetic: exit 0, 3 views, names = plan §9", rc == 0 and rep["ok"] and [v["name"] for v in rep["views"]] ==
   ["rgb/1341848000.426772.png", "rgb/1341848014.234751.png", "rgb/1341847983.570684.png"], tail if rc else "")
if rc == 0:
    v = rep["views"][1]
    img = np.array(Image.open(os.path.join(fv, "out", "V-near_depth_err.png")))
    arr = np.load(os.path.join(fv, "out", "V-near_depth_err.npy"))
    from matplotlib import cm as mcm
    want = (np.array(mcm.get_cmap("viridis")(0.1 / 0.5)[:3]) * 255 + 0.5).astype(np.uint8)
    ok("H02 depth-error map: invalid grey, valid = viridis(0.1/0.5), npy NaN at invalid, PSNR from per_view",
       (img[0, 0] == 128).all() and (img[120, 0] == 128).all() and (img[300, 300] == want).all() and np.isnan(arr[0, 0])
       and abs(arr[300, 300] - 0.1) < 1e-6 and v["unified"]["PSNR"] == 32.0 and abs(v["depth_L1_m"] - 0.1) < 1e-6, (img[300, 300], want))
rc2, _, _ = run_py(args50, None)
ok("H03 50_fixed_views refuses to overwrite", rc2 != 0)
bad_names = os.path.join(fv, "export2")
shutil.copytree(exp, bad_names)
with open(os.path.join(bad_names, "names.txt"), "w") as f_:
    f_.write("\n".join(reversed(split_test)) + "\n")
args_b = list(args50)
args_b[2], args_b[8], args_b[10] = bad_names, os.path.join(fv, "out2"), os.path.join(fv, "fv2.json")
rc3, rep3, _ = run_py(args_b, os.path.join(fv, "fv2.json"))
ok("H04 50_fixed_views: test order != plan views -> exit non-zero", rc3 != 0 and rep3 and not rep3["ok"])
ok("H05 build_condition refuses an existing directory", raises(lambda: mk.build_condition("zero", 0.0, 0, False, D["E0"], wp1=wp1), FileExistsError)[0])
if os.path.isdir(cr.cond_dir("E0")):
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "10_make_condition.py"), "--run", "E0"], cwd=WS, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    ok("H06 10_make_condition on the existing, passing data/conditions/E0 -> EXISTS-OK exit 0", p.returncode == 0 and "EXISTS-OK" in p.stdout, p.stdout[-300:])
else:
    ok("H06 data/conditions/E0 exists (run 71_make_check_conditions.sh first)", False)
# 60_queue.sh refuses unplanned / duplicate names before anything runs (no guard, no condition, no GPU); its log files are removed
for tag, lines in (("bad name", ["E0", "rot_1 deg_d0"]), ("duplicate", ["E0", "rot_1deg_d0", "E0"]), ("unplanned", ["E0", "B0_A"])):
    lst = os.path.join(SCR, "runlist_%s.txt" % tag.replace(" ", "_"))
    open(lst, "w").write("# test\n" + "\n".join(lines) + "\n")
    before = set(os.listdir(os.path.join(WS, "logs", "train")))
    p = subprocess.run(["bash", os.path.join(SCRIPTS, "60_queue.sh"), lst], cwd=WS, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True)
    new = sorted(set(os.listdir(os.path.join(WS, "logs", "train"))) - before)
    ok("H08 60_queue.sh refuses a runlist with a %s (exit 2, no guard, no run dir)" % tag, p.returncode == 2 and "05_guard" not in p.stdout
       and all(n.startswith("queue_") for n in new), (p.returncode, p.stdout[-200:], new))
    for n in new:
        os.remove(os.path.join(WS, "logs", "train", n))
import torch  # noqa: E402
ok("H07 no CUDA context was created in this process", not torch.cuda.is_initialized())

# ======================================================================================== summary
n_pass = sum(1 for _, c, _ in RESULTS if c)
n_fail = len(RESULTS) - n_pass
summary = {"date": TS, "n_pass": n_pass, "n_fail": n_fail, "failed": [n for n, c, _ in RESULTS if not c], "negative_controls": NEG,
           "results": [{"name": n, "ok": c, "info": i} for n, c, i in RESULTS]}
os.makedirs(os.path.join(WS, "logs", "tests"), exist_ok=True)
with open(os.path.join(WS, "logs", "tests", "test_offline_%s.json" % TS), "w") as f_:
    json.dump(summary, f_, indent=1, default=str)
if not KEEP:
    mk.make_writable_and_remove(SCR)
print("SUMMARY pass=%d fail=%d negatives=%d (json logs/tests/test_offline_%s.json)" % (n_pass, n_fail, len(NEG), TS))
sys.exit(0 if n_fail == 0 else 1)
