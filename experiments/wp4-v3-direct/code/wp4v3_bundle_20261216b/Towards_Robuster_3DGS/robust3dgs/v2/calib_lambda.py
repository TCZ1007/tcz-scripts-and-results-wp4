"""lambda calibration (plan §3.3 E3-11; run in s03, never in s02).

    python -m robust3dgs.v2.calib_lambda calibrate --wp2-root <ws> --run-dir <v2 H, fr1 k0 Rotation L5, 300 steps>
        --cache-dir <match caches> --out <lambda_calib.json>
    python -m robust3dgs.v2.calib_lambda freeze --calib <lambda_calib.json> --out <lambda.json>

calibrate: loads the 300-iteration state (slim.ckpt = after 300 completed iterations) frozen, replays the run's own image
order (the datamanager's sampler with the run's seed; checked against the run's recorded image_order.npy), and for the
next training images evaluates, on the frozen state with model.step = 300,
    g_base = |d L_base / d theta_i|,  g_E = |d L_E / d theta_i|   (theta_i = camera i's 6 pose parameters)
over the first 32 "valid steps" (image i has >= 1 kept partner and >= 1 non-skipped point); L_base is the full training
loss without the term (the H model has none).  lambda = 0.1 * median(g_base) / median(g_E).  A median < 1e-12 or not
finite stops (bug), no fallback.  Diagnostic only: the same medians over the parameters of both cameras i and j.
freeze: writes the lambda file the E runs read (robust3dgs.v2.train --lambda-file); s03 records the value in
DECISIONS.md (E3-11) before any E run.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

N_VALID = 32
SNAP_STEP = 300


def pose_rows(opt, idx: int, grads) -> np.ndarray:
    """The 6 gradient entries [t, r] of camera idx from grads of (pose_trans, pose_rot) or (pose_adjustment,)."""
    parts = [g[idx].detach().double().cpu().numpy() if g is not None else np.zeros(3 if len(grads) == 2 else 6) for g in grads]
    return np.concatenate(parts)


def calibrate(a) -> int:
    from robust3dgs.wp2 import protocol as P

    P.register_method_env()
    import torch

    from robust3dgs.v2 import matches as M
    from robust3dgs.v2.epipolar import EpipolarTerm
    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.wp2 import evaluate as E

    rdir = a.run_dir.resolve()
    meta = json.load(open(rdir / "run_meta.json"))
    if int(meta["max_iters"]) != SNAP_STEP:
        raise SystemExit("the calibration run must have %d iterations, got %s" % (SNAP_STEP, meta["max_iters"]))
    k = int(meta["k"])
    os.chdir(str(a.wp2_root.resolve()))
    config, pipeline, step = load_pipeline(E.find_config(rdir), rdir / "slim.ckpt", "val")
    model, dm = pipeline.model, pipeline.datamanager
    cond = a.wp2_root.resolve() / meta["cond_dir"]
    key = M.cache_key(M.condition_inputs(str(cond)))
    cache_npz = a.cache_dir.resolve() / key / "matches.npz"
    ds = dm.train_dataset
    cams = ds.cameras
    K = np.array([[float(cams.fx[0]), 0, float(cams.cx[0])], [0, float(cams.fy[0]), float(cams.cy[0])], [0, 0, 1.0]])
    scale = float(dm.train_dataparser_outputs.dataparser_scale)
    term = EpipolarTerm(M.load_cache(str(cache_npz)), [str(x) for x in ds.image_filenames], K, scale, k)
    opt = model.camera_optimizer
    params = [opt.pose_trans, opt.pose_rot] if hasattr(opt, "pose_rot") else [opt.pose_adjustment]
    c2w_in = cams.camera_to_worlds.detach().to(model.device).double()

    def pose_fn(ix):
        idx = torch.as_tensor(ix, dtype=torch.long)
        adj = opt(idx).to(model.device).double()
        c = c2w_in[idx.to(model.device)]
        return torch.cat([adj[:, :3, :3] @ c[:, :, :3], c[:, :, 3:] + adj[:, :3, 3:]], dim=-1)

    # replay the run's own image order
    recorded = np.load(rdir / "v2rec" / "image_order.npy")
    replay = []
    for s in range(SNAP_STEP):
        cam, _ = dm.next_train(s)
        replay.append(int(cam.metadata["cam_idx"]))
    if replay != recorded.tolist():
        raise SystemExit("replayed image order differs from the run's image_order.npy: the sampler state is not reproduced")
    model.train()
    model.step = SNAP_STEP
    # The Trainer sets model.optimizers in splatfacto's step_cb; here no Trainer runs and no optimizer step is taken.
    # splatfacto's training-mode forward passes it to gsplat DefaultStrategy.step_pre_backward, which (gsplat 1.4.0,
    # strategy/default.py:138-150) only asserts info["means2d"] and calls retain_grad(): an empty dict is exact.
    # (s03 fix, bundle 20261214c: without it the forward raised AttributeError 'optimizers'.)
    if not hasattr(model, "optimizers"):
        model.optimizers = {}
    rows = []
    draws = 0
    while len(rows) < N_VALID:
        if draws > 50 * N_VALID:
            raise SystemExit("fewer than %d valid steps in %d draws" % (N_VALID, draws))
        cam, batch = dm.next_train(SNAP_STEP + draws)
        draws += 1
        i = int(cam.metadata["cam_idx"])
        if not term.has_partner(i):
            continue
        lossE, info = term(i, pose_fn)
        if lossE is None:
            continue
        j = info["j"]
        gE = torch.autograd.grad(lossE, params, allow_unused=True)
        outputs = model(cam)
        loss_dict = model.get_loss_dict(outputs, batch, model.get_metrics_dict(outputs, batch))
        base = sum(loss_dict.values())
        gB = torch.autograd.grad(base, params, allow_unused=True)
        row = {"draw": draws - 1, "i": i, "j": j, "n_points": info["n"],
               "g_base": float(np.linalg.norm(pose_rows(opt, i, gB))), "g_E": float(np.linalg.norm(pose_rows(opt, i, gE))),
               "g_base_ij": float(np.linalg.norm(np.concatenate([pose_rows(opt, i, gB), pose_rows(opt, j, gB)]))),
               "g_E_ij": float(np.linalg.norm(np.concatenate([pose_rows(opt, i, gE), pose_rows(opt, j, gE)]))),
               "loss_terms": {kk: float(v.detach()) for kk, v in loss_dict.items()}}
        rows.append(row)
    mb, me = float(np.median([r["g_base"] for r in rows])), float(np.median([r["g_E"] for r in rows]))
    bad = [x for x in (mb, me) if not np.isfinite(x) or x < 1e-12]
    doc = {"rule": "lambda = 0.1 * median(g_base) / median(g_E) over %d valid steps on the %d-iteration state" % (N_VALID, SNAP_STEP),
           "run_dir": str(rdir), "slim_sha256": M.sha256_file(rdir / "slim.ckpt"), "cache_key": key,
           "cache_sha256": M.sha256_file(cache_npz), "seed_k": k, "draws": draws, "image_order_replay_equal": True,
           "median_g_base": mb, "median_g_E": me,
           "diagnostic_ij": {"median_g_base": float(np.median([r["g_base_ij"] for r in rows])),
                             "median_g_E": float(np.median([r["g_E_ij"] for r in rows]))},
           "rows": rows, "lambda": None if bad else 0.1 * mb / me, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(doc, fh, indent=1)
    if bad:
        print("FAIL: a median is < 1e-12 or not finite (g_base %r, g_E %r): check projection and gradients" % (mb, me))
        return 3
    print("lambda = %.6g  (median g_base %.4g, median g_E %.4g, %d draws)" % (doc["lambda"], mb, me, draws))
    return 0


def freeze(a) -> int:
    c = json.load(open(a.calib))
    lam = c.get("lambda")
    if lam is None or not np.isfinite(lam) or lam <= 0:
        raise SystemExit("calibration has no valid lambda")
    if a.out.exists():
        raise SystemExit("%s exists: lambda is frozen once (a change is a plan revision)" % a.out)
    from robust3dgs.v2.matches import sha256_file

    with open(a.out, "w") as fh:
        json.dump({"lambda": lam, "calib": str(a.calib), "calib_sha256": sha256_file(a.calib),
                   "frozen": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, fh, indent=1)
    print("frozen lambda %.6g -> %s" % (lam, a.out))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("calibrate")
    c.add_argument("--wp2-root", required=True, type=Path)
    c.add_argument("--run-dir", required=True, type=Path)
    c.add_argument("--cache-dir", required=True, type=Path)
    c.add_argument("--out", required=True, type=Path)
    f = sp.add_parser("freeze")
    f.add_argument("--calib", required=True, type=Path)
    f.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    return calibrate(a) if a.cmd == "calibrate" else freeze(a)


if __name__ == "__main__":
    sys.exit(main())
