"""Evaluate a trained run exactly like WP2 v2 (s04_30_evaluate.py), plus a test-time-pose-optimised score.

    python -m robust3dgs.wp2.evaluate --wp2-root <WP2 workspace> --run-dir <run dir with slim.ckpt and ns/>

Works on WP4 runs and on WP2's own runs (method ``splatfacto``), so the
evaluator can be checked against WP2's stored numbers (``--out-dir`` keeps the
WP2 folder untouched).

Score types per held-out view (WP2 plan §5.1):
  * ``unaligned``: the dataparser's ground-truth camera,
  * ``aligned``:   A^-1 . c2w_gt with A = align_se3(training poses used by the model, clean training poses);
                   if they are bitwise equal A = I and only ``aligned`` is written (WP2's ``identity`` branch),
  * ``local``:     per view, the global alignment made local: the two training cameras adjacent in time each give
                   P_k . Q_k^-1 . c2w_gt (their pose in the map moved by the ground-truth relative motion), blended
                   by time (protocol.local_heldout).  Follows a drifting / per-frame-corrected trajectory without
                   any optimisation on the held-out image.  New in WP4; skipped when aligned is the identity
                   and the model has no per-image exposure,
  * ``localw``:    ``local`` registered with a Gaussian-weighted mean over ~5 training cameras instead of two
                   (protocol.local_heldout_window): fairer to methods that keep jittered poses; written with ``local``,
  * ``tto``:       starting from ``aligned``, the 6-DoF pose of the held-out camera is optimised against its
                   own image with the map frozen (splatfacto's loss 0.8 L1 + 0.2 (1 - SSIM), Adam, cosine
                   schedule, best iterate); the pose change is recorded.  New in WP4: it separates "worse map"
                   from "map registered differently from the ground-truth poses" (TUM ground truth has a
                   systematic ~ -10 ms timing error, see HANDOFF / DECISIONS).
Held-out exposure: ``unaligned`` / ``aligned`` render per-image exposure models (scalar / affine / linear) at
their neutral setting, as WP2 would.  ``local`` and ``tto`` apply the exposure interpolated in time from the two
neighbouring training images (decision 80): the TUM sequences have real auto exposure (fr1: ~0.3 EV, lag-1
autocorrelation 0.95) that such a model learns, so a neutral render misjudges it.  Bilateral grids stay neutral.
Metrics: splatfacto's own PSNR / SSIM / LPIPS, depth vs sensor depth (accumulation >= 0.5), phase-correlation
shift.  Exposure / bilateral-grid models render held-out views at their neutral setting (they act in training only).

The test split is sealed: it is evaluated only with ``--split test --allow-test`` and written to ``sealed/``.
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

from robust3dgs.wp2 import protocol as P


def find_config(run_dir: Path) -> Path:
    found = sorted(run_dir.glob("ns/*/*/run/config.yml"))
    if len(found) != 1:
        raise FileNotFoundError("expected one ns/<run>/<method>/run/config.yml in %s, found %d" % (run_dir, len(found)))
    return found[0]


def scene_and_cond(config) -> tuple:
    data = Path(str(config.pipeline.datamanager.dataparser.data))
    parts = data.parts
    i = parts.index("data")
    scene = [k for k, v in P.SCENES.items() if v == parts[i + 1]][0]
    return scene, data


def load_pipeline(config_path: Path, run_dir: Path, split: str):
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
    pipeline = config.pipeline.setup(device=torch.device("cuda"), test_mode=split)
    pipeline.eval()
    slim = run_dir / "slim.ckpt"
    try:
        st = torch.load(slim, map_location="cpu", weights_only=False)
    except TypeError:                                           # torch < 1.13 has no weights_only
        st = torch.load(slim, map_location="cpu")
    pipeline.load_pipeline(st["pipeline"], st["step"])
    pipeline.model.eval()
    return config, pipeline, int(st["step"])


def refined_scene_poses(model, cameras) -> tuple:
    """Training c2w (scene, GL, [n,3,4]) as the model uses them, and whether any pose correction is active."""
    import torch

    opt = getattr(model, "camera_optimizer", None)
    c2w = cameras.camera_to_worlds.detach()
    active = opt is not None and (getattr(opt.config, "mode", "off") != "off" or getattr(opt, "has_shared", False))
    if not active:
        return c2w.cpu().double().numpy(), False
    with torch.no_grad():
        adj = opt(torch.arange(len(cameras), dtype=torch.long)).detach().to(c2w.device)
    R = torch.bmm(adj[:, :3, :3], c2w[:, :3, :3])
    t = c2w[:, :3, 3:] + adj[:, :3, 3:]
    return torch.cat([R, t], -1).cpu().double().numpy(), True


def method_state(model) -> dict:
    st = {}
    opt = getattr(model, "camera_optimizer", None)
    if opt is not None:
        if getattr(opt, "has_time_offset", False):
            st["time_offset_ms"] = float(opt.time_offset_seconds().detach().cpu()[0]) * 1000.0
        if getattr(opt, "has_spline", False):
            k = opt.spline_knots.detach().cpu().numpy()
            st["spline_knots"] = k.tolist()
            st["spline_trans_max_scene"] = float(np.linalg.norm(k[:, :3], axis=1).max())
            st["spline_rot_max_deg"] = float(np.degrees(np.linalg.norm(k[:, 3:], axis=1).max()))
        if getattr(opt.config, "mode", "off") != "off":
            d = (opt.pose_delta() if hasattr(opt, "pose_delta") else opt.pose_adjustment).detach().cpu().numpy()
            st["per_frame_trans_median_scene"] = float(np.median(np.linalg.norm(d[:, :3], axis=1)))
            st["per_frame_rot_median_deg"] = float(np.degrees(np.median(np.linalg.norm(d[:, 3:], axis=1))))
    bt = getattr(model, "blur_time", None)
    if bt is not None:
        st["blur_time_ms"] = float(bt.detach().abs().cpu()[0]) * 10.0
    bm = getattr(model, "blur_motion", None)
    if bm is not None:
        d = bm.detach().cpu().numpy()
        st["blur_motion_rot_median_deg"] = float(np.degrees(np.median(np.linalg.norm(d[:, 3:], axis=1))))
        st["blur_motion_trans_median_scene"] = float(np.median(np.linalg.norm(d[:, :3], axis=1)))
    g = getattr(model, "exposure_log_gain", None)
    if g is not None:
        g = g.detach().cpu().numpy()
        st["exposure_log_gain"] = g.tolist()
        st["exposure_log2_gain_sd"] = float(np.std(g / math.log(2.0)))
        st["exposure_log2_gain_mean"] = float(np.mean(g / math.log(2.0)))
    return st


# ------------------------------------------------------------------------------ held-out exposure
def heldout_exposure(model, t_train, t_heldout, injected_log2=None):
    """Per-image exposure parameters interpolated in time to the held-out views: list of (log_gain, offset) tensors,
    or None if the model has no scalar / affine / linear exposure.  t_train in the model's training-image order.

    injected_log2: WP2's injected per-image gain (log2, linear light, same order), or None.  Held-out views are clean,
    so their exposure is the camera's real one: the injected part is removed from the learned gains before
    interpolating (evaluator-side information, like the clean poses used for alignment).  Scalar / affine gains act
    on sRGB values, where a linear-light gain 2^g is about 2^(g / 2.2)."""
    import torch

    mode = getattr(getattr(model, "config", None), "exposure", "none")
    g = getattr(model, "exposure_log_gain", None)
    if mode not in ("scalar", "affine", "linear") or g is None:
        return None
    o = getattr(model, "exposure_offset", None)
    tt = np.asarray(t_train, dtype=np.float64)
    order = np.argsort(tt)
    G = g.detach().cpu().double().numpy()
    if injected_log2 is not None:
        inj = np.asarray(injected_log2, dtype=np.float64) * math.log(2.0)
        if mode != "linear":
            inj = inj / 2.2
        G = G - inj[:, None]
    G = G[order]
    O = o.detach().cpu().double().numpy()[order] if o is not None else None
    out = []
    for t in t_heldout:
        a = np.array([np.interp(t, tt[order], G[:, c]) for c in range(G.shape[1])])
        b = np.array([np.interp(t, tt[order], O[:, c]) for c in range(O.shape[1])]) if O is not None else None
        out.append((torch.tensor(a, dtype=torch.float32), None if b is None else torch.tensor(b, dtype=torch.float32)))
    return out


def apply_gain(model, rgb, gain):
    """The model's own exposure transform with given parameters (same as RobustSplatfactoModel.apply_exposure)."""
    if gain is None:
        return rgb
    import torch

    a, b = gain[0].to(rgb.device), (None if gain[1] is None else gain[1].to(rgb.device))
    if model.config.exposure == "linear":
        from robust3dgs.methods.model import linear_to_srgb, srgb_to_linear

        return linear_to_srgb(srgb_to_linear(rgb) * torch.exp(a))
    out = rgb * torch.exp(a)
    if b is not None:
        out = out + b
    return out.clamp(0.0, 1.0)


