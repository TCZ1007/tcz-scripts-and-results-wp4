"""Export a trained Nerfstudio (splatting) model into the common layout.

    python -m robust3dgs.adapters.ns_export --config <config.yml> --out <run_dir> --gt-data <clean dataset>

Runs inside the method's own environment (needs torch + nerfstudio + this
package).  Steps:
  1. read the training poses the model ended up with (camera optimizer applied),
  2. if they were refined, estimate the alignment between ground-truth and
     refined TRAINING poses and move the clean test poses into the model frame
     (test poses are never optimised),
  3. render RGB and depth for every clean test view,
  4. write poses back in the dataset world frame.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from robust3dgs import layout
from robust3dgs.compat import allow_nerfstudio_checkpoint_globals
from robust3dgs.geometry import align_poses, alignment_to_json, apply_alignment, to4x4


def world_to_model(c2w_world: np.ndarray, T: np.ndarray, scale: float) -> np.ndarray:
    """Apply the dataparser transform (3x4 ``T``, then ``scale``) to camera-to-world poses."""
    out = to4x4(T) @ to4x4(c2w_world)
    out[..., :3, 3] *= scale
    return out


def model_to_world(c2w_model: np.ndarray, T: np.ndarray, scale: float) -> np.ndarray:
    c = to4x4(c2w_model).copy()
    c[..., :3, 3] /= scale
    return np.linalg.inv(to4x4(T)) @ c


def refined_train_poses(model, cameras) -> tuple[np.ndarray, bool]:
    """Training camera-to-world poses in the model frame, with the model's pose correction applied.

    Returns (poses [N,4,4], refined?).  Methods with a non-standard pose
    parameterisation can expose ``model.get_refined_train_c2w(cameras)``.
    """
    import torch

    c2w = to4x4(cameras.camera_to_worlds.detach().cpu().double().numpy())
    if hasattr(model, "get_refined_train_c2w"):
        return to4x4(np.asarray(model.get_refined_train_c2w(cameras), dtype=float)), True
    opt = getattr(model, "camera_optimizer", None)
    mode = getattr(getattr(opt, "config", None), "mode", "off")
    if opt is None or mode == "off":
        return c2w, False
    if hasattr(opt, "num_control_knots"):
        # BAD-Gaussians: a trajectory per image, composed on the right; report the mid-exposure pose
        with torch.no_grad():
            delta = opt(torch.arange(len(cameras)), "mid").matrix().detach().cpu().double().numpy()
        return c2w @ delta.reshape(-1, 4, 4), True
    with torch.no_grad():
        adj = opt(torch.arange(len(cameras), dtype=torch.long)).detach().cpu().double().numpy()
    out = c2w.copy()
    # same composition as CameraOptimizer.apply_to_camera
    out[:, :3, :3] = adj[:, :3, :3] @ c2w[:, :3, :3]
    out[:, :3, 3] = c2w[:, :3, 3] + adj[:, :3, 3]
    return out, True


def collect_switches(config) -> dict:
    """Record what was actually on, read back from the saved training config."""
    m = config.pipeline.model
    dm = config.pipeline.datamanager
    sw = {"method": config.method_name}
    cam = getattr(m, "camera_optimizer", None)
    if cam is not None:
        sw["camera_optimizer_mode"] = getattr(cam, "mode", None)
        for src, dst in (("precondition", "pose_precond"), ("prior_weight", "pose_prior_weight")):
            if hasattr(cam, src):
                sw[dst] = getattr(cam, src)
    for k in ("use_bilateral_grid", "exposure", "exposure_reg_weight", "depth_loss_weight", "blur_weight", "random_init"):
        if hasattr(m, k):
            sw[k] = getattr(m, k)
    for k in ("depth_init", "load_depth", "sharpness"):
        if hasattr(dm, k):
            sw[k] = getattr(dm, k)
    return sw


def method_state(model, train_stems: list[str]) -> dict:
    """Per-frame quantities the method learned (for inspection and tests)."""
    state = {}
    for name in ("exposure_log_gain", "exposure_offset"):
        p = getattr(model, name, None)
        if p is not None:
            state[name] = {s: [float(x) for x in v] for s, v in zip(train_stems, p.detach().cpu().numpy())}
    opt = getattr(model, "camera_optimizer", None)
    if opt is not None and hasattr(opt, "pose_delta") and getattr(opt.config, "mode", "off") != "off":
        delta = opt.pose_delta().detach().cpu().numpy()
        state["pose_delta"] = {s: [float(x) for x in v] for s, v in zip(train_stems, delta)}
        if hasattr(opt, "precond_ready"):
            state["precond_ready_frames"] = int(opt.precond_ready.sum())
            state["precond_inv_diag_mean"] = [float(x) for x in opt.precond_inv[opt.precond_ready].diagonal(dim1=1, dim2=2).mean(0)]
    return state


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", required=True, help="Nerfstudio config.yml of the trained run")
    ap.add_argument("--out", required=True, help="run directory (common layout)")
    ap.add_argument("--gt-data", required=True, help="clean dataset directory")
    ap.add_argument("--alignment", default="sim3", choices=["sim3", "se3", "none"])
    ap.add_argument("--align-test-poses", default="auto", choices=["auto", "always", "never"],
                    help="auto: only when the method refined its training poses")
    args = ap.parse_args()

    import cv2
    import torch

    allow_nerfstudio_checkpoint_globals()
    from nerfstudio.utils.eval_utils import eval_setup

    out = Path(args.out)
    config, pipeline, _, step = eval_setup(Path(args.config), test_mode="test")
    model = pipeline.model
    model.eval()
    dm = pipeline.datamanager
    train_ds, eval_ds = dm.train_dataset, dm.eval_dataset
    dpo = train_ds._dataparser_outputs
    T = dpo.dataparser_transform.detach().cpu().double().numpy()
    scale = float(dpo.dataparser_scale)

    # ---- 1. training poses as the model sees them
    train_stems = [Path(p).stem for p in train_ds.image_filenames]
    refined_model, refined = refined_train_poses(model, train_ds.cameras)
    layout.write_poses(out / "poses_refined.json", train_stems, model_to_world(refined_model, T, scale), refined)

    state = method_state(model, train_stems)
    if state:
        (out / "method_state.json").write_text(json.dumps(state))

    # ---- 2. clean test poses, moved into the model frame
    gt_tf = layout.load_transforms(Path(args.gt_data))
    gt_train = layout.poses_by_stem(layout.split_frames(gt_tf, "train"))
    gt_test = layout.poses_by_stem(layout.split_frames(gt_tf, "test"))
    do_align = args.align_test_poses == "always" or (args.align_test_poses == "auto" and refined)
    alignment = align_poses(np.eye(4)[None], np.eye(4)[None], "none")
    if do_align and args.alignment != "none":
        common = [i for i, s in enumerate(train_stems) if s in gt_train]
        gt_model = world_to_model(np.array([gt_train[train_stems[i]] for i in common]), T, scale)
        alignment = align_poses(gt_model, refined_model[common], args.alignment)

    # ---- 3. render
    layout.renders_dir(out).mkdir(parents=True, exist_ok=True)
    layout.depth_dir(out).mkdir(parents=True, exist_ok=True)
    eval_stems = [Path(p).stem for p in eval_ds.image_filenames]
    rendered = 0
    with torch.no_grad():
        for i, stem in enumerate(eval_stems):
            if stem not in gt_test:
                continue
            cam = eval_ds.cameras[i : i + 1]
            c2w = apply_alignment(world_to_model(gt_test[stem][None], T, scale), alignment)[0]
            cam.camera_to_worlds = torch.from_numpy(c2w[None, :3, :4]).to(cam.camera_to_worlds)
            outputs = model.get_outputs_for_camera(cam.to(model.device))
            rgb = (outputs["rgb"].clamp(0, 1).cpu().numpy() * 255.0 + 0.5).astype(np.uint8)
            cv2.imwrite(str(layout.renders_dir(out) / f"{stem}.png"), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
            depth = outputs.get("depth")
            if depth is not None:
                d = depth.squeeze(-1).cpu().numpy().astype(np.float64)
                acc = outputs.get("accumulation")
                if acc is not None:  # no geometry rendered -> no depth
                    d = np.where(acc.squeeze(-1).cpu().numpy() > 1e-3, d, 0.0)
                d_m = d / (scale * alignment["s"])  # model units -> metres
                cv2.imwrite(str(layout.depth_dir(out) / f"{stem}.png"), layout.encode_depth(d_m))
            rendered += 1

    num_gaussians = None
    for attr in ("num_points",):
        if hasattr(model, attr):
            num_gaussians = int(getattr(model, attr))
    if num_gaussians is None and hasattr(model, "means"):
        num_gaussians = int(model.means.shape[0])
    (out / "export.json").write_text(json.dumps({
        "num_gaussians": num_gaussians,
        "checkpoint_step": int(step),
        "num_test_rendered": rendered,
        "depth_scale": layout.EXPORT_DEPTH_SCALE,
        "poses_refined": bool(refined),
        "test_poses_aligned": bool(do_align and args.alignment != "none"),
        "alignment_gt_to_model": alignment_to_json(alignment),
        "dataparser_scale": scale,
        "switches": collect_switches(config),
    }, indent=1, default=str))
    print(f"exported {rendered} test views, {num_gaussians} gaussians, refined={refined}")


if __name__ == "__main__":
    main()
