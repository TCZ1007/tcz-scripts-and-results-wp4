"""s09 copy of s07_post.py; only `tables` is used, and only the split changes: SPLIT = "test" reads
<run>/sealed_v3/test_{summary,record}.json (A of the S branch from the test record), cost.json["scoring"]["test"] and the
test pairs outputs/test/s07/pairs/**, and writes outputs/test/s07/s07_tables.{json,md}. Computation unchanged.

s07 post-processing (CPU) on tool, bundle d on PYTHONPATH, env nerfstudio_wp2 (through s07_post.sh):

    python s07_post.py checks  -> outputs/s07/checks.json          (release conditions 2, 3, 5 over all s07 runs)
    python s07_post.py tables  -> outputs/s07/s07_tables.{json,md}  (CL-CF, CL-(CF o S), CF-NF, N15, early exports,
                                                                      robust_ks - robust; §5.3 verdicts)
    python s07_post.py gpu     -> outputs/s07/gpu_hours.json        (GPU wall from the queue status file)

Every number is read from the run files written by train_v3 / score_v3 / P-solve / the packager; nothing is typed in.
The runs of s07 are the k3 phase, the k45 phase only if outputs/exp2/trigger.json says trigger = true, and the ks phase.
Reference runs of s06 (read only): <cell>_nf (CF of Clean, NF of CF-NF), <Mixed>_robust (Robust of the known-start
comparison).  Differences = minuend - subtrahend: CL - CF, CL - (CF o S), CF - NF, robust_ks - robust.
CF o S = the CF model with the first-frame transform A_S = X^C_0 P_0^-1 (score_v3 S branch): image metrics = CF's S branch,
trajectory = A_S P (S1 "A.P for transformed branches").
Decision rule (DECISIONS S3, EXPERIMENT_PLAN §5.3), per comparison and metric: pairs per scene = the seeds run (k3-k5,
or k3 only when the trigger did not fire: then every verdict is marked "仅 k3，单次"); 成立 = all pairs of both scenes one
strict sign and each scene median |.| >= 0.3 (dB PSNR, cm centre RMSE) in that direction; 方向一致但在噪声内 = one sign, a
median below; 不稳定 = mixed signs; zero = no sign; missing / non-finite = incomplete.  Experiment 2's centre RMSE is
over frames 1..n-1 (S1, :223), the full-frame value alongside.  Metrics without a frozen magnitude get medians and the
sign pattern only.  The early-export check (plan :218 "首帧不动、其他相机普遍偏向同一侧") is descriptive: numbers per
export, plus a flag with thresholds stated in the output (not a frozen rule).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s07_runs as RL  # noqa: E402

from robust3dgs.v3 import exp1_math as M  # noqa: E402
from robust3dgs.v3 import proto as PR  # noqa: E402
from robust3dgs.v3 import score_v3 as SC  # noqa: E402

WS = Path("/home/ryan/ws/vamr/wp4v3")
OUT = WS / "outputs"
PKG = WS / "data" / "pkg"
SPLIT, SUB = "test", "sealed_v3"
S7 = OUT / "test" / "s07"          # test pairs + test tables (val: OUT / "s07")
MANIFEST_D = "35f48c51c2704e76f7031e6e08d2f0c9fca92914c0c2a861c70d9a4c2c6a8f49"
EXPORTS = [0, 300, 1500, 3000, 9000, 30000]
EARLY = [0, 300, 1500, 3000]
FROZEN_TOL_M, FROZEN_TOL_RAD, MOVE_MIN_M = 1e-6, 1e-6, 1e-4
THR = {"psnr": 0.3, "centre_rmse_cm": 0.3}
PREV_H = {"s03": 0.35, "s05": 0.66, "s06": 11.44}
COND_NAME = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "mixed": "Mixed"}
EARLY_FLAG = {"frame0_disp_max_cm": 1e-4, "coherence_min": 0.5, "same_side_min": 0.8}


def rj(p):
    return PR.read_json(p)


def sha(p):
    return PR.sha256_file(p)


def fin(x):
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x)


def rot_angle(Ra, Rb):
    d = np.linalg.norm(np.asarray(Ra) - np.asarray(Rb))
    return float(2.0 * math.asin(min(1.0, d / (2.0 * math.sqrt(2.0)))))


def triggered():
    p = OUT / "exp2" / "trigger.json"
    return bool(p.exists() and rj(p).get("trigger") is True)


def seeds():
    return RL.KS if triggered() else [3]


def runlist():
    ph = {"k3", "ks"} | ({"k45"} if triggered() else set())
    keys = ["seq", "phase", "scene", "pkg", "k", "method", "run_id", "cond", "branches"]
    return [dict(zip(keys, r)) for r in RL.runs() if r[1] in ph]


def rdir_id(scene, rid):
    return OUT / scene / "runs" / rid


def pkg_train_of(d: Path) -> Path:
    meta = rj(d / "run_meta.json")
    return Path(meta["argv"][meta["argv"].index("--data") + 1])


# ------------------------------------------------------------------------------------------------ per-run checks
def lock_indep(d: Path, X0: np.ndarray) -> dict:
    """N12 recomputed here at every export: scene-frame camera 0 = input camera 0 (<= 1e-7), metric centre / angle vs
    X^C_0 (<= 1e-6 m / rad), raw parameter row 0 = 0; and the delivered camera 0."""
    out, ok = {}, True
    for s in EXPORTS:
        z = np.load(str(d / "v2rec" / "cameras" / ("step-%06d.npz" % s)), allow_pickle=False)
        sm = float(np.abs(np.asarray(z["c2w_scene_gl"][0], np.float64) - np.asarray(z["c2w_input_scene_gl"][0], np.float64)).max())
        Pm = np.asarray(z["c2w_metric_cv"][0], np.float64)
        c = float(np.linalg.norm(Pm[:3, 3] - X0[:3, 3]))
        a = rot_angle(Pm[:3, :3], X0[:3, :3])
        raw = float(max(np.abs(z["pose_trans"][0]).max(), np.abs(z["pose_rot"][0]).max()))
        p = sm <= PR.LOCK_SCENE_TOL and c <= PR.LOCK_CENTRE_TOL_M and a <= PR.LOCK_ROT_TOL_RAD and raw == 0.0
        out[str(s)] = {"scene_max_abs": sm, "metric_centre_m": c, "metric_rot_rad": a, "raw_row0_max_abs": raw, "pass": bool(p)}
        ok &= p
    fc = np.asarray(np.load(str(d / "delivery" / "cameras_final.npz"), allow_pickle=False)["c2w_metric_cv"][0], np.float64)
    out["delivery"] = {"metric_centre_m": float(np.linalg.norm(fc[:3, 3] - X0[:3, 3])), "metric_rot_rad": rot_angle(fc[:3, :3], X0[:3, :3])}
    out["delivery"]["pass"] = out["delivery"]["metric_centre_m"] <= PR.LOCK_CENTRE_TOL_M and out["delivery"]["metric_rot_rad"] <= PR.LOCK_ROT_TOL_RAD
    ok &= out["delivery"]["pass"]
    out["pass"] = bool(ok)
    return out


def run_check(r: dict) -> dict:
    d = rdir_id(r["scene"], r["run_id"])
    c = {"run_id": r["run_id"], "scene": r["scene"], "cond": r["cond"], "k": r["k"], "method": r["method"],
         "phase": r["phase"], "problems": []}
    P = c["problems"]
    try:
        meta, dv, spec, rc = rj(d / "run_meta.json"), rj(d / "delivery.json"), rj(d / "pmap_spec.json"), rj(d / "record_check.json")
        rj(d / "cost.json")
    except Exception as e:  # noqa: BLE001
        P.append("record file missing: %r" % e)
        c["pass"] = False
        return c
    pkg_train = pkg_train_of(d)
    man = rj(pkg_train / "PKG_MANIFEST.json")
    c["package"], c["package_kind"] = meta["package"], man["kind"]
    exports = {s: d / "v2rec" / "cameras" / ("step-%06d.npz" % s) for s in EXPORTS}
    cfg = d / dv["config_yml"]
    rec = {"exit0": meta.get("exit") == 0 and meta.get("inner_exit") == 0, "ok": bool(meta.get("ok")),
           "max_iters_30000": meta.get("max_iters") == 30000 and dv.get("final_step") == 30000,
           "exports_6": all(p.exists() for p in exports.values()) and rc.get("export_points") == EXPORTS,
           "record_check_pass": bool(rc.get("pass")),
           "config_yml": cfg.exists() and sha(cfg) == dv["config_yml_sha256"],
           "command": bool(spec.get("command")) and spec.get("command") == meta.get("argv"),
           "code_version": bool(meta["versions"].get("CODE_VERSION.txt")) and meta["versions"].get("MANIFEST.sha256") == MANIFEST_D
           and meta["versions"].get("bundle") == "wp4v3_bundle_20261216d",
           "input_hashes": meta.get("pkg_manifest_sha256") == sha(pkg_train / "PKG_MANIFEST.json") == dv.get("pkg_manifest_sha256"),
           "norm_cell": sha(pkg_train / "norm_cell.json") == dv.get("norm_cell_sha256"),
           "slim_ckpt": (d / "slim.ckpt").exists() and sha(d / "slim.ckpt") == dv.get("slim_ckpt_sha256"),
           "seeds_k": meta["seeds"]["machine"] == r["k"] == meta["seeds"]["train_cameras_sampling"],
           "method": meta.get("method") == r["method"],
           "package_as_planned": meta.get("package") == r["pkg"],
           "lock_flag": bool(spec.get("lock_first_frame")) == (r["method"] == "cl")
           and (("--lock-first-frame" in meta["argv"]) == (r["method"] == "cl"))}
    c["record"] = rec
    P += ["record:%s" % k for k, v in rec.items() if not v]
    acc = rj(d / "access" / "check.json")
    a = {"pmap_access_pass": bool(meta.get("access_check_pass")) and bool(acc.get("pass")) and acc.get("n_violations") == 0,
         "torch_ext_unchanged": bool(meta.get("torch_ext_unchanged"))}
    if man["kind"] == "Y":
        sacc = rj(Path(man["solve_dir"]) / "access" / "check.json")
        a["psolve_access_pass"] = bool(sacc.get("pass")) and sacc.get("n_violations") == 0
        srec = rj(Path(man["solve_dir"]) / "solve_record.json")
        c["solve_end_state"] = srec.get("end_state")
        a["solve_end_state_recorded"] = srec.get("end_state") in ("converged", "stalled", "max_iter", "solver_failed") \
            and sha(Path(man["solve_dir"]) / "solve_record.json") == man["solve_record_sha256"]
        a["solve_mode_robust_ks"] = srec.get("mode") == "robust_ks" and man.get("solve_package_kind") == "C"
    c["access"] = a
    P += ["access:%s" % k for k, v in a.items() if not v]
    # names
    raw = [str(x) for x in np.load(str(exports[30000]), allow_pickle=False)["names"]] if exports[30000].exists() else None
    pkg_names = [str(x) for x in np.load(str(pkg_train / "X.npz"), allow_pickle=False)["names"]]
    if raw and [os.path.normpath(n).split("/frames_train/", 1)[-1] for n in raw] != pkg_names:
        P.append("export names != package X names")
    c["ids"] = {"pkg_train": str(pkg_train), "pkg_manifest_sha256": dv.get("pkg_manifest_sha256"),
                "norm_cell_sha256": dv.get("norm_cell_sha256"), "cloud_sha256": sha(pkg_train / "sparse_pc.ply"),
                "cloud_manifest_sha256": (man.get("cloud") or {}).get("sha256"), "cloud_poses": man.get("cloud_poses"),
                "X_sha256": man.get("X_sha256"),
                "pkg_names_sha256": hashlib.sha256("\n".join(pkg_names).encode()).hexdigest()}
    if c["ids"]["cloud_sha256"] != c["ids"]["cloud_manifest_sha256"]:
        P.append("cloud file != manifest")
    # cameras
    cam = {}
    if all(p.exists() for p in exports.values()):
        X = np.load(str(pkg_train / "X.npz"), allow_pickle=False)["X"]
        if r["method"] == "robust_ks":
            ref = np.load(str(pkg_train / "Y.npz"), allow_pickle=False)["Y"]
            dc = da = 0.0
            for p in exports.values():
                Pm = np.load(str(p), allow_pickle=False)["c2w_metric_cv"]
                dc = max(dc, float(np.linalg.norm(Pm[:, :3, 3] - ref[:, :3, 3], axis=1).max()))
                da = max(da, max(rot_angle(Pm[i, :3, :3], ref[i, :3, :3]) for i in range(len(ref))))
            cam = {"rule": "exports = Y (frozen)", "max_centre_diff_m": dc, "max_rot_diff_rad": da,
                   "pass": dc <= FROZEN_TOL_M and da <= FROZEN_TOL_RAD}
        else:
            P0 = np.load(str(exports[0]), allow_pickle=False)["c2w_metric_cv"]
            P1 = np.load(str(exports[30000]), allow_pickle=False)["c2w_metric_cv"]
            mv = float(np.linalg.norm(P1[1:, :3, 3] - P0[1:, :3, 3], axis=1).max())
            cam = {"rule": "frames 1.. move: max centre change export 0 -> 30000 >= 1e-4 m", "max_centre_change_m": mv,
                   "frame0_centre_change_m": float(np.linalg.norm(P1[0, :3, 3] - P0[0, :3, 3])), "pass": mv >= MOVE_MIN_M}
            if r["method"] == "cl":
                rl = rc.get("lock") or {}
                cam["lock_record_check"] = {"n": len(rl), "all_pass": len(rl) == 6 and all(v.get("pass") for v in rl.values())}
                cam["lock_indep"] = lock_indep(d, np.asarray(X[0], np.float64))
                cam["pass"] = cam["pass"] and cam["lock_record_check"]["all_pass"] and cam["lock_indep"]["pass"]
        fin_cam = np.load(str(d / "delivery" / "cameras_final.npz"), allow_pickle=False)["c2w_metric_cv"]
        cam["delivery_equals_export_30000"] = bool(np.array_equal(fin_cam, np.load(str(exports[30000]), allow_pickle=False)["c2w_metric_cv"]))
        cam["pass"] = cam["pass"] and cam["delivery_equals_export_30000"]
    else:
        cam = {"pass": False, "why": "exports missing"}
    c["cameras"] = cam
    if not cam.get("pass"):
        P.append("cameras rule")
    sp = d / "eval_v3" / "val_summary.json"
    if sp.exists():
        sm = rj(sp)
        br = r["branches"].split(",")
        okb = {}
        for b in br:
            x = sm.get(b) or {}
            okb[b] = bool(x.get("finite")) and all(fin(x.get(k)) for k in ("psnr", "ssim", "lpips", "depth_mae_mean_own")) \
                and x.get("n_views_no_support", 1) < sm["n_views"] and (x.get("coverage_mean") or 0) > 0
        tr = sm.get("trajectory") or {}
        okb["trajectory"] = all(fin(tr.get(k)) for k in ("centre_rmse_cm", "rot_err_mean_deg", "centre_rmse_cm_frames_1_on"))
        c["score"] = {"checks_pass": bool(sm.get("checks_pass")), "branches_finite": okb, "n_views": sm["n_views"],
                      "branches": sm.get("branches"), "query_hash": sm.get("query_hash")}
        if not (sm.get("checks_pass") and all(okb.values()) and sm.get("branches") == br):
            P.append("score")
    else:
        c["score"] = None
        P.append("score missing")
    c["pass"] = not P
    return c


def c_input_checks(rows: list) -> dict:
    """N13 per C package used: X^C[1:] = X[1:] bitwise, X^C[0] = clean[0] bitwise, X^C[0] != X[0], same names, norm_cell.json
    bytes = the N cell's (not recomputed); robust_ks: its solve read that C package and Y_0 = X^C_0."""
    out, ok = {}, True
    for r in rows:
        if r["method"] not in ("cf", "cl", "robust_ks") or r["cond"] == "clean":
            continue
        s = r["scene"]
        nb = RL.base(s, r["cond"])
        cname = "%s_k%d_C" % (nb, r["k"])
        if cname not in out:
            cp, nnp, clp = PKG / s / cname / "train", PKG / s / ("%s_k%d" % (nb, r["k"])) / "train", PKG / s / ("%s_clean" % s) / "train"
            zc, zn, zcl = (np.load(str(p / "X.npz"), allow_pickle=False) for p in (cp, nnp, clp))
            XC, XN, XCl = zc["X"], zn["X"], zcl["X"]
            ch = {"rows_1_on_bitwise": XC.dtype == XN.dtype and XC.shape == XN.shape and XC[1:].tobytes() == XN[1:].tobytes(),
                  "row0_equals_clean_bitwise": XC[0].tobytes() == XCl[0].tobytes(),
                  "row0_changed": XC[0].tobytes() != XN[0].tobytes(),
                  "names_equal": [str(x) for x in zc["names"]] == [str(x) for x in zn["names"]] == [str(x) for x in zcl["names"]],
                  "norm_cell_bytes_equal_N": (cp / "norm_cell.json").read_bytes() == (nnp / "norm_cell.json").read_bytes(),
                  "manifest_n_cell": rj(cp / "PKG_MANIFEST.json")["n_cell"] == "%s_k%d" % (nb, r["k"])}
            ch["row0_first_frame_err_cm"] = float(np.linalg.norm(XN[0][:3, 3] - XC[0][:3, 3]) * 100.0)
            ch["row0_first_frame_err_deg"] = math.degrees(rot_angle(XN[0][:3, :3], XC[0][:3, :3]))
            ch["pass"] = all(v for k, v in ch.items() if not k.startswith("row0_first"))
            out[cname] = ch
            ok &= ch["pass"]
        if r["method"] == "robust_ks":
            yp = PKG / s / r["pkg"] / "train"
            man = rj(yp / "PKG_MANIFEST.json")
            Y = np.load(str(yp / "Y.npz"), allow_pickle=False)["Y"]
            XC = np.load(str(PKG / s / cname / "train" / "X.npz"), allow_pickle=False)["X"]
            ks = {"solve_package_cell": man.get("solve_package_cell") == cname, "solve_package_kind_C": man.get("solve_package_kind") == "C",
                  "Y0_minus_XC0_max_abs": float(np.abs(np.asarray(Y[0], np.float64) - np.asarray(XC[0], np.float64)).max())}
            ks["Y0_equals_XC0"] = ks["Y0_minus_XC0_max_abs"] <= 1e-9
            ks["pass"] = ks["solve_package_cell"] and ks["solve_package_kind_C"] and ks["Y0_equals_XC0"]
            out["%s|robust_ks" % r["pkg"]] = ks
            ok &= ks["pass"]
    return {"packages": out, "pass": bool(ok)}


