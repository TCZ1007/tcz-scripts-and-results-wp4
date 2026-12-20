#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2 only: scenes room0/office0, va-only hosts/slots/roles, no joint
runs; executable specs bounded to the frozen 164-run set by planned_or_raise (C5); EXPERIMENT_PLAN §8, §9, X13).
wp2-replica run ids: room0_clean_k0_fixed, office0_pose_rot_0p241deg_k1_so3, room0_blur_0p00486s_k0_fixed; roles
__smoke_va / __timing_va (room0 clean k0 only). The fr1/fr3, joint, __xhost and tool examples below are v2 text and do
not apply. s13 (2026-12-07, plan revision V2 §8): role ctl_v2 (clean k0 fixed control, both scenes, va), V2 levels
(V.REPLICA_LEVELS_V2) executable for the fixed arm with k 0/1 only, is_v2_spec(), test_is_open_v2(), and read_sealed_bytes
refuses the sealed files of a V2 run until manifest_v2.lock.json + test_opened_v2.json (V2 §6); coarse rules unchanged.
Original docstring:
WP2 v2 part B (s04) run library: run ids, run specs, paths, the planned ns-train argv and its whitelist, seed rules,
config.yml checks without importing nerfstudio, GPU slots and the VRAM sampler argv, the sealed-test guard.
CPU only; imports neither torch nor nerfstudio (the evaluator and the wrapper do). Written in s04 (2026-12-02) from
refine-logs/EXPERIMENT_PLAN.md (frozen): §3.1 training, §3.2 seeds, §3.5 JIT cache, §3.6 records, §6.8 sealed test,
§8.1 slots. Paths derive from v2_common (location of scripts/), so the same bytes run on tool and va (S02-19).

Run id (plan §4.2 naming): <condition name with _k<k> always>_<arm>[__<role>]
  clean:   fr1_clean_k0_fixed          kinds:  fr3_pose_rot_0p241deg_k1_so3, fr3_blur_0p00486s_k0_fixed (blur conditions
  have no _k, the run id does), fr1_pose_rot_0p439deg__blur_0p00438s_k0_fixed (fr1 joint pair)
  roles (not part of the results): __xhost (tool cross-host clean refs, plan §8.2), __smoke_tool/__smoke_va (2000 steps),
  __timing_tool/__timing_va (plan §9/§10 s05)
Layout (relative to the workspace):
  outputs/<scene>/runs/<run_id>/a<attempt>/            run_meta.json, status.json, eval/, sealed/, slim.ckpt, ns/
  outputs/<scene>/runs/<run_id>/a<attempt>/ns/<run_id>/splatfacto/run/   nerfstudio output (config.yml, TB, checkpoints)
  logs/train/<run_id>/a<attempt>/                      wrapper.log, stage logs, stages.tsv, vram.csv, torch mem json
