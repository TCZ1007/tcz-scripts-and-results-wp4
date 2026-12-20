"""P-score for new WP4 v3 runs and trajectories (DECISIONS N3, S1, S2, S5, S6, R9, D3/E8, D4, N15).

    python -m robust3dgs.v3.score_v3 run  --run-dir <outputs/<scene>/runs/<run id>> --pkg-root R --wp2-scene-dir D
        [--split val | --split test --allow-test] [--branches U,S,P00]
    python -m robust3dgs.v3.score_v3 traj --traj-dir <outputs/<scene>/traj/<name>> --pkg-root R --wp2-scene-dir D
    python -m robust3dgs.v3.score_v3 input --pkg-root R --scene fr1 --pkg <package> --out <json>    (Frozen = X metrics)
    python -m robust3dgs.v3.score_v3 pair --run-a <run A> --run-b <run B> [--split val] [--branch-a U --branch-b U]
        --out <json>          (S2: paired common-support depth MAE of A vs B on the same query views)

run: starts only if delivery.json exists, run_meta.json says ok with the access check PASS, and the delivered hashes
(slim.ckpt, cameras_final.npz, norm_cell.json, package manifest) are unchanged; every pre-render check (score package norm
= delivered norm, G and names = split.json, training names, U query recomputation, dataparser scale) must pass before any
view is rendered, otherwise the record with the failed checks is written and nothing is scored (exit 5).  Query of view v (N3): U = G_v (metric
OpenCV c2w from split.json) -> scene GL with the cell's T_cell, s_cell (protocol.metric_to_scene64), recomputed
independently (float64 einsum) within 1e-9; written into a fresh perspective camera with the package intrinsics (no
dataparser eval split).  Optional branches: S = A_S^-1 G with A_S = X_0 P_0^-1 (exp1_math.estimate_S on the delivered
training cameras P and the package X; NL prediction / CL-(CF.S)); P00 = A_old^-1 G with A_old = protocol.align_se3(P,
G_train) (v2's unweighted unscaled alignment, diagnostic, D4/N9).  Neutral exposure (model rgb, no gain, E8).
Per (branch, view): PSNR, SSIM, LPIPS (the model's metrics, full image), depth on own support (reference > 0 and finite,
prediction finite, accumulation >= 0.5: MAE, RMSE, AbsRel, coverage); support masks and absolute errors are saved for the
paired common-support comparisons (S2).  S5: sha256 of the metric G array of the split and of the cell's scene-frame query.
Trajectory (S1): unaligned centre RMSE, mean / RMS rotation error, RPE lag 1 / 10 of the delivered cameras vs G_train; the
same on frames 1..n-1 (experiment 2), error by path length (N15), aligned ATE diagnostic, the input X's metrics.
traj: the same trajectory metrics for Y (and X), plus R9 edge diagnostics: error of every accepted edge Z_{j<-i} vs
G_j^-1 G_i (translation cm, angle deg), median / p90, counts by rejection reason, fallback fraction, components; written to
<traj>/eval_v3/edges.json and traj_metrics.json (never read by P-solve / P-map).
Depth of a view with empty own support is recorded as missing (null, counted), never as NaN.
Outputs of run: <run>/eval_v3/<split>_{metrics,record,summary}.json, <split>_depth_<b>.npz (test: sealed_v3/, only with
--allow-test); the scoring cost (wall, render wall, peak GPU memory allocated / reserved) is added to the run's cost.json
under "scoring" (S6).  Exit 0 if every check passes, 5 otherwise.
pair (S2): both runs scored on the same split with identical query hashes (S5: same metric G and scene-frame query); per
view, common support = support_A & support_B, MAE_A and MAE_B on it; run value = mean over views with non-empty common
support; views with empty common support listed as missing; own coverage of A and B reported alongside.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_math as M
from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR

QUERY_RECOMPUTE_TOL = 1e-9
CODE_ID = "robust3dgs.v3.score_v3"


# ------------------------------------------------------------------------------------------------ pure helpers
def scene_query(G: np.ndarray, T34, s: float) -> np.ndarray:
    from robust3dgs.wp2 import protocol as P

    return P.metric_to_scene64(G, T34, s)


def scene_query_independent(G: np.ndarray, T34, s: float) -> np.ndarray:
    """(n,3,4) = [R_T | t_T] . (G . diag(1,-1,-1,1)), translation column x s; written out without protocol's helper."""
    G = np.asarray(G, dtype=np.float64)
    T = np.asarray(T34, dtype=np.float64)
    gl = G.copy()
    gl[:, :3, 1] *= -1.0
    gl[:, :3, 2] *= -1.0
    out = np.zeros((len(G), 3, 4))
    for n in range(len(G)):
        out[n, :, :3] = T[:, :3] @ gl[n, :3, :3]
        out[n, :, 3] = (T[:, :3] @ gl[n, :3, 3] + T[:, 3]) * float(s)
    return out


