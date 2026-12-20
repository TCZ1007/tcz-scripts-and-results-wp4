"""Flags of ``robust-splatfacto`` and their translation into ``ns-train`` options.

Pure Python with no Nerfstudio import, so both the matrix runner
(``robust3dgs.adapters.robust_splatfacto``) and the WP2-protocol runner
(``robust3dgs.wp2``) build commands from the same table.  Kept compatible with
Python 3.8 (the WP2 environment on the cluster).
"""
from __future__ import annotations

from typing import Dict, List

#: every flag with its default; the defaults are "all corrections off"
DEFAULT_FLAGS = {
    # --- poses: per-frame correction (Nerfstudio camera optimizer)
    "pose_opt": "off",              # off | SO3xR3 | SE3
    "pose_lr": None,                # camera optimizer learning rate (default 1e-4)
    "pose_lr_warmup_steps": None,   # default 1000; set small for short runs
    "pose_trans_penalty": None,     # weight of the penalty on the length of the translation corrections (default 1e-2)
    "pose_precond": False,          # CamP-style preconditioning
    "pose_prior": 0.0,              # weight of the prior pulling poses to their initial values
    "pose_prior_trans_sigma": None, # scene units (default 0.05)
    "pose_prior_rot_sigma_deg": None,  # degrees (default 2)
    # --- poses: shared low-dimensional corrections (work with pose_opt off or SO3xR3)
    "pose_time_offset": False,      # one learnable time offset between images and poses for all frames
    "pose_time_lr": None,           # learning rate of the offset, in units of 10 ms (default 1e-3)
    "pose_spline_knots": 0,         # >= 2: smooth (low-frequency) pose correction over time with this many knots
    "pose_spline_lr": None,         # learning rate of the knots (default 1e-4)
    "pose_spline_prior": 0.0,       # weight of an L2 penalty on the knots, in prior sigmas (0 = off)
    # --- exposure
    "exposure": "none",             # none | bilateral_grid | scalar | affine | linear
    "exposure_lr": None,            # learning rate of scalar/affine/linear parameters (default 5e-3)
    "exposure_reg": 0.0,            # weight of the penalty on the mean exposure offset
    "exposure_oracle": None,        # diagnostic: JSON {image: log2 gain}, gains fixed (needs exposure linear)
    # --- depth
    "depth_loss": 0.0,              # weight of the sensor-depth L1 loss
    "depth_loss_start": 0,          # step at which it switches on
    "depth_loss_warmup": 0,         # steps of linear ramp-up
    "depth_init": False,            # initialise Gaussians from back-projected sensor depth
    "depth_init_num_points": None,  # default 100000
    # --- blur
    "blur_weight": 0.0,             # strength in [0,1] of down-weighting blurred frames
    "sharpness_window": None,       # temporal neighbours for the relative sharpness (default 9)
    "blur_model": "none",           # none | shared | frame: average of renders along the camera motion; one exposure time
                                    # for all frames (shared), plus a learnable motion correction per frame (frame)
    "blur_samples": None,           # renders per step of the blur model (default 4)
    "blur_init_ms": None,           # initial exposure time (default 10 ms)
    "blur_start": None,             # first step with the blur model (default 5000)
    "blur_linear": None,            # False: average sRGB values instead of linear light (ablation)
    "blur_lr": None,                # learning rate of the exposure time, in units of 10 ms (default 2e-3)
    "blur_frame_lr": None,          # learning rate of the per-frame motion (default 2e-4)
    # --- WP4 v2 (all off = round 1); robust3dgs/v2, plan wp4-v2-pose/refine-logs/EXPERIMENT_PLAN.md §2.2
    "pose_split": False,            # rotation / translation as two groups camera_opt_rot / camera_opt_trans (needs SO3xR3)
    "pose_dof": "both",             # both | rot | trans: optimise only one part, the other stays exactly 0 (needs pose_split)
    "pose_rot_lr": None,            # lr0 of camera_opt_rot (lr_final = 5e-4 lr0); default 1e-3
    "pose_trans_lr": None,          # lr0 of camera_opt_trans (lr_final = 5e-4 lr0); default 1e-3
    "pose_damp": False,             # D: both pose groups' lr times m_D(step / run length)
    "epipolar": False,              # single-pair symmetric epipolar loss on the pose parameters (needs pose_split)
    "epi_lambda": None,             # its weight lambda (number, or "file": read by robust3dgs.v2.train from --lambda-file)
}