"""
import math
import os
import re

import v2_common as V

OUTPUTS = os.path.join(V.WS, "outputs")
LOGS_TRAIN = os.path.join(V.WS, "logs", "train")
TORCH_EXT = os.path.join(V.WS, ".torch_extensions")
REFERENCE_DIR = os.path.join(OUTPUTS, "reference")
REFERENCE_CONFIG = os.path.join(REFERENCE_DIR, "env_trainer_config_clean_s0.yml")      # plan §11 (set in s05)
TEST_OPENED = os.path.join(OUTPUTS, "test_opened.json")                                # plan §6.8 / s11
MANIFEST_LOCK = os.path.join(OUTPUTS, "manifest.lock.json")

NS_COMMIT = "6b60855003011b2ca23c2fe3f8e2ca6314c69924"            # CLAUDE.md pinned version
ENV_NAME = "nerfstudio_wp2"
METHOD = "splatfacto"
MAX_ITERS = 30000                                                 # plan §3.1 splatfacto default
SMOKE_ITERS = 2000                                                # plan §9 smoke runs
ARMS = {"fixed": "off", "so3": "SO3xR3"}                          # plan §3.1
ROLES = ("main", "smoke_va", "timing_va", V.CTL_V2_ROLE)          # wp2-replica: va only (plan §8, §10: smoke 2 + timing 2;
                                                                  # V2 §4.3: ctl_v2 = clean k0 fixed control per scene)
ROLE_HOST = {"smoke_va": "va", "timing_va": "va", V.CTL_V2_ROLE: "va"}
SCENE_SHORT = ("room0", "office0")

# -------------------------------------------------------------------------------------------- hosts and slots
HOSTS = {"va": {"ws": "/mnt/public/users/va/vamr/wp2replica"}}   # wp2-replica: only va runs (plan §8, S02-13)
SLOTS = {"va_gpu6": {"host": "va", "phys": 6}, "va_gpu7": {"host": "va", "phys": 7}}
SLOT_ORDER = ("va_gpu6", "va_gpu7")                               # plan §7 tie order
VA_ALLOWED_PHYS = (6, 7)                                          # CLAUDE.md: va GPU 6/7 only
TOOL_FOREIGN_GPU_LOCKS = ("wp1/.gpu.lock", "wp2/.gpu.lock", "nerfstudio/.gpu.lock", "3dgs/.gpu.lock")   # relative to VAMR


def host_key(ws=None):
    """'tool' or 'va' from the workspace path (the same script bytes on both hosts, S02-19)"""
    ws = os.path.abspath(ws or V.WS)
    for k, h in HOSTS.items():
        if ws == h["ws"]:
            return k
    raise RuntimeError("unknown workspace %s (not the va wp2replica workspace)" % ws)


def slot_violations(slot, host):
    """slot must exist, belong to this host, and on va be physical GPU 6 or 7"""
    bad = []
    if slot not in SLOTS:
        return ["unknown slot %r" % slot]
    s = SLOTS[slot]
    if s["host"] != host:
        bad.append("slot %s belongs to %s, this host is %s" % (slot, s["host"], host))
    if s["host"] == "va" and s["phys"] not in VA_ALLOWED_PHYS:
        bad.append("va slot on physical GPU %d (only 6/7 allowed)" % s["phys"])
    return bad


def jit_dir(slot):
    """plan §3.5: TORCH_EXTENSIONS_DIR = <wp2v2>/.torch_extensions/<host>_gpu<physical>"""
    return os.path.join(TORCH_EXT, slot)


def jit_record(slot):
    return os.path.join(V.WS, "logs", "env", "jit_%s.json" % slot)


VRAM_FIELDS = "timestamp,index,uuid,memory.used,utilization.gpu"


def vram_sampler_argv(slot, ms=500):
    """nvidia-smi sampler on the PHYSICAL index of the slot (nvidia-smi ignores CUDA_VISIBLE_DEVICES; CLAUDE.md)"""
    return ["nvidia-smi", "-i", str(SLOTS[slot]["phys"]), "--query-gpu=" + VRAM_FIELDS, "--format=csv,noheader,nounits",
            "-lms", str(int(ms))]


def sampler_violations(argv, slot):
    """the sampler must query exactly the slot's physical GPU (one -i, equal to SLOTS[slot]['phys']) and record the index"""
    bad = []
    argv = list(argv)
    if not argv or os.path.basename(argv[0]) != "nvidia-smi":
        bad.append("not an nvidia-smi command")
    idx = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a in ("-i", "--id")]
    idx += [a.split("=", 1)[1] for a in argv if a.startswith("--id=")]
    want = str(SLOTS[slot]["phys"]) if slot in SLOTS else None
    if idx != [want]:
        bad.append("sampler -i %s != physical GPU %s of slot %s" % (idx, want, slot))
    q = [a for a in argv if a.startswith("--query-gpu=")]
    if len(q) != 1 or "index" not in q[0].split("=", 1)[1].split(","):
        bad.append("sampler must record the GPU index")
    if slot in SLOTS and argv != vram_sampler_argv(slot):
        bad.append("sampler argv differs from the planned command %s (fields, format, 500 ms interval)"
                   % vram_sampler_argv(slot))
    return bad