def path_segments(Pm: np.ndarray, G: np.ndarray, n_seg: int = 4) -> dict:
    """N15: cumulative path length along G, 4 equal-length segments; per segment mean centre error (cm) and rotation
    error (deg), first frame excluded; last-frame errors; mean displacement of frames >= 1 (cm)."""
    C, Cg = Pm[:, :3, 3], G[:, :3, 3]
    L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Cg, axis=0), axis=1))])
    dC = np.linalg.norm(C - Cg, axis=1) * 100.0
    ang = np.degrees(M.rot_angle(np.einsum("nji,njk->nik", G[:, :3, :3], Pm[:, :3, :3])))
    edges = np.linspace(0.0, L[-1], n_seg + 1)
    seg = []
    for a in range(n_seg):
        hi = (L <= edges[a + 1]) if a == n_seg - 1 else (L < edges[a + 1])
        m = (L >= edges[a]) & hi
        m[0] = False
        seg.append({"from_m": float(edges[a]), "to_m": float(edges[a + 1]), "n": int(m.sum()),
                    "centre_err_mean_cm": float(dC[m].mean()) if m.any() else None,
                    "rot_err_mean_deg": float(ang[m].mean()) if m.any() else None})
    return {"path_length_m": float(L[-1]), "segments": seg, "last_frame_centre_err_cm": float(dC[-1]),
            "last_frame_rot_err_deg": float(ang[-1]),
            "mean_displacement_frames1_cm": ((C[1:] - Cg[1:]).mean(0) * 100.0).tolist()}


def traj_block(Pm: np.ndarray, G: np.ndarray) -> dict:
    from robust3dgs.v2 import geometry as G2

    out = {"all": M.unaligned_metrics(Pm, G), "frames_1_on": M.unaligned_metrics(Pm[1:], G[1:]),
           "by_distance": path_segments(Pm, G)}
    al = G2.trajectory_metrics(Pm, G)
    out["aligned_ate_cm_diag"] = al["ate_cm"]
    out["aligned_rot_err_mean_deg_diag"] = al["rot_err_mean_deg"]
    return out


def edge_errors(Z: np.ndarray, Gi: np.ndarray, Gj: np.ndarray):
    """R9: E = Z^-1 (G_j^-1 G_i): translation (cm) and angle (deg)."""
    E = np.linalg.inv(Z) @ np.linalg.inv(Gj) @ Gi
    return float(np.linalg.norm(E[:3, 3]) * 100.0), float(math.degrees(PR.rot_angle(E[:3, :3])))


def score_pkg(pkg_root: Path, scene: str, n_cell: str):
    sd = pkg_root / scene / n_cell / "score"
    doc = PR.read_json(sd / "score_pkg.json")
    z = np.load(str(sd / "heldout.npz"), allow_pickle=False)
    if PR.sha256_file(sd / "heldout.npz") != doc["heldout_npz_sha256"]:
        raise RuntimeError("heldout.npz sha256 differs from score_pkg.json")
    return doc, z


def check_G_against_split(z, split_doc: dict, split: str) -> dict:
    fr = [f for f in split_doc["frames"] if f["split"] == split]
    G = np.array([f["c2w_cv"] for f in fr], dtype=np.float64)
    ok = (G.tobytes() == np.asarray(z["G_%s" % split], np.float64).tobytes()
          and [str(x) for x in z["names_%s" % split]] == [f["rgb"] for f in fr])
    return {"pass": bool(ok), "G_metric_sha256": PR.arr_sha(G), "n": len(fr)}


# ------------------------------------------------------------------------------------------------ run scoring
def verify_delivery(rdir: Path) -> dict:
    meta = PR.read_json(rdir / "run_meta.json")
    d = PR.read_json(rdir / "delivery.json")
    pkg = Path(meta["argv"][meta["argv"].index("--data") + 1])
    checks = {"run_ok": bool(meta.get("ok")), "access_check_pass": bool(meta.get("access_check_pass")),
              "slim": PR.sha256_file(rdir / "slim.ckpt") == d["slim_ckpt_sha256"],
              "cameras_final": PR.sha256_file(rdir / "delivery" / "cameras_final.npz") == d["cameras_final_npz_sha256"],
              "norm_cell": PR.sha256_file(pkg / "norm_cell.json") == d["norm_cell_sha256"],
              "pkg_manifest": PR.sha256_file(pkg / "PKG_MANIFEST.json") == d["pkg_manifest_sha256"]}
    return {"pass": all(checks.values()), "checks": checks, "meta": meta, "delivery": d, "pkg": pkg}


