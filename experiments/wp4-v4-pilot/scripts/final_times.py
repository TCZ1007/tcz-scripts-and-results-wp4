"""Wall times for "Requirements and Cost" of the report, measured once on an idle machine after every training and scoring.

The records of the final experiment give upper bounds only: its solves ran several at a time on one core each, next to the
trainings.  This script repeats single steps with the unchanged code of the bundle, one at a time, in a folder of its own
(~/wp4v4p/probes/timing/<name>, an output root the sandbox allows); the packages are only read and nothing of the final experiment is written.

    bash scripts/final_times.sh <bundle> cpu  [--name run1]    match caches, loop-match caches, Method B's solves
    bash scripts/final_times.sh <bundle> gpu  [--name run1]    trainings: Frozen, H, H+Depth+E (and the epipolar matches)
    bash scripts/final_times.sh <bundle> show [--name run1]    table; writes outputs/final_v23/final_times.json
    ... --try                                                  function test on a busy machine: one scene, one solve, not shown

cpu and gpu refuse to start while a training, a preparation or a scoring runs, or while the machine is busy.
Times are the ones the steps record themselves (without the package scan and the sandbox, which only the experiment needs).
"""
import argparse
import json
import os
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "code"))
import final_v23 as FV  # noqa: E402  (paths, cell names; nothing runs on import)

K = 4
SOLVES = ("clean", "rot5", "yaw5")                     # nothing to correct, jitter, drift
METHODS = ("frozen", "nf", "nf_depth_e")
BUSY = ("robust3dgs.v3.train_v3", "final_v23.py train", "final_v23.py prep", "score_v23.py", "robust3dgs.v3.psolve", "diag_noise_frames.py")


def refuse_if_busy():
    for pat in BUSY:
        r = subprocess.run(["pgrep", "-f", pat], capture_output=True, text=True).stdout.split()
        if [p for p in r if int(p) != os.getpid()]:
            raise SystemExit("not idle: %s runs (process %s); nothing was started" % (pat, ", ".join(r)))
    load = os.getloadavg()[0]
    if load > 1.5:
        raise SystemExit("not idle: load average %.1f; nothing was started" % load)