# ------------------------------------------------------------------------------------------------ run ids
_UNIT_RE = {kind: re.escape(V.UNIT[kind]) for kind in V.KINDS}


def run_base(scene, comps, k):
    """condition name with _k<k> always (the run carries k even when the condition does not, S03-2)"""
    name = V.cond_name(scene, comps, k)
    if not name.endswith("_k%d" % int(k)):
        name += "_k%d" % int(k)
    return name


def make_run_id(scene, comps, k, arm, role="main"):
    if scene not in SCENE_SHORT or arm not in ARMS or role not in ROLES:
        raise ValueError("bad run spec %r %r %r" % (scene, arm, role))
    rid = "%s_%s" % (run_base(scene, comps, k), arm)
    return rid if role == "main" else rid + "__" + role


def _parse_comp(tok):
    for kind in sorted(V.KINDS, key=len, reverse=True):
        unit = V.UNIT[kind]
        m = re.fullmatch(r"%s_([0-9p]+)%s" % (re.escape(kind), re.escape(unit)), tok)
        if m:
            s = m.group(1).replace("p", ".")
            return kind, (int(s) if kind == "stride" else float(s))
    raise ValueError("cannot parse component %r" % tok)


def parse_run_id(rid):
    """run id -> spec dict; raises unless make_run_id(spec) reproduces rid exactly"""
    if not re.fullmatch(r"[A-Za-z0-9_.]+", rid or ""):
        raise ValueError("bad run id %r" % rid)
    role = "main"
    for r in ROLES[1:]:
        if rid.endswith("__" + r):
            role, rid0 = r, rid[: -len(r) - 2]
            break
    else:
        rid0 = rid
    m = re.fullmatch(r"(room0|office0)_(.+)_k(\d+)_(fixed|so3)", rid0)
    if not m:
        raise ValueError("cannot parse run id %r" % rid)
    scene, body, k, arm = m.group(1), m.group(2), int(m.group(3)), m.group(4)
    comps = [] if body == "clean" else [_parse_comp(t) for t in body.split("__")]
    spec = make_spec(scene, comps, k, arm, role)
    if spec["run_id"] != rid:
        raise ValueError("run id %r does not round-trip (%r)" % (rid, spec["run_id"]))
    return spec


def planned_or_raise(scene, comps, k, arm, role):
    """C5: only the frozen run set is executable (plan §5-§8, §10): main clean k 0..4 (fixed, so3); main single kind in
    V.REPLICA_KINDS at a V.REPLICA_LEVELS level, k 0/1, arm fixed (so3 only for V.SO3_KINDS); smoke_va/timing_va =
    room0 clean k0 (fixed, so3)"""
    k = int(k)
    if scene not in SCENE_SHORT or arm not in ARMS or role not in ROLES:
        raise ValueError("bad run spec %r %r %r" % (scene, arm, role))
    if role == V.CTL_V2_ROLE:                                       # V2 §4.3: one clean k0 fixed control per scene
        if not comps and k == 0 and arm == V.V2_ARM:
            return
        raise ValueError("role %s is only <scene> clean k0 fixed (plan revision V2 §4.3)" % role)
    if role != "main":
        if scene == "room0" and not comps and k == 0:
            return
        raise ValueError("role %s is only room0 clean k0 (plan §11 s04)" % role)
    if not comps:
        if k in V.REPLICA_K_CLEAN:
            return
        raise ValueError("clean reference k %d not in %s (D1)" % (k, V.REPLICA_K_CLEAN))
    (kind, lv), = comps
    if kind not in V.REPLICA_KINDS:
        raise ValueError("kind %s is not a wp2-replica kind %s (D1)" % (kind, V.REPLICA_KINDS))
    if float(lv) not in V.REPLICA_LEVELS[kind]:
        if float(lv) not in V.REPLICA_LEVELS_V2[kind]:
            raise ValueError("level %r of %s is not a frozen level %s or a V2 level %s (plan §4.2, revision V2 §3.3)" % (
                lv, kind, V.REPLICA_LEVELS[kind], V.REPLICA_LEVELS_V2[kind]))
        if arm != V.V2_ARM:
            raise ValueError("V2 level %r of %s only for the %s arm (plan revision V2 §2)" % (lv, kind, V.V2_ARM))
    if k not in V.REPLICA_K_PERT:
        raise ValueError("repeat k %d not in %s (D1)" % (k, V.REPLICA_K_PERT))
    if arm == "so3" and kind not in V.SO3_KINDS:
        raise ValueError("so3 arm only for %s (D1)" % (V.SO3_KINDS,))