def _fin(x):
    """float, or None if not finite (recorded as missing; never NaN in JSON)."""
    x = float(x)
    return x if math.isfinite(x) else None


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def make_cameras(S_q: np.ndarray, intr: dict):
    import torch
    from nerfstudio.cameras.cameras import Cameras, CameraType

    n = len(S_q)
    return Cameras(camera_to_worlds=torch.from_numpy(np.asarray(S_q, dtype=np.float32)),
                   fx=torch.full((n, 1), float(intr["fx"])), fy=torch.full((n, 1), float(intr["fy"])),
                   cx=torch.full((n, 1), float(intr["cx"])), cy=torch.full((n, 1), float(intr["cy"])),
                   width=torch.full((n, 1), int(intr["w"]), dtype=torch.int64),
                   height=torch.full((n, 1), int(intr["h"]), dtype=torch.int64), camera_type=CameraType.PERSPECTIVE)


# ------------------------------------------------------------------------------------------------ round-4 pilot extras
# FROZEN_RULES_v4_pose.md 9.2: decisions use N only (neutral exposure, unchanged below); for a model with linear exposure
# gains the scorer also reports, on the same render of each view, the extra scores I (gain interpolated in time), S
# (gain smoothed in time, bandwidth by leave-one-out) and I-inj (as I after removing the injected gain of pert.npz).
S_BANDWIDTHS = (1, 2, 4, 8, 16, 32)          # multiples of the median training-frame interval
EXTRA_MODES = ("I", "S", "I-inj")


def _nw(t_eval, t, a, h: float) -> np.ndarray:
    W = np.exp(-0.5 * ((np.asarray(t_eval, dtype=np.float64)[:, None] - t[None, :]) / h) ** 2)
    return (W @ a) / W.sum(1)


def smooth_gain_choice(t: np.ndarray, a: np.ndarray):
    """S: bandwidth from {1, 2, 4, 8, 16, 32} x median interval or the constant 0 (= N), by the leave-one-out mean
    squared error of a Nadaraya-Watson Gaussian smoother on the training frames (first minimum in that order)."""
    dt = float(np.median(np.diff(t)))
    cands = [("zero", None)] + [("%dx" % m, m * dt) for m in S_BANDWIDTHS]
    cv = {}
    for name, h in cands:
        if h is None:
            pred = np.zeros_like(a)
        else:
            W = np.exp(-0.5 * ((t[:, None] - t[None, :]) / h) ** 2)
            np.fill_diagonal(W, 0.0)
            pred = (W @ a) / W.sum(1)
        cv[name] = float(np.mean((a - pred) ** 2))
    best = min(cands, key=lambda c: cv[c[0]])
    return best, cv, dt


def extra_exposure_gains(pipeline, pkg: Path, doc: dict, names, split_doc: dict):
    """({mode: log-gain per view}, info) for the extra scores; (None, info) for a model without linear exposure gains.
    Uses the learned training gains and the timestamps; I-inj also reads the condition's pert.npz (scorer side)."""
    model = pipeline.model
    g = getattr(model, "exposure_log_gain", None)
    if g is None or getattr(model.config, "exposure", None) != "linear":
        return None, {"reason": "no linear exposure model: extra scores not defined"}
    a_ds = g.detach().cpu().numpy().astype(np.float64)[:, 0]
    fn = [Path(str(p)).name for p in pipeline.datamanager.train_dataset._dataparser_outputs.image_filenames]
    nx = np.load(str(pkg / "X.npz"), allow_pickle=False)
    pnames = [str(x) for x in nx["names"]]
    pos = {n: i for i, n in enumerate(fn)}
    a = a_ds[[pos[Path(n).name] for n in pnames]]                 # training gains in the package's time order
    t = np.asarray(nx["timestamps"], dtype=np.float64)
    fr = {f["rgb"]: f for f in split_doc["frames"]}
    tv = np.array([float(fr[n]["rgb_ts"]) for n in names], dtype=np.float64)
    out = {"I": np.interp(tv, t, a)}
    (sname, h), cv, dt = smooth_gain_choice(t, a)
    out["S"] = np.zeros_like(tv) if h is None else _nw(tv, t, a, h)
    cdir = Path(doc["cond_dir"])
    if PR.sha256_file(cdir / "CONDITION_MANIFEST.json") != doc["condition_manifest_sha256"]:
        raise RuntimeError("CONDITION_MANIFEST.json differs from the score package's record")
    if PR.sha256_file(cdir / "pert.npz") != PR.read_json(cdir / "CONDITION_MANIFEST.json")["files_sha256"]["pert.npz"]:
        raise RuntimeError("pert.npz differs from CONDITION_MANIFEST.json")
    pz = np.load(str(cdir / "pert.npz"), allow_pickle=False)
    if "exposure__g" in pz.files:
        inj = np.asarray(pz["exposure__g"], dtype=np.float64) * math.log(2.0)
        if len(inj) != len(a):
            raise RuntimeError("pert.npz exposure__g length differs from the training frames")
        out["I-inj"] = np.interp(tv, t, a - inj)
        note = "interpolated (learned - ln2 * exposure__g)"
    else:
        out["I-inj"] = out["I"].copy()
        note = "no injected exposure in this condition: I-inj = I"
    info = {"train_names": pnames, "train_log_gain": a.tolist(), "train_timestamps": t.tolist(), "view_timestamps": tv.tolist(),
            "S_choice": sname, "S_bandwidth_s": h, "S_loo_mse": cv, "median_interval_s": dt, "I_inj": note,
            "log_gain_per_view": {m: out[m].tolist() for m in EXTRA_MODES}}
    return out, info


