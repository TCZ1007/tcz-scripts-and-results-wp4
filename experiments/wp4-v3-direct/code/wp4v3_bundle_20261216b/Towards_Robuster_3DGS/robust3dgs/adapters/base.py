"""Adapter interface: how the runner talks to a method.

An adapter declares
  * ``env``: the conda environment its commands run in (None = the runner's own
    interpreter, used by the GPU-free dummy method),
  * ``train_commands``: the command(s) that train on ``ctx.data_dir``,
  * ``export_commands``: the command(s) that write renders, depth and refined
    poses in the common layout (robust3dgs/layout.py) into ``ctx.run_dir``.

Commands are argv lists.  A leading ``"python"`` is replaced by the right
interpreter.  Adapters never evaluate anything themselves.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

MAIN_ENV = "r3dgs"


@dataclass
class RunContext:
    run_dir: Path            # common output directory of this run
    data_dir: Path           # dataset to train on (possibly degraded)
    gt_dir: Path             # clean dataset (ground truth for export/eval)
    flags: dict              # method flags from the matrix
    seed: int
    train: dict              # e.g. {"max_iterations": 300}
    eval: dict               # e.g. {"alignment": "sim3", "align_test_poses": "auto"}
    dataset: dict = field(default_factory=dict)  # dataset config (depth_scale, ...)

    @property
    def work_dir(self) -> Path:
        """Method-private directory (checkpoints, configs)."""
        return self.run_dir / "train"


class MethodAdapter:
    name: str = ""
    env: str | None = MAIN_ENV
    #: flags this adapter understands, with defaults (used for validation and docs)
    default_flags: dict = {}
    #: one-line pointer to how the environment is created
    setup_hint: str = "envs/setup_r3dgs.sh"

    def resolve_flags(self, flags: dict) -> dict:
        unknown = set(flags) - set(self.default_flags)
        if unknown:
            raise ValueError(f"{self.name}: unknown flags {sorted(unknown)}; known: {sorted(self.default_flags)}")
        return {**self.default_flags, **flags}

    def environment(self, ctx: RunContext) -> dict[str, str]:
        """Extra environment variables for this adapter's commands."""
        return {}

    def train_commands(self, ctx: RunContext) -> list[list[str]]:
        raise NotImplementedError

    def export_commands(self, ctx: RunContext) -> list[list[str]]:
        raise NotImplementedError


_REGISTRY: dict[str, type[MethodAdapter]] = {}


def register(cls: type[MethodAdapter]) -> type[MethodAdapter]:
    if not cls.name:
        raise ValueError("adapter needs a name")
    _REGISTRY[cls.name] = cls
    return cls


def get_adapter(name: str) -> MethodAdapter:
    import robust3dgs.adapters  # noqa: F401  (imports all adapter modules)

    if name not in _REGISTRY:
        raise KeyError(f"unknown adapter {name!r}; available: {sorted(_REGISTRY)}")
    return _REGISTRY[name]()


def available_adapters() -> list[str]:
    import robust3dgs.adapters  # noqa: F401

    return sorted(_REGISTRY)
