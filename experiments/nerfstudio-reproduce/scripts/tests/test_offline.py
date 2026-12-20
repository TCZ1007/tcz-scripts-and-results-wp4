#!/usr/bin/env python
"""Offline (CPU, read-only) tests of our wrapper helpers. No training, no GPU, nothing written to data.
Run: cd /home/ryan/ws/vamr/nerfstudio && python scripts/tests/test_offline.py </dev/null"""
import os
import random
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import collect_run as cr  # noqa: E402

fails = []


def ok(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(info)) if info else ""))
    if not cond:
        fails.append(name)


# 1. whitelist
ok("extra empty", cr.parse_extra([]) == {})
ok("extra M0", cr.parse_extra(["--max-num-iterations", "1000"]) == {"max-num-iterations": 1000})
ok("extra N2", cr.parse_extra(["--pipeline.model.camera-optimizer.mode", "SO3xR3"]) ==
   {"pipeline.model.camera-optimizer.mode": "SO3xR3"})
for bad in (["--steps-per-eval-all-images", "0"], ["--max-num-iterations"], ["--pipeline.model.camera-optimizer.mode", "SE3"],
            ["--max-num-iterations", "10", "--max-num-iterations", "20"], ["--max-num-iterations", "-5"], ["colmap"]):
    try:
        cr.parse_extra(bad)
        ok("extra rejects %s" % bad, False)
    except ValueError as e:
        ok("extra rejects %s" % bad, True, e)

# 2. recover_step_times against nerfstudio's real writer.put_time (float32 round trip like TB)
from nerfstudio.configs import base_config  # noqa: E402,F401  (import order: avoids writer<->base_config cycle)
from nerfstudio.utils import writer as W  # noqa: E402
W.GLOBAL_BUFFER.clear()
W.GLOBAL_BUFFER.update({"max_iter": 3000, "max_buffer_size": 20, "steps_per_log": 10, "events": {}})
W.EVENT_STORAGE.clear()
random.seed(0)
true_d = [random.uniform(0.01, 0.08) * (5 if k % 1000 == 0 else 1) for k in range(3000)]
logged = []
for k, d in enumerate(true_d):
    W.put_time(name=W.EventName.ITER_TRAIN_TIME, duration=d, step=k, avg_over_steps=True, update_eta=True)
    for ev in W.EVENT_STORAGE:
        if ev["name"] == W.EventName.ITER_TRAIN_TIME.value:
            logged.append(struct.unpack("f", struct.pack("f", ev["event"]))[0])   # TB stores float32
    W.EVENT_STORAGE.clear()
rec = cr.recover_step_times(logged, 20)
err = max(abs(a - b) for a, b in zip(rec, true_d))
ok("iter time recovery (3000 steps, float32)", len(rec) == 3000 and err < 1e-4 and abs(sum(rec) - sum(true_d)) < 1e-3,
   "max|err|=%.2e sum rec=%.4f true=%.4f mean-sum=%.4f" % (err, sum(rec), sum(true_d), sum(logged)))

# 3. read-only identity helpers
s = cr.snapshot()
man = cr.read_json(cr.MANIFEST)
errs = cr.snapshot_errors(s, man)
ok("data digest == manifest", s["data_digest_sha256"] == man["truck_files_digest_sha256"], s["data_digest_sha256"][:12])
ok("git ns clean @ v1.1.5", s["git"]["ns_head"] == cr.EXPECTED_COMMIT and not s["git"]["ns_status_porcelain"].strip())
ok("git 3dgs clean", s["git"]["gs_head"] == cr.GS_COMMIT and not s["git"]["gs_status_tracked"].strip())
ok("gsplat so present", s["gsplat_so"]["exists"], s["gsplat_so"].get("path"))
print("snapshot errors now (truck_ns may not exist yet):", errs)
ok("snapshot_diff identical", cr.snapshot_diff(s, cr.snapshot()) == [])
e = cr.env_state()
ok("env matches locks", e["pip_matches_lock"] and e["conda_matches_lock"] and e["spec_hash"] == cr.EXPECTED_ENV_HASH, e)

# 4. the exact ns-train argument lists parse with tyro (config only, no dataparser call)
import tyro  # noqa: E402
from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion  # noqa: E402
DP = ["colmap", "--data", "data/truck_ns", "--colmap-path", "sparse/0", "--downscale-factor", "2",
      "--downscale-rounding-mode", "ceil"]