def render_views(pipeline, cams, frames_dir: Path, names, depth_names, s: float, extra_gains=None, extra_rows=None):
    """per view: metrics + own-support mask and |error| (neutral exposure: rgb unchanged).  Round-4 pilot: with
    extra_gains ({mode: log-gain per view}) the same render is also scored with each extra gain into extra_rows."""
    import torch
    from PIL import Image

    from robust3dgs.v3.exp1_score import own_support
    from robust3dgs.wp2 import protocol as P

    model = pipeline.model
    rows, sups, errs = {}, [], []
    for v, (n, dn) in enumerate(zip(names, depth_names)):
        gt = np.array(Image.open(frames_dir / n))[..., :3]
        gtd = P.gt_depth_m(np.array(Image.open(frames_dir / dn)))
        cam = cams[v:v + 1].to(torch.device("cuda"))
        with torch.no_grad():
            out = model.get_outputs_for_camera(camera=cam)
            m, _ = model.get_image_metrics_and_images(out, {"image": torch.from_numpy(gt)})
        dep = (out["depth"][..., 0].float() / s).detach().cpu().numpy().astype(np.float64)
        acc = out["accumulation"][..., 0].float().detach().cpu().numpy().astype(np.float64)
        dm = P.depth_metrics(dep, gtd, acc)
        sp = own_support(dep, gtd, acc)
        e = np.full(sp.shape, np.nan, np.float32)
        e[sp] = np.abs(dep[sp] - gtd[sp]).astype(np.float32)
        sups.append(sp)
        errs.append(e)
        rows[n] = {"psnr": _fin(m["psnr"]), "ssim": _fin(m["ssim"]), "lpips": _fin(m["lpips"]),
                   "mae": _fin(dm["mae"]) if dm["n_sup"] else None, "rmse": _fin(dm["rmse"]) if dm["n_sup"] else None,
                   "absrel": _fin(dm["absrel"]) if dm["n_sup"] else None, "cov": _fin(dm["cov"]), "n_sup": int(dm["n_sup"]),
                   "depth_missing": not dm["n_sup"]}
        if extra_gains is not None:                    # round-4 pilot extras, after N and on the same render
            from robust3dgs.methods.model import linear_to_srgb, srgb_to_linear

            ex = {}
            for mode, gv in extra_gains.items():
                with torch.no_grad():
                    rgb = linear_to_srgb(srgb_to_linear(out["rgb"]) * math.exp(float(gv[v])))
                    me, _ = model.get_image_metrics_and_images(dict(out, rgb=rgb), {"image": torch.from_numpy(gt)})
                ex[mode] = {"log_gain": float(gv[v]), "psnr": _fin(me["psnr"]), "ssim": _fin(me["ssim"]),
                            "lpips": _fin(me["lpips"])}
            extra_rows[n] = ex
    return rows, np.array(sups), np.array(errs)


