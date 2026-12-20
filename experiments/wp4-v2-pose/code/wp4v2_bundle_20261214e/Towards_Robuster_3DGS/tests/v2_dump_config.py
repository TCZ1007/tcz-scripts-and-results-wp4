"""Helper of test_v2_config_equiv (run as a subprocess with one bundle on PYTHONPATH):

    python v2_dump_config.py <methods.yaml> <method>   -> JSON on stdout: ns-train method options, the tyro-parsed
    TrainerConfig flattened to {dotted path: repr}, and the model's param groups {name: [shapes]} (model built on CPU,
    random init, 4 training images).
"""
import dataclasses
import json
import os
import sys


def flat(x, path, out):
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        out[path + ".__class__"] = type(x).__module__ + "." + type(x).__qualname__
        for f in dataclasses.fields(x):
            flat(getattr(x, f.name), path + "." + f.name, out)
    elif isinstance(x, dict):
        for k in sorted(x, key=str):
            flat(x[k], "%s[%s]" % (path, k), out)
    elif isinstance(x, (list, tuple)):
        out[path] = repr(type(x).__name__) + ":" + json.dumps([repr(v) for v in x])
    elif isinstance(x, type):
        out[path] = "type:" + x.__module__ + "." + x.__qualname__
    elif callable(x):
        out[path] = "callable:" + getattr(x, "__module__", "?") + "." + getattr(x, "__qualname__", repr(x))
    else:
        out[path] = repr(x)


def main():
    methods_file, name = sys.argv[1], sys.argv[2]
    from robust3dgs.wp2 import protocol as P

    P.register_method_env()
    import torch
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion
    from nerfstudio.data.scene_box import SceneBox

    from robust3dgs.methods import cli

    flags = dict(P.load_methods(methods_file)[name]["flags"])
    f = cli.resolve_flags(flags)
    args = ["robust-splatfacto"] + cli.model_cli_args(f)
    if hasattr(cli, "v2_cli_args"):
        args += cli.v2_cli_args(f, 30000)
    cfg = tyro.cli(AnnotatedBaseConfigUnion, args=args)
    out = {}
    flat(cfg, "cfg", out)
    for k in [k for k in out if k.startswith("cfg.timestamp") or k.startswith("cfg.output_dir") or "experiment_name" in k]:
        del out[k]
    torch.manual_seed(0)
    model = cfg.pipeline.model.setup(scene_box=SceneBox(aabb=torch.tensor([[-1.0, -1, -1], [1, 1, 1]])), num_train_data=4,
                                     metadata={}, device="cpu")
    groups = {k: [list(p.shape) for p in v] for k, v in model.get_param_groups().items()}
    print("JSON:" + json.dumps({"args": args, "config": out, "groups": groups}))


if __name__ == "__main__":
    main()
