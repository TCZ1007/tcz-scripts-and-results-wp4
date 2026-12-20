"""The degradation operators and their registry.

Every operator has two phases:
  * ``sample(ctx, rng)`` draws ALL random numbers up front and returns one record
    per training frame.  The records go into the manifest, so the manifest holds
    the exact perturbation of every frame.
  * ``apply_pose`` / ``apply_image`` apply one record deterministically.

Only training frames are ever touched.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from robust3dgs.geometry import se3_exp

_OPS: dict[str, type["Degradation"]] = {}


def register(cls):
    _OPS[cls.type] = cls
    return cls


def get_op(op_type: str) -> type["Degradation"]:
    if op_type not in _OPS:
        raise KeyError(f"unknown degradation {op_type!r}; available: {sorted(_OPS)}")
    return _OPS[op_type]


def available_ops() -> list[str]:
    return sorted(_OPS)


@dataclass
class DegradeContext:
    clean_dir: Path
    frames: list[dict]            # all selected frames in time order: stem, split, stream_index, timestamp
    train_stems: list[str]        # stems of the training frames, in time order
    raw_dir: Path | None = None   # original sequence (needed for frame-averaging blur)
    stream_rgb: list[str] = field(default_factory=list)  # every RGB file of the full-rate stream


# ------------------------------------------------------------ colour helpers
def to_linear(img: np.ndarray, gamma) -> np.ndarray:
    """Gamma-encoded [0,1] -> approximately linear intensity."""
    if gamma == "srgb":
        return np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4)
    return img ** float(gamma)


def from_linear(lin: np.ndarray, gamma) -> np.ndarray:
    lin = np.clip(lin, 0.0, None)
    if gamma == "srgb":
        return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return lin ** (1.0 / float(gamma))


# --------------------------------------------------------------------- base
class Degradation:
    type: str = ""
    kind: str = ""            # "pose" or "image"
    required: tuple = ()      # parameter names that must be present after resolution

    def __init__(self, params: dict):
        missing = [k for k in self.required if k not in params]
        if missing:
            raise ValueError(f"{self.type}: missing parameters {missing} (give a severity or set them inline)")
        self.params = dict(params)

    def sample(self, ctx: DegradeContext, rng: np.random.Generator) -> dict[str, dict]:
        raise NotImplementedError

    def apply_pose(self, c2w: np.ndarray, record: dict) -> np.ndarray:
        return c2w

    def apply_image(self, img: np.ndarray, record: dict, ctx: DegradeContext) -> np.ndarray:
        """img: float32 RGB in [0,1], gamma encoded."""
        return img


def _perturb(c2w: np.ndarray, xi: np.ndarray, frame: str) -> np.ndarray:
    """Apply twist xi = [v (m), w (rad)].  The rotation always acts about the camera centre."""
    D = se3_exp(xi)
    if frame == "camera":
        return c2w @ D
    if frame == "world":  # rotate/translate along world axes, keeping the camera centre as pivot
        out = c2w.copy()
        out[:3, :3] = D[:3, :3] @ c2w[:3, :3]
        out[:3, 3] = c2w[:3, 3] + D[:3, 3]
        return out
    raise ValueError(f"frame must be 'camera' or 'world', got {frame!r}")


# --------------------------------------------------------------- pose jitter
@register
class PoseJitter(Degradation):
    """Independent zero-mean Gaussian twist per training frame."""

    type, kind = "pose_jitter", "pose"
    required = ("rot_sigma_deg", "trans_sigma_cm")

    def sample(self, ctx, rng):
        p = self.params
        scale = 1.0 if p.get("sigma_mode", "per_axis") == "per_axis" else 1.0 / np.sqrt(3.0)
        st = p["trans_sigma_cm"] / 100.0 * scale
        sr = np.radians(p["rot_sigma_deg"]) * scale
        out = {}
        for stem in ctx.train_stems:
            xi = np.r_[rng.normal(0, 1, 3) * st, rng.normal(0, 1, 3) * sr]
            out[stem] = {"xi": xi.tolist()}
        return out

    def apply_pose(self, c2w, record):
        return _perturb(c2w, np.array(record["xi"]), self.params.get("frame", "camera"))


# ---------------------------------------------------------------- pose drift
@register
class PoseDrift(Degradation):
    """Random walk in the se(3) tangent space, scaled to a chosen end-of-sequence error.

    One increment is drawn per selected frame in time order (test frames take part
    in the walk so that it advances uniformly in time, but are not modified).  The
    accumulated twist at the last frame has exactly ``end_trans_cm`` /
    ``end_rot_deg`` magnitude.
    """

    type, kind = "pose_drift", "pose"
    required = ("end_trans_cm", "end_rot_deg")

    def sample(self, ctx, rng):
        n = len(ctx.frames)
        steps = rng.normal(0, 1, (n, 6))
        steps[0] = 0.0  # the first frame is the reference
        walk = np.cumsum(steps, axis=0)
        for cols, target in ((slice(0, 3), self.params["end_trans_cm"] / 100.0),
                             (slice(3, 6), np.radians(self.params["end_rot_deg"]))):
            end = np.linalg.norm(walk[-1, cols])
            walk[:, cols] *= (target / end) if end > 1e-12 else 0.0
        train = set(ctx.train_stems)
        return {f["stem"]: {"xi": walk[i].tolist()} for i, f in enumerate(ctx.frames) if f["stem"] in train}

    def apply_pose(self, c2w, record):
        return _perturb(c2w, np.array(record["xi"]), self.params.get("frame", "camera"))


# --------------------------------------------------------------- pose offset
@register
class PoseOffset(Degradation):
    """One common rigid transform applied to ALL training poses (diagnostic, not a brief default).

    The training trajectory stays perfectly consistent with itself but lives in a
    shifted world frame, like the output of a SLAM system with a different origin.
    A model trained on it can only be evaluated correctly if the test poses are
    aligned to the training frame, so this op is used to test that alignment.
    """

    type, kind = "pose_offset", "pose"
    required = ("trans_cm", "rot_deg")

    def sample(self, ctx, rng):
        direction = rng.normal(0, 1, 3)
        axis = rng.normal(0, 1, 3)
        xi = np.r_[direction / np.linalg.norm(direction) * self.params["trans_cm"] / 100.0,
                   axis / np.linalg.norm(axis) * np.radians(self.params["rot_deg"])]
        return {stem: {"xi": xi.tolist()} for stem in ctx.train_stems}

    def apply_pose(self, c2w, record):
        return se3_exp(np.array(record["xi"])) @ c2w  # the whole world moves rigidly


# ------------------------------------------------------------------ exposure
@register
class Exposure(Degradation):
    """Per-image gain of 2^d EV applied in (approximately) linear intensity."""

    type, kind = "exposure", "image"
    required = ("max_ev",)

    def sample(self, ctx, rng):
        s = float(self.params["max_ev"])
        out = {}
        for stem in ctx.train_stems:
            ev = float(rng.uniform(-s, s))
            out[stem] = {"ev": ev, "gain": float(2.0**ev)}
        return out

    def apply_image(self, img, record, ctx):
        gamma = self.params.get("gamma", "srgb")
        return np.clip(from_linear(to_linear(img, gamma) * record["gain"], gamma), 0.0, 1.0).astype(np.float32)


# --------------------------------------------------------------- motion blur
@register
class MotionBlur(Degradation):
    """Motion blur behind one interface, two modes.

    * ``frames``: average ``n_frames`` consecutive frames of the full-rate stream
      centred on the selected frame (real camera motion, including parallax).
    * ``kernel``: convolve with a straight-line kernel of random direction whose
      length grows with ``n_frames`` (no neighbouring frames needed).

    ``fraction`` < 1 blurs only that share of the training frames (chosen at
    random), which is what per-frame blur down-weighting needs to be meaningful.
    """

    type, kind = "motion_blur", "image"
    required = ("n_frames",)

    def sample(self, ctx, rng):
        n = int(self.params["n_frames"])
        mode = self.params.get("mode", "frames")
        if n < 1:
            raise ValueError("motion_blur: n_frames must be >= 1")
        by_stem = {f["stem"]: f for f in ctx.frames}
        fraction = float(self.params.get("fraction", 1.0))
        out = {}
        for stem in ctx.train_stems:
            # one draw per frame whatever the fraction, so the kernel angles below stay aligned
            if rng.random() >= fraction:
                out[stem] = {"mode": "none"}
                if mode == "kernel":
                    rng.uniform(0, 180)
                continue
            if mode == "frames":
                if not ctx.stream_rgb or ctx.raw_dir is None:
                    raise ValueError("motion_blur mode 'frames' needs the full-rate stream (raw sequence); use mode 'kernel'")
                c = int(by_stem[stem]["stream_index"])
                lo = c - n // 2
                idx = [min(max(i, 0), len(ctx.stream_rgb) - 1) for i in range(lo, lo + n)]
                idx = sorted(set(idx))  # window is clipped at the ends of the sequence
                out[stem] = {"mode": "frames", "stream_indices": idx}
            elif mode == "kernel":
                length = max(1.0, n * float(self.params.get("kernel_px_per_frame", 1.5)))
                out[stem] = {"mode": "kernel", "length_px": length, "angle_deg": float(rng.uniform(0, 180))}
            else:
                raise ValueError(f"motion_blur: unknown mode {mode!r}")
        return out

    @staticmethod
    def line_kernel(length_px: float, angle_deg: float) -> np.ndarray:
        import cv2

        size = int(np.ceil(length_px)) | 1  # odd
        k = np.zeros((size, size), np.float32)
        c = (size - 1) / 2.0
        dx, dy = np.cos(np.radians(angle_deg)), np.sin(np.radians(angle_deg))
        half = (length_px - 1) / 2.0
        p0 = (int(round(c - dx * half)), int(round(c - dy * half)))
        p1 = (int(round(c + dx * half)), int(round(c + dy * half)))
        cv2.line(k, p0, p1, 1.0, 1)
        return k / k.sum()

    def apply_image(self, img, record, ctx):
        import cv2

        gamma = self.params.get("gamma", "srgb")
        linear = bool(self.params.get("linear", True))
        enc = (lambda x: to_linear(x, gamma)) if linear else (lambda x: x)
        dec = (lambda x: from_linear(x, gamma)) if linear else (lambda x: x)
        if record["mode"] == "none":
            return img
        if record["mode"] == "kernel":
            k = self.line_kernel(record["length_px"], record["angle_deg"])
            out = cv2.filter2D(enc(img).astype(np.float32), -1, k, borderType=cv2.BORDER_REFLECT)
            return np.clip(dec(out), 0, 1).astype(np.float32)
        acc = None
        for i in record["stream_indices"]:
            path = ctx.raw_dir / ctx.stream_rgb[i]
            raw = cv2.imread(str(path))
            if raw is None:
                raise FileNotFoundError(path)
            lin = enc(cv2.cvtColor(raw, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0)
            acc = lin if acc is None else acc + lin
        return np.clip(dec(acc / len(record["stream_indices"])), 0, 1).astype(np.float32)