def make_spec(scene, comps, k, arm, role="main"):
    comps = [(kind, int(lv) if kind == "stride" else float(lv)) for kind, lv in comps]
    comps.sort(key=lambda c: V.STACK_ORDER.index(c[0]))
    kinds_ = tuple(sorted(c[0] for c in comps))
    if len(comps) > 1:
        raise ValueError("combination %s: joint runs are not part of wp2-replica (D1)" % (kinds_,))
    planned_or_raise(scene, comps, k, arm, role)
    rid = make_run_id(scene, comps, k, arm, role)
    cname = V.cond_name(scene, comps, k)
    kinds = [c[0] for c in comps]
    return {"run_id": rid, "scene": scene, "arm": arm, "role": role, "k": int(k), "comps": comps, "kinds": kinds,
            "kind": "clean" if not comps else "__".join(kinds), "cond_name": cname,
            "cond_rel": os.path.join("data", V.SCENES[scene]["dir"], "conditions", cname),
            "seeds": {"machine": int(k), "train_cameras_sampling": int(k)},
            "pose_kind": any(c in V.GEOM_KINDS for c in kinds), "is_clean": not comps,
            "max_iters": SMOKE_ITERS if role.startswith("smoke") else MAX_ITERS}


def run_dir(spec, attempt, ws=None):
    return os.path.join(ws or V.WS, "outputs", spec["scene"], "runs", spec["run_id"], "a%d" % int(attempt))


def run_dir_rel(spec, attempt):
    return os.path.relpath(run_dir(spec, attempt), V.WS)


def log_dir(spec, attempt, ws=None):
    return os.path.join(ws or V.WS, "logs", "train", spec["run_id"], "a%d" % int(attempt))


def ns_output_rel(spec, attempt):
    return os.path.join(run_dir_rel(spec, attempt), "ns")


def ns_run_dir(spec, attempt, ws=None):
    """nerfstudio base dir = <output-dir>/<experiment-name>/<method>/<timestamp>"""
    return os.path.join(run_dir(spec, attempt, ws), "ns", spec["run_id"], METHOD, "run")


def config_path(spec, attempt, ws=None):
    return os.path.join(ns_run_dir(spec, attempt, ws), "config.yml")


def attempts(spec, ws=None):
    d = os.path.dirname(run_dir(spec, 1, ws))
    if not os.path.isdir(d):
        return []
    return sorted(int(x[1:]) for x in os.listdir(d) if re.fullmatch(r"a\d+", x))


# ----------------------------------------------------------------------------------------------- argv
TRAINER_OPTS = ("--vis", "--output-dir", "--experiment-name", "--timestamp", "--machine.seed",
                "--pipeline.datamanager.train-cameras-sampling-seed", "--pipeline.model.camera-optimizer.mode")
SMOKE_OPTS = ("--max-num-iterations",)
DATAPARSER = "nerfstudio-data"
DATAPARSER_OPTS = ("--data", "--orientation-method", "--center-method", "--auto-scale-poses", "--scale-factor")