def cmd_run(a) -> int:
    t0 = time.time()
    if a.split == "test" and not a.allow_test:
        raise SystemExit("the test split is scored once at the end (DECISIONS S4): --allow-test only then")
    rdir = a.run_dir.resolve()
    out_dir = rdir / ("eval_v3" if a.split == "val" else "sealed_v3")
    try:
        dv = verify_delivery(rdir)
    except (OSError, KeyError, ValueError) as e:
        out_dir.mkdir(exist_ok=True)
        return _refuse(out_dir, a.split, {"code": CODE_ID, "run_id": rdir.name, "split": a.split},
                       {"delivery": {"pass": False, "error": repr(e)}}, "delivery record missing or unreadable")
    if not dv["pass"]:
        out_dir.mkdir(exist_ok=True)
        return _refuse(out_dir, a.split, {"code": CODE_ID, "run_id": rdir.name, "split": a.split},
                       {"delivery": {"pass": False, "checks": dv["checks"]}}, "delivery / access checks failed")
    meta, pkg = dv["meta"], dv["pkg"]
    scene, n_cell = meta["scene"], meta["n_cell"]
    branches = [b for b in a.branches.split(",") if b]
    if branches[0] != "U" or set(branches) - {"U", "S", "P00"}:
        raise SystemExit("--branches must start with U and use U, S, P00")
    doc, z = score_pkg(a.pkg_root, scene, n_cell)
    T, s = PK.load_norm_cell(pkg / "norm_cell.json")
    split_doc = PR.read_json(a.wp2_scene_dir / "split.json")
    chk = {"delivery": {"pass": dv["pass"], "checks": dv["checks"]}}
    chk["norm_cell_equals_score_pkg"] = {"pass": doc["norm_cell_sha256"] == dv["delivery"]["norm_cell_sha256"]}
    gq = check_G_against_split(z, split_doc, a.split)
    chk["G_equals_split_json"] = gq
    G = np.asarray(z["G_%s" % a.split], dtype=np.float64)
    names = [str(x) for x in z["names_%s" % a.split]]
    fr = {f["rgb"]: f for f in split_doc["frames"]}
    cam_d = np.load(str(rdir / "delivery" / "cameras_final.npz"), allow_pickle=False)
    Pm = np.asarray(cam_d["c2w_metric_cv"], dtype=np.float64)
    X = np.load(str(pkg / "X.npz"), allow_pickle=False)["X"]
    Gtr = np.asarray(z["G_train"], dtype=np.float64)
    chk["train_names"] = {"pass": [PR_name(x) for x in cam_d["names"]] == [str(x) for x in z["names_train"]]}
    A = {"U": np.eye(4)}
    if "S" in branches:
        A["S"] = M.estimate_S(Pm, X)[0]
    if "P00" in branches:
        from robust3dgs.wp2 import protocol as P

        A["P00"] = P.align_se3(Pm, Gtr)[0]
    Q, S_q = {}, {}
    rec = {"code": CODE_ID, "run_id": rdir.name, "scene": scene, "n_cell": n_cell, "split": a.split, "branches": branches,
           "views": names, "query_hash": {"G_metric_sha256": PR.arr_sha(G), "n": len(names)}, "checks": chk,
           "A": {b: A[b].tolist() for b in branches}}
    for b in branches:
        Q[b] = G.copy() if b == "U" else np.einsum("ij,njk->nik", np.linalg.inv(A[b]), G)
        S_q[b] = scene_query(Q[b], T, s)
        rec["query_hash"]["scene_%s_sha256" % b] = PR.arr_sha(S_q[b])
    dq = float(np.abs(S_q["U"] - scene_query_independent(G, T, s)).max())
    chk["U_query_recomputed"] = {"max_abs": dq, "tolerance": QUERY_RECOMPUTE_TOL, "pass": dq <= QUERY_RECOMPUTE_TOL}
    rec["trajectory"] = traj_block(Pm, Gtr)
    rec["trajectory_input"] = traj_block(np.asarray(X, np.float64), Gtr)
    out_dir.mkdir(exist_ok=True)
    if not all(v["pass"] for v in chk.values()):
        return _refuse(out_dir, a.split, rec, chk, "pre-render checks failed")
    # render
    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    P.register_method_env()
    cfg = E.find_config(rdir)
    t_r = time.time()
    config, pipeline, step = load_pipeline(cfg, rdir / "slim.ckpt", "val")
    chk["dataparser_scale"] = {"pass": float(pipeline.datamanager.train_dataset._dataparser_outputs.dataparser_scale) == float(s)}
    rec["step"], rec["n_gaussians"] = step, int(pipeline.model.num_points)
    if not chk["dataparser_scale"]["pass"]:
        return _refuse(out_dir, a.split, rec, chk, "dataparser scale differs from s_cell")
    gains, ginfo = extra_exposure_gains(pipeline, pkg, doc, names, split_doc) if a.extra_exposure else (None, None)
    extra_rows = {} if gains is not None else None
    tables = {}
    for b in branches:
        cams = make_cameras(S_q[b], doc["intrinsics"])
        rows, sup, err = render_views(pipeline, cams, Path(doc["frames_dir"]), names, [fr[n]["depth"] for n in names], s,
                                      extra_gains=gains if b == "U" else None, extra_rows=extra_rows if b == "U" else None)
        tables[b] = rows
        np.savez_compressed(out_dir / ("%s_depth_%s.npz" % (a.split, b)), views=np.array(names), support=sup, abs_err_m=err)
    import torch

    rec["render_wall_s"] = round(time.time() - t_r, 2)
    rec["peak_gpu_mem_allocated_mb"] = float(torch.cuda.max_memory_allocated()) / 2 ** 20
    rec["peak_gpu_mem_reserved_mb"] = float(torch.cuda.max_memory_reserved()) / 2 ** 20
    summ = {"run_id": rdir.name, "split": a.split, "n_views": len(names), "branches": branches}
    for b in branches:
        v = tables[b]
        summ[b] = {k: _mean([v[n][k] for n in names]) for k in ("psnr", "ssim", "lpips")}
        summ[b]["depth_mae_mean_own"] = _mean([v[n]["mae"] for n in names])
        summ[b]["coverage_mean"] = _mean([v[n]["cov"] for n in names])
        summ[b]["n_views_no_support"] = int(sum(v[n]["n_sup"] == 0 for n in names))
        summ[b]["finite"] = bool(all(v[n]["psnr"] is not None and v[n]["ssim"] is not None for n in names))
        chk["finite_%s" % b] = {"pass": summ[b]["finite"]}
    summ["trajectory"] = {"centre_rmse_cm": rec["trajectory"]["all"]["centre_rmse_cm"],
                          "rot_err_mean_deg": rec["trajectory"]["all"]["rot_err_mean_deg"],
                          "centre_rmse_cm_frames_1_on": rec["trajectory"]["frames_1_on"]["centre_rmse_cm"]}
    summ["query_hash"] = rec["query_hash"]
    summ["checks_failed"] = [k for k, v in chk.items() if not v["pass"]]
    summ["checks_pass"] = not summ["checks_failed"]
    rec["wall_s"] = round(time.time() - t0, 2)
    PR.write_json(out_dir / ("%s_metrics.json" % a.split), {"split": a.split, "views": names, "branches": tables,
                                                            "exposure": "neutral (model rgb, no gain; E8)"})
    PR.write_json(out_dir / ("%s_record.json" % a.split), rec)
    sc = {"scoring_wall_s": rec["wall_s"], "render_wall_s": rec["render_wall_s"],
          "peak_gpu_mem_allocated_mb": rec["peak_gpu_mem_allocated_mb"],
          "peak_gpu_mem_reserved_mb": rec["peak_gpu_mem_reserved_mb"], "branches": branches, "n_views": len(names)}
    PR.write_json(out_dir / ("%s_cost.json" % a.split), sc)
    add_scoring_cost(rdir, a.split, sc)
    PR.write_json(out_dir / ("%s_summary.json" % a.split), summ)
    if a.extra_exposure:                               # round-4 pilot extras (FROZEN_RULES_v4_pose.md 9.2), own files
        PR.write_json(out_dir / ("%s_metrics_extra_exposure.json" % a.split),
                      {"split": a.split, "branch": "U", "note": "extra scores, never used to decide (FROZEN_RULES 9.2)",
                       "gain_info": ginfo, "views": names, "rows": extra_rows})
        ex = {"run_id": rdir.name, "split": a.split, "branch": "U", "N": {k: summ["U"][k] for k in ("psnr", "ssim", "lpips")}}
        if extra_rows:
            for md in EXTRA_MODES:
                ex[md] = {k: _mean([extra_rows[n][md][k] for n in names]) for k in ("psnr", "ssim", "lpips")}
            ex.update(S_choice=ginfo["S_choice"], S_bandwidth_s=ginfo["S_bandwidth_s"], I_inj=ginfo["I_inj"])
        else:
            ex["reason"] = ginfo["reason"]
        PR.write_json(out_dir / ("%s_summary_extra_exposure.json" % a.split), ex)
    print("%s %s: %s checks %s" % (rdir.name, a.split, "  ".join("%s %s" % (b, summ[b]["psnr"]) for b in branches),
                                   "PASS" if summ["checks_pass"] else "FAIL %s" % summ["checks_failed"]))
    return 0 if summ["checks_pass"] else 5


