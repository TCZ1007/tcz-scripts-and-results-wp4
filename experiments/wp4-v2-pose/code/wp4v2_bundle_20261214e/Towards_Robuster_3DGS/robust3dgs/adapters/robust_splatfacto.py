"""Adapter for the custom ``robust-splatfacto`` method: matrix flags -> ns-train options.

A "combination" of corrections is simply a set of these flags.  The flag table
and its translation live in ``robust3dgs.methods.cli`` (shared with the WP2 runner).
"""
from __future__ import annotations

from robust3dgs.adapters.base import MethodAdapter, RunContext, register
from robust3dgs.adapters.nerfstudio_common import ns_export_command, ns_train_command
from robust3dgs.methods import cli


@register
class RobustSplatfactoAdapter(MethodAdapter):
    name = "robust_splatfacto"
    default_flags = cli.DEFAULT_FLAGS

    def resolve_flags(self, flags: dict) -> dict:
        return cli.resolve_flags(flags, self.name)

    def train_commands(self, ctx: RunContext) -> list[list[str]]:
        return [ns_train_command(ctx, "robust-splatfacto", cli.model_cli_args(ctx.flags))]

    def export_commands(self, ctx: RunContext) -> list[list[str]]:
        return [ns_export_command(ctx)]
