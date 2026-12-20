"""WP4 v2 four-cell scorer (plan §3.1, §5; DECISIONS E1-2 … E1-7, R5 … R7).

    python -m robust3dgs.v2.score --wp2-root <ws> --run-dir <run dir> [--ckpt <snapshot>] [--out-dir <dir>]
        [--ref-metrics <round-1 val_metrics.json>] [--split test --allow-test]

Cells per held-out view, all rendered separately by the model's own ``get_outputs_for_camera``:
  P00 = ``aligned`` pose (round 1: A^-1 . c2w_gt, A = align_se3(used training poses, clean training poses); the
        dataparser camera if A is the identity), neutral exposure
  P01 = ``aligned`` pose, exposure interpolated in time from the two time-adjacent training images (round 1's rule,
        injected gains removed on Exposure L5); the same gain as P11
  P10 = ``localw`` pose (round 1's Gaussian-weighted local registration), neutral exposure
  P11 = ``localw`` pose + interpolated exposure  (= round 1's ``localw``)
Without an exposure model P01 = P00 and P11 = P10 by construction (checked).  Writes to the out dir (default
<run>/eval_v2, sealed_v2 for test): ``<split>_metrics.json`` (per view and cell), ``<split>_summary.json``,
``<split>_record.json`` (alignment, trajectory metrics, checks), ``<split>_exp1_cameras.npz`` + ``.json``,
``<split>_depth_P00.npz`` (per-view support mask and absolute depth error under the P00 cameras); with --view-figure
(E1-10) ``<split>_view_figure/``; for a v2 run the evaluation wall time goes into the run's cost.json.  Never writes into
the run folder of a reused model (give --out-dir).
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

from robust3dgs.v2 import geometry as G
from robust3dgs.v2 import schedule as S
from robust3dgs.wp2 import evaluate as E
from robust3dgs.wp2 import protocol as P

CELLS = ("P00", "P01", "P10", "P11")
POSE_OF = {"P00": "aligned", "P01": "aligned", "P10": "localw", "P11": "localw"}
GAIN_OF = {"P00": False, "P01": True, "P10": False, "P11": True}
RECOMPUTE_TOL_DB = 0.02
DEPTH_ID_TOL_M = 1e-6
TRAIN_CAM_TOL = 1e-5


def load_pipeline(config_path: Path, ckpt: Path, split: str):
    """Round 1's load_pipeline with an explicit checkpoint; the epipolar term is switched off (not used in scoring)."""
    import torch
    import yaml
    from nerfstudio.configs.method_configs import all_methods

    try:
        from robust3dgs.compat import allow_nerfstudio_checkpoint_globals
        allow_nerfstudio_checkpoint_globals()
    except Exception:
        pass
    config = yaml.load(config_path.read_text(), Loader=yaml.Loader)
    config.pipeline.datamanager._target = all_methods[config.method_name].pipeline.datamanager._target
    for obj in (config.pipeline.model, config.pipeline.datamanager):
        if hasattr(obj, "epipolar"):
            obj.epipolar = False
    if hasattr(config.pipeline.model, "v2_record_dir"):
        config.pipeline.model.v2_record_dir = ""
    pipeline = config.pipeline.setup(device=torch.device("cuda"), test_mode=split)
    pipeline.eval()
    try:
        st = torch.load(ckpt, map_location="cpu", weights_only=False)
    except TypeError:
        st = torch.load(ckpt, map_location="cpu")
    pipeline.load_pipeline(st["pipeline"], st["step"])
    pipeline.model.eval()
    return config, pipeline, int(st["step"])


def localw_weights(t_heldout: float, t_train) -> np.ndarray:
    """The weights protocol.local_heldout_window uses for one held-out view (same order as t_train)."""
    tt = np.asarray(t_train, dtype=np.float64)
    sigma = P.local_window_sigma(tt)
    d2 = ((tt - t_heldout) / sigma) ** 2
    w = np.exp(-0.5 * (d2 - d2.min()))
    return w / w.sum()


