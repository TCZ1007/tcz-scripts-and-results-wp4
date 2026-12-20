"""Closed-form learning-rate schedules, the D multiplier, the epipolar weight w(t) and the record points.

Pure Python (no Nerfstudio import): the training code (``robust3dgs.methods.schedulers``) and the log checks
(``robust3dgs.v2.checks``) use the same functions.  Plan §2.2, §3.2, §3.3; DECISIONS E2-2, E2-3, E2-4, E3-12.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

TOTAL_STEPS = 30000
WARMUP_STEPS = 1000
LR_FINAL_RATIO = 5e-4                      # lr_final = 5e-4 * lr0 (E2-2)
EXPOSURE_LR = (5e-3, 5e-4)                 # exposure group: lr0 -> lr_final, no warm-up (E2-6)
DAMP_START, DAMP_END, DAMP_FLOOR = 0.2, 0.5, 0.1      # m_D (E2-3)
EPI_W_START, EPI_W_END = 3000, 9000                   # w(t) (E3-12)
LR_LOG_EXTRA = (0, 1, 999, 1000, 6000, 9000, 15000, 29999)   # E2-4
EXPORT_FRACTIONS = (0.0, 0.1, 0.3, 0.6, 1.0)                 # camera exports (E2-7)
SNAPSHOT_FRACTIONS = (0.0, 0.1, 0.3, 0.6)                    # quality snapshots of curve runs (E2-7, E2-8)

#: pose learning rates (rot lr0, trans lr0) and the D switch per strategy (E2-1); E variants use the same values
STRATEGIES = {"H": (1e-3, 1e-3, False), "L": (1e-4, 1e-4, False), "S": (1e-3, 1e-4, False), "D": (1e-3, 1e-3, True)}


def lr_final_of(lr0: float) -> float:
    """5e-4 * lr0, rounded to 6 significant digits (so that H gets exactly round 1's 5e-7)."""
    return float("%.6g" % (LR_FINAL_RATIO * float(lr0)))


def exp_decay_lr(step: int, lr0: float, lr_final: Optional[float], warmup: int = 0, max_steps: int = 100000,
                 lr_pre: float = 1e-8) -> float:
    """Nerfstudio 1.1.5 ``ExponentialDecayScheduler`` (cosine ramp) as a closed form: the lr the optimizer uses at
    iteration ``step``."""
    lr_final = lr0 if lr_final is None else lr_final
    if step < warmup:
        return lr_pre + (lr0 - lr_pre) * math.sin(0.5 * math.pi * min(max(step / warmup, 0.0), 1.0))
    t = min(max((step - warmup) / (max_steps - warmup), 0.0), 1.0)
    return math.exp(math.log(lr0) * (1 - t) + math.log(lr_final) * t)


def damp_multiplier(p: float, start: float = DAMP_START, end: float = DAMP_END, floor: float = DAMP_FLOOR) -> float:
    """m_D(p): 1 before ``start``, log-linear from 1 to ``floor`` between ``start`` and ``end``, ``floor`` after."""
    if p < start:
        return 1.0
    if p > end:
        return float(floor)
    return 10.0 ** (math.log10(floor) * (p - start) / (end - start))


def pose_lr(step: int, lr0: float, damp: bool = False, progress_steps: int = TOTAL_STEPS) -> float:
    """lr of a pose group at iteration ``step``: H's curve (warm-up 1000 from 0, decay to 5e-4*lr0 at 30000) times
    m_D(step / progress_steps) for D."""
    lr = exp_decay_lr(step, lr0, lr_final_of(lr0), WARMUP_STEPS, TOTAL_STEPS, 0.0)
    return lr * damp_multiplier(step / float(progress_steps)) if damp else lr


def exposure_lr(step: int) -> float:
    return exp_decay_lr(step, EXPOSURE_LR[0], EXPOSURE_LR[1], 0, TOTAL_STEPS, 1e-8)


def epi_weight(step: int, start: int = EPI_W_START, end: int = EPI_W_END) -> float:
    """w(t): 1 before ``start``, linear to 0 at ``end``, 0 from ``end`` on (the term is then not evaluated)."""
    if step < start:
        return 1.0
    if step >= end:
        return 0.0
    return 1.0 - (step - start) / float(end - start)


def points(max_iters: int, fractions) -> List[int]:
    """Iteration counts round(f * max_iters) (sorted, unique)."""
    return sorted({int(round(f * max_iters)) for f in fractions})


def export_points(max_iters: int) -> List[int]:
    return points(max_iters, EXPORT_FRACTIONS)


def snapshot_points(max_iters: int) -> List[int]:
    return points(max_iters, SNAPSHOT_FRACTIONS)


def lr_log_steps(max_iters: int, every: int = 100) -> List[int]:
    """Iterations at which lr_log.tsv gets a row: every ``every`` steps, the fixed list (E2-4) and the last step."""
    s = set(range(0, max_iters, max(1, int(every))))
    s.update(x for x in LR_LOG_EXTRA if x < max_iters)
    s.add(max_iters - 1)
    return sorted(s)


def expected_lrs(step: int, strategy: str, dof: str = "both", progress_steps: int = TOTAL_STEPS) -> Dict[str, float]:
    """Closed-form lr of every logged group of a v2 method at iteration ``step`` (for the log checks)."""
    rot0, trans0, damp = STRATEGIES[strategy]
    out = {"exposure": exposure_lr(step)}
    if dof in ("both", "rot"):
        out["camera_opt_rot"] = pose_lr(step, rot0, damp, progress_steps)
    if dof in ("both", "trans"):
        out["camera_opt_trans"] = pose_lr(step, trans0, damp, progress_steps)
    return out