def train_argv(spec, attempt, scale):
    """plan §3.1/§3.2: splatfacto defaults + experiment bookkeeping + the two seeds + the arm + (smoke: 2000 steps) +
    nerfstudio-data with --data and exactly the four plan §2.4 options (v2_cond.dataparser_option_list)"""
    import v2_cond as VC
    k = spec["k"]
    argv = ["ns-train", METHOD, "--vis", "tensorboard", "--output-dir", ns_output_rel(spec, attempt),
            "--experiment-name", spec["run_id"], "--timestamp", "run",
            "--machine.seed", str(k), "--pipeline.datamanager.train-cameras-sampling-seed", str(k),
            "--pipeline.model.camera-optimizer.mode", ARMS[spec["arm"]]]
    if spec["role"].startswith("smoke"):
        argv += ["--max-num-iterations", str(SMOKE_ITERS)]
    argv += [DATAPARSER, "--data", spec["cond_rel"]] + VC.dataparser_option_list(scale)
    return argv


def split_argv(argv):
    """-> (positionals, {'trainer': {opt: val}, 'dataparser': {opt: val}}); every option is '--opt value'; repeats raise"""
    pos, segs, seg, i = [], {"trainer": {}, "dataparser": {}}, "trainer", 0
    while i < len(argv):
        x = argv[i]
        if x.startswith("--"):
            if "=" in x:
                raise ValueError("option %s: '--opt=value' form not allowed" % x)
            if i + 1 >= len(argv):
                raise ValueError("option %s without value" % x)
            if x in segs[seg]:
                raise ValueError("option %s repeated" % x)
            segs[seg][x] = argv[i + 1]
            i += 2
        else:
            pos.append(x)
            if x == DATAPARSER:
                seg = "dataparser"
            i += 1
    return pos, segs


def argv_violations(argv, spec, attempt, scale):
    """config whitelist on the command line: positionals, option set and every value must equal the plan's argv
    (plan §10 s04: one extra --pipeline.model.* option -> refused; seeds must be k)"""
    bad = []
    try:
        pos, segs = split_argv(list(argv))
        pos0, segs0 = split_argv(train_argv(spec, attempt, scale))
    except ValueError as e:
        return ["argv: %s" % e]
    if pos != pos0:
        bad.append("positionals %s != %s" % (pos, pos0))
    allowed = {"trainer": set(TRAINER_OPTS) | (set(SMOKE_OPTS) if spec["role"].startswith("smoke") else set()),
               "dataparser": set(DATAPARSER_OPTS)}
    for seg in ("trainer", "dataparser"):
        a, b = segs[seg], segs0[seg]
        for opt in sorted(set(a) | set(b)):
            if opt not in allowed[seg]:
                bad.append("option %s (%s) is not on the whitelist" % (opt, seg))
            elif opt not in a:
                bad.append("option %s (%s) missing" % (opt, seg))
            elif opt not in b:
                bad.append("option %s (%s) not planned for this run" % (opt, seg))
            elif a[opt] != b[opt]:
                bad.append("option %s (%s) = %r, planned %r" % (opt, seg, a[opt], b[opt]))
    tr = segs["trainer"]
    for opt in ("--machine.seed", "--pipeline.datamanager.train-cameras-sampling-seed"):
        if tr.get(opt) != str(spec["k"]):
            bad.append("seed %s = %r != k = %d" % (opt, tr.get(opt), spec["k"]))
    return sorted(set(bad))


