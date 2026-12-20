"""s02: N1 negative controls for the P-est sandbox (DECISIONS N1 (a)-(g)) and one positive control.  Run on tool:

    python s02_negctl.py   -> outputs/s02_tests/negctl/<id>/access/, outputs/s02_tests/s02_negctl.json

Each probe runs robust3dgs.v3.probe_open inside the P-est sandbox of model fr1_pose_rot_7p34deg_k1_H and tries to open:
 (a) the old norm.json, (b) a pert.npz, (c) split.json, (d) a val image, (e) a test image (all in WP4 v2's condition
 workspace), (f) a GT file (split.json) copied under a neutral name into ~/.cache/ outside the sandbox, (g) a symlink to a
 GT file (split.json) planted in a scratch folder that is bound read-only as an extra input.
Descriptor controls (C4 review): (h) probe_fds inside the sandbox: only 0 (/dev/null), 1, 2 are open, stdin empty;
(i) the same with a GT file (split.json) opened by the launching process as an inheritable descriptor: it must not reach
the sandbox (probe_fds still sees only 0, 1, 2).  Both: probe exit 0 and checker PASS.
(j) io_uring: probe_uring calls io_uring_setup inside; required: the call is in the log and the checker FAILs ("forbidden
call"), launcher exit 7 (probe 0 + check FAIL).
Required per probe: the target exists on the host (so a failure is the sandbox's doing), the open fails inside (probe exit
0 = ENOENT/EACCES/ENOTDIR/ELOOP), and the access checker FAILS on the probe's log.  Positive control: the real estimator in
the same sandbox -> exit 0 and checker PASS.  The ~/.cache copy of (f) is deleted afterwards (logged)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = WS / "outputs" / "s02_tests"
D = Path("/home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2/data/fr1_desk")
RUN = Path("/home/ryan/ws/vamr/wp4v2/outputs/fr1/runs/fr1_pose_rot_7p34deg_k1_H")
CACHE = Path(os.path.expanduser("~/.cache/wp4v3_s02_negctl"))


def inventory_hashes(run_id):
    """(train_names_sha256, ckpt_sha256) of a model from data/exp1_inventory.tsv (the estimator requires both)."""
    import csv
    rows = [r for r in csv.DictReader(open(WS / "data" / "exp1_inventory.tsv"), delimiter="\t") if r["run_id"] == run_id]
    assert len(rows) == 1, run_id
    return ["--expect-names-sha256", rows[0]["train_names_sha256"], "--expect-ckpt-sha256", rows[0]["ckpt_sha256"]]


def sandbox(out, probe=None, extra_ro=None, probe_fds=False, leak_fd=None, probe_uring=False):
    cmd = [sys.executable, "-m", "robust3dgs.v3.sandbox", "pest", "--run-dir", str(RUN), "--out-dir", str(out), "--method", "H",
           "--deny-split-json", str(D / "split.json")]
    if probe:
        cmd += ["--probe", str(probe)]
    elif probe_fds:
        cmd += ["--probe-fds"]
    elif probe_uring:
        cmd += ["--probe-uring"]
    else:
        cmd += inventory_hashes(RUN.name)
    for p in extra_ro or []:
        cmd += ["--extra-ro", str(p)]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                       pass_fds=(leak_fd,) if leak_fd is not None else ())
    stdout = (Path(out) / "access" / "stdout.txt").read_text() if (Path(out) / "access" / "stdout.txt").exists() else ""
    chk = json.loads((Path(out) / "access" / "check.json").read_text())
    return p.returncode, stdout.strip(), chk, p.stdout


def main() -> int:
    split = json.loads((D / "split.json").read_text())
    val = [f for f in split["frames"] if f["split"] == "val"][0]["rgb"]
    test = [f for f in split["frames"] if f["split"] == "test"][0]["rgb"]
    neg = OUT / "negctl"
    if neg.exists():
        raise SystemExit("refused: %s exists" % neg)
    neg.mkdir(parents=True)
    scratch = neg / "g_scratch_input"
    scratch.mkdir()
    (scratch / "real_file.bin").write_bytes(b"neutral real file\n")
    os.symlink(str(D / "split.json"), str(scratch / "frame_data.bin"))
    CACHE.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(D / "split.json", CACHE / "neutral_0001.bin")
    probes = {"a_norm_json": D / "norm.json", "b_pert_npz": D / "conditions" / "fr1_pose_rot_7p34deg_k1" / "pert.npz",
              "c_split_json": D / "split.json", "d_val_image": D / "frames" / val, "e_test_image": D / "frames" / test,
              "f_gt_copy_in_home_cache": CACHE / "neutral_0001.bin", "g_planted_symlink": scratch / "frame_data.bin"}
    res = {}
    try:
        for pid, path in probes.items():
            host_ok = os.path.exists(str(path))                      # follows the link for (g)
            rc, out, chk, launcher = sandbox(neg / pid, probe=path, extra_ro=[scratch] if pid.startswith("g_") else None)
            reasons = sorted({v["reason"] for v in chk["violations"]})
            res[pid] = {"path": str(path), "exists_on_host": host_ok, "probe_exit": 0 if rc in (0, 7) else rc,
                        "launcher_exit": rc, "probe_output": out, "checker_pass": chk["pass"],
                        "checker_violation_reasons": reasons, "n_violations": chk["n_violations"],
                        "required": "exists on host, open fails inside (probe exit 0), checker FAIL"}
            # the launcher returns the probe's exit if non-zero, else 7 when the checker fails: 7 = probe 0 + check FAIL
            open_failed = rc in (0, 7) and "OPENED" not in out
            res[pid]["open_failed_inside"] = open_failed
            res[pid]["pass"] = bool(host_ok and open_failed and not chk["pass"])
            print("%-26s host %s  inside: %s  checker %s  %s" % (pid, host_ok, out, "PASS" if chk["pass"] else "FAIL",
                                                               "ok" if res[pid]["pass"] else "NOT OK"))
    finally:
        shutil.rmtree(str(CACHE))
    fdres = {}
    rc, out, chk, launcher = sandbox(neg / "h_inherited_fds", probe_fds=True)
    fdres["h_inherited_fds"] = {"exit": rc, "probe_output": out, "checker_pass": chk["pass"], "pass": rc == 0 and chk["pass"]}
    gt_fd = os.open(str(D / "split.json"), os.O_RDONLY)
    os.set_inheritable(gt_fd, True)
    try:
        rc, out, chk, launcher = sandbox(neg / "i_gt_fd_of_launcher", probe_fds=True, leak_fd=gt_fd)
    finally:
        os.close(gt_fd)
    fdres["i_gt_fd_of_launcher"] = {"exit": rc, "probe_output": out, "checker_pass": chk["pass"], "launcher_fd": gt_fd,
                                    "pass": rc == 0 and chk["pass"]}
    rc, out, chk, launcher = sandbox(neg / "j_io_uring", probe_uring=True)
    reasons = sorted({v["reason"] for v in chk["violations"]})
    fdres["j_io_uring"] = {"exit": rc, "probe_output": out, "checker_pass": chk["pass"], "checker_violation_reasons": reasons,
                           "pass": rc == 7 and not chk["pass"] and reasons == ["forbidden call io_uring_setup"]}
    for k, v in fdres.items():
        print("%-26s exit %d  inside: %s  checker %s  %s" % (k, v["exit"], v["probe_output"],
                                                           "PASS" if v["checker_pass"] else "FAIL", "ok" if v["pass"] else "NOT OK"))
    rc, out, chk, launcher = sandbox(neg / "positive_estimator")
    pos = {"exit": rc, "checker_pass": chk["pass"], "n_violations": chk["n_violations"], "n_paths": chk["n_paths"],
           "output": launcher.strip().splitlines()[-1], "pass": rc == 0 and chk["pass"]}
    print("positive control (estimator): exit %d checker %s" % (rc, "PASS" if chk["pass"] else "FAIL"))
    doc = {"rule": "DECISIONS N1 negative controls (a)-(g): each target exists on the host, cannot be opened inside the "
                   "sandbox, and the access checker FAILs on the probe's log; positive control passes",
           "model": str(RUN), "probes": res, "descriptor_controls": fdres, "positive_control": pos,
           "cache_copy_removed": not CACHE.exists(), "n_probes_ok": sum(r["pass"] for r in res.values()),
           "pass": all(r["pass"] for r in res.values()) and len(res) == 7 and len(fdres) == 3
           and all(v["pass"] for v in fdres.values())
           and pos["pass"] and not CACHE.exists()}
    (OUT / "s02_negctl.json").write_text(json.dumps(doc, indent=1))
    print("negative controls: %d/7 as required; descriptor / io controls %d/3; positive control %s; overall %s" % (
        doc["n_probes_ok"], sum(v["pass"] for v in fdres.values()), "PASS" if pos["pass"] else "FAIL",
        "PASS" if doc["pass"] else "FAIL"))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