def run(tag, args, root, core=None):
    t0 = time.time()
    with open(root / "log.txt", "a") as fh:
        fh.write("\n### %s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), " ".join(str(a) for a in args)))
        fh.flush()
        pin = ["taskset", "-c", str(core)] if core is not None else []
        rc = subprocess.run(pin + [str(a) for a in args], stdout=fh, stderr=subprocess.STDOUT).returncode
    print("%-34s exit %d  %.0f s" % (tag, rc, time.time() - t0), flush=True)
    if rc:
        raise SystemExit("STOP: %s failed, see %s" % (tag, root / "log.txt"))


def newest(folder, name):
    f = sorted(folder.glob("*/" + name), key=lambda p: p.stat().st_mtime)
    return json.load(open(f[-1]))


def add(root, **row):
    row["written"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(root / "times.jsonl", "a") as fh:
        fh.write(json.dumps(row) + "\n")


def cmd_cpu(root, a):
    for s in ("fr1",) if a.trial else FV.SP.SCENES:
        base = ["--pkg-root", FV.PKG, "--scene", s, "--wp2-scene-dir", FV.sd(s)]
        c = FV.cname(s, "rot5", K)
        run("%s match" % s, [FV.PY, "-m", "robust3dgs.v3.psolve", "match", *base, "--pkg", c, "--cache-root", root / "match"], root)
        add(root, step="match", scene=s, s=newest(root / "match", "meta.json")["build_time_s"])
        run("%s loop match" % s, [FV.PY, "-m", "robust3dgs.v3.psolve", "loopmatch", *base, "--pkg", c, "--cache-root", root / "loop"], root)
        add(root, step="loop match", scene=s, s=newest(root / "loop", "meta.json")["build_time_s"])
        for cores, pin in (("one core", 2), ("all cores", None)):
            for cid in ("clean",) if a.trial else SOLVES:
                if a.trial and pin is None:
                    continue
                out = root / ("out_" + cores.replace(" ", "_"))
                run("%s solve %s, %s" % (s, cid, cores), [FV.PY, "-m", "robust3dgs.v3.psolve", "solve", *base, "--pkg", FV.cname(s, cid, K),
                    "--cache-root", root / "match", "--loop-cache-root", root / "loop", "--k", K, "--mode", "e1h", "--out", out], root, pin)
                d = out / s / "traj" / FV.traj_dir(s, cid, K, "e1h").name
                cost = json.load(open(d / "cost.json"))
                import numpy as np
                same = float(np.abs(FV.load_Y(d) - FV.load_Y(FV.traj_dir(s, cid, K, "e1h"))).max())
                add(root, step="solve", scene=s, cid=cid, cores=cores, s=cost["solve_total_wall_s"], edges_s=cost["gap_edges_wall_s"],
                    backend_s=cost["backend_wall_s"], cloud_s=cost["cloud_build_s"], differs_from_the_experiment=same)


def cmd_gpu(root, a):
    if a.trial:
        raise SystemExit("--try is for the cpu part only")
    for s in FV.SP.SCENES:
        c = FV.cname(s, "rot5", K)
        pool = FV.PKG / s / FV.rj(FV.PKG / s / c / "train" / "PKG_MANIFEST.json")["pool"]
        t0 = time.time()
        run("%s epipolar matches" % s, [FV.PY, "-m", "robust3dgs.v4p.epi_cache", "build", "--cond", FV.cond_dir(s, "rot5", K), "--pool", pool,
            "--wp2-scene-dir", FV.sd(s), "--cache-root", root / "epi"], root)
        add(root, step="epipolar matches", scene=s, s=round(time.time() - t0, 1))
        for m in METHODS:
            run("%s training %s" % (s, m), [FV.PY, "-m", "robust3dgs.v3.train_v3", "--pkg-root", FV.PKG, "--scene", s, "--pkg", c, "--k", K,
                "--method", m, "--out", root / "out_gpu", "--wp2-scene-dir", FV.sd(s)] +
                (["--epi-cache-root", FV.EPI_CACHE] if m in FV.SP.EPI_CONFIGS else []), root)
            meta = json.load(open(root / "out_gpu" / s / "runs" / FV.run_dir(s, c, K, m).name / "run_meta.json"))
            add(root, step="training", scene=s, method=m, s=meta["pmap_wall_s"])


def cmd_show(root, a):
    rows = [json.loads(x) for x in open(root / "times.jsonl")]
    doc = {}
    for r in rows:
        key = " ".join([r["step"]] + [r[k] for k in ("method", "cid", "cores") if k in r])
        doc.setdefault(key, {})[r["scene"]] = r["s"]
        if r["step"] == "solve":
            assert r["differs_from_the_experiment"] <= 1e-8, r
    for k, v in doc.items():
        print("%-34s %s   median %.0f s" % (k, "  ".join("%s %6.1f" % x for x in v.items()), st.median(v.values())))
    json.dump({"what": "wall times on an idle machine, one step at a time (scripts/final_times.py)", "seed": K, "seconds": doc},
              open(HERE.parent / "outputs" / "final_v23" / "final_times.json", "w"), indent=1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["cpu", "gpu", "show"])
    p.add_argument("--name", default="run1")
    p.add_argument("--try", dest="trial", action="store_true")
    a = p.parse_args()
    root = Path.home() / "wp4v4p" / "probes" / "timing" / (a.name + ("_try" if a.trial else ""))
    if a.cmd == "show":
        return cmd_show(root, a)
    if not a.trial:
        refuse_if_busy()
    root.mkdir(parents=True, exist_ok=True)
    {"cpu": cmd_cpu, "gpu": cmd_gpu}[a.cmd](root, a)
    print("finished: %s" % (root / "times.jsonl"))


if __name__ == "__main__":
    main()
