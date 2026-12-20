#!/usr/bin/env python
"""WP2 v2 evaluation of one trained run (EXPERIMENT_PLAN §3.3, §5, §6.8; s04, 2026-12-02). GPU, nerfstudio_wp2 env.
  python scripts/s04_30_evaluate.py --run <run_id> --attempt <N>      (cwd = workspace root, stdin </dev/null)

Loads the pipeline from config.yml exactly like nerfstudio's eval_setup (eval_utils.py:83-110: yaml config, datamanager
_target from all_methods, pipeline.setup(test_mode='val'), pipeline.eval()) but the weights from slim.ckpt ({step, pipeline},
plan §3.6 — proving the slim checkpoint is usable). nerfstudio is not modified and ns-eval is not run (it defaults to the
test split, fact F7).
Per held-out view of val AND test (same process, plan §6.8): render with model.get_outputs_for_camera, metrics with the
model's own get_image_metrics_and_images (splatfacto.py:758-803: PSNR, SSIM, LPIPS-alex on float renders, plan §3.3), depth
metrics (v2_evlib.depth_metrics: GT = clean depth PNG / 5000, pred = depth / s, accumulation >= 0.5), RGB shift
(phase correlation) and depth ratios for the clean check (§8.3).
Score types (plan §5.1): unaligned = dataparser (clean) held-out poses; aligned = A^-1 . c2w_gt with A = align_se3(P, Q),
P = training cameras the model used (fixed: input poses; so3: optimized poses exported with nerfstudio's
collect_camera_poses, joined by file name, converted to metric OpenCV, §5.4), Q = clean training poses. If A = I exactly
(branch identity) the views are rendered once and both score types are the same numbers (flag aligned_is_unaligned).
Primary score = aligned (= unaligned when A = I).
Outputs: <run>/eval/{val_metrics.json, eval_record.json, poses.npz, views/*} ; test metrics + 3 test representative views
ONLY in <run>/sealed/ (written as bytes, sha256 computed from the bytes in memory, never read back; plan §6.8).
Exit 0 iff every required check passes.
"""
import argparse
import contextlib
import io
import json
import os
import sys
import time
import traceback
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_evlib as E  # noqa: E402
import v2_runs as R  # noqa: E402

EVAL_BACKGROUND = (0.1490, 0.1647, 0.2157)       # splatfacto.py:300-302 eval background (fixed, plan §3.3)
LPIPS_WEIGHT_FILES = ("~/.cache/torch/hub/checkpoints/alexnet-owt-7be5be79.pth",)   # torchvision alexnet (torchmetrics LPIPS)


def lpips_weights():
    """sha256 of the LPIPS-alex weight files this env uses (plan §3.3: recorded on both hosts, compared in s05)"""
    out = {}
    try:
        import torchmetrics
        d = os.path.join(os.path.dirname(torchmetrics.__file__), "functional", "image", "lpips_models")
        for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            out["torchmetrics/" + fn] = V.sha256_file(os.path.join(d, fn))
    except Exception as e:                       # pragma: no cover
        out["torchmetrics_error"] = repr(e)
    for p in LPIPS_WEIGHT_FILES:
        q = os.path.expanduser(p)
        out[p] = V.sha256_file(q) if os.path.exists(q) else None
    return out


def png_bytes(rgb_u8):
    import cv2
    ok, buf = cv2.imencode(".png", np.ascontiguousarray(rgb_u8[:, :, ::-1]))
    if not ok:
        raise RuntimeError("png encode failed")
    return buf.tobytes()


def npy_bytes(arr):
    b = io.BytesIO()
    np.save(b, arr)
    return b.getvalue()


