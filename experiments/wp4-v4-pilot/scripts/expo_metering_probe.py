#!/usr/bin/env python3
"""Exposure "rendered metering" probe, FROZEN_RULES_v4_pose.md section 13 (post-hoc; rules written before running).

For each run: render the neutral image at every training pose and every validation pose; meter the linear Rec. 709
luminance; predict each validation view's log gain P (metering + OU-GP residual in time) and P0 (metering only); score
N, P and P0 on the same validation render.  Diagnostics: leave-one-out metering error on the training views, and the
per-view PSNR-optimal gain (uses validation pixels: diagnostic only, never used to choose anything).  Validation views by
default; `--split test --allow-test` scores the test views the same way (FROZEN_RULES_v4_pose.md 23.2, 23.8: once, at the
very end, after every training and every verdict; the output then has "test" / "n_test" in place of "val" / "n_val").
Inside WSL with bundle e's environment (code/run_pilot.sh-style activation):
    python scripts/expo_metering_probe.py --pkg-root ~/wp4v4p/data/pkg --wp2-data ~/wp2_local/data --out <dir> <run dir>...
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

LUMA = (0.2126, 0.7152, 0.0722)
LN2 = math.log(2.0)
ELL = (0.5, 1, 2, 4, 8, 16, 32)          # x median training interval
SS = (0.25, 0.5, 1, 2, 4)                # x var(r)
SN = (0.01, 0.03, 0.1, 0.3, 1, 3)        # x var(r)
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}


def ou_gp(t: np.ndarray, r: np.ndarray, t_eval: np.ndarray):
    """OU kernel + white noise, constant mean = mean(r), hyperparameters by maximum marginal likelihood on the grid.
    Returns (prediction at t_eval, choice, leave-one-out prediction at t)."""
    mu = float(r.mean())
    y = r - mu
    var = float(r.var()) or 1e-12
    dt = float(np.median(np.diff(t)))
    D = np.abs(t[:, None] - t[None, :])
    best = None
    for ell in ELL:
        Kb = np.exp(-D / (ell * dt))
        for ss in SS:
            for sn in SN:
                K = ss * var * Kb + sn * var * np.eye(len(t))
                L = np.linalg.cholesky(K)
                alpha = np.linalg.solve(L.T, np.linalg.solve(L, y))
                ll = float(-0.5 * y @ alpha - np.log(np.diag(L)).sum() - 0.5 * len(t) * math.log(2 * math.pi))
                if best is None or ll > best[0]:
                    best = (ll, ell, ss, sn, K, alpha)
    ll, ell, ss, sn, K, alpha = best
    Ks = ss * var * np.exp(-np.abs(np.asarray(t_eval)[:, None] - t[None, :]) / (ell * dt))
    pred = mu + Ks @ alpha
    loo = mu + (y - alpha / np.diag(np.linalg.inv(K)))
    return pred, {"ell_x_dt": ell, "sigma_s2_x_var": ss, "sigma_n2_x_var": sn, "log_ml": ll, "median_dt_s": dt,
                  "var_r": var, "mean_r": mu}, loo


def probe_run(rdir: Path, pkg_root: Path, wp2_data: Path, split: str = "val") -> dict:
    import torch
    from PIL import Image

    from robust3dgs.methods.model import linear_to_srgb, srgb_to_linear
    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.v3 import package as PK
    from robust3dgs.v3 import proto as PR
    from robust3dgs.v3 import score_v3 as SC
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    t0 = time.time()
    dv = SC.verify_delivery(rdir)
    if not dv["pass"]:
        raise RuntimeError("%s: delivery / access checks failed" % rdir.name)
    meta, pkg = dv["meta"], dv["pkg"]
    scene, n_cell = meta["scene"], meta["n_cell"]
    doc, z = SC.score_pkg(pkg_root, scene, n_cell)
    T, s = PK.load_norm_cell(pkg / "norm_cell.json")
    split_doc = PR.read_json(wp2_data / SCENE_DIR[scene] / "split.json")
    names_v = [str(x) for x in z["names_%s" % split]]
    Gv = np.asarray(z["G_%s" % split], dtype=np.float64)
    nx = np.load(str(pkg / "X.npz"), allow_pickle=False)
    X = np.asarray(nx["X"], dtype=np.float64)
    names_t = [str(x) for x in nx["names"]]
    # FROZEN_RULES_v4_pose.md 23.19: meter each training view where the model was trained, i.e. at its training pose.
    # X.npz of a Y package keeps the input poses (record only); its training poses are Y.npz.  A run with a pose
    # optimiser (Method A) ends at the poses of delivery/cameras_final.npz.  Everything else: X.npz, as before.
    metering = "X (package X.npz)"
    if (pkg / "Y.npz").exists():
        ny = np.load(str(pkg / "Y.npz"), allow_pickle=False)
        if [str(x) for x in ny["names"]] != names_t:
            raise RuntimeError("%s: Y.npz names differ from X.npz" % rdir.name)
        X = np.asarray(ny["Y"], dtype=np.float64)
        metering = "Y (package Y.npz)"
    t_tr = np.asarray(nx["timestamps"], dtype=np.float64)
    fr = {f["rgb"]: f for f in split_doc["frames"]}
    t_v = np.array([float(fr[n]["rgb_ts"]) for n in names_v], dtype=np.float64)

    P.register_method_env()
    _, pipeline, step = load_pipeline(E.find_config(rdir), rdir / "slim.ckpt", "val")
    if float(pipeline.datamanager.train_dataset._dataparser_outputs.dataparser_scale) != float(s):
        raise RuntimeError("%s: dataparser scale differs from s_cell" % rdir.name)
    model = pipeline.model
    co = getattr(getattr(model, "config", None), "camera_optimizer", None)
    if co is not None and str(getattr(co, "mode", "off")) != "off":
        if metering != "X (package X.npz)":
            raise RuntimeError("%s: a pose optimiser on a Y package is not expected" % rdir.name)
        cf = np.load(str(rdir / "delivery" / "cameras_final.npz"), allow_pickle=False)
        key = lambda n: "/".join(str(n).replace("\\", "/").split("/")[-2:])  # noqa: E731
        pos = {key(n): i for i, n in enumerate(cf["names"])}
        if sorted(pos) != sorted(key(n) for n in names_t):
            raise RuntimeError("%s: cameras_final.npz names differ from X.npz" % rdir.name)
        X = np.asarray(cf["c2w_metric_cv"], dtype=np.float64)[[pos[key(n)] for n in names_t]]
        metering = "final training cameras (delivery/cameras_final.npz; pose optimiser %s)" % getattr(co, "mode", "?")
    g = getattr(model, "exposure_log_gain", None)
    if g is not None and getattr(model.config, "exposure", None) == "linear":
        a_ds = g.detach().cpu().numpy().astype(np.float64)[:, 0]
        fn = [Path(str(p)).name for p in pipeline.datamanager.train_dataset._dataparser_outputs.image_filenames]
        pos = {n: i for i, n in enumerate(fn)}
        a = a_ds[[pos[Path(n).name] for n in names_t]]
        kind = "gain model"
    else:
        a = np.zeros(len(names_t))
        kind = "no gain model (plain)"

    def lum(rgb) -> float:
        lin = srgb_to_linear(rgb.clamp(0.0, 1.0))
        Y = lin[..., 0] * LUMA[0] + lin[..., 1] * LUMA[1] + lin[..., 2] * LUMA[2]
        return float(Y.mean())

    dev = torch.device("cuda")
    cams_t = SC.make_cameras(SC.scene_query(X, T, s), doc["intrinsics"])
    M_t = np.empty(len(X))
    for j in range(len(X)):
        with torch.no_grad():
            M_t[j] = lum(model.get_outputs_for_camera(camera=cams_t[j:j + 1].to(dev))["rgb"])
    lnM_t = np.log(M_t)
    C = float(np.mean(lnM_t + a))
    r = a - (C - lnM_t)
    rhat_v, gp, loo = ou_gp(t_tr, r, t_v)
    # leave-one-out metering error on the training views (EV): metering only, and metering + GP residual
    C_loo = (C * len(a) - (lnM_t + a)) / (len(a) - 1)
    e0 = a - (C_loo - lnM_t)
    e1 = a - (C - lnM_t + loo)

    cams_v = SC.make_cameras(SC.scene_query(Gv, T, s), doc["intrinsics"])
    frames_dir = Path(doc["frames_dir"])
    rows = {}
    for v, n in enumerate(names_v):
        gt_np = np.array(Image.open(frames_dir / n))[..., :3]
        gt = torch.from_numpy(gt_np)
        with torch.no_grad():
            out = model.get_outputs_for_camera(camera=cams_v[v:v + 1].to(dev))
            lnM_v = math.log(lum(out["rgb"]))
            p0 = float(np.clip(C - lnM_v, -2 * LN2, 2 * LN2))
            p = float(np.clip(C - lnM_v + rhat_v[v], -2 * LN2, 2 * LN2))
            lin = srgb_to_linear(out["rgb"])
            row = {"lnM": lnM_v, "gain_P": p, "gain_P0": p0}
            for mode, gv in (("N", 0.0), ("P", p), ("P0", p0)):
                rgb = out["rgb"] if mode == "N" else linear_to_srgb(lin * math.exp(gv))
                m, _ = model.get_image_metrics_and_images(dict(out, rgb=rgb), {"image": gt})
                row[mode] = {k: float(m[k]) for k in ("psnr", "ssim", "lpips")}
            # diagnostic: PSNR-optimal scalar gain (golden section on the sRGB MSE; uses validation pixels)
            ref = gt.to(dev).float() / 255.0

            def mse(gl: float) -> float:
                return float(((linear_to_srgb(lin * math.exp(gl)).clamp(0, 1) - ref) ** 2).mean())

            lo, hi = -3.0, 3.0
            phi = (math.sqrt(5) - 1) / 2
            x1, x2 = hi - phi * (hi - lo), lo + phi * (hi - lo)
            f1, f2 = mse(x1), mse(x2)
            for _ in range(40):
                if f1 < f2:
                    hi, x2, f2 = x2, x1, f1
                    x1 = hi - phi * (hi - lo)
                    f1 = mse(x1)
                else:
                    lo, x1, f1 = x1, x2, f2
                    x2 = lo + phi * (hi - lo)
                    f2 = mse(x2)
            row["gain_oracle"] = (lo + hi) / 2
        rows[n] = row
    mean = lambda md, k: float(np.mean([rows[n][md][k] for n in names_v]))
    res = {"run": rdir.name, "scene": scene, "kind": kind, "step": step, "n_train": len(names_t), "n_%s" % split: len(names_v),
           "C": C, "gp": gp, "metering_poses": metering,
           "loo_train_ev": {"metering_only_rms": float(np.sqrt(np.mean(e0 ** 2)) / LN2),
                            "metering_plus_gp_rms": float(np.sqrt(np.mean(e1 ** 2)) / LN2),
                            "neutral_rms": float(np.sqrt(np.mean((a - a.mean()) ** 2)) / LN2)},
           split: {md: {k: mean(md, k) for k in ("psnr", "ssim", "lpips")} for md in ("N", "P", "P0")},
           "gain_minus_oracle_ev": {md: float(np.sqrt(np.mean([(rows[n]["gain_" + md] - rows[n]["gain_oracle"]) ** 2
                                                               for n in names_v])) / LN2) for md in ("P", "P0")},
           "per_view": rows, "wall_s": round(time.time() - t0, 1)}
    ex = rdir / ("eval_v3" if split == "val" else "sealed_v3") / ("%s_summary_extra_exposure.json" % split)
    if ex.exists():
        d = json.load(open(ex))
        res["existing_extra"] = {m: d[m]["psnr"] for m in ("I", "S", "I-inj") if m in d and "psnr" in d[m]}
        res["existing_N"] = d.get("N", {}).get("psnr")
    del pipeline, model
    torch.cuda.empty_cache()
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pkg-root", type=Path, required=True)
    ap.add_argument("--wp2-data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--allow-test", action="store_true", help="the test split: once, at the very end (23.2, 23.8)")
    ap.add_argument("runs", nargs="+", type=Path)
    a = ap.parse_args()
    if a.split == "test" and not a.allow_test:
        raise SystemExit("the test split is scored once at the very end: --allow-test only then")
    a.out.mkdir(parents=True, exist_ok=True)
    allres = []
    for rd in a.runs:
        res = probe_run(rd.resolve(), a.pkg_root, a.wp2_data, a.split)
        json.dump(res, open(a.out / ("%s.json" % rd.name), "w"), indent=1)
        print("%-34s %-22s N %.2f  P %.2f  P0 %.2f  existing I %s  (%.0f s)" % (
            res["run"], res["kind"], res[a.split]["N"]["psnr"], res[a.split]["P"]["psnr"], res[a.split]["P0"]["psnr"],
            res.get("existing_extra", {}).get("I"), res["wall_s"]), flush=True)
        allres.append({k: v for k, v in res.items() if k != "per_view"})
    # section 13 pass criteria (gain-model runs only)
    by = {(r["scene"], "exposure" if "exposure" in r["run"] else "clean"): r for r in allres if r["kind"] == "gain model"}
    crit = {}
    if len(by) == 4 and a.split == "val":
        c1 = {s: by[(s, "exposure")]["val"]["P"]["psnr"] - by[(s, "exposure")]["val"]["N"]["psnr"] for s in ("fr1", "fr3")}
        c2 = {s: by[(s, "clean")]["val"]["P"]["psnr"] - by[(s, "clean")]["existing_extra"]["I"] for s in ("fr1", "fr3")}
        crit = {"exposure_P_minus_N": c1, "exposure_pass": all(v >= 0.3 for v in c1.values()),
                "clean_P_minus_I": c2, "clean_pass": all(v >= -0.2 for v in c2.values())}
        crit["probe_pass"] = crit["exposure_pass"] and crit["clean_pass"]
    json.dump({"rule": "FROZEN_RULES_v4_pose.md section 13 (post-hoc)", "runs": allres, "criteria": crit},
              open(a.out / "probe_summary.json", "w"), indent=1)
    print(json.dumps(crit, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