# ------------------------------------------------------------------------- config.yml without nerfstudio
def load_config_yaml(path_or_text):
    """nerfstudio config.yml -> plain nested dicts. Python object tags become dicts with '__type__', PosixPath becomes the
    joined path string, enums/names become strings. Never imports nerfstudio (yaml SafeLoader + generic constructors)."""
    import yaml

    class _L(yaml.SafeLoader):
        pass

    def multi(loader, suffix, node):
        if isinstance(node, yaml.MappingNode):
            d = loader.construct_mapping(node, deep=True)
            d = dict(d)
            d["__type__"] = suffix
            return d
        if isinstance(node, yaml.SequenceNode):
            seq = loader.construct_sequence(node, deep=True)
            if suffix.startswith("object/apply:pathlib."):
                return "/".join(str(x) for x in seq)
            if suffix.startswith("object/apply:"):
                return "%s(%s)" % (suffix.split(":", 1)[1], ",".join(repr(x) for x in seq))
            return list(seq)
        val = loader.construct_scalar(node)
        return "%s:%s" % (suffix, val) if val else suffix

    _L.add_multi_constructor("tag:yaml.org,2002:python/", multi)
    text = path_or_text
    if "\n" not in path_or_text and os.path.exists(path_or_text):
        with open(path_or_text) as f:
            text = f.read()
    return yaml.load(text, Loader=_L)


def flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict) and not [k for k in obj if k != "__type__"]:
        out[prefix[:-1] if prefix else "<root>"] = "{}"          # empty mapping is a leaf (K1: add/remove must show)
        if "__type__" in obj:
            out[prefix + "__type__"] = repr(obj["__type__"])
        return out
    if isinstance(obj, dict):
        for k in sorted(obj, key=str):
            if k == "__type__":
                out[prefix + "__type__"] = repr(obj[k])
                continue
            out.update(flatten(obj[k], prefix + str(k) + "."))
    else:
        out[prefix[:-1]] = repr(obj)
    return out


# keys that may differ between two runs (plan §3.1 "only experiment name, data path, camera_optimizer.mode" + the seeds,
# which differ by k, and the scene scale, which differs by scene; output_dir carries the run id)
CONFIG_DIFF_OK = {"experiment_name", "output_dir", "machine.seed", "pipeline.datamanager.train_cameras_sampling_seed",
                  "pipeline.model.camera_optimizer.mode", "pipeline.datamanager.dataparser.data",
                  "pipeline.datamanager.dataparser.scale_factor"}
CONFIG_DIFF_OK_SMOKE = {"max_num_iterations"}
PAIR_DIFF_OK = {"experiment_name", "output_dir", "pipeline.model.camera_optimizer.mode"}       # plan §7.3 / s09


def config_violations(cfg, spec, attempt, scale, reference=None):
    """checks on a parsed config.yml (load_config_yaml): method, seeds = k (plan §3.2), arm mode, iterations, data path,
    dataparser options (plan §2.4), vis; plus diff vs the reference config within CONFIG_DIFF_OK"""
    f = flatten(cfg)
    bad = []

    def want(key, val):
        if f.get(key) != repr(val):
            bad.append("config %s = %s, expected %r" % (key, f.get(key), val))

    want("method_name", METHOD)
    want("experiment_name", spec["run_id"])
    want("machine.seed", spec["k"])
    want("pipeline.datamanager.train_cameras_sampling_seed", spec["k"])
    want("pipeline.model.camera_optimizer.mode", ARMS[spec["arm"]])
    want("max_num_iterations", spec["max_iters"])
    want("pipeline.datamanager.dataparser.data", spec["cond_rel"])
    want("pipeline.datamanager.dataparser.orientation_method", "none")
    want("pipeline.datamanager.dataparser.center_method", "none")
    want("pipeline.datamanager.dataparser.auto_scale_poses", False)
    want("pipeline.datamanager.dataparser.scale_factor", float(scale))
    want("pipeline.datamanager.dataparser.load_3D_points", True)
    want("vis", "tensorboard")
    want("timestamp", "run")
    want("output_dir", ns_output_rel(spec, attempt))
    diff = None
    if reference is not None:
        fr = flatten(reference)
        diff = sorted(k for k in set(f) | set(fr) if f.get(k) != fr.get(k))
        ok = CONFIG_DIFF_OK | (CONFIG_DIFF_OK_SMOKE if spec["role"].startswith("smoke") else set())
        for k in diff:
            if k not in ok:
                bad.append("config key %s differs from the reference config (not whitelisted)" % k)
    return sorted(set(bad)), diff