for method, extra, want in (
        ("splatfacto", ["--max-num-iterations", "1000"], (1000, "off", 0.1)),
        ("splatfacto", [], (30000, "off", 0.1)),
        ("splatfacto", ["--pipeline.model.camera-optimizer.mode", "SO3xR3"], (30000, "SO3xR3", 0.1)),
        ("splatfacto-big", [], (30000, "off", 0.005))):
    c = tyro.cli(AnnotatedBaseConfigUnion, args=[method, "--vis", "tensorboard", "--output-dir", "outputs",
                                                  "--experiment-name", "T", "--timestamp", "run"] + extra + DP)
    dp = c.pipeline.datamanager.dataparser
    got = (c.max_num_iterations, c.pipeline.model.camera_optimizer.mode, c.pipeline.model.cull_alpha_thresh)
    ok("tyro %s %s" % (method, extra), got == want and type(dp).__name__ == "ColmapDataParserConfig"
       and str(dp.data) == "data/truck_ns" and dp.downscale_factor == 2 and dp.downscale_rounding_mode == "ceil"
       and dp.eval_mode == "interval" and dp.eval_interval == 8 and c.method_name == "splatfacto"
       and str(c.get_base_dir()) == "outputs/T/splatfacto/run" and c.mixed_precision is False and c.machine.seed == 42
       and c.pipeline.datamanager.cache_images_type == "uint8", got)

# 5. profiles agree with the whitelist parser; planned presets have the values collect_run expects
for run, (m, ex) in cr.PROFILES.items():
    flat = [x for k, v in ex.items() for x in ("--" + k, str(v))]
    ok("profile %s parses" % run, cr.parse_extra(flat) == ex and m in cr.METHODS)
from nerfstudio.configs.method_configs import method_configs  # noqa: E402
for m in cr.METHODS:
    r = method_configs[m]
    ok("preset %s literals" % m, (r.steps_per_eval_all_images, r.steps_per_eval_image, r.steps_per_save, r.mixed_precision,
                                   r.pipeline.model.num_downscales, r.pipeline.model.resolution_schedule,
                                   r.pipeline.model.sh_degree, r.pipeline.model.background_color,
                                   r.pipeline.model.use_bilateral_grid) ==
       (1000, 100, 2000, False, 2, 3000, 3, "random", False),
       (r.pipeline.model.cull_alpha_thresh, r.pipeline.model.densify_grad_thresh))

# 6. eval background literal used by 30_render_test_png.py, and the N2 helper import
import torch  # noqa: E402
from nerfstudio.models.splatfacto import SplatfactoModel  # noqa: E402,F401
import inspect  # noqa: E402
src = inspect.getsource(SplatfactoModel.populate_modules)
ok("eval background literal in splatfacto source", "0.1490" in src and "0.1647" in src and "0.2157" in src)
from nerfstudio.cameras.lie_groups import exp_map_SO3xR3  # noqa: E402
pa = torch.zeros(4, 6); pa[1, 0] = 0.5; pa[2, 3] = 0.1
st = cr.pose_adjustment_stats({"_model.camera_optimizer.pose_adjustment": pa}, "/nonexistent")
ok("pose stats", st["available"] and abs(st["translation_ns_units"]["max"] - 0.5) < 1e-5
   and abs(st["rotation_deg"]["max"] - 5.7296) < 1e-2, st)
ok("pose stats off", cr.pose_adjustment_stats({"_model.camera_optimizer.pose_adjustment": torch.zeros(3, 6)}, "/x")["available"] is False)

# 7. stdin guard: this test runs with </dev/null; a pipe must be refused
import subprocess  # noqa: E402
r1 = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'scripts'); import collect_run as c; c.require_root_and_devnull(); print('ran')"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, input="y\n")
r2 = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'scripts'); import collect_run as c; c.require_root_and_devnull(); print('ran')"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
ok("guard refuses piped stdin", r1.returncode != 0 and "REFUSED" in r1.stdout and "ran" not in r1.stdout, r1.stdout.strip())
ok("guard accepts /dev/null", r2.returncode == 0 and "ran" in r2.stdout, r2.stdout.strip())
r3 = subprocess.run([sys.executable, "scripts/ns_runpy.py", "--stats", "/dev/null", "--", "ns-train", "--help"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, input="y\n")
ok("ns_runpy refuses piped stdin", r3.returncode != 0 and "REFUSED" in r3.stdout, r3.stdout.strip()[-200:])

print("\n%d FAILED: %s" % (len(fails), fails) if fails else "\nALL PASS")
sys.exit(1 if fails else 0)