def cloud_checks(checks: list) -> dict:
    """plan :214 同一首帧条件下锁定组与自由组的初始点云相同: cf and cl of a cell read the same package and cloud; Clean cl and
    the s06 nf (Clean CF) the same Clean package and cloud; cf/cl clouds are built from X^C (C) or X (Clean)."""
    by = {}
    for c in checks:
        if c["method"] in ("cf", "cl") and "ids" in c:
            by.setdefault((c["scene"], c["cond"], c["k"]), {})[c["method"]] = c
    out, ok = {}, True
    for (s, ck, k), m in sorted(by.items()):
        cl = m.get("cl")
        if ck == "clean":
            nf = rdir_id(s, RL.run_id(s, ck, k, "nf"))
            pk = pkg_train_of(nf)
            free = {"pkg_train": str(pk), "cloud_sha256": sha(pk / "sparse_pc.ply"),
                    "pkg_manifest_sha256": rj(nf / "delivery.json")["pkg_manifest_sha256"]}
            exp_poses = "X"
        else:
            cf = m.get("cf")
            free = cf["ids"] if cf else None
            exp_poses = "X^C"
        g = {"free_present": free is not None and cl is not None}
        if g["free_present"]:
            g["same_package"] = free["pkg_train"] == cl["ids"]["pkg_train"] and free["pkg_manifest_sha256"] == cl["ids"]["pkg_manifest_sha256"]
            g["same_cloud_bytes"] = free["cloud_sha256"] == cl["ids"]["cloud_sha256"]
            g["cloud_poses"] = cl["ids"]["cloud_poses"] == exp_poses
        out["%s|%s|k%d" % (s, ck, k)] = {"checks": g, "cloud_sha256": cl["ids"]["cloud_sha256"] if cl else None,
                                         "pass": all(g.values())}
        ok &= all(g.values())
    return {"cells": out, "pass": bool(ok)}


