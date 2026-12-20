"""Compare a WP4 run's Nerfstudio config with its WP2 partner's, field by field.

    python -m robust3dgs.wp2.check --ours <WP4 run dir or config.yml> --wp2 <WP2 run dir or config.yml>

A WP4 run with all switches off must equal WP2's ``fixed`` arm except for
bookkeeping (method name, output paths) and the class names of the subclassed
components.  Fields that exist only in WP4 (the switches) are listed with their
values; with all switches off they must all be off.  Exit code 1 on any real difference.
"""
from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path
from typing import List, Tuple

IGNORE = {"method_name", "output_dir", "experiment_name", "timestamp", "relative_model_dir", "load_dir", "load_config",
          "load_checkpoint", "load_step", "vis"}
#: values that mean "switched off" for WP4-only fields
OFF = (False, 0, 0.0, "none", "off", None, "")          # "" = no file (exposure_oracle)


def _fields(obj):
    if dataclasses.is_dataclass(obj):
        return {f.name: getattr(obj, f.name) for f in dataclasses.fields(obj)}
    return None


def config_diff(ours, theirs, path: str = "") -> Tuple[List[str], List[Tuple[str, object]]]:
    """(differences, extras): differences are real mismatches; extras are WP4-only fields with their values."""
    diffs, extras = [], []
    fo, ft = _fields(ours), _fields(theirs)
    if fo is not None and ft is not None:
        for name, vo in fo.items():
            p = path + "." + name if path else name
            if name in IGNORE:
                continue
            if name not in ft:
                extras.append((p, vo))
                continue
            if name == "_target":
                if not (isinstance(vo, type) and isinstance(ft[name], type) and issubclass(vo, ft[name])):
                    diffs.append("%s: %r is not a subclass of %r" % (p, vo, ft[name]))
                continue
            d, e = config_diff(vo, ft[name], p)
            diffs += d
            extras += e
        for name in ft:
            if name not in fo and name not in IGNORE:
                diffs.append("%s: missing in ours" % (path + "." + name))
        return diffs, extras
    if isinstance(ours, dict) and isinstance(theirs, dict):
        for k in ours:
            p = "%s[%r]" % (path, k)
            if k not in theirs:
                extras.append((p, ours[k]))
                continue
            d, e = config_diff(ours[k], theirs[k], p)
            diffs += d
            extras += e
        for k in theirs:
            if k not in ours:
                diffs.append("%s[%r]: missing in ours" % (path, k))
        return diffs, extras
    if isinstance(ours, (list, tuple)) and isinstance(theirs, (list, tuple)):
        if len(ours) != len(theirs):
            return ["%s: length %d vs %d" % (path, len(ours), len(theirs))], []
        for i, (a, b) in enumerate(zip(ours, theirs)):
            d, e = config_diff(a, b, "%s[%d]" % (path, i))
            diffs += d
            extras += e
        return diffs, extras
    if isinstance(ours, Path) or isinstance(theirs, Path):
        ours, theirs = str(ours), str(theirs)
    if type(ours) is not type(theirs) and not (isinstance(ours, (int, float)) and isinstance(theirs, (int, float))):
        if not (isinstance(ours, type) and isinstance(theirs, type) and issubclass(ours, theirs)):
            return ["%s: %r (%s) vs %r (%s)" % (path, ours, type(ours).__name__, theirs, type(theirs).__name__)], []
        return [], []
    if ours != theirs:
        return ["%s: %r vs %r" % (path, ours, theirs)], []
    return [], []


def extras_all_off(extras) -> List[str]:
    """WP4-only fields that are not at an 'off' value (optimizer groups and tuning constants are allowed)."""
    bad = []
    for p, v in extras:
        if ".optimizers[" in p or p.startswith("optimizers["):
            continue                       # extra optimizer groups are unused unless their switch is on
        leaf = p.rsplit(".", 1)[-1]
        if leaf.startswith(("precond_", "prior_trans", "prior_rot", "time_offset_unit", "depth_loss_max", "depth_init_",
                            "sharpness_window", "depth_loss_start", "depth_loss_warmup",
                            "blur_samples", "blur_init", "blur_start", "blur_linear")):
            continue                       # parameters of a switch, inert while the switch is off
        if dataclasses.is_dataclass(v) or v not in OFF:
            bad.append("%s = %r" % (p, v))
    return bad


def load_config(path: Path):
    import yaml

    path = Path(path)
    if path.is_dir():
        found = sorted(path.glob("ns/*/*/run/config.yml"))
        if len(found) != 1:
            raise FileNotFoundError("no unique ns/*/*/run/config.yml in %s" % path)
        path = found[0]
    return yaml.load(path.read_text(), Loader=yaml.Loader)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ours", required=True, type=Path)
    ap.add_argument("--wp2", required=True, type=Path)
    ap.add_argument("--expect-all-off", action="store_true", help="also fail if a WP4 switch is on")
    a = ap.parse_args(argv)
    diffs, extras = config_diff(load_config(a.ours), load_config(a.wp2))
    for d in diffs:
        print("DIFF  " + d)
    on = extras_all_off(extras)
    for p, v in extras:
        print("WP4   %s = %r" % (p, v))
    if a.expect_all_off:
        for b in on:
            print("ON    " + b)
    ok = not diffs and (not a.expect_all_off or not on)
    print("OK" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
