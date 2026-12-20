"""s07b shared helpers (added analysis O12: map-level T/R on the 72 s06 core models; report-only, val).

Paths, the 72-model list (from s06_runs.py, core methods only), JSON / sha helpers, GPU state, logging.  Used by the
s07b_*.py scripts on tool with bundle d on PYTHONPATH (env nerfstudio_wp2, read-only use)."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s06_runs as RL  # noqa: E402

WS = Path("/home/ryan/ws/vamr/wp4v3")
BUNDLE = WS / "code" / "wp4v3_bundle_20261216d"
MANIFEST_D = "35f48c51c2704e76f7031e6e08d2f0c9fca92914c0c2a861c70d9a4c2c6a8f49"
OUT = Path("/data/vamr/wp4v3/outputs")              # = WS/outputs (link); /data paths as in the s06 run records
S7B = OUT / "s07b"
PKG = Path("/data/vamr/wp4v3/data/pkg")
W2 = Path("/home/ryan/ws/vamr/wp2v2/data")
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
QUEUE_LOG = WS / "logs" / "train" / "s07b_queue.log"
GPU_WALL = S7B / "gpu_wall.json"
GPU_BUDGET_S = int(1.5 * 3600)          # brief: about 0.3-0.5 GPU h; hard stop well below the 32 h ceiling
EXPORT = "v2rec/cameras/step-030000.npz"
CORE = ("frozen", "nf", "robust")
U_RECHECK = {(s, "mixed", 3, m) for s in RL.SCENES for m in CORE}      # 6 models: one per method and scene (k3 Mixed)
EXPLICIT = [(s, ck, 3, "nf") for s in RL.SCENES for ck in ("trans", "mixed")]   # E4 rev. V1 spot check, branch R


def models():
    """the 72 core models of s06: dicts with scene, cond (clean/rot/trans/mixed), k, method, run_id, pkg, run_dir,
    and the cell's frozen run (source of the noisy input X)."""
    out = []
    for seq, ph, s, pkg, k, m, rid, ck in RL.runs():
        if m not in CORE:
            continue
        out.append({"scene": s, "cond": ck, "k": int(k), "method": m, "run_id": rid, "pkg": pkg,
                    "run_dir": str(OUT / s / "runs" / rid),
                    "x_run_id": RL.run_id(s, ck, int(k), "frozen"),
                    "x_run_dir": str(OUT / s / "runs" / RL.run_id(s, ck, int(k), "frozen")),
                    "n_cell": RL.pkg_for(s, ck, int(k), "frozen"),
                    "est_dir": str(S7B / s / rid / "est"), "score_dir": str(S7B / s / rid / "eval")})
    assert len(out) == 72 and len({x["run_id"] for x in out}) == 72, len(out)
    return out


def split_json(scene: str) -> Path:
    return W2 / SCENE_DIR[scene] / "split.json"


def sha(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_json(p):
    return json.loads(Path(p).read_text())


def write_json(p, doc) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(p) + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1))
    os.replace(str(tmp), str(p))


def qlog(msg: str) -> None:
    line = "%s  %s" % (time.strftime("%Y-%m-%d %H:%M:%S %Z"), msg)
    print(line, flush=True)
    QUEUE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(QUEUE_LOG, "a") as fh:
        fh.write(line + "\n")


def gpu_compute_pids():
    out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout.strip()
    return [l for l in out.splitlines() if l.strip()]


def run_logged(cmd, log: Path, env=None) -> dict:
    log.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(log, "w") as fh:
        fh.write("# %s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S %Z"), " ".join(str(c) for c in cmd)))
        fh.flush()
        p = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        for line in p.stdout:
            fh.write(line)
            print(line, end="", flush=True)
        rc = p.wait()
        fh.write("# exit %d\n" % rc)
    t1 = time.time()
    return {"exit": rc, "start_unix": t0, "end_unix": t1, "wall_s": round(t1 - t0, 2), "log": str(log),
            "oom": "out of memory" in log.read_text(errors="replace").lower()}
