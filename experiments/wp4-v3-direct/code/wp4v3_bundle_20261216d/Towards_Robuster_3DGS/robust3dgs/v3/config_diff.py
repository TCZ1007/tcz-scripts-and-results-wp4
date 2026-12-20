"""N6 check: the TrainerConfig a v3 method would train with (built by tyro from train_v3's exact command, no training)
against a historical config.yml (frozen vs round-1 exp_linear, nf vs v2 H).

    python -m robust3dgs.v3.config_diff --method nf --pkg <pkg>/train --k 1 --reference <historical config.yml> --out <json>

Every differing leaf is classified:
  package  data path, output dir / experiment name / timestamp / relative dirs (run location), dataparser scale factor
  eval     steps_per_eval_batch / _image / _all_images (D10)
  export   the v2 record keys (record dir, run length, snapshots, lr-log interval: N11 exports)
  added    a field absent from the older reference (code version) whose v3 value is the field's inactive default
  inactive an optimizer entry absent from the older reference for the camera-pose parameter groups
           (optimizers.camera_opt*) while the v3 camera optimizer mode is 'off': nerfstudio builds optimizers only for
           parameter groups that exist, and with pose optimisation off there are none (bundle d always writes the split
           pose groups; round-1 code did not)
  other    anything else -> FAIL
PASS iff no leaf is "other".
"""
from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

PACKAGE = {"data", "output_dir", "experiment_name", "timestamp", "relative_model_dir", "load_dir", "scale_factor",
           "method_name_dir"}
EVAL = {"steps_per_eval_batch", "steps_per_eval_image", "steps_per_eval_all_images"}
EXPORT = {"v2_record_dir", "v2_max_iters", "v2_snapshots", "v2_lr_log_every"}
MISSING = "<absent>"


def flatten(obj, prefix="", out=None):
    out = {} if out is None else out
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            flatten(getattr(obj, f.name), prefix + f.name + ".", out)
    elif isinstance(obj, dict):
        for k in sorted(obj, key=str):
            flatten(obj[k], prefix + str(k) + ".", out)
    else:
        out[prefix[:-1]] = repr(obj) if not isinstance(obj, (int, float, str, bool, type(None))) else obj
    return out


def classify(key: str, ref, new, cam_off: bool = False) -> str:
    leaf = key.split(".")[-1]
    if cam_off and ref == MISSING and key.startswith("optimizers.camera_opt"):
        return "inactive"
    if leaf in PACKAGE:
        return "package"
    if leaf in EVAL:
        return "eval"
    if leaf in EXPORT:
        return "export"
    if ref == MISSING and new in (False, 0, 0.0, None, "", "off", "none", "both", "'both'"):
        return "added"
    return "other"


def build_v3_config(method: str, pkg_train: Path, k: int, max_iters: int = 30000):
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion

    from robust3dgs.v3 import package as PK
    from robust3dgs.v3 import train_v3 as TV

    m = TV.load_methods()[method]
    _, s = PK.load_norm_cell(pkg_train / "norm_cell.json")
    rid = "config_diff_%s" % method
    cmd = TV.ns_command(Path("/nonexistent/run"), rid, pkg_train, s, k, m, max_iters, 100)
    i = cmd.index(TV.NS_METHOD)
    return tyro.cli(AnnotatedBaseConfigUnion, args=cmd[i:]), cmd


def main(argv=None) -> int:
    import yaml

    from robust3dgs.v3 import proto as PR
    from robust3dgs.wp2 import protocol as P

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--method", required=True)
    ap.add_argument("--pkg", required=True, type=Path)
    ap.add_argument("--k", type=int, required=True)
    ap.add_argument("--reference", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    P.register_method_env()
    try:
        from robust3dgs.compat import allow_nerfstudio_checkpoint_globals
        allow_nerfstudio_checkpoint_globals()
    except Exception:
        pass
    new, cmd = build_v3_config(a.method, a.pkg, a.k)
    ref = yaml.load(a.reference.read_text(), Loader=yaml.Loader)
    fn, fr = flatten(new), flatten(ref)
    cam_off = str(new.pipeline.model.camera_optimizer.mode) == "off"
    rows = []
    for key in sorted(set(fn) | set(fr)):
        nv, rv = fn.get(key, MISSING), fr.get(key, MISSING)
        if nv != rv:
            rows.append({"key": key, "reference": rv, "v3": nv, "class": classify(key, rv, nv, cam_off)})
    other = [r for r in rows if r["class"] == "other"]
    doc = {"method": a.method, "reference": str(a.reference), "reference_sha256": PR.sha256_file(a.reference),
           "package": str(a.pkg), "k": a.k, "command": cmd, "n_leaves_v3": len(fn), "n_leaves_reference": len(fr),
           "n_diff": len(rows), "by_class": {c: [r["key"] for r in rows if r["class"] == c]
                                             for c in ("package", "eval", "export", "added", "inactive", "other")},
           "camera_optimizer_off": cam_off,
           "diff": rows, "pass": not other}
    PR.write_json(a.out, doc)
    for r in rows:
        print("%-8s %-70s ref=%r v3=%r" % (r["class"], r["key"], r["reference"], r["v3"]))
    print("config diff %s vs %s: %d leaves differ, other %d -> %s" % (a.method, a.reference.name, len(rows), len(other),
                                                                     "PASS" if not other else "FAIL"))
    return 0 if not other else 1


if __name__ == "__main__":
    sys.exit(main())
