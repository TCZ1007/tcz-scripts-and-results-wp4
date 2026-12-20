"""s09 shared helpers: test scoring once (EXPERIMENT_PLAN §4 s09, DECISIONS S4; O12 adds the s07b T/R branches).

The complete, fixed job list (no selection), in queue order, with the same branches as on val:
  exp1  72  historical v2 models (fixed: U; H/HE: U, T, R, S), bundle-d exp1_score, existing A files (E5, read only)
  r0     4  R0 nf runs (val branches U, P00), score_v3 run
  s06   84  main 3a runs (nf, robust_nf: U, S; others U), score_v3 run
  o12   72  s06 core models, branches T, R (U too for the 6 recheck models, as on val), s09_s07b_score.py with the
            s07b A files (read only); needs the s06 test U files, so it runs after s06
  s07   48  experiment 2 + known start (cf: U, S; cl, robust_ks: U), score_v3 run
Test outputs: <model>/sealed_v3/ (bundle d: exp1_score writes <outputs/exp1/<scene>/<run>>/sealed_v3/, score_v3 run writes
<run>/sealed_v3/ and adds cost.json["scoring"]["test"]); O12: outputs/test/s07b/<scene>/<run>/eval/.  Everything else of
s09 (lock, access logs, pairs, tables, checks) lives in outputs/test/.
Every job runs under strace (open/openat/openat2, -f -y -ttt) so that the time of the first test-image read is on record.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s03_common as C3  # noqa: E402
import s06_runs as RL6  # noqa: E402
import s07_runs as RL7  # noqa: E402
import s07b_common as C7B  # noqa: E402

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = Path("/data/vamr/wp4v3/outputs")
TEST = OUT / "test"
PKG = Path("/data/vamr/wp4v3/data/pkg")
W2 = Path("/home/ryan/ws/vamr/wp2v2/data")                     # new runs' scene data (split.json, frames)
WP2_V2 = Path("/home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2")      # exp-1 historical condition workspace
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
BUNDLE = WS / "code" / "wp4v3_bundle_20261216d"
MANIFEST_D = "35f48c51c2704e76f7031e6e08d2f0c9fca92914c0c2a861c70d9a4c2c6a8f49"
SCRIPTS = WS / "scripts"
N_TEST = {"fr1": 36, "fr3": 32}
STATUS = TEST / "queue.status"
QUEUE_LOG = WS / "logs" / "train" / "s09_queue.log"
GPU_WALL = TEST / "gpu_wall.json"
PREV_GPU_H = 19.52                                              # s03 + s05 + s06 + s07 + s07b (orchestrator, brief)
CEILING_H = 32.0
GPU_BUDGET_S = int((CEILING_H - PREV_GPU_H - 0.25) * 3600)     # stop before a job beyond this (S7 ceiling, 0.25 h margin)
R0 = [("fr1", "fr1_clean_k1_nf_r0"), ("fr1", "fr1_pose_trans_7p46cm_k1_nf_r0"),
      ("fr3", "fr3_clean_k1_nf_r0"), ("fr3", "fr3_pose_trans_12p6cm_k1_nf_r0")]
S06_BRANCHES = {"nf": "U,S", "robust_nf": "U,S"}


def rdir(scene, rid) -> Path:
    return OUT / scene / "runs" / rid


def _score_v3(scene, rid, br):
    return ["-m", "robust3dgs.v3.score_v3", "run", "--run-dir", str(rdir(scene, rid)), "--pkg-root", str(PKG),
            "--wp2-scene-dir", str(W2 / SCENE_DIR[scene]), "--split", "test", "--allow-test", "--branches", br]


def jobs():
    """the fixed job list in queue order; each job: group, scene, run_id, branches, cmd (python args), out_dir, summary."""
    J = []
    for r in C3.inventory():
        md = C3.model_dir(r)
        br = "U" if r["method"] == "fixed" else "U,T,R,S"
        J.append({"group": "exp1", "scene": r["scene"], "run_id": r["run_id"], "method": r["method"], "cond": r["condition"],
                  "k": int(r["k"]), "branches": br,
                  "cmd": ["-m", "robust3dgs.v3.exp1_score", "--wp2-root", str(WP2_V2), "--run-dir", r["run_dir"],
                          "--out-root", str(md), "--method", r["method"], "--split", "test", "--allow-test"],
                  "out_dir": str(md / "sealed_v3"), "summary": str(md / "sealed_v3" / "test_summary.json")})
    for s, rid in R0:
        J.append({"group": "r0", "scene": s, "run_id": rid, "method": "nf", "branches": "U,P00", "cmd": _score_v3(s, rid, "U,P00"),
                  "out_dir": str(rdir(s, rid) / "sealed_v3"), "summary": str(rdir(s, rid) / "sealed_v3" / "test_summary.json")})
    for seq, ph, s, pkg, k, m, rid, ck in RL6.runs():
        br = S06_BRANCHES.get(m, "U")
        J.append({"group": "s06", "scene": s, "run_id": rid, "method": m, "cond": ck, "k": int(k), "branches": br,
                  "cmd": _score_v3(s, rid, br), "out_dir": str(rdir(s, rid) / "sealed_v3"),
                  "summary": str(rdir(s, rid) / "sealed_v3" / "test_summary.json")})
    for m in C7B.models():
        br = "U,T,R" if (m["scene"], m["cond"], m["k"], m["method"]) in C7B.U_RECHECK else "T,R"
        od = TEST / "s07b" / m["scene"] / m["run_id"] / "eval"
        J.append({"group": "o12", "scene": m["scene"], "run_id": m["run_id"], "method": m["method"], "cond": m["cond"],
                  "k": m["k"], "branches": br,
                  "cmd": [str(SCRIPTS / "s09_s07b_score.py"), "--run-dir", m["run_dir"], "--est-dir", m["est_dir"],
                          "--out-dir", str(od), "--pkg-root", str(PKG), "--wp2-scene-dir", str(W2 / SCENE_DIR[m["scene"]]),
                          "--branches", br, "--split", "test", "--allow-test"],
                  "out_dir": str(od), "summary": str(od / "test_summary.json")})
    for seq, ph, s, pkg, k, m, rid, ck, br in RL7.runs():
        J.append({"group": "s07", "scene": s, "run_id": rid, "method": m, "cond": ck, "k": int(k), "branches": br,
                  "cmd": _score_v3(s, rid, br), "out_dir": str(rdir(s, rid) / "sealed_v3"),
                  "summary": str(rdir(s, rid) / "sealed_v3" / "test_summary.json")})
    n = {g: sum(j["group"] == g for j in J) for g in ("exp1", "r0", "s06", "o12", "s07")}
    assert n == {"exp1": 72, "r0": 4, "s06": 84, "o12": 72, "s07": 48}, n
    assert len({(j["group"], j["run_id"]) for j in J}) == len(J) == 280
    return J


def job_key(j) -> str:
    return "%s__%s" % (j["group"], j["run_id"])


def n_branch_scorings(j) -> int:
    """branch scorings this job contributes to the brief's counts (O12: T, R only; the U recheck is a check)."""
    br = j["branches"].split(",")
    if j["group"] == "o12":
        return len([b for b in br if b in ("T", "R")])
    if j["group"] == "r0":
        return 1                                    # U (P00 = diagnostic)
    return len(br)


def test_names(scene: str, split_json: Path = None) -> set:
    """'rgb/<ts>.png' and 'depth/<ts>.png' of the test frames (split.json), used to find test-image reads in access logs."""
    p = split_json or (W2 / SCENE_DIR[scene] / "split.json")
    d = json.loads(p.read_text())
    out = set()
    for f in d["frames"]:
        if f["split"] == "test":
            out.add(f["rgb"])
            out.add(f["depth"])
    return out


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
    tmp.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    os.replace(str(tmp), str(p))


def qlog(msg: str) -> None:
    line = "%s  %s" % (time.strftime("%Y-%m-%d %H:%M:%S %Z"), msg)
    print(line, flush=True)
    QUEUE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(QUEUE_LOG, "a") as fh:
        fh.write(line + "\n")


def status(msg: str) -> None:
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    with open(STATUS, "a") as fh:
        fh.write("%s %s\n" % (msg, time.strftime("%Y-%m-%d %H:%M:%S %Z")))


def gpu_compute_pids():
    out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout.strip()
    return [l for l in out.splitlines() if l.strip()]