def step_checks():
    rows = runlist()
    checks = [run_check(r) for r in rows]
    cin = c_input_checks(rows)
    cld = cloud_checks(checks)
    st = (S7 / "gpu_queue.status").read_text().splitlines()
    qh = {}
    for c in checks:
        if c.get("score"):
            qh.setdefault(c["scene"], set()).add(c["score"]["query_hash"]["G_metric_sha256"])
    pairs = []
    for row in [l.split("\t") for l in (S7 / "pairs.tsv").read_text().splitlines()]:
        s, ck, k, ra, ba, rb, bb, cmp, fn = row
        p = S7 / "pairs" / s / fn
        if not p.exists():
            pairs.append({"file": fn, "exists": False, "pass": False})
            continue
        d = rj(p)
        pairs.append({"file": fn, "exists": True, "checks": d["checks"], "n_views_missing": d["n_views_missing"],
                      "pass": all(d["checks"].values()) and fin(d.get("mae_b_minus_a_m")) and d["run_a"] == ra and d["run_b"] == rb
                      and d["branch_a"] == ba and d["branch_b"] == bb})
    n_exp = {"k3": 14, "k45": 28, "ks": 6}
    exp_n = sum(n_exp[p] for p in {r["phase"] for r in rows})
    res = {"n_runs": len(checks), "n_expected": exp_n, "n_pass": sum(c["pass"] for c in checks), "triggered": triggered(),
           "failed": [{"run_id": c["run_id"], "problems": c["problems"]} for c in checks if not c["pass"]],
           "c_input": cin, "clouds": cld,
           "lock": {"n_cl": sum(1 for c in checks if c["method"] == "cl"),
                    "n_cl_pass": sum(1 for c in checks if c["method"] == "cl" and c["cameras"].get("lock_indep", {}).get("pass")
                                     and c["cameras"].get("lock_record_check", {}).get("all_pass")),
                    "max_scene_abs": max([v["scene_max_abs"] for c in checks if c["method"] == "cl" for kk, v in c["cameras"]["lock_indep"].items()
                                          if kk not in ("delivery", "pass")] or [None]),
                    "max_metric_centre_m": max([v["metric_centre_m"] for c in checks if c["method"] == "cl" for kk, v in c["cameras"]["lock_indep"].items()
                                                if kk not in ("pass",)] or [None]),
                    "max_metric_rot_rad": max([v["metric_rot_rad"] for c in checks if c["method"] == "cl" for kk, v in c["cameras"]["lock_indep"].items()
                                               if kk not in ("pass",)] or [None])},
           "query_G_per_scene": {s: sorted(v) for s, v in qh.items()},
           "pairs": {"n": len(pairs), "n_pass": sum(p["pass"] for p in pairs), "failed": [p for p in pairs if not p["pass"]]},
           "retries": [l for l in st if l.startswith("RETRY")], "set_aside": [l for l in st if l.startswith("SET_ASIDE")],
           "runs": checks, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    res["pass"] = (res["n_pass"] == exp_n == len(checks) and cin["pass"] and cld["pass"]
                   and res["lock"]["n_cl_pass"] == res["lock"]["n_cl"] and all(len(v) == 1 for v in qh.values())
                   and res["pairs"]["n_pass"] == res["pairs"]["n"] > 0)
    PR.write_json(S7 / "checks.json", res)
    print("checks: %s; runs %d/%d, C input %s (%d entries), clouds %s, lock %d/%d (max scene %.2e, centre %.2e m, rot %.2e rad), "
          "pairs %d/%d, retries %d" % ("PASS" if res["pass"] else "FAIL", res["n_pass"], exp_n, cin["pass"], len(cin["packages"]),
                                       cld["pass"], res["lock"]["n_cl_pass"], res["lock"]["n_cl"], res["lock"]["max_scene_abs"] or 0,
                                       res["lock"]["max_metric_centre_m"] or 0, res["lock"]["max_metric_rot_rad"] or 0,
                                       res["pairs"]["n_pass"], res["pairs"]["n"], len(res["retries"])))
    for f in res["failed"]:
        print("  FAIL %s: %s" % (f["run_id"], f["problems"]))
    return res["pass"]


# ------------------------------------------------------------------------------------------------ values
_GTR = {}


def g_train(scene, n_cell):
    if n_cell not in _GTR:
        _, z = SC.score_pkg(PKG, scene, n_cell)
        _GTR[n_cell] = np.asarray(z["G_train"], dtype=np.float64)
    return _GTR[n_cell]


def traj_vals(tb: dict) -> dict:
    a, f1, bd = tb["all"], tb["frames_1_on"], tb["by_distance"]
    return {"centre_1on_cm": f1["centre_rmse_cm"], "centre_all_cm": a["centre_rmse_cm"],
            "rot_1on_deg": f1["rot_err_mean_deg"], "rot_all_deg": a["rot_err_mean_deg"],
            "rpe1_t_cm": a["rpe1"]["trans_rms_cm"], "rpe1_r_deg": a["rpe1"]["rot_rms_deg"],
            "rpe10_t_cm": a["rpe10"]["trans_rms_cm"], "rpe10_r_deg": a["rpe10"]["rot_rms_deg"],
            "rpe1_t_1on_cm": f1["rpe1"]["trans_rms_cm"], "rpe10_t_1on_cm": f1["rpe10"]["trans_rms_cm"],
            "first_centre_cm": a["first_frame_centre_err_cm"], "first_rot_deg": a["first_frame_rot_err_deg"],
            "last_centre_cm": bd["last_frame_centre_err_cm"], "last_rot_deg": bd["last_frame_rot_err_deg"],
            "seg_centre_cm": [x["centre_err_mean_cm"] for x in bd["segments"]],
            "seg_rot_deg": [x["rot_err_mean_deg"] for x in bd["segments"]],
            "seg_n": [x["n"] for x in bd["segments"]], "path_length_m": bd["path_length_m"],
            "common_shift_cm": bd["mean_displacement_frames1_cm"],
            "common_shift_norm_cm": float(np.linalg.norm(bd["mean_displacement_frames1_cm"]))}


def run_values(scene: str, rid: str, branch: str = "U") -> dict:
    d = rdir_id(scene, rid)
    sm, rec = rj(d / SUB / ("%s_summary.json" % SPLIT)), rj(d / SUB / ("%s_record.json" % SPLIT))
    v = {"run_id": rid, "branch": branch, "psnr": sm[branch]["psnr"], "ssim": sm[branch]["ssim"], "lpips": sm[branch]["lpips"],
         "depth_mae_own_m": sm[branch]["depth_mae_mean_own"], "coverage_own": sm[branch]["coverage_mean"]}
    if branch == "U":
        v.update(traj_vals(rec["trajectory"]))
        v["traj_source"] = "%s/%s_record.json trajectory (delivered cameras)" % (SUB, SPLIT)
    else:
        A = np.asarray(rec["A"][branch], dtype=np.float64)
        Pm = np.asarray(np.load(str(d / "delivery" / "cameras_final.npz"), allow_pickle=False)["c2w_metric_cv"], np.float64)
        PA = np.einsum("ij,njk->nik", A, Pm)
        v.update(traj_vals(SC.traj_block(PA, g_train(scene, rec["n_cell"]))))
        v["traj_source"] = "A_%s @ delivered cameras (A from %s/%s_record.json), score_v3.traj_block" % (branch, SUB, SPLIT)
        v["A"] = rec["A"][branch]
    v["query_U_sha256"] = sm["query_hash"]["scene_U_sha256"]
    return v


def sgn(x):
    return 0 if x == 0 else (1 if x > 0 else -1)


def verdict(per_scene: dict, thr: float, better_sign: int, n_exp: int) -> dict:
    """S3 on {scene: [pairs]} with n_exp pairs per scene; higher better if better_sign = +1."""
    out = {"pairs": per_scene, "medians": {}, "per_scene": {}, "n_pairs_per_scene": n_exp}
    vals = [x for s in RL.SCENES for x in per_scene.get(s, [])]
    if any(len(per_scene.get(s, [])) != n_exp for s in RL.SCENES) or not all(fin(x) for x in vals):
        out["verdict"] = "incomplete"
        return out
    for s in RL.SCENES:
        p = per_scene[s]
        med = float(np.median(p))
        out["medians"][s] = med
        sg = {sgn(x) for x in p}
        if sg in ({1}, {-1}):
            out["per_scene"][s] = {"verdict": "成立" if abs(med) >= thr else "方向一致但在噪声内", "sign": sg.pop()}
        else:
            out["per_scene"][s] = {"verdict": "不稳定", "sign": None}
    signs = {sgn(x) for x in vals}
    if signs in ({1}, {-1}):
        out["sign"] = signs.pop()
        out["verdict"] = "成立" if all(abs(out["medians"][s]) >= thr for s in RL.SCENES) else "方向一致但在噪声内"
        out["direction"] = "minuend better" if out["sign"] == better_sign else "minuend worse"
    else:
        out["sign"] = None
        out["verdict"] = "不稳定"
        sc = [out["per_scene"][s]["sign"] for s in RL.SCENES]
        if None not in sc and sc[0] != sc[1]:
            out["note"] = "scenes conflict: reported per scene"
    if n_exp == 1:
        out["scope"] = "仅 k3，单次"
    return out


def sign_pattern(per_scene: dict) -> dict:
    vals = [x for s in RL.SCENES for x in per_scene.get(s, [])]
    if not vals or not all(fin(x) for x in vals):
        return {"medians": {}, "pattern": "incomplete"}
    sg = {sgn(x) for x in vals}
    return {"medians": {s: float(np.median(per_scene[s])) for s in RL.SCENES},
            "pattern": "all +" if sg == {1} else ("all -" if sg == {-1} else "mixed")}


SCALAR = ["psnr", "ssim", "lpips", "centre_1on_cm", "centre_all_cm", "rot_1on_deg", "rot_all_deg", "rpe1_t_cm", "rpe1_r_deg",
          "rpe10_t_cm", "rpe10_r_deg", "rpe1_t_1on_cm", "rpe10_t_1on_cm", "last_centre_cm", "last_rot_deg", "common_shift_norm_cm"]


def comparison(name: str, conds: list, ks: list, getter) -> dict:
    """getter(scene, cond, k) -> (minuend values, subtrahend values, pair file)."""
    res = {}
    for ck in conds:
        per = {m: {s: [] for s in RL.SCENES} for m in SCALAR + ["depth_common_mm", "coverage_pp"]}
        seg = {s: [] for s in RL.SCENES}
        det = []
        for s in RL.SCENES:
            for k in ks:
                a, b, pf = getter(s, ck, k)
                for m in SCALAR:
                    per[m][s].append(a[m] - b[m])
                pj = rj(pf)
                per["depth_common_mm"][s].append(1000.0 * pj["mae_b_minus_a_m"] if fin(pj.get("mae_b_minus_a_m")) else None)
                per["coverage_pp"][s].append(100.0 * (pj["own_coverage_b"] - pj["own_coverage_a"]))
                seg[s].append([x - y for x, y in zip(a["seg_centre_cm"], b["seg_centre_cm"])])
                det.append({"scene": s, "k": k, "minuend": "%s[%s]" % (a["run_id"], a["branch"]),
                            "subtrahend": "%s[%s]" % (b["run_id"], b["branch"]), "pair_file": str(pf),
                            "n_views_missing_depth": pj["n_views_missing"],
                            "minuend_values": {m: a[m] for m in SCALAR + ["seg_centre_cm", "seg_rot_deg", "common_shift_cm", "first_centre_cm"]},
                            "subtrahend_values": {m: b[m] for m in SCALAR + ["seg_centre_cm", "seg_rot_deg", "common_shift_cm", "first_centre_cm"]},
                            "seg_centre_diff_cm": seg[s][-1]})
        n = len(ks)
        res["%s|%s" % (name, ck)] = {
            "comparison": name, "cond": ck, "pairs": det,
            "psnr": verdict(per["psnr"], THR["psnr"], +1, n),
            "centre_1on_cm": verdict(per["centre_1on_cm"], THR["centre_rmse_cm"], -1, n),
            "centre_all_cm": verdict(per["centre_all_cm"], THR["centre_rmse_cm"], -1, n),
            "other": {m: sign_pattern(per[m]) for m in per if m not in ("psnr", "centre_1on_cm", "centre_all_cm")},
            "seg_centre_diff_median_cm": {s: [float(np.median([row[i] for row in seg[s]])) for i in range(4)] for s in RL.SCENES}}
    return res


def early_exports(scene: str, rid: str) -> dict:
    """displacement of every training camera from its input pose at the exports (metric, cm): frame 0, the mean vector of
    frames >= 1, mean |d| of frames >= 1, coherence = |mean d| / mean |d|, share of frames >= 1 with d . mean > 0; mean
    rotation change (deg)."""
    d = rdir_id(scene, rid)
    X = np.asarray(np.load(str(pkg_train_of(d) / "X.npz"), allow_pickle=False)["X"], np.float64)
    out = {}
    for s in EXPORTS:
        P = np.asarray(np.load(str(d / "v2rec" / "cameras" / ("step-%06d.npz" % s)), allow_pickle=False)["c2w_metric_cv"], np.float64)
        D = (P[:, :3, 3] - X[:, :3, 3]) * 100.0
        m = D[1:].mean(0)
        nrm = np.linalg.norm(D[1:], axis=1)
        mm = float(nrm.mean())
        ang = np.degrees(M.rot_angle(np.einsum("nji,njk->nik", X[:, :3, :3], P[:, :3, :3])))
        e = {"frame0_disp_cm": float(np.linalg.norm(D[0])), "frame0_rot_deg": float(ang[0]),
             "mean_vec_1on_cm": m.tolist(), "mean_vec_norm_cm": float(np.linalg.norm(m)), "mean_abs_1on_cm": mm,
             "coherence": float(np.linalg.norm(m) / mm) if mm > 0 else None,
             "same_side_share": float(((D[1:] @ m) > 0).mean()) if np.linalg.norm(m) > 0 else None,
             "mean_rot_change_1on_deg": float(ang[1:].mean())}
        e["flag"] = bool(e["frame0_disp_cm"] <= EARLY_FLAG["frame0_disp_max_cm"] and (e["coherence"] or 0) >= EARLY_FLAG["coherence_min"]
                         and (e["same_side_share"] or 0) >= EARLY_FLAG["same_side_min"]) if s > 0 else None
        out[str(s)] = e
    return out


def step_tables():
    ks = seeds()
    pf = lambda s, fn: S7 / "pairs" / s / fn
    fname = lambda rb, bb, ra, ba: "%s_%s__minus__%s_%s.json" % (rb, bb, ra, ba)
    cache = {}

    def val(s, rid, b="U"):
        if (rid, b) not in cache:
            cache[(rid, b)] = run_values(s, rid, b)
        return cache[(rid, b)]

    def g_clcf(s, ck, k):
        cl, cf = RL.run_id(s, ck, k, "cl"), RL.cf_id(s, ck, k)
        return val(s, cl), val(s, cf), pf(s, fname(cl, "U", cf, "U"))

    def g_clcfs(s, ck, k):
        cl, cf = RL.run_id(s, ck, k, "cl"), RL.cf_id(s, ck, k)
        return val(s, cl), val(s, cf, "S"), pf(s, fname(cl, "U", cf, "S"))

    def g_cfnf(s, ck, k):
        cf, nf = RL.run_id(s, ck, k, "cf"), RL.run_id(s, ck, k, "nf")
        return val(s, cf), val(s, nf), pf(s, fname(cf, "U", nf, "U"))

    def g_ks(s, ck, k):
        a, b = RL.run_id(s, ck, k, "robust_ks"), RL.run_id(s, ck, k, "robust")
        return val(s, a), val(s, b), pf(s, fname(a, "U", b, "U"))

    comps = {}
    comps.update(comparison("cl-cf", ["clean"] + RL.NOISY, ks, g_clcf))
    comps.update(comparison("cl-(cf∘S)", ["clean"] + RL.NOISY, ks, g_clcfs))
    comps.update(comparison("cf-nf", RL.NOISY, ks, g_cfnf))
    comps.update(comparison("robust_ks-robust", ["mixed"], RL.KS, g_ks))
    # pooled over the three noisy conditions (per scene, all seeds): main comparisons only
    pooled = {}
    for name in ("cl-cf", "cl-(cf∘S)", "cf-nf"):
        for m in ("psnr", "centre_1on_cm"):
            per = {s: [x for ck in RL.NOISY for x in comps["%s|%s" % (name, ck)][m]["pairs"][s]] for s in RL.SCENES}
            pooled["%s|%s" % (name, m)] = {"medians": {s: float(np.median(per[s])) for s in RL.SCENES},
                                           "means": {s: float(np.mean(per[s])) for s in RL.SCENES}, "pattern": sign_pattern(per)["pattern"],
                                           "n_per_scene": len(per["fr1"])}
    early = {}
    for s in RL.SCENES:
        for ck in ["clean"] + RL.NOISY:
            for k in ks:
                for m in (["nf", "cl"] if ck == "clean" else ["nf", "cf", "cl"]):
                    rid = RL.run_id(s, ck, k, m)
                    early[rid] = {"scene": s, "cond": ck, "k": k, "method": m + (" (=CF, s06)" if ck == "clean" and m == "nf" else ""),
                                  "exports": early_exports(s, rid)}
    runs = {}
    for r in runlist():
        v = val(r["scene"], r["run_id"])
        cost = rj(rdir_id(r["scene"], r["run_id"]) / "cost.json")
        meta = rj(rdir_id(r["scene"], r["run_id"]) / "run_meta.json")
        pre = cost.get("pre_delivery") or {}
        v.update({"scene": r["scene"], "cond": r["cond"], "k": r["k"], "method": r["method"],
                  "cost_pmap_wall_s": meta.get("pmap_wall_s"), "cost_train_wall_s": cost.get("train_wall_s"),
                  "cost_psolve_wall_s": pre.get("solve_total_wall_s"),
                  "cost_scoring_wall_s": ((cost.get("scoring") or {}).get(SPLIT) or {}).get("scoring_wall_s"),
                  "peak_vram_alloc_mb": cost.get("peak_gpu_mem_allocated_mb"), "peak_vram_reserved_mb": cost.get("peak_gpu_mem_reserved_mb"),
                  "n_gaussians": cost.get("n_gaussians")})
        if "S" in r["branches"]:
            vs = val(r["scene"], r["run_id"], "S")
            v.update({"S_psnr": vs["psnr"], "S_ssim": vs["ssim"], "S_centre_1on_cm": vs["centre_1on_cm"]})
        runs[r["run_id"]] = v
    trig = rj(OUT / "exp2" / "trigger.json")
    res = {"seeds": ks, "triggered": triggered(), "trigger": trig, "trigger_check": rj(OUT / "exp2" / "trigger_check.json")["agree"],
           "runs": runs, "comparisons": comps, "pooled_noisy": pooled, "early_exports": early,
           "early_flag_thresholds": dict(EARLY_FLAG, note="descriptive only (plan :218), not a frozen rule"),
           "rule": {"verdict": "DECISIONS S3 / EXPERIMENT_PLAN §5.3", "thresholds": THR,
                    "exp2_centre": "frames 1..n-1 (S1, :223); full-frame alongside"},
           "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "source": "scripts/s09_s07_post.py tables", "split": SPLIT}
    PR.write_json(S7 / "s07_tables.json", res)
    (S7 / "s07_tables.md").write_text(render_md(res))
    print("tables: seeds %s, %d runs, %d comparisons" % (ks, len(runs), len(comps)))
    return True


def f(x, n=3):
    return "—" if x is None else ("%.*f" % (n, x))


def render_md(res):
    one = len(res["seeds"]) == 1
    L = ["# s07 tables — experiment 2 (first-frame lock) + known-start Robust (test, U, neutral exposure; test，只报告；判定以验证集为准)", "",
         "Generated %s by `scripts/s09_s07_post.py tables` (copy of `s07_post.py`, split only) from `outputs/<scene>/runs/<run>/sealed_v3/test_{summary,record}.json`, "
         "`delivery/cameras_final.npz`, `v2rec/cameras/step-*.npz`, `cost.json`, `run_meta.json`, `outputs/test/s07/pairs/**`, "
         "`outputs/exp2/trigger{,_check}.json`. Differences are minuend − subtrahend (PSNR: + = minuend better; centre RMSE: − = "
         "minuend better). Experiment-2 centre RMSE = frames 1…n−1 (S1); full frame alongside. CF∘S = CF with the first-frame "
         "transform A_S (S branch: image metrics; trajectory A_S·P). Clean: CF = the s06 NF run (identical input). Rule S3 (§5.3): "
         "成立 = all pairs one sign and each scene median ≥ 0.3 dB / 0.3 cm; 方向一致但在噪声内 = one sign, a median below; "
         "不稳定 = mixed signs. Verdict words on test are for reporting only; the trigger and every decision stand on val (S4). "
         "Trajectory columns and the early-export section use the training cameras and do not depend on the split." % res["time"], ""]
    t = res["trigger"]
    L += ["## 0. k4/k5 trigger (N14)", "",
          "Δ fr1 = %+.4f cm, Δ fr3 = %+.4f cm (mean over Rotation, Translation, Mixed of CL − CF centre RMSE frames 1…n−1, k3) → "
          "**trigger = %s**; independent recomputation agrees: %s (max diff %.1e cm). Seeds in the tables: %s%s." % (
              t["per_scene"]["fr1"]["delta_cm"], t["per_scene"]["fr3"]["delta_cm"], t["trigger"], res["trigger_check"]["pass"],
              res["trigger_check"]["max_abs_diff_cm"], ", ".join("k%d" % k for k in res["seeds"]),
              " — **仅 k3，单次**: one pair per scene, every verdict is a single run" if one else ""), "",
          "| Scene | Condition | CF centre 1… (cm) | CL centre 1… (cm) | CL − CF |", "|---|---|---|---|---|"]
    for s in RL.SCENES:
        for p in t["per_scene"][s]["pairs"]:
            L.append("| %s | %s | %.4f | %.4f | %+.4f |" % (s, COND_NAME[p["cond"]], p["cf_centre_rmse_cm_frames_1_on"],
                                                         p["cl_centre_rmse_cm_frames_1_on"], p["cl_minus_cf_cm"]))
    L += ["", "## 1. Verdicts (PSNR U; centre RMSE frames 1…n−1; full-frame centre RMSE)", "",
          "| Comparison | Condition | PSNR pairs fr1 | fr3 | median fr1 / fr3 (dB) | PSNR verdict | centre 1… pairs fr1 | fr3 | median fr1 / fr3 (cm) | centre 1… verdict | centre all median fr1 / fr3 (cm) | centre all verdict |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]

    def vd(v):
        s = v["verdict"] + ((" (%s)" % v["direction"]) if v.get("direction") else "")
        if v["verdict"] == "不稳定" and v.get("per_scene"):
            s += " — fr1 %s, fr3 %s" % (v["per_scene"]["fr1"]["verdict"], v["per_scene"]["fr3"]["verdict"])
        if v.get("scope"):
            s += " [%s]" % v["scope"]
        return s

    pv = lambda v, s: ", ".join("%+.3f" % x for x in v["pairs"][s])
    for key, e in res["comparisons"].items():
        p, c, ca = e["psnr"], e["centre_1on_cm"], e["centre_all_cm"]
        L.append("| %s | %s | %s | %s | %+.3f / %+.3f | %s | %s | %s | %+.3f / %+.3f | %s | %+.3f / %+.3f | %s |" % (
            e["comparison"], COND_NAME[e["cond"]], pv(p, "fr1"), pv(p, "fr3"), p["medians"]["fr1"], p["medians"]["fr3"], vd(p),
            pv(c, "fr1"), pv(c, "fr3"), c["medians"]["fr1"], c["medians"]["fr3"], vd(c), ca["medians"]["fr1"], ca["medians"]["fr3"], vd(ca)))
    L += ["", "## 2. Other metrics (medians fr1 / fr3 of the paired differences; sign pattern over all pairs; no frozen magnitude)", "",
          "| Comparison | Condition | SSIM | LPIPS | common depth MAE (mm) | coverage (pp) | rot err 1… (°) | RPE1 t (cm) | RPE1 r (°) | RPE10 t (cm) | last frame (cm) | last frame (°) | common shift |·| (cm) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for key, e in res["comparisons"].items():
        o = e["other"]
        cell = lambda m, n=3: "%s / %s (%s)" % (f(o[m]["medians"].get("fr1"), n), f(o[m]["medians"].get("fr3"), n), o[m]["pattern"])
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            e["comparison"], COND_NAME[e["cond"]], cell("ssim", 4), cell("lpips", 4), cell("depth_common_mm", 2), cell("coverage_pp"),
            cell("rot_1on_deg"), cell("rpe1_t_cm"), cell("rpe1_r_deg"), cell("rpe10_t_cm"), cell("last_centre_cm"), cell("last_rot_deg"),
            cell("common_shift_norm_cm")))
    L += ["", "## 3. Error by path length (N15): median over seeds of the paired difference of the per-segment mean centre error (cm), "
          "4 equal-length segments of the reference path, first frame excluded", "",
          "| Comparison | Condition | fr1 seg 1 / 2 / 3 / 4 | fr3 seg 1 / 2 / 3 / 4 |", "|---|---|---|---|"]
    for key, e in res["comparisons"].items():
        sd = e["seg_centre_diff_median_cm"]
        L.append("| %s | %s | %s | %s |" % (e["comparison"], COND_NAME[e["cond"]], " / ".join("%+.3f" % x for x in sd["fr1"]),
                                            " / ".join("%+.3f" % x for x in sd["fr3"])))
    L += ["", "Per run (centre error per segment, cm; last frame cm / °; common shift of frames ≥ 1, x / y / z cm):", "",
          "| Run [branch] | seg 1 / 2 / 3 / 4 | last frame | common shift | first frame (cm) |", "|---|---|---|---|---|"]
    seen = set()
    for key, e in res["comparisons"].items():
        for p in e["pairs"]:
            for lab, vv in ((p["minuend"], p["minuend_values"]), (p["subtrahend"], p["subtrahend_values"])):
                if lab in seen:
                    continue
                seen.add(lab)
                L.append("| %s | %s | %.3f / %.3f | %s | %.4f |" % (lab, " / ".join(f(x) for x in vv["seg_centre_cm"]), vv["last_centre_cm"],
                                                                   vv["last_rot_deg"], " / ".join("%+.3f" % x for x in vv["common_shift_cm"]),
                                                                   vv["first_centre_cm"]))
    L += ["", "## 4. Pooled over Rotation, Translation, Mixed (per scene, all seeds)", "",
          "| Comparison | metric | median fr1 / fr3 | mean fr1 / fr3 | pattern | n per scene |", "|---|---|---|---|---|---|"]
    for key, p in res["pooled_noisy"].items():
        nm, m = key.split("|")
        L.append("| %s | %s | %+.3f / %+.3f | %+.3f / %+.3f | %s | %d |" % (nm, m, p["medians"]["fr1"], p["medians"]["fr3"],
                                                                         p["means"]["fr1"], p["means"]["fr3"], p["pattern"], p["n_per_scene"]))
    th = res["early_flag_thresholds"]
    L += ["", "## 5. Early exports (plan :218): displacement of the training cameras from their input pose", "",
          "Per export (0 / 1 / 5 / 10 / 30 / 100 %% = steps 0 / 300 / 1500 / 3000 / 9000 / 30000): frame-0 displacement (cm), "
          "|mean displacement of frames ≥ 1| (cm), mean |displacement| of frames ≥ 1 (cm), coherence = ratio of the two, share of "
          "frames ≥ 1 on the side of the mean. Flag (descriptive, not a frozen rule): frame 0 ≤ %.0e cm and coherence ≥ %.1f and "
          "share ≥ %.0f %%." % (th["frame0_disp_max_cm"], th["coherence_min"], 100 * th["same_side_min"]), "",
          "| Run | method | step | frame 0 (cm) | |mean| 1… (cm) | mean |d| 1… (cm) | coherence | same side | flag |", "|---|---|---|---|---|---|---|---|---|"]
    for rid, e in res["early_exports"].items():
        for st, x in e["exports"].items():
            if int(st) == 0 or int(st) > 3000:
                continue
            L.append("| %s | %s | %s | %.4f | %.3f | %.3f | %s | %s | %s |" % (rid, e["method"], st, x["frame0_disp_cm"], x["mean_vec_norm_cm"],
                                                                         x["mean_abs_1on_cm"], f(x["coherence"]), f(x["same_side_share"]),
                                                                         "yes" if x["flag"] else "no"))
    L += ["", "## 6. Per run (test, U; cf also S)", "",
          "| Run | PSNR | SSIM | LPIPS | depth MAE own (m) | cov | centre 1… (cm) | centre all (cm) | rot 1… (°) | RPE1 t cm / r ° | S PSNR | S centre 1… (cm) | P-map s | peak VRAM MB (alloc/res) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for rid, v in res["runs"].items():
        L.append("| %s | %.3f | %.4f | %.4f | %.4f | %.4f | %.3f | %.3f | %.3f | %.3f / %.3f | %s | %s | %s | %.0f / %.0f |" % (
            rid, v["psnr"], v["ssim"], v["lpips"], v["depth_mae_own_m"], v["coverage_own"], v["centre_1on_cm"], v["centre_all_cm"],
            v["rot_1on_deg"], v["rpe1_t_cm"], v["rpe1_r_deg"], f(v.get("S_psnr")), f(v.get("S_centre_1on_cm")), f(v["cost_pmap_wall_s"], 1),
            v["peak_vram_alloc_mb"] or 0, v["peak_vram_reserved_mb"] or 0))
    return "\n".join(L) + "\n"


def step_gpu():
    st = (S7 / "gpu_queue.status").read_text().splitlines()
    tr = [int(m.group(1)) for l in st for m in [re.search(r"^END train .* wall (\d+) s", l)] if m]
    sc = [int(m.group(1)) for l in st for m in [re.search(r"^END score .* wall (\d+) s", l)] if m]
    res = {"train_jobs": len(tr), "train_wall_s": sum(tr), "score_jobs": len(sc), "score_wall_s": sum(sc),
           "gpu_wall_s": sum(tr) + sum(sc), "gpu_wall_h": (sum(tr) + sum(sc)) / 3600.0, "previous_steps_h": PREV_H, "ceiling_h": 32.0}
    res["cumulative_h"] = res["gpu_wall_h"] + sum(PREV_H.values())
    done = [l for l in st if l.startswith("QUEUE_DONE")]
    res["queue_wall"] = done[-1] if done else None
    PR.write_json(S7 / "gpu_hours.json", res)
    print("GPU s07: %.0f s = %.2f h (train %d jobs %.0f s, score %d jobs %.0f s); cumulative %.2f h of 32.0" % (
        res["gpu_wall_s"], res["gpu_wall_h"], len(tr), sum(tr), len(sc), sum(sc), res["cumulative_h"]))
    return True


if __name__ == "__main__":
    ok = {"checks": step_checks, "tables": step_tables, "gpu": step_gpu}[sys.argv[1]]()
    sys.exit(0 if ok else 1)