EXPOSURE_MODES = ("none", "bilateral_grid", "scalar", "affine", "linear")


def resolve_flags(flags: Dict, name: str = "robust_splatfacto") -> Dict:
    """Fill defaults and reject unknown or inconsistent flags."""
    unknown = set(flags) - set(DEFAULT_FLAGS)
    if unknown:
        raise ValueError("%s: unknown flags %s; known: %s" % (name, sorted(unknown), sorted(DEFAULT_FLAGS)))
    f = dict(DEFAULT_FLAGS)
    f.update(flags)
    if f["pose_opt"] is False:  # YAML reads a bare `off` as boolean false
        f["pose_opt"] = "off"
    if f["pose_opt"] not in ("off", "SO3xR3", "SE3"):
        raise ValueError("pose_opt must be off, SO3xR3 or SE3, got %r" % (f["pose_opt"],))
    if f["exposure"] not in EXPOSURE_MODES:
        raise ValueError("exposure must be one of %s, got %r" % (", ".join(EXPOSURE_MODES), f["exposure"]))
    if f["pose_opt"] == "off" and (f["pose_precond"] or f["pose_prior"] > 0):
        raise ValueError("pose_precond and pose_prior need pose_opt to be on")
    knots = int(f["pose_spline_knots"])
    if knots == 1 or knots < 0:
        raise ValueError("pose_spline_knots must be 0 (off) or >= 2")
    if (f["pose_time_offset"] or knots) and f["pose_opt"] == "SE3":
        raise ValueError("pose_time_offset and pose_spline_knots compose with SO3xR3 only (or pose_opt off)")
    if f["pose_spline_prior"] > 0 and not knots:
        raise ValueError("pose_spline_prior needs pose_spline_knots")
    if f["exposure"] == "none" and f["exposure_reg"] > 0:
        raise ValueError("exposure_reg needs an exposure model")
    if f["exposure_oracle"] and f["exposure"] != "linear":
        raise ValueError("exposure_oracle needs exposure linear")
    if not 0.0 <= float(f["blur_weight"]) <= 1.0:
        raise ValueError("blur_weight must be between 0 and 1")
    if f["blur_model"] not in ("none", "shared", "frame"):
        raise ValueError("blur_model must be none, shared or frame, got %r" % (f["blur_model"],))
    if f["blur_model"] == "none" and any(f[x] is not None for x in ("blur_samples", "blur_init_ms", "blur_start", "blur_lr", "blur_linear")):
        raise ValueError("blur_samples / blur_init_ms / blur_start / blur_lr need blur_model")
    if f["blur_model"] != "frame" and f["blur_frame_lr"] is not None:
        raise ValueError("blur_frame_lr needs blur_model frame")
    check_v2_flags(f)
    return f


def check_v2_flags(f: Dict) -> None:
    """Consistency of the WP4 v2 flags (no-op when they are all off)."""
    if f["pose_split"]:
        if f["pose_opt"] != "SO3xR3":
            raise ValueError("pose_split needs pose_opt SO3xR3")
        if (f["pose_precond"] or f["pose_prior"] > 0 or f["pose_time_offset"] or int(f["pose_spline_knots"])
                or f["blur_model"] != "none"):
            raise ValueError("pose_split does not compose with precond / prior / time offset / spline / blur model")
        if f["pose_lr"] is not None or f["pose_lr_warmup_steps"] is not None:
            raise ValueError("with pose_split set pose_rot_lr / pose_trans_lr, not pose_lr / pose_lr_warmup_steps")
        if f["pose_dof"] not in ("both", "rot", "trans"):
            raise ValueError("pose_dof must be both, rot or trans, got %r" % (f["pose_dof"],))
        if f["pose_dof"] == "rot" and f["pose_trans_lr"] is not None or f["pose_dof"] == "trans" and f["pose_rot_lr"] is not None:
            raise ValueError("pose_dof %s: the closed group has no learning rate" % f["pose_dof"])
    else:
        used = [k for k in ("pose_rot_lr", "pose_trans_lr") if f[k] is not None]
        used += [k for k in ("pose_damp", "epipolar") if f[k]] + (["pose_dof"] if f["pose_dof"] != "both" else [])
        if used:
            raise ValueError("%s need pose_split" % ", ".join(used))
    if f["epipolar"] and f["epi_lambda"] is None:
        raise ValueError("epipolar needs epi_lambda (a number or 'file')")
    if not f["epipolar"] and f["epi_lambda"] is not None:
        raise ValueError("epi_lambda needs epipolar")


