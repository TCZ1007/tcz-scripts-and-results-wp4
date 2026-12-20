"""WP4 v2 scheduler of the pose groups (plan §2.2, DECISIONS E2-2, E2-3).

``PoseExponentialDecaySchedulerConfig`` is Nerfstudio's ``ExponentialDecaySchedulerConfig`` plus the D multiplier
m_D(step / progress_steps) (``robust3dgs.v2.schedule.damp_multiplier``).  With ``damp=False`` its multiplier function is
the stock one (same code path: the stock function is called and returned unchanged).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Type

from nerfstudio.engine.schedulers import ExponentialDecayScheduler, ExponentialDecaySchedulerConfig
from torch.optim import lr_scheduler

from robust3dgs.v2.schedule import DAMP_END, DAMP_FLOOR, DAMP_START, TOTAL_STEPS, damp_multiplier


@dataclass
class PoseExponentialDecaySchedulerConfig(ExponentialDecaySchedulerConfig):
    _target: Type = field(default_factory=lambda: PoseExponentialDecayScheduler)
    damp: bool = False
    """D strategy: multiply by m_D(step / progress_steps)."""
    progress_steps: int = TOTAL_STEPS
    """Length of the run the D progress p = step / progress_steps refers to (the run's own number of iterations)."""
    damp_start: float = DAMP_START
    damp_end: float = DAMP_END
    damp_floor: float = DAMP_FLOOR


class PoseExponentialDecayScheduler(ExponentialDecayScheduler):
    config: PoseExponentialDecaySchedulerConfig

    def get_scheduler(self, optimizer, lr_init: float):
        if not self.config.damp:
            return super().get_scheduler(optimizer, lr_init)
        import torch

        # the stock multiplier function, taken from a stock scheduler built on a throw-away optimizer
        dummy = torch.optim.SGD([torch.zeros(1, requires_grad=True)], lr=lr_init)
        base = super().get_scheduler(dummy, lr_init).lr_lambdas[0]
        c = self.config

        def func(step):
            return base(step) * damp_multiplier(step / float(c.progress_steps), c.damp_start, c.damp_end, c.damp_floor)

        return lr_scheduler.LambdaLR(optimizer, lr_lambda=func)