def interp_neighbours(t: float, tt_sorted: np.ndarray):
    """(a, b, alpha) of np.interp at t over sorted times: value = (1 - alpha) y[a] + alpha y[b] (clamped at the ends)."""
    if t <= tt_sorted[0]:
        return 0, 0, 0.0
    if t >= tt_sorted[-1]:
        n = len(tt_sorted) - 1
        return n, n, 0.0
    b = int(np.searchsorted(tt_sorted, t, side="right"))
    a = b - 1
    return a, b, float((t - tt_sorted[a]) / (tt_sorted[b] - tt_sorted[a]))


def median_view(names, tables) -> int:
    """E1-10: index of the view whose P11 - P01 is the median over views (even count: the lower of the two middle
    values); ties -> lower index."""
    d = np.array([tables["P11"][n]["psnr"] - tables["P01"][n]["psnr"] for n in names])
    target = np.sort(d)[(len(d) - 1) // 2]
    return int(np.flatnonzero(d == target)[0])


def view_figure(out_dir, split, names, tables, cams, S_al, S_win, identity, ho_gain, model, sdir, frames, s, dev):
    """E1-10: the four renders (RGB, PNG) and the four absolute depth-error maps (m, npz + PNG scaled 0-0.5 m) of the
    median view, rendered exactly as in the cell loop."""
    import torch
    from PIL import Image

    i = median_view(names, tables)
    n = names[i]
    fd = out_dir / ("%s_view_figure" % split)
    fd.mkdir(parents=True, exist_ok=True)
    gtd = P.gt_depth_m(np.array(Image.open(sdir / "frames" / frames[n]["depth"])))
    errs = {}
    for c in CELLS:
        cam = cams[i:i + 1].to(dev)
        if POSE_OF[c] == "aligned" and not identity:
            cam.camera_to_worlds[0] = torch.from_numpy(S_al[i]).to(cam.camera_to_worlds.dtype).to(dev)
        if POSE_OF[c] == "localw":
            cam.camera_to_worlds[0] = torch.from_numpy(S_win[i]).to(cam.camera_to_worlds.dtype).to(dev)
        with torch.no_grad():
            out = model.get_outputs_for_camera(camera=cam)
            if GAIN_OF[c] and ho_gain is not None:
                out["rgb"] = E.apply_gain(model, out["rgb"], ho_gain[i])
        rgb = (out["rgb"].clamp(0, 1).detach().cpu().numpy() * 255.0 + 0.5).astype(np.uint8)
        Image.fromarray(rgb).save(fd / ("%s_rgb.png" % c))
        dep = (out["depth"][..., 0].float() / s).detach().cpu().numpy().astype(np.float64)
        acc = out["accumulation"][..., 0].float().detach().cpu().numpy().astype(np.float64)
        sup = np.isfinite(gtd) & (gtd > 0) & np.isfinite(dep) & (acc >= P.DEPTH_ACC_MIN)
        e = np.full(dep.shape, np.nan, np.float32)
        e[sup] = np.abs(dep[sup] - gtd[sup])
        errs[c] = e
        img = np.zeros(dep.shape, np.uint8)
        img[sup] = (np.clip(e[sup] / 0.5, 0, 1) * 255).astype(np.uint8)
        Image.fromarray(img).save(fd / ("%s_depth_abs_err_0-0.5m.png" % c))
    np.savez_compressed(fd / "depth_abs_err_m.npz", view=n, **errs)
    doc = {"view": n, "index": i, "rule": "median of P11-P01 over views (lower middle), ties -> lower index",
           "psnr": {c: tables[c][n]["psnr"] for c in CELLS}, "files": sorted(os.listdir(str(fd)))}
    with open(fd / "view.json", "w") as fh:
        json.dump(doc, fh, indent=1)
    return {"dir": fd.name, "view": n, "n_files": len(doc["files"])}


def check_frames(n: int):
    return [int(x) for x in np.round(np.linspace(0, n - 1, 10))]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--wp2-root", required=True, type=Path)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--ckpt", type=Path, default=None, help="default <run-dir>/slim.ckpt (snapshots: v2rec/snapshots/...)")
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--allow-test", action="store_true")
    ap.add_argument("--ref-metrics", type=Path, default=None, help="round-1 / WP2 val_metrics.json for the E1-4 recompute check")
    ap.add_argument("--exports", action="store_true", help="also score the run's camera exports (v2 training runs)")
    ap.add_argument("--view-figure", action="store_true",
                    help="E1-10: save the four renders and depth-error maps of the view whose P11-P01 is the median")
    a = ap.parse_args(argv)
    if a.split == "test" and not a.allow_test:
        raise SystemExit("the test split is sealed; pass --allow-test only after the last val decision (plan §4.7)")

    P.register_method_env()
    import torch
    from PIL import Image

    wp2 = a.wp2_root.resolve()
    rdir = a.run_dir.resolve()
    ckpt = (a.ckpt or rdir / "slim.ckpt").resolve()
    out_dir = (a.out_dir.resolve() if a.out_dir else rdir / ("sealed_v2" if a.split == "test" else "eval_v2"))
    if a.out_dir is None and not os.access(str(rdir), os.W_OK):
        raise SystemExit("run folder is not writable (reused model?): give --out-dir")
    cfg_path = E.find_config(rdir)
    t_start = time.time()
    os.chdir(str(wp2))
    config, pipeline, step = load_pipeline(cfg_path, ckpt, a.split)
    model, dm = pipeline.model, pipeline.datamanager
    scene, cond_rel = E.scene_and_cond(config)
    cond = wp2 / cond_rel
    T34, s = P.load_norm(wp2, scene)
    split = P.load_split(wp2, scene)
    frames = {f["rgb"]: f for f in split["frames"]}
    sdir = P.scene_dir(wp2, scene)
    rec = {"run_dir": str(rdir), "ckpt": str(ckpt), "method": config.method_name, "scene": scene, "condition": str(cond_rel),
           "step": step, "n_gaussians": int(model.num_points), "split": a.split, "scorer": "robust3dgs.v2.score", "checks": {}}
    chk = rec["checks"]
    if abs(float(dm.train_dataset._dataparser_outputs.dataparser_scale) - s) > 0:
        raise RuntimeError("dataparser scale differs from norm.json")

    # ---------------------------------------------------------------- training poses (round 1's evaluator, unchanged)
    tr_names = [P.name_key(x) for x in dm.train_dataset.image_filenames]
    pert = np.load(cond / "pert.npz", allow_pickle=False) if (cond / "pert.npz").exists() else None
    train_split = [f["rgb"] for f in split["frames"] if f["split"] == "train"]
    if pert is not None:
        kept = [int(x) for x in pert["kept_positions"]] if "kept_positions" in pert.files else list(range(len(train_split)))
        kept_names = [train_split[p] for p in kept]
        Q = np.asarray(pert["c2w_clean"], dtype=np.float64)[kept]
        P_in = np.asarray(pert["c2w_input"], dtype=np.float64)[kept]
    else:
        kept = None
        kept_names = [n for n in train_split if n in set(tr_names)]
        Q = np.array([frames[n]["c2w_cv"] for n in kept_names], dtype=np.float64)
        P_in = None
    order = [tr_names.index(n) for n in kept_names]
    S_used, refined = E.refined_scene_poses(model, dm.train_dataset.cameras)
    S_in = dm.train_dataset.cameras.camera_to_worlds.detach().cpu().double().numpy()
    P_in_scene = P.scene_to_metric(S_in[order], T34, s)
    if P_in is None:
        P_in = P_in_scene
    chk["train_cameras_equal_input_poses"] = bool(np.abs(P_in_scene[:, :3, 3] - P_in[:, :3, 3]).max() <= 1e-6 and
                                                  np.abs(P_in_scene[:, :3, :3] - P_in[:, :3, :3]).max() <= 1e-6)
    P_used = P.scene_to_metric(S_used[order], T34, s) if refined else P_in
    A, ainfo = P.align_se3(P_used, Q)
    identity = ainfo["branch"] == "identity"
    rec["alignment"] = {"A": A.tolist(), "info": ainfo, "refined": refined}
    rec["trajectory"] = {"before": G.trajectory_metrics(P_in, Q), "after": G.trajectory_metrics(P_used, Q, P_in),
                         "round1_after": P.ate_rpe(P_used, Q), "measured_perturbation": G.measured_perturbation(P_in, Q),
                         "n_train": len(kept_names)}
    rec["method_state"] = E.method_state(model)

    # E1-7 train-camera check: the c2w of the training code path (camera_optimizer + apply_to_camera; the input camera
    # for models without pose optimisation) vs the exported P_used (metric OpenCV, kept_names order), 10 frames
    opt = getattr(model, "camera_optimizer", None)
    tc = []
    cams_tr = dm.train_dataset.cameras
    with torch.no_grad():
        for j in check_frames(len(kept_names)):
            i = order[j]
            cam = cams_tr[i:i + 1].to(model.device)
            cam.metadata = {"cam_idx": i}
            c2w = (opt.apply_to_camera(cam) if opt is not None else cam.camera_to_worlds)[0].detach().cpu().double().numpy()
            exp = P.metric_to_scene64(P_used[j:j + 1], T34, s)[0]          # exported P_used back in the scene frame
            tc.append({"frame": kept_names[j], "model_index": i, "rot_max_abs": float(np.abs(c2w[:, :3] - exp[:, :3]).max()),
                       "centre_max_abs_scene": float(np.abs(c2w[:, 3] - exp[:, 3]).max())})
    chk["train_camera_check"] = {"frames": tc, "tolerance": TRAIN_CAM_TOL, "reference": "exported P_used",
                                 "pass": len(tc) == 10 and all(x["rot_max_abs"] <= TRAIN_CAM_TOL and
                                                               x["centre_max_abs_scene"] <= TRAIN_CAM_TOL for x in tc)}
    chk["train_cameras_equal_input"] = {"pass": chk.pop("train_cameras_equal_input_poses"),
                                        "rule": "dataparser training cameras = the condition's input poses (1e-6)"}

    # camera exports of a v2 training run (E2-7): trajectory metrics at 0/10/30/60/100 %
    if a.exports:
        ex = {}
        for f in sorted((rdir / "v2rec" / "cameras").glob("step-*.npz")):
            z = np.load(f, allow_pickle=False)
            nm = [P.name_key(x) for x in z["names"]]
            o = [nm.index(n) for n in kept_names]
            ex[str(int(z["step"]))] = G.trajectory_metrics(z["c2w_metric_cv"][o], Q, z["c2w_input_metric_cv"][o])
        rec["trajectory_exports"] = ex
        meta_p = rdir / "run_meta.json"
        want = S.export_points(int(json.load(open(meta_p))["max_iters"])) if meta_p.exists() else None
        got = sorted(int(k) for k in ex)
        chk["exports_complete"] = {"expected_steps": want, "found_steps": got, "pass": want is not None and got == want}

    # ---------------------------------------------------------------- held-out views
    dpo = dm.dataparser.get_dataparser_outputs(split=a.split)
    names = [P.name_key(x) for x in dpo.image_filenames]
    want = [f["rgb"] for f in split["frames"] if f["split"] == a.split]
    chk["names_equal_split"] = sorted(names) == sorted(want)
    cams = dpo.cameras
    Gh = np.array([frames[n]["c2w_cv"] for n in names], dtype=np.float64)
    M_al = P.aligned_heldout(Gh, A)
    S_al = P.metric_to_scene64(M_al, T34, s).astype(np.float32)
    t_tr = [float(frames[n]["rgb_ts"]) for n in kept_names]
    t_ho = [float(frames[n]["rgb_ts"]) for n in names]
    M_win = P.local_heldout_window(Gh, t_ho, P_used, Q, t_tr)
    S_win = P.metric_to_scene64(M_win, T34, s).astype(np.float32)
    injected = None
    if pert is not None and "exposure__g" in pert.files:
        inj_by_name = {n: float(g) for n, g in zip([train_split[p] for p in kept], np.asarray(pert["exposure__g"], dtype=np.float64)[kept])}
        injected = [inj_by_name[n] for n in tr_names]
    t_model = [float(frames[n]["rgb_ts"]) for n in tr_names]
    ho_gain = E.heldout_exposure(model, t_model, t_ho, injected)

    # camera / neighbour / gain record (E1-7)
    tt_model = np.asarray(t_model)
    srt = np.argsort(tt_model)
    nV = len(names)
    cam_gl = np.zeros((nV, 4, 3, 4))
    cam_cv = np.zeros((nV, 4, 4, 4))
    W = np.zeros((nV, len(kept_names)))
    exp_nb = np.full((nV, 2), -1, np.int64)
    exp_alpha = np.full(nV, np.nan)
    gain_ln = np.full((nV, 3), np.nan)
    interp_err = 0.0
    Gm = model.exposure_log_gain.detach().cpu().double().numpy() if getattr(model, "exposure_log_gain", None) is not None else None
    for i in range(nV):
        W[i] = localw_weights(t_ho[i], t_tr)
        if ho_gain is not None:
            a_, b_, al = interp_neighbours(t_ho[i], tt_model[srt])
            exp_nb[i] = [srt[a_], srt[b_]]
            exp_alpha[i] = al
            g = ho_gain[i][0].double().numpy()
            gain_ln[i, :len(g)] = g
            Gc = Gm.copy()
            if injected is not None:
                inj = np.asarray(injected) * math.log(2.0) / (1.0 if model.config.exposure == "linear" else 2.2)
                Gc = Gc - inj[:, None]
            interp_err = max(interp_err, float(np.abs((1 - al) * Gc[srt[a_]] + al * Gc[srt[b_]] - g).max()))
    chk["exposure_interp_consistent"] = {"max_abs": interp_err, "pass": interp_err <= 1e-6}

    dev = torch.device("cuda")
    tables = {c: {} for c in CELLS}
    dsup = np.zeros((nV,) + tuple(np.array(Image.open(sdir / "frames" / frames[names[0]]["depth"])).shape), bool)
    derr = np.full(dsup.shape, np.nan, np.float32)
    dcheck = []
    for i, n in enumerate(names):
        gt = np.array(Image.open(sdir / "frames" / n))[..., :3]
        gtd = P.gt_depth_m(np.array(Image.open(sdir / "frames" / frames[n]["depth"])))
        depths = {}
        for c in CELLS:
            cam = cams[i:i + 1].to(dev)
            if POSE_OF[c] == "aligned" and not identity:
                cam.camera_to_worlds[0] = torch.from_numpy(S_al[i]).to(cam.camera_to_worlds.dtype).to(dev)
            if POSE_OF[c] == "localw":
                cam.camera_to_worlds[0] = torch.from_numpy(S_win[i]).to(cam.camera_to_worlds.dtype).to(dev)
            used = cam.camera_to_worlds[0].detach().cpu().double().numpy()
            cam_gl[i, CELLS.index(c)] = used
            cam_cv[i, CELLS.index(c)] = P.scene_to_metric(used[None], T34, s)[0]
            with torch.no_grad():
                out = model.get_outputs_for_camera(camera=cam)
                if GAIN_OF[c] and ho_gain is not None:
                    out["rgb"] = E.apply_gain(model, out["rgb"], ho_gain[i])
                m, _ = model.get_image_metrics_and_images(out, {"image": torch.from_numpy(gt)})
            dep = (out["depth"][..., 0].float() / s).detach().cpu().numpy().astype(np.float64)
            acc = out["accumulation"][..., 0].float().detach().cpu().numpy().astype(np.float64)
            dmx = P.depth_metrics(dep, gtd, acc)
            ref = np.isfinite(gtd) & (gtd > 0)
            sup = ref & np.isfinite(dep) & np.isfinite(acc) & (acc >= P.DEPTH_ACC_MIN)
            depths[c] = (dep, sup)
            if c == "P00":
                dsup[i] = sup
                derr[i][sup] = np.abs(dep[sup] - gtd[sup]).astype(np.float32)
            tables[c][n] = {"psnr": float(m["psnr"]), "ssim": float(m["ssim"]), "lpips": float(m["lpips"]), "mae": dmx["mae"],
                            "rmse": dmx["rmse"], "absrel": dmx["absrel"], "cov": dmx["cov"], "n_sup": dmx["n_sup"]}
        for x, y in (("P01", "P00"), ("P11", "P10")):
            (dx, sx), (dy, sy) = depths[x], depths[y]
            fx, fy = np.isfinite(dx), np.isfinite(dy)
            both = fx & fy
            dmax = float(np.abs(dx[both] - dy[both]).max()) if both.any() else 0.0
            dcheck.append({"view": n, "pair": "%s-%s" % (x, y), "max_abs_m": dmax, "finite_equal": bool((fx == fy).all()),
                           "support_equal": bool((sx == sy).all())})
    chk["depth_identity"] = {"tolerance_m": DEPTH_ID_TOL_M, "worst_m": max(d["max_abs_m"] for d in dcheck),
                             "pass": all(d["max_abs_m"] <= DEPTH_ID_TOL_M and d["finite_equal"] and d["support_equal"] for d in dcheck),
                             "failures": [d for d in dcheck if not (d["max_abs_m"] <= DEPTH_ID_TOL_M and d["finite_equal"] and d["support_equal"])]}
    if ho_gain is None:
        same = all(tables["P01"][n] == tables["P00"][n] and tables["P11"][n] == tables["P10"][n] for n in names)
        chk["no_exposure_identity"] = {"pass": same, "rule": "no exposure model: P01 = P00 and P11 = P10 exactly"}

    # E1-4 recompute check against the stored round-1 / WP2 scores
    if a.ref_metrics is not None:
        refm = json.load(open(a.ref_metrics))["score_types"]
        r00 = refm["aligned"]
        r11 = refm.get("localw", refm["aligned"])
        d00 = max(abs(tables["P00"][n]["psnr"] - r00[n]["psnr"]) for n in names)
        d11 = max(abs(tables["P11"][n]["psnr"] - r11[n]["psnr"]) for n in names)
        chk["recompute"] = {"ref": str(a.ref_metrics), "P11_ref": "localw" if "localw" in refm else "aligned (no localw stored)",
                            "max_abs_P00_db": d00, "max_abs_P11_db": d11, "tolerance_db": RECOMPUTE_TOL_DB,
                            "pass": d00 <= RECOMPUTE_TOL_DB and d11 <= RECOMPUTE_TOL_DB}

    # ---------------------------------------------------------------- summary
    def mean(c, k, nan=False):
        v = [tables[c][n][k] for n in names]
        return float(np.nanmean(v) if nan else np.mean(v))

    summ = {c: {"psnr": mean(c, "psnr"), "ssim": mean(c, "ssim"), "lpips": mean(c, "lpips"), "mae": mean(c, "mae", True),
                "rmse": mean(c, "rmse", True), "cov": mean(c, "cov", True)} for c in CELLS}
    pairs = {}
    for x in CELLS:
        for y in CELLS:
            if x < y:
                pairs["%s-%s" % (y, x)] = float(np.mean([tables[y][n]["psnr"] - tables[x][n]["psnr"] for n in names]))
    summ["psnr_differences"] = pairs
    summ["interaction"] = float(np.mean([tables["P11"][n]["psnr"] - tables["P10"][n]["psnr"] - tables["P01"][n]["psnr"]
                                         + tables["P00"][n]["psnr"] for n in names]))
    tr = rec["trajectory"]["after"]
    summ["trajectory"] = {"ate_cm": tr["ate_cm"], "rot_err_mean_deg": tr["rot_err_mean_deg"], "rot_err_rms_deg": tr["rot_err_rms_deg"],
                          "rpe1": tr["rpe1"], "rpe10": tr["rpe10"], "sim3_scale": tr["sim3_scale"], "sim3_ate_cm": tr["sim3_ate_cm"]}
    summ["coverage_P00"] = summ["P00"]["cov"]
    gating = ("train_camera_check", "train_cameras_equal_input", "exposure_interp_consistent", "depth_identity",
              "no_exposure_identity", "recompute", "exports_complete")
    summ["checks_pass"] = bool(chk["names_equal_split"]) and all(chk[k]["pass"] for k in gating if k in chk)
    summ["checks_failed"] = [k for k in gating if k in chk and not chk[k]["pass"]] + ([] if chk["names_equal_split"] else ["names_equal_split"])
    rec["wall_s"] = round(time.time() - t_start, 1)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / ("%s_metrics.json" % a.split), "w") as fh:
        json.dump({"split": a.split, "views": names, "cells": tables, "aligned_is_identity": identity}, fh, indent=1)
    with open(out_dir / ("%s_record.json" % a.split), "w") as fh:
        json.dump(rec, fh, indent=1)
    np.savez(out_dir / ("%s_exp1_cameras.npz" % a.split), views=np.array(names), cells=np.array(CELLS), c2w_scene_gl=cam_gl, c2w_metric_cv=cam_cv,
             localw_weights=W, train_names=np.array(kept_names), model_train_names=np.array(tr_names), exp_neighbours=exp_nb,
             exp_alpha=exp_alpha, gain_ln=gain_ln, P_used=P_used, P_input=P_in, Q=Q, A=A)
    top = lambda w: [[kept_names[j], float(w[j])] for j in np.argsort(-w)[:6]]
    with open(out_dir / ("%s_exp1_cameras.json" % a.split), "w") as fh:
        json.dump({"sigma_s": P.local_window_sigma(t_tr), "views": {n: {
            "localw_top6": top(W[i]), "exposure": None if ho_gain is None else {
                "neighbours": [tr_names[exp_nb[i, 0]], tr_names[exp_nb[i, 1]]], "weights": [1 - exp_alpha[i], exp_alpha[i]],
                "gain_log2": (gain_ln[i][np.isfinite(gain_ln[i])] / math.log(2.0)).tolist()}} for i, n in enumerate(names)}}, fh, indent=1)
    np.savez_compressed(out_dir / ("%s_depth_P00.npz" % a.split), views=np.array(names), support=dsup, abs_err_m=derr)
    if a.view_figure:
        summ["view_figure"] = view_figure(out_dir, a.split, names, tables, cams, S_al, S_win, identity, ho_gain, model, sdir, frames, s, dev)
    if (rdir / "v2rec").is_dir() and str(out_dir).startswith(str(rdir) + os.sep):   # v2 run: evaluation time into cost.json
        cp = rdir / "cost.json"
        cost = json.load(open(cp)) if cp.exists() else {}
        cost.setdefault("eval_wall_s", {})[os.path.relpath(str(out_dir), str(rdir)) + ":" + a.split] = rec["wall_s"]
        with open(str(cp) + ".tmp", "w") as fh:
            json.dump(cost, fh, indent=1)
        os.replace(str(cp) + ".tmp", str(cp))
    # the summary is written last (atomically): its presence marks a complete score, figure and cost included
    sp = out_dir / ("%s_summary.json" % a.split)
    with open(str(sp) + ".tmp", "w") as fh:
        json.dump(summ, fh, indent=1)
    os.replace(str(sp) + ".tmp", str(sp))
    print("%s [%s]  P00 %.2f  P01 %.2f  P10 %.2f  P11 %.2f dB  ATE %.2f cm  checks %s" % (
        rdir.name, ckpt.name, summ["P00"]["psnr"], summ["P01"]["psnr"], summ["P10"]["psnr"], summ["P11"]["psnr"],
        tr["ate_cm"], "PASS" if summ["checks_pass"] else "FAIL"))
    return 0 if summ["checks_pass"] else 5


if __name__ == "__main__":
    sys.exit(main())