# ------------------------------------------------------------------------------ test-time pose optimisation
def _exp_so3(w):
    import torch

    th2 = (w * w).sum()
    th = torch.sqrt(th2 + 1e-24)
    z = torch.zeros((), device=w.device, dtype=w.dtype)
    K = torch.stack([torch.stack([z, -w[2], w[1]]), torch.stack([w[2], z, -w[0]]), torch.stack([-w[1], w[0], z])])
    a = torch.where(th2 < 1e-12, 1.0 - th2 / 6.0, torch.sin(th) / th)
    b = torch.where(th2 < 1e-12, 0.5 - th2 / 24.0, (1.0 - torch.cos(th)) / (th2 + 1e-24))
    return torch.eye(3, device=w.device, dtype=w.dtype) + a * K + b * (K @ K)


def tto_pose(model, cam, start_c2w, gt_u8, steps: int, lr: float, gain=None):
    """Optimise [w, tau] (R' = Exp(w) R, t' = t + tau, scene units) of one held-out camera; map frozen.
    Returns (best c2w [3,4] tensor, info)."""
    import torch

    dev = start_c2w.device
    gt = model.get_gt_img(torch.from_numpy(gt_u8).to(dev))
    w = torch.zeros(3, device=dev, requires_grad=True)
    tau = torch.zeros(3, device=dev, requires_grad=True)
    opt = torch.optim.Adam([w, tau], lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(steps, 1), eta_min=lr * 0.01)
    best = (float("inf"), torch.zeros(3, device=dev), torch.zeros(3, device=dev))
    first = None
    req = [p.requires_grad for p in model.parameters()]
    for p in model.parameters():
        p.requires_grad_(False)
    try:
        for it in range(steps + 1):
            c2w = torch.cat([_exp_so3(w) @ start_c2w[:, :3], start_c2w[:, 3:] + tau[:, None]], dim=1)
            cam.camera_to_worlds = c2w[None]
            out = model.get_outputs(cam)
            gtc = model.composite_with_background(gt, out["background"])
            pred = apply_gain(model, out["rgb"], gain)
            loss = 0.8 * torch.abs(pred - gtc).mean() + 0.2 * (1 - model.ssim(gtc.permute(2, 0, 1)[None], pred.permute(2, 0, 1)[None]))
            lv = float(loss.detach())
            first = lv if first is None else first
            if lv < best[0]:
                best = (lv, w.detach().clone(), tau.detach().clone())
            if it == steps:
                break
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
    finally:
        for p, r in zip(model.parameters(), req):
            p.requires_grad_(r)
    wb, tb = best[1], best[2]
    c2w = torch.cat([_exp_so3(wb) @ start_c2w[:, :3], start_c2w[:, 3:] + tb[:, None]], dim=1).detach()
    return c2w, {"loss_first": first, "loss_best": best[0], "rot_vec_scene": wb.cpu().tolist(),
                 "trans_vec_scene": tb.cpu().tolist(), "rot_deg": float(np.degrees(wb.norm().item()))}