def pair_input_violations(rec_fixed, rec_so3, host_fixed=None, host_so3=None):
    """plan §7.3: the so3 run reuses its fixed partner's condition: identical input-file records (paths + sha256 of
    transforms.json, sparse_pc.ply and every training image/depth), identical seeds, arms fixed / so3, same host"""
    bad = []
    if rec_fixed.get("files") != rec_so3.get("files"):
        bad.append("input files differ between the pair members")
    if rec_fixed.get("seeds") != rec_so3.get("seeds"):
        bad.append("seeds differ between the pair members")
    if rec_fixed.get("arm") != "fixed" or rec_so3.get("arm") != "so3":
        bad.append("arms are %r / %r, expected fixed / so3" % (rec_fixed.get("arm"), rec_so3.get("arm")))
    if host_fixed is not None and host_fixed != host_so3:
        bad.append("pair members on different hosts (%s / %s)" % (host_fixed, host_so3))
    return bad


def pair_config_violations(cfg_so3, cfg_fixed):
    """plan §7.3 / s09: the so3 run and its fixed partner differ only in arm (and run name)"""
    a, b = flatten(cfg_so3), flatten(cfg_fixed)
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    return ["pair config key %s differs" % k for k in diff if k not in PAIR_DIFF_OK], diff


# ----------------------------------------------------------------------------------------------- sealed test
SEALED = "sealed"
TEST_METRICS_KEY = os.path.join(SEALED, "test_metrics.json")   # key of the test metrics file in eval_record sha256 maps
SCAN_MODULE = "s04_80_scan_sealed"                                # plan revision V2 §6 step 3: the static scan, run before the V2 lock


def sealed_dir(rdir):
    """plan §6.8: test metrics/renders are written here during the run; only open_test.py reads them after test_opened"""
    return os.path.join(rdir, SEALED)


def test_is_open(ws=None):
    """valid test_opened.json: exists and its manifest-lock hash matches manifest.lock.json"""
    to = os.path.join(ws or V.WS, "outputs", "test_opened.json")
    ml = os.path.join(ws or V.WS, "outputs", "manifest.lock.json")
    cal = os.path.join(ws or V.WS, "outputs", "calibration", "calibration.json")
    if not (os.path.exists(to) and os.path.exists(ml) and os.path.exists(cal)):
        return False
    t, m = V.read_json(to), V.read_json(ml)
    if t.get("manifest_lock_sha256") != V.sha256_file(ml) or t.get("calibration_sha256") != V.sha256_file(cal):
        return False
    if m.get("calibration_sha256") != V.sha256_file(cal):
        return False
    a, b = m.get("created_ns"), t.get("time_ns")             # strict order, nanosecond clock of the writing host
    if not (isinstance(a, int) and isinstance(b, int) and a < b):
        return False
    return _iso(m.get("created")) <= _iso(t.get("time")) < float("inf")


def _iso(s):
    """ISO time with numeric offset ('%Y-%m-%dT%H:%M:%S%z', v2_common.now_iso) -> POSIX seconds (inf if unparsable)"""
    import datetime
    try:
        return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z").timestamp()
    except (TypeError, ValueError):
        return float("inf")


def is_v2_spec(spec):
    """plan revision V2: a V2 run = the ctl_v2 control or a main run at a V2 level (V.REPLICA_LEVELS_V2)"""
    if spec["role"] == V.CTL_V2_ROLE:
        return True
    if spec["role"] != "main" or len(spec["comps"]) != 1:
        return False
    kind, lv = spec["comps"][0]
    return float(lv) in V.REPLICA_LEVELS_V2.get(kind, ()) and float(lv) not in V.REPLICA_LEVELS.get(kind, ())


