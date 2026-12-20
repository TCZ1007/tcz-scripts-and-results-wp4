"""P-map inside the sandbox: one 3DGS training on a training package, then post-processing and the delivery export.

    python -m robust3dgs.v3.pmap_inner --spec <run>/pmap_spec.json

Reads only the spec (written by robust3dgs.v3.train_v3 on the host), the package (<pkg>/train, read-only) and the frame
pool; writes only into the run folder:
  train.log                Nerfstudio's output (ns-train through robust3dgs.v3.ns_train_v3: v3 exports N11, lock N12)
  slim.ckpt                {step, pipeline} of the final checkpoint (WP2's slim stage; full checkpoints removed)
  v2rec/cameras/step-N.npz exports after N in export_points_v3(run length), with c2w_metric_cv / c2w_input_metric_cv
                           added through the package's norm_cell.json (T_cell, s_cell; K4)
  record_check.json        completeness (N11: all six exports) + train-camera check + Adam counters + frozen-camera
                           check (methods without pose optimisation: refined = input at every export, exactly) + lock
                           check (cl, N12: P_0 = X^C_0 at every export: scene-frame entries <= 1e-7, metric centre <= 1e-6 m,
                           rotation <= 1e-6 rad; raw parameter rows of camera 0 exactly 0)
  delivery/cameras_final.npz, delivery.json   the delivered map + final training cameras (metric) + transform (S5/N1:
                           P-score starts only after delivery.json exists and the access check passed)
  cost.json                launcher cost (peak GPU memory, process time) + train wall + Gaussian count
  pmap_result.json         exit code and problems
Exit 0 only if training, post-processing and every check passed.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import proto as PR


def lock_check(z, X0) -> dict:
    """N12 at one export: refined camera 0 = input camera 0 (scene frame) and = X^C_0 (metric)."""
    S, Sin = z["c2w_scene_gl"], z["c2w_input_scene_gl"]
    scene_max = float(np.abs(np.asarray(S[0], np.float64) - np.asarray(Sin[0], np.float64)).max())
    M = z["c2w_metric_cv"][0]
    centre = float(np.linalg.norm(M[:3, 3] - X0[:3, 3]))
    rot = float(PR.rot_angle(M[:3, :3].T @ X0[:3, :3]))
    raw0 = float(max(np.abs(z["pose_trans"][0]).max(), np.abs(z["pose_rot"][0]).max()))
    ok = (scene_max <= PR.LOCK_SCENE_TOL and centre <= PR.LOCK_CENTRE_TOL_M and rot <= PR.LOCK_ROT_TOL_RAD and raw0 == 0.0)
    return {"scene_max_abs": scene_max, "metric_centre_m": centre, "metric_rot_rad": rot, "raw_param_row0_max_abs": raw0,
            "pass": bool(ok)}


def record_check(rdir: Path, spec: dict) -> dict:
    r = rdir / "v2rec"
    mx = int(spec["max_iters"])
    probs = []
    for f in ("lr_log.tsv", "loss_log.tsv", "final_state.json", "image_order.npy"):
        if not (r / f).exists():
            probs.append("missing v2rec/%s" % f)
    pts = PR.export_points_v3(mx)
    exports, lock, frozen = {}, {}, {}
    X = np.load(spec["pkg"] + "/X.npz", allow_pickle=False)["X"]
    for n in pts:
        f = r / "cameras" / ("step-%06d.npz" % n)
        if not f.exists():
            probs.append("missing export step-%06d" % n)
            continue
        z = np.load(f, allow_pickle=False)
        if "c2w_metric_cv" not in z.files:
            probs.append("export step-%06d without c2w_metric_cv" % n)
            continue
        exports[str(n)] = PR.sha256_file(f)
        if [str(x) for x in z["names"]] and len(z["names"]) != len(X):
            probs.append("export step-%06d: %d cameras, package %d" % (n, len(z["names"]), len(X)))
        if spec["lock_first_frame"]:
            lock[str(n)] = lock_check(z, X[0])
            if not lock[str(n)]["pass"]:
                probs.append("lock check failed at step %d" % n)
        if not spec["pose_opt"]:
            d = float(np.abs(np.asarray(z["c2w_scene_gl"], np.float64) - np.asarray(z["c2w_input_scene_gl"], np.float64)).max())
            frozen[str(n)] = d
            if d != 0.0:
                probs.append("frozen cameras moved at step %d (max %.3g)" % (n, d))
    extra = sorted(int(p.stem.split("-")[1]) for p in (r / "cameras").glob("step-*.npz")) if (r / "cameras").exists() else []
    if extra != pts:
        probs.append("export steps %s != %s" % (extra, pts))
    if (r / "final_state.json").exists():
        fs = json.load(open(r / "final_state.json"))
        if not fs.get("train_camera_check", {}).get("pass"):
            probs.append("final_state.json: train-camera check failed")
        steps = [x for g, v in (fs.get("adam_steps") or {}).items() if g.startswith("camera_opt") for x in v]
        if spec["pose_opt"] and (not steps or any(x != mx for x in steps)):
            probs.append("pose Adam step counters %s" % sorted(set(steps), key=str))
        if not spec["pose_opt"] and steps:
            probs.append("pose groups present in a method without pose optimisation")
    if (r / "image_order.npy").exists():
        order = np.load(r / "image_order.npy")
        if len(order) != mx or (order < 0).any():
            probs.append("image_order.npy length / missing camera index")
    return {"export_points": pts, "exports_sha256": exports, "lock": lock or None, "frozen_max_abs": frozen or None,
            "problems": probs, "pass": not probs}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spec", required=True, type=Path)
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec))
    rdir = Path(spec["run_dir"])
    res = {"problems": []}
    t0 = time.time()
    with open(rdir / "train.log", "w") as log:
        # no cwd= here: the sandbox already starts in the run folder (bwrap --chdir); a chdir makes the N1 checker fail
        # closed on every later relative path (s05 finding, bundle d)
        rc = subprocess.run(spec["command"], stdout=log, stderr=subprocess.STDOUT).returncode
    res["train_wall_s"] = round(time.time() - t0, 1)
    res["train_exit"] = rc
    slim = None
    if rc == 0:
        try:
            from robust3dgs.v2 import train as V2T
            from robust3dgs.v3 import package as PK
            from robust3dgs.wp2 import train as T

            slim = T.make_slim(rdir, spec["run_id"], int(spec["max_iters"]) - 1, False)
            res["slim"] = slim
            T34, s = PK.load_norm_cell(Path(spec["pkg"]) / "norm_cell.json")
            res["metric_exports_added"] = V2T.add_metric_cameras(rdir, T34, s)
        except Exception as e:
            res["problems"].append("post-processing: %r" % (e,))
            rc = 3
    if rc == 0:
        rc_doc = record_check(rdir, spec)
        PR.write_json(rdir / "record_check.json", rc_doc)
        if not rc_doc["pass"]:
            res["problems"] += rc_doc["problems"]
            rc = 4
    if rc == 0 and slim and slim.get("nonfinite_param_keys"):
        res["problems"].append("non-finite parameters %s" % slim["nonfinite_param_keys"])
        rc = 5
    cost = json.load(open(rdir / "cost_train.json")) if (rdir / "cost_train.json").exists() else {}
    cost.update({"train_wall_s": res["train_wall_s"], "n_gaussians": (slim or {}).get("n_gaussians")})
    PR.write_json(rdir / "cost.json", cost)
    if rc == 0:
        cfgs = sorted((rdir / "ns").glob("*/*/run/config.yml"))
        mx = int(spec["max_iters"])
        fin = rdir / "v2rec" / "cameras" / ("step-%06d.npz" % mx)
        z = np.load(fin, allow_pickle=False)
        d = rdir / "delivery"
        d.mkdir()
        np.savez(str(d / "cameras_final.npz"), c2w_metric_cv=z["c2w_metric_cv"], names=z["names"])
        norm = json.load(open(Path(spec["pkg"]) / "norm_cell.json"))
        doc = {"run_id": spec["run_id"], "method": spec["method"], "scene": spec["scene"], "k": spec["k"],
               "final_step": mx, "slim_ckpt_sha256": PR.sha256_file(rdir / "slim.ckpt"),
               "config_yml": str(cfgs[0].relative_to(rdir)) if len(cfgs) == 1 else None,
               "config_yml_sha256": PR.sha256_file(cfgs[0]) if len(cfgs) == 1 else None,
               "cameras_final_npz_sha256": PR.sha256_file(d / "cameras_final.npz"),
               "cameras_final_metric_sha256": PR.arr_sha(z["c2w_metric_cv"]),
               "final_export_sha256": PR.sha256_file(fin),
               "norm_cell_sha256": PR.sha256_file(Path(spec["pkg"]) / "norm_cell.json"),
               "T_float32_hex": norm["T_float32_hex"], "scale_repr": norm["scale_repr"],
               "pkg_manifest_sha256": PR.sha256_file(Path(spec["pkg"]) / "PKG_MANIFEST.json"),
               "record_check_sha256": PR.sha256_file(rdir / "record_check.json"),
               "exposure_at_scoring": "neutral (model output rgb, no gain; E8)",
               "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        if len(cfgs) != 1:
            res["problems"].append("expected one config.yml, found %d" % len(cfgs))
            rc = 6
        else:
            PR.write_json(rdir / "delivery.json", doc)
    res["exit"] = rc
    PR.write_json(rdir / "pmap_result.json", res)
    print("pmap %s: exit %d, %.0f s, problems %s" % (spec["run_id"], rc, res["train_wall_s"], res["problems"][:5]))
    return rc


if __name__ == "__main__":
    sys.exit(main())