def _refuse(out_dir: Path, split: str, rec: dict, chk: dict, why: str) -> int:
    rec["refused"] = why
    rec["checks_failed"] = [k for k, v in chk.items() if not v["pass"]]
    PR.write_json(out_dir / ("%s_record.json" % split), rec)
    print("refused (%s): %s; nothing rendered or scored" % (why, rec["checks_failed"]), file=sys.stderr)
    return 5


def add_scoring_cost(rdir: Path, split: str, sc: dict) -> None:
    """S6: the per-run cost.json gets cost["scoring"][split] (the P-map record and pre-delivery cost stay as they are)."""
    p = rdir / "cost.json"
    cost = PR.read_json(p) if p.exists() else {}
    cost.setdefault("scoring", {})[split] = sc
    PR.write_json(p, cost)


def common_support(sup_a: np.ndarray, err_a: np.ndarray, sup_b: np.ndarray, err_b: np.ndarray, views) -> dict:
    """S2: per view MAE of A and B on the intersection of their own supports; run value = mean over views with
    non-empty common support; empty views are missing (listed and counted)."""
    per, ma, mb, miss = {}, [], [], []
    for v, n in enumerate(views):
        c = sup_a[v] & sup_b[v]
        nc = int(c.sum())
        if nc == 0:
            per[n] = {"n_common": 0, "mae_a_m": None, "mae_b_m": None}
            miss.append(n)
            continue
        a_, b_ = float(err_a[v][c].astype(np.float64).mean()), float(err_b[v][c].astype(np.float64).mean())
        if not (math.isfinite(a_) and math.isfinite(b_)):
            raise RuntimeError("non-finite error on the common support of view %s" % n)
        per[n] = {"n_common": nc, "mae_a_m": a_, "mae_b_m": b_, "cov_a": float(sup_a[v].mean()), "cov_b": float(sup_b[v].mean())}
        ma.append(a_)
        mb.append(b_)
    return {"per_view": per, "mae_a_m": float(np.mean(ma)) if ma else None, "mae_b_m": float(np.mean(mb)) if mb else None,
            "mae_b_minus_a_m": float(np.mean(mb) - np.mean(ma)) if ma else None, "n_views": len(views),
            "n_views_used": len(ma), "n_views_missing": len(miss), "views_missing": miss}