def v2_cli_args(f: Dict, progress_steps: int = 30000) -> List[str]:
    """ns-train options of the WP4 v2 flags; empty when they are all off (so round-1 methods get round-1 commands)."""
    from robust3dgs.v2.schedule import lr_final_of

    if not f["pose_split"]:
        return []
    m = "--pipeline.model."
    args = [m + "camera-optimizer.split-groups", "True", m + "camera-optimizer.dof", f["pose_dof"]]
    for part in ("rot", "trans"):
        if f["pose_dof"] not in ("both", part):
            continue
        lr0 = float(f["pose_%s_lr" % part] if f["pose_%s_lr" % part] is not None else 1e-3)
        o = "--optimizers.camera-opt-%s." % part
        args += [o + "optimizer.lr", repr(lr0), o + "scheduler.lr-final", repr(lr_final_of(lr0))]
        if f["pose_damp"]:
            args += [o + "scheduler.damp", "True", o + "scheduler.progress-steps", str(int(progress_steps))]
    return args


def uses_depth_files(f: Dict) -> bool:
    """True when the run reads sensor depth (the dataparser then needs the right depth unit)."""
    return float(f["depth_loss"]) > 0 or bool(f["depth_init"])


def model_cli_args(flags: Dict) -> List[str]:
    """ns-train options (method part, before the dataparser) for a set of flags."""
    f = resolve_flags(flags)
    m, d = "--pipeline.model.", "--pipeline.datamanager."
    knots = int(f["pose_spline_knots"])
    args = [
        m + "camera-optimizer.mode", f["pose_opt"],
        m + "camera-optimizer.precondition", str(bool(f["pose_precond"])),
        m + "camera-optimizer.prior-weight", str(float(f["pose_prior"])),
        m + "camera-optimizer.time-offset", str(bool(f["pose_time_offset"])),
        m + "camera-optimizer.spline-knots", str(knots),
        m + "camera-optimizer.spline-prior-weight", str(float(f["pose_spline_prior"])),
        m + "exposure", f["exposure"],
        m + "use-bilateral-grid", str(f["exposure"] == "bilateral_grid"),
        m + "exposure-reg-weight", str(float(f["exposure_reg"])),
        m + "depth-loss-weight", str(float(f["depth_loss"])),
        m + "depth-loss-start-step", str(int(f["depth_loss_start"])),
        m + "depth-loss-warmup-steps", str(int(f["depth_loss_warmup"])),
        m + "blur-weight", str(float(f["blur_weight"])),
        d + "load-depth", str(float(f["depth_loss"]) > 0),
        d + "depth-init", str(bool(f["depth_init"])),
        d + "sharpness", str(float(f["blur_weight"]) > 0),
        d + "pose-trajectory", str(bool(f["pose_time_offset"]) or knots > 0 or f["blur_model"] != "none"),
    ]
    if f["blur_model"] != "none":
        args += [m + "blur-model", f["blur_model"]]
    optional = {
        "pose_prior_trans_sigma": m + "camera-optimizer.prior-trans-sigma",
        "pose_prior_rot_sigma_deg": m + "camera-optimizer.prior-rot-sigma-deg",
        "depth_init_num_points": d + "depth-init-num-points",
        "sharpness_window": d + "sharpness-window",
        "pose_lr": "--optimizers.camera-opt.optimizer.lr",
        "pose_lr_warmup_steps": "--optimizers.camera-opt.scheduler.warmup-steps",
        "pose_trans_penalty": m + "camera-optimizer.trans-l2-penalty",
        "pose_time_lr": "--optimizers.camera-time.optimizer.lr",
        "pose_spline_lr": "--optimizers.camera-spline.optimizer.lr",
        "exposure_lr": "--optimizers.exposure.optimizer.lr",
        "exposure_oracle": d + "exposure-oracle",
        "blur_samples": m + "blur-samples",
        "blur_linear": m + "blur-linear",
        "blur_init_ms": m + "blur-init-ms",
        "blur_start": m + "blur-start-step",
        "blur_lr": "--optimizers.blur.optimizer.lr",
        "blur_frame_lr": "--optimizers.blur-frame.optimizer.lr",
    }
    for flag, cli in optional.items():
        if f[flag] is not None:
            args += [cli, str(f[flag])]
    return args
