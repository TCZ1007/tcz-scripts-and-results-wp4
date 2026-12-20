"""Command line: python -m robust3dgs.degrade <clean_dir> --ops '<json list>' [--seed 0] [--name NAME]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from robust3dgs.degrade import available_ops, build_degraded_dataset


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate a degraded copy of a clean dataset.")
    ap.add_argument("clean_dir")
    ap.add_argument("--ops", required=True, help=f"JSON list of ops; types: {available_ops()}")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--name", default=None)
    ap.add_argument("--root", default=".")
    ap.add_argument("--overwrite", action="store_true")
    a = ap.parse_args()
    ops = json.loads(a.ops)
    name = a.name or "+".join(f"{o['type']}{'_s' + str(o['severity']) if 'severity' in o else ''}" for o in ops)
    out = build_degraded_dataset(Path(a.clean_dir).resolve(), {"name": name, "ops": ops}, a.seed, Path(a.root), overwrite=a.overwrite)
    m = json.loads((out / "manifest.json").read_text())
    print(out)
    print(json.dumps({"ops": m["ops"], "pose_error_summary": m["pose_error_summary"]}, indent=1))


if __name__ == "__main__":
    main()