def cmd_pair(a) -> int:
    sub = "eval_v3" if a.split == "val" else "sealed_v3"
    ra, rb = a.run_a.resolve(), a.run_b.resolve()
    reca = PR.read_json(ra / sub / ("%s_record.json" % a.split))
    recb = PR.read_json(rb / sub / ("%s_record.json" % a.split))
    if reca.get("refused") or recb.get("refused"):
        print("refused: a run's scoring was refused (%s / %s)" % (reca.get("refused"), recb.get("refused")), file=sys.stderr)
        return 5
    za = np.load(str(ra / sub / ("%s_depth_%s.npz" % (a.split, a.branch_a))), allow_pickle=False)
    zb = np.load(str(rb / sub / ("%s_depth_%s.npz" % (a.split, a.branch_b))), allow_pickle=False)
    views = [str(x) for x in za["views"]]
    chk = {"same_views": views == [str(x) for x in zb["views"]] == reca["views"] == recb["views"],
           "same_scene_cell": (reca["scene"], reca["n_cell"]) == (recb["scene"], recb["n_cell"]),
           "same_metric_G": reca["query_hash"]["G_metric_sha256"] == recb["query_hash"]["G_metric_sha256"],
           "same_scene_query_U": reca["query_hash"]["scene_U_sha256"] == recb["query_hash"]["scene_U_sha256"],
           "both_scored_ok": not reca.get("refused") and not recb.get("refused")}
    if not all(chk.values()):
        print("refused: pair checks %s" % chk, file=sys.stderr)
        return 5
    res = common_support(za["support"], za["abs_err_m"], zb["support"], zb["abs_err_m"], views)
    sa = PR.read_json(ra / sub / ("%s_summary.json" % a.split))
    sb = PR.read_json(rb / sub / ("%s_summary.json" % a.split))
    res.update({"run_a": ra.name, "run_b": rb.name, "branch_a": a.branch_a, "branch_b": a.branch_b, "split": a.split,
                "checks": chk, "own_coverage_a": sa[a.branch_a]["coverage_mean"],
                "own_coverage_b": sb[a.branch_b]["coverage_mean"], "query_hash": reca["query_hash"]})
    PR.write_json(a.out, res)
    print("pair %s vs %s: common-support MAE %s / %s m, %d views missing" % (ra.name, rb.name, res["mae_a_m"], res["mae_b_m"],
                                                                         res["n_views_missing"]))
    return 0


def PR_name(x) -> str:
    from robust3dgs.wp2 import protocol as P

    return P.name_key(str(x))


