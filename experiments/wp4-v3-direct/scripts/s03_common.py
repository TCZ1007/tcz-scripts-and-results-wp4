"""s03 shared helpers (tool paths, inventory, JSON, GPU state).  Used by s03_*.py on tool."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

WS = Path("/home/ryan/ws/vamr/wp4v3")
BUNDLE = WS / "code" / "wp4v3_bundle_20261216b"            # plan revision V1 (s03)
EXP1 = WS / "outputs" / "exp1"
CHECKS = EXP1 / "checks"
WP2 = Path("/home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2")          # v2 condition workspace (read only)
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
QUEUE_LOG = WS / "logs" / "train" / "s03_queue.log"
GPU_BUDGET_S = 2 * 3600                                              # brief: stop and report beyond 2 h


def inventory():
    rows = list(csv.DictReader(open(WS / "data" / "exp1_inventory.tsv"), delimiter="\t"))
    assert len(rows) == 72 and all(r["status"] == "present" for r in rows), len(rows)
    return rows


def model_dir(r) -> Path:
    return EXP1 / r["scene"] / r["run_id"]


def split_json(scene: str) -> Path:
    return WP2 / "data" / SCENE_DIR[scene] / "split.json"


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_json(p: Path, doc) -> None:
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


def wait_gpu_free(tag: str, max_wait_s: int = 3600) -> bool:
    """one GPU job at a time: wait while any other compute process holds the GPU."""
    t0 = time.time()
    while True:
        p = gpu_compute_pids()
        if not p:
            return True
        if time.time() - t0 > max_wait_s:
            qlog("GPU busy for > %d s before %s: %s" % (max_wait_s, tag, p))
            return False
        qlog("GPU busy before %s, waiting 60 s: %s" % (tag, p))
        time.sleep(60)


def run_logged(cmd, log: Path, env=None) -> dict:
    """run a command, stdout+stderr to `log` (tee-like: also echoed), return exit / start / end / wall."""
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
    txt = log.read_text(errors="replace")
    return {"exit": rc, "start_unix": t0, "end_unix": t1, "wall_s": round(t1 - t0, 2),
            "oom": ("out of memory" in txt.lower()), "log": str(log)}