# ----------------------------------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--wp2-root", required=True, type=Path)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--out-dir", type=Path, default=None, help="default <run-dir>/eval (sealed/ for test)")
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--allow-test", action="store_true", help="required for --split test (WP2 seals the test split)")
    ap.add_argument("--tto-steps", type=int, default=200)
    ap.add_argument("--tto-lr", type=float, default=1e-3)
    ap.add_argument("--no-tto", action="store_true")
    ap.add_argument("--score-types", default="auto",
                    help="comma list out of unaligned,aligned,local,localw,tto (default: all that apply); with a subset, "
                         "write to a separate --out-dir so the full evaluation is kept")
    a = ap.parse_args(argv)
    if a.split == "test" and not a.allow_test:
        raise SystemExit("the test split is sealed; pass --allow-test only when the methods are frozen")

    P.register_method_env()                               # before Nerfstudio's method registry is imported
    import torch
    from PIL import Image

    wp2 = a.wp2_root.resolve()
    rdir = a.run_dir.resolve()
    out_dir = (a.out_dir.resolve() if a.out_dir else rdir / ("sealed" if a.split == "test" else "eval"))
    cfg_path = find_config(rdir)
    t_start = time.time()
    os.chdir(str(wp2))                                    # config data paths are relative to the WP2 root
    config, pipeline, step = load_pipeline(cfg_path, rdir, a.split)
    model, dm = pipeline.model, pipeline.datamanager
    scene, cond_rel = scene_and_cond(config)
    cond = wp2 / cond_rel
    T34, s = P.load_norm(wp2, scene)
    split = P.load_split(wp2, scene)
    frames = {f["rgb"]: f for f in split["frames"]}
    sdir = P.scene_dir(wp2, scene)
    rec = {"run_dir": str(rdir), "method": config.method_name, "scene": scene, "condition": str(cond_rel), "step": step,
           "n_gaussians": int(model.num_points), "split": a.split, "checks": {}}
    chk = rec["checks"]
    if abs(float(dm.train_dataset._dataparser_outputs.dataparser_scale) - s) > 0:
        raise RuntimeError("dataparser scale differs from norm.json")

    # ------------------------------------------------------------------ training poses, alignment, ATE/RPE
    tr_names = [P.name_key(x) for x in dm.train_dataset.image_filenames]
    pert = np.load(cond / "pert.npz", allow_pickle=False) if (cond / "pert.npz").exists() else None
    train_split = [f["rgb"] for f in split["frames"] if f["split"] == "train"]
    if pert is not None:
        kept = [int(x) for x in pert["kept_positions"]] if "kept_positions" in pert.files else list(range(len(train_split)))
        kept_names = [train_split[p] for p in kept]
        Q = np.asarray(pert["c2w_clean"], dtype=np.float64)[kept]
        P_in = np.asarray(pert["c2w_input"], dtype=np.float64)[kept]
    else:
        kept_names = [n for n in train_split if n in set(tr_names)]
        Q = np.array([frames[n]["c2w_cv"] for n in kept_names], dtype=np.float64)
        P_in = None
    order = [tr_names.index(n) for n in kept_names]
    S_used, refined = refined_scene_poses(model, dm.train_dataset.cameras)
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
    rec["trajectory"] = {"before": P.ate_rpe(P_in, Q), "after": P.ate_rpe(P_used, Q), "n_train": len(kept_names)}
    rec["method_state"] = method_state(model)

    # ---------------------------------------------------------------------------- held-out views
    dpo = dm.dataparser.get_dataparser_outputs(split=a.split)
    names = [P.name_key(x) for x in dpo.image_filenames]
    want = [f["rgb"] for f in split["frames"] if f["split"] == a.split]
    chk["names_equal_split"] = sorted(names) == sorted(want)
    cams = dpo.cameras
    G = np.array([frames[n]["c2w_cv"] for n in names], dtype=np.float64)
    S_al = P.metric_to_scene64(P.aligned_heldout(G, A), T34, s).astype(np.float32)
    t_tr = [float(frames[n]["rgb_ts"]) for n in kept_names]
    t_ho = [float(frames[n]["rgb_ts"]) for n in names]
    S_loc = P.metric_to_scene64(P.local_heldout(G, t_ho, P_used, Q, t_tr), T34, s).astype(np.float32)
    S_win = P.metric_to_scene64(P.local_heldout_window(G, t_ho, P_used, Q, t_tr), T34, s).astype(np.float32)
    injected = None
    if pert is not None and "exposure__g" in pert.files:
        inj_by_name = {n: float(g) for n, g in zip([train_split[p] for p in kept],
                                                   np.asarray(pert["exposure__g"], dtype=np.float64)[kept])}
        injected = [inj_by_name[n] for n in tr_names]
    ho_gain = heldout_exposure(model, [float(frames[n]["rgb_ts"]) for n in tr_names], t_ho, injected)
    if ho_gain is not None:
        rec["heldout_exposure"] = {"mode": model.config.exposure, "rule": "time interpolation of training images"
                                   + (" after removing the injected gains" if injected is not None else ""),
                                   "log2_gain": {n: (g[0].numpy() / math.log(2.0)).tolist() for n, g in zip(names, ho_gain)}}
    score_types = ["aligned"] if identity else ["unaligned", "aligned"]
    if not identity or ho_gain is not None:
        score_types += ["local", "localw"]
    if not a.no_tto:
        score_types.append("tto")
    if a.score_types != "auto":
        want_st = [x.strip() for x in a.score_types.split(",") if x.strip()]
        bad = [x for x in want_st if x not in ("unaligned", "aligned", "local", "localw", "tto")]
        if bad:
            raise SystemExit("unknown score types: %s" % bad)
        score_types = [x for x in score_types if x in want_st]
    dev = torch.device("cuda")
    tables = {st: {} for st in score_types}
    tto_info = {}
    for i, n in enumerate(names):
        gt = np.array(Image.open(sdir / "frames" / n))[..., :3]
        gtd = P.gt_depth_m(np.array(Image.open(sdir / "frames" / frames[n]["depth"])))
        for st in score_types:
            cam = cams[i:i + 1].to(dev)
            if st in ("aligned", "tto") and not identity:
                cam.camera_to_worlds[0] = torch.from_numpy(S_al[i]).to(cam.camera_to_worlds.dtype).to(dev)
            if st == "local":
                cam.camera_to_worlds[0] = torch.from_numpy(S_loc[i]).to(cam.camera_to_worlds.dtype).to(dev)
            if st == "localw":
                cam.camera_to_worlds[0] = torch.from_numpy(S_win[i]).to(cam.camera_to_worlds.dtype).to(dev)
            if st == "tto":
                c2w, info = tto_pose(model, cam, cam.camera_to_worlds[0].clone(), gt, a.tto_steps, a.tto_lr,
                                     gain=ho_gain[i] if ho_gain is not None else None)
                info["trans_cm"] = float(np.linalg.norm(info["trans_vec_scene"]) / s * 100.0)
                tto_info[n] = info
                cam.camera_to_worlds = c2w[None]
            with torch.no_grad():
                out = model.get_outputs_for_camera(camera=cam)
                if st in ("local", "localw", "tto") and ho_gain is not None:
                    out["rgb"] = apply_gain(model, out["rgb"], ho_gain[i])
                m, _ = model.get_image_metrics_and_images(out, {"image": torch.from_numpy(gt)})
            rgb = out["rgb"].clamp(0, 1).detach().cpu().numpy()
            dep = (out["depth"][..., 0].float() / s).detach().cpu().numpy().astype(np.float64)
            acc = out["accumulation"][..., 0].float().detach().cpu().numpy().astype(np.float64)
            dmx = P.depth_metrics(dep, gtd, acc)
            sh, dxy = P.rgb_shift_px(rgb, gt)
            tables[st][n] = {"psnr": float(m["psnr"]), "ssim": float(m["ssim"]), "lpips": float(m["lpips"]),
                             "mae": dmx["mae"], "rmse": dmx["rmse"], "absrel": dmx["absrel"], "cov": dmx["cov"],
                             "depth_ratio_median": dmx["ratio_median"], "rgb_shift_px": sh, "rgb_shift_dxdy": dxy}
    summ = {}
    for st in score_types:
        tb = tables[st]
        summ[st] = {"psnr_mean": float(np.mean([tb[n]["psnr"] for n in names])),
                    "ssim_mean": float(np.mean([tb[n]["ssim"] for n in names])),
                    "lpips_mean": float(np.mean([tb[n]["lpips"] for n in names])),
                    "mae_mean_finite": float(np.nanmean([tb[n]["mae"] for n in names])),
                    "cov_mean": float(np.nanmean([tb[n]["cov"] for n in names])),
                    "rgb_shift_median_px": float(np.median([tb[n]["rgb_shift_px"] for n in names]))}
    if tto_info:
        summ["tto"]["pose_change_rot_deg_median"] = float(np.median([v["rot_deg"] for v in tto_info.values()]))
        summ["tto"]["pose_change_trans_cm_median"] = float(np.median([v["trans_cm"] for v in tto_info.values()]))
    res = {"split": a.split, "views": names, "score_types": tables, "aligned_is_unaligned": identity,
           "primary": "aligned", "summary": summ, "tto": {"steps": a.tto_steps, "lr": a.tto_lr, "per_view": tto_info}
           if tto_info else None}
    rec["wall_s"] = round(time.time() - t_start, 1)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / ("%s_metrics.json" % a.split), "w") as fh:
        json.dump(res, fh, indent=1)
    with open(out_dir / ("%s_record.json" % a.split), "w") as fh:
        json.dump(rec, fh, indent=1)
    np.savez(out_dir / "poses.npz", Q=Q, P_input=P_in, P_used=P_used, A=A, names=np.array(kept_names))
    if a.split == "val":
        line = "  ".join("%s %.2f dB / %.4f / %.4f" % (st, summ[st]["psnr_mean"], summ[st]["ssim_mean"], summ[st]["lpips_mean"])
                         for st in score_types)
        print("%s  ATE %.3f cm  %s" % (rdir.name, rec["trajectory"]["after"]["ate_trans_cm"], line))
    else:
        print("test metrics written to %s (sealed)" % out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
