"""Light motion-blur model: camera velocities from the training trajectory times a learnable exposure time.

A training image is the average, in linear light, of sharp renders at several instants of the exposure
``[-T/2, T/2]`` around the frame's pose.  The camera is taken to move at constant velocity during the exposure.
The velocity of a frame comes from a parabola through it and its two neighbours in time, read from the CURRENT (refined)
training poses and treated as fixed.  Jittery poses make false velocities, so it is scaled by how well the motion before
and after the frame agree (1 = same velocity, 0 = opposite: that is jitter, not motion).  The exposure time ``T`` is one learnable number shared by all frames
(``shared``, 1 parameter).  ``frame`` adds a learnable 6-D correction of the motion of every frame, starting at 0: at
TUM's frame spacing the neighbours miss about a third of the true motion within the exposure.  Compared with
BAD-Gaussians (two free poses per frame, ten renders) it needs a few renders per step and starts from a good guess.
Held-out views are rendered sharp.

Only training renders are affected; nothing uses ground truth.  Python 3.8 compatible.
"""
from __future__ import annotations

import numpy as np
import torch


def exp_so3(w: torch.Tensor) -> torch.Tensor:
    """[n, 3] rotation vectors -> [n, 3, 3] (Rodrigues; smooth at 0)."""
    th2 = (w * w).sum(-1)
    th = torch.sqrt(th2 + 1e-24)
    z = torch.zeros_like(th)
    K = torch.stack([torch.stack([z, -w[:, 2], w[:, 1]], -1), torch.stack([w[:, 2], z, -w[:, 0]], -1),
                     torch.stack([-w[:, 1], w[:, 0], z], -1)], -2)
    small = th2 < 1e-10
    a = torch.where(small, 1.0 - th2 / 6.0, torch.sin(th) / th)
    b = torch.where(small, 0.5 - th2 / 24.0, (1.0 - torch.cos(th)) / (th2 + 1e-24))
    return torch.eye(3, device=w.device, dtype=w.dtype) + a[:, None, None] * K + b[:, None, None] * (K @ K)


def log_so3(R: torch.Tensor) -> torch.Tensor:
    """[3, 3] rotation -> rotation vector (angle < pi)."""
    v = 0.5 * torch.stack([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    s = v.norm()
    ang = torch.atan2(s, (torch.trace(R) - 1.0) / 2.0)
    return v * (ang / s) if float(s) > 1e-9 else v


def neighbours_in_time(times) -> tuple:
    """Per image: index of the previous and of the next one in time, and their times relative to it in seconds (<= 0, >= 0).
    The first / last image is its own neighbour on the missing side (time 0)."""
    t = np.asarray(times, dtype=np.float64)
    order = np.argsort(t, kind="stable")
    n = len(t)
    prev, nxt = np.arange(n), np.arange(n)
    for r, i in enumerate(order):
        prev[i] = order[max(r - 1, 0)]
        nxt[i] = order[min(r + 1, n - 1)]
    return prev, nxt, t[prev] - t, t[nxt] - t


def velocity_at(xa, a: float, xb, b: float):
    """Derivative at time 0 of the parabola through (a, xa), (0, 0), (b, xb), a <= 0 <= b, times agreement() of the two
    sides; a line if one side is missing."""
    if a >= 0 and b <= 0:
        return torch.zeros_like(xa)
    if a >= 0:
        return xb / b
    if b <= 0:
        return xa / a
    return (xa * b * b - xb * a * a) / (a * b * (b - a)) * agreement(xa / a, xb / b)


def agreement(va: torch.Tensor, vb: torch.Tensor) -> torch.Tensor:
    """In [0, 1]: 1 if two velocities are equal, 0 if they are perpendicular or opposite (pose jitter)."""
    return (2.0 * (va @ vb) / (va @ va + vb @ vb).clamp_min(1e-12)).clamp(0.0, 1.0)


def sample_offsets(n: int, jitter: bool, device=None) -> torch.Tensor:
    """n instants in [-1/2, 1/2] of the exposure, one per equal sub-interval (random inside it, or its middle)."""
    u = torch.rand(n, device=device) if jitter else torch.full((n,), 0.5, device=device)
    return (torch.arange(n, device=device, dtype=torch.float32) + u) / n - 0.5


def moved_viewmats(viewmat: torch.Tensor, shift: torch.Tensor, rot: torch.Tensor) -> torch.Tensor:
    """World-to-camera matrices [n, 4, 4] of a camera (world-to-camera [1, 4, 4]) moved in the world frame by ``shift``
    [n, 3] and turned by the rotation vectors ``rot`` [n, 3]: R' = exp(rot) R, c' = c + shift (R, c: camera-to-world)."""
    R0 = viewmat[0, :3, :3]
    c = -R0.T @ viewmat[0, :3, 3]
    R = R0[None] @ exp_so3(rot).transpose(1, 2)
    t = -(R @ (c[None] + shift)[:, :, None])
    bottom = torch.tensor([0.0, 0.0, 0.0, 1.0], device=viewmat.device, dtype=viewmat.dtype).expand(len(rot), 1, 4)
    return torch.cat([torch.cat([R, t], dim=2), bottom], dim=1)


def blurred_rasterization(rasterization, viewmat_fn, encode, decode):
    """Wrap gsplat's ``rasterization`` (one camera in) so that it renders ``viewmat_fn(viewmats)`` [n, 4, 4] and
    returns their average: colours averaged in linear light (decode -> mean -> encode), the rest plainly."""

    def render(*args, **kw):
        views = viewmat_fn(kw["viewmats"])
        kw["viewmats"] = views
        kw["Ks"] = kw["Ks"].expand(len(views), 3, 3)
        out, alpha, info = rasterization(*args, **kw)
        rgb = encode(decode(out[..., :3]).mean(0, keepdim=True))
        return torch.cat([rgb, out[..., 3:].mean(0, keepdim=True)], -1), alpha.mean(0, keepdim=True), info

    return render