def test_is_open_v2(ws=None):
    """plan revision V2 §6: the coarse test is open AND test_opened_v2.json is valid for the current manifest_v2.lock.json
    (hash), the calibration is unchanged, and the V2 lock is strictly older than the V2 opening"""
    if not test_is_open(ws):
        return False
    o = os.path.join(ws or V.WS, "outputs")
    to, ml = os.path.join(o, V.TEST_OPENED_V2), os.path.join(o, V.MANIFEST_V2_LOCK)
    cal = os.path.join(o, "calibration", "calibration.json")
    if not (os.path.exists(to) and os.path.exists(ml)):
        return False
    t, m = V.read_json(to), V.read_json(ml)
    if t.get("manifest_v2_lock_sha256") != V.sha256_file(ml) or t.get("calibration_sha256") != V.sha256_file(cal):
        return False
    if m.get("calibration_sha256") != V.sha256_file(cal):
        return False
    a, b = m.get("created_ns"), t.get("time_ns")
    if not (isinstance(a, int) and isinstance(b, int) and a < b):
        return False
    return _iso(m.get("created")) <= _iso(t.get("time")) < float("inf")


def _rdir_v2_state(rdir):
    """'v2' / 'coarse' for a run directory <...>/outputs/<scene>/runs/<run_id>/a<N> (real path), 'unknown' otherwise"""
    m = re.search(r"/outputs/(room0|office0)/runs/([A-Za-z0-9_.]+)/a\d+$", os.path.realpath(rdir))
    if not m:
        return "unknown"
    try:
        return "v2" if is_v2_spec(parse_run_id(m.group(2))) else "coarse"
    except ValueError:
        return "unknown"


def read_sealed_bytes(rdir, name, ws=None):
    """the ONLY reader of sealed files (used by open_test.py); refuses before the manifest lock + test_opened.json, and for a
    V2 run also before manifest_v2.lock.json + test_opened_v2.json (plan revision V2 §6)"""
    if not test_is_open(ws):
        raise PermissionError("sealed test files may not be read before manifest.lock.json + test_opened.json (plan §6.8)")
    if os.path.basename(name) != name or name in ("", ".", ".."):
        raise PermissionError("sealed file name must be a plain file name: %r" % name)
    if _rdir_v2_state(rdir) != "coarse" and not test_is_open_v2(ws):     # V2 run or unparsable path: fail closed
        raise PermissionError("sealed test files of a V2 run (or of an unrecognised run directory) may not be read before "
                              "manifest_v2.lock.json + test_opened_v2.json (plan revision V2 §6)")
    with open(os.path.join(sealed_dir(rdir), name), "rb") as f:
        return f.read()


def sealed_exists(rdir, names):
    """existence only (os.stat, no read) — used by the post-run check 'sealed files exist and were not read'"""
    return {n: os.path.isfile(os.path.join(sealed_dir(rdir), n)) for n in names}


def walk_unsealed(root):
    """os.walk that never enters a sealed/ directory"""
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d != SEALED]
        yield dp, dns, fns


def path_in_test_store(rel):
    """S05-4: True if a relative path has a sealed/ component (such a path is never pushed or placed)"""
    return SEALED in rel.split(os.sep)


def test_store_entry_in(d):
    """S05-4: True if directory d has a sealed entry (existence only, never opened)"""
    return os.path.lexists(os.path.join(d, SEALED))


# ------------------------------------------------------------------------------------------------ misc
def stdin_is_devnull():
    try:
        return os.path.samestat(os.fstat(0), os.stat(os.devnull))
    except OSError:
        return False


def require_ws_and_devnull():
    """every entry point that runs nerfstudio code: cwd = workspace root (config.yml stores relative paths), stdin /dev/null"""
    import sys
    if os.path.abspath(os.getcwd()) != V.WS:
        sys.exit("REFUSED: cwd %s != workspace root %s" % (os.getcwd(), V.WS))
    if not stdin_is_devnull():
        sys.exit("REFUSED: stdin is not /dev/null (run with </dev/null)")


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
