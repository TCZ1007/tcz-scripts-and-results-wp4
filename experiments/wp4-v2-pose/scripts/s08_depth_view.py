#!/usr/bin/env python3
"""s08 (E3-14): depth error of training view i under the final camera, for the epipolar figure.

Run on tool (GPU, read-only on outputs/ and data/), PYTHONPATH = bundle d (REPO), cwd anywhere:
    python s08_depth_view.py
Only bundle functions are used, in the way the bundle's scorer uses them (robust3dgs/v2/score.py):
  load_pipeline (final checkpoint slim.ckpt, epipolar term off), wp2.evaluate.refined_scene_poses (training c2w as the
  model uses them), model.get_outputs_for_camera (render), depth / dataparser scale -> metres, wp2.protocol.gt_depth_m,
  support = finite GT > 0, finite render, accumulation >= DEPTH_ACC_MIN (as score.view_figure).
Training view i = frame i of the epipolar pair in logs/env/s08_epi_check.json.  The used camera is checked against the
run's own step-30000 camera export.  Writes only docs/figures/renders/ (npz, png, json)."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

W = Path("/home/ryan/ws/vamr/wp4v2")
WS = Path(os.environ.get("WS", "/home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2"))
RUN = W / "outputs" / "fr1" / "runs" / "fr1_pose_rot_7p34deg_k0_HE"
OUTD = W / "docs" / "figures" / "renders"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    import torch
    from PIL import Image
    from robust3dgs.v2 import score as SC
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    ec = json.loads((W / "logs" / "env" / "s08_epi_check.json").read_text())
    i_frame = int(ec["i"])
    name = ec["images"][str(i_frame)]["name"]
    P.register_method_env()
    cfg_path = E.find_config(RUN)
    ckpt = RUN / "slim.ckpt"
    os.chdir(str(WS))
    config, pipeline, step = SC.load_pipeline(cfg_path, ckpt, "val")
    model, dm = pipeline.model, pipeline.datamanager
    scene, cond_rel = E.scene_and_cond(config)
    T34, s = P.load_norm(WS, scene)
    assert float(dm.train_dataset._dataparser_outputs.dataparser_scale) == s
    split = P.load_split(WS, scene)
    frames = {f["rgb"]: f for f in split["frames"]}
    sdir = P.scene_dir(WS, scene)
    tr_names = [P.name_key(x) for x in dm.train_dataset.image_filenames]
    idx = tr_names.index(name)
    S_used, refined = E.refined_scene_poses(model, dm.train_dataset.cameras)
    assert refined
    # the used camera = the run's own final camera export (scene, GL)
    exp = np.load(RUN / "v2rec" / "cameras" / "step-030000.npz")
    en = [P.name_key(x) for x in exp["names"]]
    d_exp = float(np.abs(S_used[idx] - np.asarray(exp["c2w_scene_gl"], np.float64)[en.index(name)]).max())
    d_in = float(np.abs(dm.train_dataset.cameras.camera_to_worlds[idx].double().numpy()
                        - np.asarray(exp["c2w_input_scene_gl"], np.float64)[en.index(name)]).max())
    dev = model.device
    cam = dm.train_dataset.cameras[idx:idx + 1].to(dev)
    cam.camera_to_worlds[0] = torch.from_numpy(S_used[idx]).to(cam.camera_to_worlds.dtype).to(dev)
    with torch.no_grad():
        out = model.get_outputs_for_camera(camera=cam)
    dep = (out["depth"][..., 0].float() / s).detach().cpu().numpy().astype(np.float64)
    acc = out["accumulation"][..., 0].float().detach().cpu().numpy().astype(np.float64)
    gtd = P.gt_depth_m(np.array(Image.open(sdir / "frames" / frames[name]["depth"])))
    sup = np.isfinite(gtd) & (gtd > 0) & np.isfinite(dep) & (acc >= P.DEPTH_ACC_MIN)
    err = np.full(dep.shape, np.nan, np.float32)
    err[sup] = np.abs(dep[sup] - gtd[sup])
    OUTD.mkdir(parents=True, exist_ok=True)
    npz = OUTD / ("depth_err_train_%03d_final.npz" % i_frame)
    np.savez_compressed(npz, err_m=err, support=sup, depth_m=dep.astype(np.float32), gt_m=gtd.astype(np.float32),
                        acc=acc.astype(np.float32))
    img = np.zeros(dep.shape, np.uint8)
    img[sup] = (np.clip(err[sup] / 0.5, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(img).save(OUTD / ("depth_err_train_%03d_final_0-0.5m.png" % i_frame))
    e = err[sup].astype(np.float64)
    doc = {"rule": "E3-14: depth error of training view i at the final camera", "run": str(RUN), "ckpt": str(ckpt),
           "ckpt_sha256": sha(ckpt), "step": step, "frame_i": i_frame, "name": name, "model_index": idx,
           "depth_file": frames[name]["depth"], "camera": "wp2.evaluate.refined_scene_poses (final)",
           "max_abs_vs_step30000_export": d_exp, "max_abs_dataparser_vs_input_export": d_in,
           "dataparser_scale": s, "acc_min": P.DEPTH_ACC_MIN, "shape": list(dep.shape),
           "support_fraction": float(sup.mean()), "n_support": int(sup.sum()),
           "abs_err_m": {"mean": float(e.mean()), "median": float(np.median(e)), "p90": float(np.percentile(e, 90)),
                         "max": float(e.max())},
           "npz": npz.name, "npz_sha256": sha(npz), "torch": torch.__version__,
           "code": {f: sha(Path(SC.__file__).parent.parent / f) for f in ("v2/score.py", "wp2/evaluate.py", "wp2/protocol.py")}}
    (OUTD / ("depth_err_train_%03d_final.json" % i_frame)).write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps({k: doc[k] for k in ("frame_i", "name", "model_index", "step", "max_abs_vs_step30000_export",
                                          "max_abs_dataparser_vs_input_export", "support_fraction", "abs_err_m")}, indent=1))
    if d_exp > 1e-5 or d_in > 1e-6:
        print("CAMERA CHECK FAILED")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