# ------------------------------------------------------------------------------------------------ trajectories
def cmd_traj(a) -> int:
    tdir = a.traj_dir.resolve()
    meta = PR.read_json(tdir / "psolve_meta.json")
    rec = PR.read_json(tdir / "solve_record.json")
    if not (meta.get("exit") == 0 and meta.get("access_check_pass")):
        print("refused: P-solve not ok / access check not PASS", file=sys.stderr)
        return 5
    scene = rec["scene"]
    from robust3dgs.v3 import train_v3 as TV

    n_cell = TV.root_cell(a.pkg_root, scene, meta["package"])
    doc, z = score_pkg(a.pkg_root, scene, n_cell)
    Gtr = np.asarray(z["G_train"], dtype=np.float64)
    Y = np.load(str(tdir / "Y.npz"), allow_pickle=False)["Y"]
    X = np.load(str(a.pkg_root / scene / meta["package"] / "train" / "X.npz"), allow_pickle=False)["X"]
    if PR.arr_sha(Y) != rec["Y_sha256"]:
        raise RuntimeError("Y.npz differs from the solve record")
    e = np.load(str(tdir / "edges_solve.npz"), allow_pickle=False)
    n_e = rec["n_candidate_edges"]
    if not (len(e["pairs"]) == len(e["accepted"]) == len(e["Z"]) == n_e) or int(np.sum(e["accepted"])) != rec["n_accepted_edges"]:
        raise RuntimeError("edges_solve.npz differs from the solve record (array lengths / accepted count)")
    errs = []
    for (i, j), acc, Z in zip(e["pairs"], e["accepted"], e["Z"]):
        if acc:
            t, r = edge_errors(Z, Gtr[i], Gtr[j])
            errs.append([int(i), int(j), t, r])
    ta = np.array([x[2] for x in errs]) if errs else np.zeros(0)
    ra = np.array([x[3] for x in errs]) if errs else np.zeros(0)
    comp = PR.read_json(tdir / "components.json")
    edoc = {"traj": tdir.name, "mode": rec["mode"], "n_candidate_edges": rec["n_candidate_edges"],
            "n_accepted": rec["n_accepted_edges"], "rejected_by_reason": rec["rejected_by_reason"],
            "trans_err_cm": {"median": float(np.median(ta)) if len(ta) else None,
                             "p90": float(np.percentile(ta, 90)) if len(ta) else None},
            "rot_err_deg": {"median": float(np.median(ra)) if len(ra) else None,
                            "p90": float(np.percentile(ra, 90)) if len(ra) else None},
            "fallback_fraction": rec["fallback_fraction"], "end_state": rec["end_state"],
            "components": {"n": comp["n_components"], "more_than_one": comp["more_than_one"],
                           "isolated": comp["isolated_frames"]}, "per_edge": errs}
    out = tdir / "eval_v3"
    out.mkdir(exist_ok=True)
    PR.write_json(out / "edges.json", edoc)
    PR.write_json(out / "traj_metrics.json", {"traj": tdir.name, "Y": traj_block(Y, Gtr), "X": traj_block(X, Gtr),
                                              "G_train_sha256": PR.arr_sha(Gtr)})
    print("traj %s: edges %d/%d, edge err median %.2f cm / %.2f deg, Y centre RMSE %.2f cm" % (
        tdir.name, rec["n_accepted_edges"], rec["n_candidate_edges"], edoc["trans_err_cm"]["median"] or float("nan"),
        edoc["rot_err_deg"]["median"] or float("nan"), traj_block(Y, Gtr)["all"]["centre_rmse_cm"]))
    return 0


def cmd_input(a) -> int:
    from robust3dgs.v3 import train_v3 as TV

    n_cell = TV.root_cell(a.pkg_root, a.scene, a.pkg)
    doc, z = score_pkg(a.pkg_root, a.scene, n_cell)
    X = np.load(str(a.pkg_root / a.scene / a.pkg / "train" / "X.npz"), allow_pickle=False)["X"]
    PR.write_json(a.out, {"package": a.pkg, "X": traj_block(X, np.asarray(z["G_train"], np.float64))})
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--run-dir", required=True, type=Path)
    r.add_argument("--split", default="val", choices=["val", "test"])
    r.add_argument("--allow-test", action="store_true")
    r.add_argument("--branches", default="U")
    r.add_argument("--extra-exposure", action="store_true",
                   help="round-4 pilot: also write the extra exposure scores I, S, I-inj (never used to decide)")
    t = sub.add_parser("traj")
    t.add_argument("--traj-dir", required=True, type=Path)
    pr = sub.add_parser("pair")
    pr.add_argument("--run-a", required=True, type=Path)
    pr.add_argument("--run-b", required=True, type=Path)
    pr.add_argument("--split", default="val", choices=["val", "test"])
    pr.add_argument("--branch-a", default="U")
    pr.add_argument("--branch-b", default="U")
    pr.add_argument("--out", required=True, type=Path)
    i = sub.add_parser("input")
    i.add_argument("--scene", required=True)
    i.add_argument("--pkg", required=True)
    i.add_argument("--out", required=True, type=Path)
    for p in (r, t, i):
        p.add_argument("--pkg-root", required=True, type=Path)
    for p in (r, t):
        p.add_argument("--wp2-scene-dir", required=True, type=Path)
    a = ap.parse_args(argv)
    return {"run": cmd_run, "traj": cmd_traj, "input": cmd_input, "pair": cmd_pair}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