class Writer:
    """writes files under a base dir and records sha256 from the bytes (never reads files back)"""

    def __init__(self, base, rel_to):
        self.base, self.rel_to, self.sha = base, rel_to, {}
        os.makedirs(base, exist_ok=False)

    def put(self, name, data):
        p = os.path.join(self.base, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.exists(p):
            raise FileExistsError(p)
        with open(p, "wb") as f:
            f.write(data)
        self.sha[os.path.relpath(p, self.rel_to)] = V.sha256_bytes(data)

    def put_json(self, name, obj):
        self.put(name, (json.dumps(V._jsonable(obj), indent=1, allow_nan=False) + "\n").encode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--attempt", type=int, required=True)
    a = ap.parse_args()
    R.require_ws_and_devnull()
    spec = R.parse_run_id(a.run)
    rdir = R.run_dir(spec, a.attempt)
    rec = {"run_id": spec["run_id"], "attempt": a.attempt, "start": V.now_iso(), "host": V.host(), "checks": {},
           "errors": [], "scripts_sha256": V.script_hashes()}
    chk = rec["checks"]
    ok = False
    t_start = time.time()
    try:
        meta = V.read_json(os.path.join(rdir, "run_meta.json"))
        S = V.load_scene(spec["scene"])
        N = V.load_norm(spec["scene"], S)
        T34, s = np.asarray(N["T_f32"], dtype=np.float32), float(N["scale"])
        views_json = V.read_json(V.P(spec["scene"], "views.json"))
        cond = os.path.join(V.WS, spec["cond_rel"])
        man = V.read_json(os.path.join(cond, "CONDITION_MANIFEST.json"))
        chk["condition_manifest_unchanged"] = V.sha256_file(os.path.join(cond, "CONDITION_MANIFEST.json")) == \
            meta["condition"]["manifest_sha256"]
        pert = np.load(os.path.join(cond, "pert.npz"), allow_pickle=False)
        kept = [int(x) for x in pert["kept_positions"]]
        train_frames = S["by_split"]["train"]
        kept_frames = [train_frames[p] for p in kept]
        Q = np.asarray(pert["c2w_clean"], dtype=np.float64)[kept]
        P_in = np.asarray(pert["c2w_input"], dtype=np.float64)[kept]
        chk["pert_clean_equals_split"] = bool(np.array_equal(np.asarray(pert["c2w_clean"]), S["c2w_train"]))

        import torch
        import yaml
        from nerfstudio.configs.method_configs import all_methods
        from nerfstudio.exporter.exporter_utils import collect_camera_poses
        from PIL import Image

        cfgp = R.config_path(spec, a.attempt)
        config = yaml.load(open(cfgp).read(), Loader=yaml.Loader)
        config.pipeline.datamanager._target = all_methods[config.method_name].pipeline.datamanager._target
        dev = torch.device("cuda")
        pipeline = config.pipeline.setup(device=dev, test_mode="val")
        pipeline.eval()
        slim_path = os.path.join(rdir, "slim.ckpt")
        slim = torch.load(slim_path, map_location="cpu")
        chk["slim_keys"] = sorted(slim.keys()) == ["pipeline", "step"]
        pipeline.load_pipeline(slim["pipeline"], slim["step"])
        rec["slim_sha256"] = V.sha256_file(slim_path)
        rec["step"] = int(slim["step"])
        model = pipeline.model
        model.eval()
        bg = [float(x) for x in model.background_color.flatten()]
        rec["n_gaussians"] = int(model.num_points)
        chk["eval_state"] = (not model.training and int(slim["step"]) == spec["max_iters"] - 1 and len(bg) == 3
                             and all(abs(x - y) < 1e-3 for x, y in zip(bg, EVAL_BACKGROUND)))
        chk["camera_optimizer_mode"] = model.camera_optimizer.config.mode == R.ARMS[spec["arm"]]
        dm = pipeline.datamanager
        tr = dm.train_dataset._dataparser_outputs
        chk["dataparser_scale_bitwise"] = float(tr.dataparser_scale) == s

        # ---------------------------------------------------------------- training cameras, export (§5.4)
        tr_names = [str(x) for x in dm.train_dataset.image_filenames]
        S_in = dm.train_dataset.cameras.camera_to_worlds.detach().cpu().numpy().astype(np.float64)
        S_in_k = E.match_by_name(list(zip(tr_names, S_in)), kept_frames)
        P_in_from_scene = E.scene_to_metric(S_in_k, T34, s)
        d_in = float(np.abs(P_in_from_scene[:, :3, 3] - P_in[:, :3, 3]).max())
        r_in = float(np.abs(P_in_from_scene[:, :3, :3] - P_in[:, :3, :3]).max())
        rec["train_cameras_vs_input"] = {"max_abs_centre_m": d_in, "max_abs_rot_elem": r_in}
        chk["train_cameras_equal_input_poses"] = d_in <= E.ROUNDTRIP_TOL_M and r_in <= 1e-6
        rt = E.scene_to_metric(E.metric_to_scene64(Q, T34, s), T34, s)
        rec["roundtrip_clean_max_abs_m"] = float(np.abs(rt - Q)[:, :3, :].max())
        chk["roundtrip_clean"] = rec["roundtrip_clean_max_abs_m"] <= E.ROUNDTRIP_TOL_M
        train_exp, _ = collect_camera_poses(pipeline)
        S_exp_k = E.match_by_name([(f["file_path"], f["transform"]) for f in train_exp], kept_frames)
        P_exp = E.scene_to_metric(S_exp_k, T34, s)
        exp_rec = {"n_exported": len(train_exp)}
        if spec["arm"] == "so3":
            pa = model.camera_optimizer.pose_adjustment.detach().cpu().numpy().astype(np.float64)
            S_re = E.so3xr3_apply(S_in, pa)                              # dataset order
            S_re_k = E.match_by_name(list(zip(tr_names, S_re)), kept_frames)
            exp_rec["max_abs_export_vs_recompute_scene"] = float(np.abs(S_re_k - S_exp_k).max())
            exp_rec["pose_adjustment_trans_norm_max"] = float(np.linalg.norm(pa[:, :3], axis=1).max())
            exp_rec["pose_adjustment_rot_deg_max"] = float(np.degrees(np.linalg.norm(pa[:, 3:], axis=1).max()))
            chk["export_equals_recompute"] = exp_rec["max_abs_export_vs_recompute_scene"] <= E.EXPORT_TOL_SCENE
            P = P_exp
        else:
            exp_rec["max_abs_export_vs_input_m"] = float(np.abs(P_exp - P_in)[:, :3, :].max())
            chk["export_equals_input_fixed"] = exp_rec["max_abs_export_vs_input_m"] <= E.ROUNDTRIP_TOL_M
            P = P_in
        rec["export"] = exp_rec
        A, ainfo = V.align_se3(P, Q)
        rec["alignment"] = {"A": A, "info": ainfo, "P_source": "optimized (export)" if spec["arm"] == "so3" else "input poses"}
        identity = ainfo["branch"] == "identity"
        if not spec["pose_kind"] and spec["arm"] == "fixed":
            chk["identity_for_non_pose_fixed"] = identity
        traj = {"before": V.ate_rpe(P_in, Q), "after": V.ate_rpe(P, Q) if spec["arm"] == "so3" else V.ate_rpe(P_in, Q),
                "after_is_before": spec["arm"] == "fixed", "n_train_kept": len(kept)}
        rec["trajectory"] = traj
        os.makedirs(os.path.join(rdir, "eval"), exist_ok=False)
        with open(os.path.join(rdir, "eval", "trajectory.csv"), "w") as f:      # plan §5.3 per run (report merges them)
            cols = ["ate_trans_cm", "ate_rot_deg", "rpe_trans_cm", "rpe_rot_deg", "align_branch"]
            f.write("run_id,arm,which," + ",".join(cols) + ",n_train_kept\n")
            for which in ("before", "after"):
                f.write("%s,%s,%s,%s,%d\n" % (spec["run_id"], spec["arm"], which,
                                               ",".join(repr(traj[which][c]) if c != "align_branch" else traj[which][c]
                                                        for c in cols), len(kept)))
        npz = io.BytesIO()
        np.savez(npz, Q=Q, P_input=P_in, P_used=P, P_export=P_exp, A=A, names=np.array([f["rgb"] for f in kept_frames]))
        with open(os.path.join(rdir, "eval", "poses.npz"), "wb") as f:
            f.write(npz.getvalue())

        # ---------------------------------------------------------------- held-out views (§3.3, §5.1, §6.8)
        sealed = Writer(R.sealed_dir(rdir), rdir)
        vwrite = Writer(os.path.join(rdir, "eval", "views"), rdir)
        score_types = ["aligned"] if identity else ["unaligned", "aligned"]
        def run_split(split, w_rep, cam_checks, diag):
            """one held-out split; returns the metrics record. Checks/diagnostics go to cam_checks/diag (sealed for test)"""
            dpo = dm.dataparser.get_dataparser_outputs(split=split)
            names = [E.name_key(x) for x in dpo.image_filenames]
            frames = {f["rgb"]: f for f in S["by_split"][split]}
            order = [f["rgb"] for f in S["by_split"][split]]
            cam_checks["%s_names_equal_split" % split] = sorted(names) == sorted(order) and len(names) == len(order)
            cams = dpo.cameras
            G = np.array([frames[n]["c2w_cv"] for n in names], dtype=np.float64)
            dp_c2w = cams.camera_to_worlds.detach().cpu().numpy().astype(np.float64)
            mine = E.metric_to_scene(G, T34, s)
            dcam = float(np.abs(mine - dp_c2w).max())
            cam_checks["%s_our_camera_equals_dataparser" % split] = dcam <= E.CAMERA_TOL_SCENE
            diag["camera_convention_max_abs"] = dcam
            intr = S["intrinsics"]
            cam_checks["%s_intrinsics" % split] = bool((cams.width == intr["w"]).all() and (cams.height == intr["h"]).all()
                                                        and (cams.fx == float(np.float32(intr["fx"]))).all())
            S_al = E.metric_to_scene64(E.aligned_heldout(G, A), T34, s).astype(np.float32)
            reps = views_json["views"][split]
            rep_names = {reps[k]["rgb"]: k for k in ("V-near", "V-mid", "V-far")}
            tables = {st: {} for st in score_types}
            pooled = {st: [] for st in score_types}
            shifts = {st: [] for st in score_types}
            nonfin = {st: {"rgb": 0, "depth": 0, "accumulation": 0} for st in score_types}
            t0 = time.time()
            for i, n in enumerate(names):
                fr = frames[n]
                fp = str(dpo.image_filenames[i])
                if V.sha256_file(fp) != fr["rgb_sha256"]:
                    raise RuntimeError("GT image sha256 mismatch %s" % n)
                gt = np.array(Image.open(fp))
                dpath = V.frame_path(spec["scene"], fr["depth"])
                if V.sha256_file(dpath) != fr["depth_sha256"]:
                    raise RuntimeError("GT depth sha256 mismatch %s" % n)
                gtd = E.gt_depth_m(V.read_depth_u16(dpath))
                for st in score_types:
                    cam = cams[i:i + 1].to(dev)
                    if st == "aligned" and not identity:              # in place on the copy (as the pilot's 30_render_test.py)
                        cam.camera_to_worlds[0] = torch.from_numpy(S_al[i]).to(cam.camera_to_worlds.dtype).to(dev)
                    with torch.no_grad():
                        out = model.get_outputs_for_camera(camera=cam)
                        m, _ = model.get_image_metrics_and_images(out, {"image": torch.from_numpy(gt)})
                    for key, k2 in (("rgb", "rgb"), ("depth", "depth"), ("accumulation", "accumulation")):
                        nonfin[st][k2] += int((~torch.isfinite(out[key])).sum())
                    rgb = out["rgb"].clamp(0, 1).detach().cpu().numpy()
                    dep = (out["depth"][..., 0].float() / s).detach().cpu().numpy().astype(np.float64)
                    acc = out["accumulation"][..., 0].float().detach().cpu().numpy().astype(np.float64)
                    dm_ = E.depth_metrics(dep, gtd, acc)
                    pooled[st].append(E.depth_ratios(dep, gtd, acc))
                    sh, dxy = E.rgb_shift_px(rgb, gt)
                    shifts[st].append(sh)
                    tables[st][n] = {"psnr": m["psnr"], "ssim": m["ssim"], "lpips": m["lpips"], "mae": dm_["mae"],
                                     "rmse": dm_["rmse"], "absrel": dm_["absrel"], "cov": dm_["cov"], "n_ref": dm_["n_ref"],
                                     "n_sup": dm_["n_sup"], "depth_ratio_median": dm_["ratio_median"], "rgb_shift_px": sh,
                                     "rgb_shift_dxdy": dxy}
                    if n in rep_names and st == "aligned":                  # primary score only
                        tag = rep_names[n]
                        u8 = np.clip(np.rint(rgb * 255.0), 0, 255).astype(np.uint8)
                        base = "%s_%s" % (split, tag)
                        w_rep.put(base + "_rgb.png", png_bytes(u8))
                        w_rep.put(base + "_depth_m.npy", npy_bytes(dep.astype(np.float16)))
                        w_rep.put(base + "_acc.npy", npy_bytes(acc.astype(np.float16)))
            summ = {}
            for st in score_types:
                tb = tables[st]
                pr = np.concatenate(pooled[st]) if pooled[st] else np.zeros(0, np.float32)
                summ[st] = {"psnr_mean": float(np.mean([tb[n]["psnr"] for n in names])),
                            "ssim_mean": float(np.mean([tb[n]["ssim"] for n in names])),
                            "lpips_mean": float(np.mean([tb[n]["lpips"] for n in names])),
                            "cov_mean": float(np.nanmean([tb[n]["cov"] for n in names])),
                            "mae_mean_finite": float(np.nanmean([tb[n]["mae"] for n in names])),
                            "n_views_depth_nan": int(sum(1 for n in names if not E.isf(tb[n]["mae"]))),
                            "rgb_shift_median_px": float(np.median(shifts[st])),
                            "depth_ratio_median_pooled": float(np.median(pr)) if pr.size else float("nan"),
                            "n_pooled_depth_px": int(pr.size), "nonfinite": {
                                "ssim": int(sum(1 for n in names if not E.isf(tb[n]["ssim"]))),
                                "psnr": int(sum(1 for n in names if not E.isf(tb[n]["psnr"]))),
                                "lpips": int(sum(1 for n in names if not E.isf(tb[n]["lpips"])))},
                            "nonfinite_outputs": nonfin[st]}
            res = {"run_id": spec["run_id"], "attempt": a.attempt, "split": split, "views": order,
                   "score_types": {("aligned" if st == "aligned" else st): tables[st] for st in score_types},
                   "aligned_is_unaligned": identity, "primary": "aligned", "summary": summ,
                   "render_wall_s": round(time.time() - t0, 2), "alignment_branch": ainfo["branch"]}
            if identity:
                res["score_types"]["unaligned"] = "same as aligned (A = I exactly)"
            cam_checks["%s_all_views" % split] = all(len(tables[st]) == len(order) for st in score_types)
            return res

        val_checks, val_diag = {}, {}
        res_val = run_split("val", vwrite, val_checks, val_diag)
        V.write_json(os.path.join(rdir, "eval", "val_metrics.json"), res_val)
        rec["val_summary"] = res_val["summary"]
        rec["val_diagnostics"] = val_diag
        chk.update(val_checks)
        # test split (plan §6.8): metrics, renders, checks, diagnostics and any traceback ONLY inside sealed/; the
        # unsealed record gets one generic boolean and the sha256 of the sealed files
        rec["lpips_weights_sha256"] = lpips_weights()
        rec["torch_val_phase"] = {"max_memory_allocated_MiB": round(torch.cuda.max_memory_allocated() / 2 ** 20, 1),
                                  "max_memory_reserved_MiB": round(torch.cuda.max_memory_reserved() / 2 ** 20, 1),
                                  "note": "snapshot before the test split (later values are sealed)"}
        rec["wall_s_until_test"] = round(time.time() - t_start, 2)
        test_checks, test_diag = {}, {}
        t_test = time.time()
        out_buf, err_buf = io.StringIO(), io.StringIO()
        with warnings.catch_warnings(record=True) as wlist, contextlib.redirect_stdout(out_buf), \
                contextlib.redirect_stderr(err_buf):
            warnings.simplefilter("always")
            try:
                res_test = run_split("test", sealed, test_checks, test_diag)
                sealed.put_json("test_metrics.json", res_test)
                test_ok = all(v is True for v in test_checks.values())
            except Exception:
                test_diag["error"] = traceback.format_exc()[-6000:]
                test_ok = False
        test_diag.update(warnings=[str(w.message)[:300] for w in wlist][:50], stdout=out_buf.getvalue()[-4000:],
                         stderr=err_buf.getvalue()[-4000:], wall_s=round(time.time() - t_test, 2),
                         torch_max_memory_allocated_MiB=round(torch.cuda.max_memory_allocated() / 2 ** 20, 1))
        sealed.put_json("test_eval_record.json", {"checks": test_checks, "diagnostics": test_diag, "ok": test_ok})
        chk["test_split_ok (details sealed)"] = test_ok
        rec["sealed_sha256"] = sealed.sha
        rec["views_sha256"] = vwrite.sha
        chk["sealed_written"] = "sealed/test_metrics.json" in sealed.sha and len(sealed.sha) == 11
        chk["val_views_written"] = len(vwrite.sha) == 9
        bad = [k for k, v in chk.items() if v is not True]
        if bad:
            rec["errors"].append("failed checks: %s" % bad)
        ok = not bad
    except Exception:
        rec["errors"].append(traceback.format_exc()[-6000:])
    rec["ok"] = ok
    rec["end"] = V.now_iso()
    V.write_json(os.path.join(rdir, "eval", "eval_record.json") if os.path.isdir(os.path.join(rdir, "eval"))
                 else os.path.join(rdir, "eval_record_failed.json"), rec)
    print(json.dumps({"ok": ok, "checks": chk, "errors": [e[-800:] for e in rec["errors"]]}, indent=1, default=str))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
