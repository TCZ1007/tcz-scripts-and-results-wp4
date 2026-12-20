"""s07b stage 1 (CPU): P-est for the 72 s06 core models, each inside the N1 sandbox (bundle d sandbox.build + check_access),
then the driver-side checks.

    CUDA_VISIBLE_DEVICES='' python s07b_estimate.py  -> outputs/s07b/<scene>/<run>/est/{A_U,A_T,A_R}.{json,npy},
                                                        A_index.json, estimate_record.json, timing.json, access/;
                                                        outputs/s07b/s07b_estimate.json

Per model: expected names sha256 = the scene's split.json train list (rgb names, split order; computed here, outside the
sandbox, which never sees split.json); sandbox exit 0 and access check PASS (deny list incl. split.json, norm.json,
groundtruth, eval_v3, val/test frame names); A files verified against A_index.json; frozen: E6 recomputed from the .npy
(A_U, A_T bitwise I; A_R within 1e-9) and P == X bitwise.  Report-only (outside the sandbox, after it): the noisy input
X of the export vs the package X.npz (float64 original; differs by the float32 scene-frame round trip) and the A_T / A_R
that the package X would give (difference to the production A).  Exit 0 only if 72/72 pass."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import check_access as CA
from robust3dgs.v3 import exp1_math as M
from robust3dgs.v3 import sandbox as SB

from s07b_common import BUNDLE, EXPORT, PKG, S7B, models, qlog, read_json, sha, split_json, write_json

SCRIPTS = Path(__file__).resolve().parent


def train_names_sha(scene: str) -> str:
    d = read_json(split_json(scene))
    return M.sha_text([f["rgb"] for f in d["frames"] if f["split"] == "train"])


def sandbox_run(r: dict, expect_sha: str) -> dict:
    out = Path(r["est_dir"])
    if out.exists() and any(out.iterdir()):
        raise SystemExit("refused: %s exists and is not empty" % out)
    out.mkdir(parents=True, exist_ok=True)
    acc = out / "access"
    acc.mkdir()
    run, xrun = Path(r["run_dir"]), Path(r["x_run_dir"])
    pn, xn, ck = run / EXPORT, xrun / EXPORT, run / "slim.ckpt"
    env_dir = Path(sys.prefix)
    home = os.path.expanduser("~")
    ro = [(env_dir, "env"), (BUNDLE, "code"), (SCRIPTS, "code"), (pn, "input"), (ck, "input")]
    if xn != pn:
        ro.append((xn, "input"))
    cache = out / ".cache"
    env = {"PATH": "%s/bin:/usr/bin:/bin" % env_dir, "HOME": home, "PYTHONPATH": str(BUNDLE / "Towards_Robuster_3DGS"),
           "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1", "XDG_CACHE_HOME": str(cache),
           "TORCH_HOME": str(cache / "torch"), "MPLCONFIGDIR": str(cache / "mpl"), "CUDA_VISIBLE_DEVICES": "",
           "LANG": "C.UTF-8"}
    py = str(env_dir / "bin" / "python")
    cmd = [py, str(SCRIPTS / "s07b_estimate_one.py"), "--p-npz", str(pn), "--x-npz", str(xn), "--ckpt", str(ck),
           "--out-dir", str(out), "--method", r["method"], "--expect-names-sha256", expect_sha]
    log_fd = os.open(str(acc / "strace.log"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        argv, binds, log = SB.build(ro, [out], out, env, cmd, acc, home, log_fd)
        doc = {"role": "P-est (s07b)", "binds": binds, "cwd": str(out), "env": env, "command": cmd, "argv": argv,
               "strace_log": log, "strace_log_fd": log_fd, "launcher": SB.LAUNCHER, "expected_exe": py,
               "forbidden_calls": list(SB.FORBIDDEN_CALLS)}
        with open(acc / "binds.json", "w") as fh:
            json.dump(doc, fh, indent=1)
        p = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           pass_fds=(log_fd,), close_fds=True)
    finally:
        os.close(log_fd)
    (acc / "stdout.txt").write_text(p.stdout)
    (acc / "stderr.txt").write_text(p.stderr)
    deny = CA.split_frame_names(str(split_json(r["scene"])), ("val", "test"))
    res = CA.check(Path(log), doc, deny, expected_exit=p.returncode)
    res["command_exit"] = p.returncode
    with open(acc / "check.json", "w") as fh:
        json.dump(res, fh, indent=1)
    return {"exit": p.returncode, "access_pass": bool(res["pass"]), "access_violations": res["n_violations"],
            "stdout_last": p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "",
            "stderr_tail": p.stderr.strip().splitlines()[-3:] if p.stderr.strip() else []}


def verify_files(o: Path) -> bool:
    idx = json.loads((o / "A_index.json").read_text())
    ok = True
    for b in "UTR":
        f = idx["files"][b]
        ok &= sha(o / f["json"]) == f["json_sha256"] and sha(o / f["npy"]) == f["npy_sha256"]
        a = np.load(o / f["npy"], allow_pickle=False)
        ok &= json.loads((o / f["json"]).read_text())["A_float64_hex"] == a.astype("<f8").tobytes().hex()
    return bool(ok)


def report_pkg_x(r: dict, o: Path) -> dict:
    """report-only: export X vs package X.npz (float64), and the A the package X would give."""
    z = np.load(Path(r["x_run_dir"]) / EXPORT, allow_pickle=False)
    Xe = np.asarray(z["c2w_input_metric_cv"])
    pk = np.load(PKG / r["scene"] / r["pkg"] / "train" / "X.npz", allow_pickle=False)
    Xp = np.asarray(pk["X"], dtype=np.float64)
    names_ok = [M.name_key(x) for x in z["names"]] == [str(x) for x in pk["names"]]
    P = np.asarray(np.load(Path(r["run_dir"]) / EXPORT, allow_pickle=False)["c2w_metric_cv"])
    AT, _ = M.estimate_T(P, Xp)
    AR, _ = M.estimate_R(P, Xp, AT)
    prod = {b: np.load(o / ("A_%s.npy" % b)) for b in "TR"}
    return {"pkg": r["pkg"], "names_equal": bool(names_ok),
            "export_vs_pkg_X_centre_maxdiff_m": float(np.abs(Xe[:, :3, 3] - Xp[:, :3, 3]).max()),
            "export_vs_pkg_X_rot_maxdiff": float(np.abs(Xe[:, :3, :3] - Xp[:, :3, :3]).max()),
            "A_T_pkgX_minus_prod_maxabs": float(np.abs(AT - prod["T"]).max()),
            "A_R_pkgX_minus_prod_maxabs": float(np.abs(AR - prod["R"]).max())}


def main() -> int:
    rows = models()
    want = {s: train_names_sha(s) for s in ("fr1", "fr3")}
    res = []
    for r in rows:
        t0 = time.time()
        sb = sandbox_run(r, want[r["scene"]])
        o = Path(r["est_dir"])
        row = {k: r[k] for k in ("run_id", "scene", "cond", "k", "method", "x_run_id")}
        row.update(sb)
        row["wall_s"] = round(time.time() - t0, 2)
        ok = sb["exit"] == 0 and sb["access_pass"]
        if sb["exit"] == 0:
            idx = read_json(o / "A_index.json")
            rec = read_json(o / "estimate_record.json")
            row["A_files_verified"] = verify_files(o)
            row["n_json"] = len(list(o.glob("A_[UTR].json")))
            row["n_npy"] = len(list(o.glob("A_[UTR].npy")))
            row["names_sha256_equal_split"] = idx["inputs"]["names_sha256"] == want[r["scene"]]
            row["estimator_end_unix"] = read_json(o / "timing.json")["end_unix"]
            row["R_fallback_T"] = bool(idx["R_fallback_T"])
            row["t_hat_cm"] = rec["branches"]["T"]["A_trans_cm"]
            row["t_hat_norm_cm"] = rec["branches"]["T"]["A_trans_norm_cm"]
            row["R_angle_deg"] = rec["branches"]["R"]["A_rot_angle_deg"]
            row["R_trans_norm_cm"] = rec["branches"]["R"]["A_trans_norm_cm"]
            row["R_info"] = rec["branches"]["R"]["info"]
            ok &= row["A_files_verified"] and row["n_json"] == 3 and row["n_npy"] == 3 and row["names_sha256_equal_split"]
            if r["method"] == "frozen":
                A = {b: np.load(o / ("A_%s.npy" % b)) for b in "UTR"}
                I = np.eye(4).tobytes()
                zp = np.load(Path(r["run_dir"]) / EXPORT, allow_pickle=False)
                e6 = {"P_eq_X_bitwise": bool(np.array_equal(zp["c2w_metric_cv"], zp["c2w_input_metric_cv"])),
                      "A_U_bitwise_I": A["U"].tobytes() == I, "A_T_bitwise_I": A["T"].tobytes() == I,
                      "A_R_rot_maxdev": float(np.abs(A["R"][:3, :3] - np.eye(3)).max()),
                      "A_R_trans_maxdev_m": float(np.abs(A["R"][:3, 3]).max()),
                      "estimator_E6_pass": bool((idx.get("E6") or {}).get("pass"))}
                e6["pass"] = bool(e6["P_eq_X_bitwise"] and e6["A_U_bitwise_I"] and e6["A_T_bitwise_I"]
                                  and e6["A_R_rot_maxdev"] <= 1e-9 and e6["A_R_trans_maxdev_m"] <= 1e-9 and e6["estimator_E6_pass"])
                row["E6"] = e6
                ok &= e6["pass"]
            row["pkg_X_report"] = report_pkg_x(r, o)
        row["pass"] = bool(ok)
        res.append(row)
        qlog("estimate %-44s exit %d access %s %s %s" % (r["run_id"], sb["exit"], "PASS" if sb["access_pass"] else "FAIL",
                                                        sb["stdout_last"], "OK" if ok else "FAIL %s" % sb["stderr_tail"]))
    fz = [x for x in res if x["method"] == "frozen"]
    doc = {"stage": "s07b estimate (P-est, sandboxed, CPU; DECISIONS E2/E5/E6 rules; X = noisy input, not Y)",
           "n_models": len(res), "n_pass": sum(x["pass"] for x in res), "n_access_pass": sum(x["access_pass"] for x in res),
           "n_A_json": sum(x.get("n_json", 0) for x in res), "n_A_npy": sum(x.get("n_npy", 0) for x in res),
           "n_names_equal_split": sum(bool(x.get("names_sha256_equal_split")) for x in res),
           "split_train_names_sha256": want,
           "E6_frozen": {"n_models": len(fz), "n_pass": sum(x.get("E6", {}).get("pass", False) for x in fz),
                         "worst_A_R_rot_maxdev": max((x["E6"]["A_R_rot_maxdev"] for x in fz if "E6" in x), default=None),
                         "worst_A_R_trans_maxdev_m": max((x["E6"]["A_R_trans_maxdev_m"] for x in fz if "E6" in x), default=None)},
           "n_R_fallback_T": sum(x.get("R_fallback_T", False) for x in res),
           "pkg_X_report_worst": {k: max(x["pkg_X_report"][k] for x in res if "pkg_X_report" in x)
                                  for k in ("export_vs_pkg_X_centre_maxdiff_m", "export_vs_pkg_X_rot_maxdiff",
                                            "A_T_pkgX_minus_prod_maxabs", "A_R_pkgX_minus_prod_maxabs")}
           if all("pkg_X_report" in x for x in res) else None,
           "last_estimator_end_unix": max(x.get("estimator_end_unix", 0) for x in res), "models": res}
    doc["pass"] = doc["n_pass"] == 72 and doc["E6_frozen"]["n_pass"] == 24
    write_json(S7B / "s07b_estimate.json", doc)
    qlog("estimate: %d/72 pass, access %d/72, A json %d npy %d, names %d/72, E6 frozen %d/24, R fallback %d" % (
        doc["n_pass"], doc["n_access_pass"], doc["n_A_json"], doc["n_A_npy"], doc["n_names_equal_split"],
        doc["E6_frozen"]["n_pass"], doc["n_R_fallback_T"]))
    return 0 if doc["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
