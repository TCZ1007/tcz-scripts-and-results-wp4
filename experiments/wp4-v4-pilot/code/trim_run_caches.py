#!/usr/bin/env python3
"""Remove the per-run `.cache` folders of finished trainings (about 400 MB each; added 2026-12-23 after F:, the host drive
of the WSL disk, ran full).  The training sandbox stages these inside the run folder: a copy of the verified AlexNet hub
checkpoint (LPIPS), the NVIDIA shader cache, fontconfig and matplotlib caches.  Nothing reads them after the training: the
host-side scorers use ~/.cache/torch, and the delivery check covers slim.ckpt, cameras_final.npz and the package only.

A run is touched only when run_meta.json says ok (written last by the trainer) and its `.cache` holds nothing but the four
known kinds; anything else is listed and left alone.  Records, checkpoints, access logs and scores are never touched.

    python3 trim_run_caches.py [--only <run name>] [--dry-run] [--loop <minutes>]
"""
import argparse
import json
import shutil
import time
from pathlib import Path

OUT = Path.home() / "wp4v4p" / "outputs"
KNOWN = {"torch", "nv", "fontconfig", "mpl"}
ALEX = ("alexnet-owt-7be5be79.pth", 244408911)


def problem(cache: Path):
    if cache.is_symlink():
        return "is a link"
    extra = {p.name for p in cache.iterdir()} - KNOWN
    if extra:
        return "unknown entries %s" % sorted(extra)
    for f in (cache / "torch").rglob("*"):
        if f.is_file() and (f.name, f.stat().st_size) != ALEX:
            return "unknown torch file %s" % f.name
    return None


def sweep(only, dry: bool) -> None:
    n = skipped = 0
    for cache in sorted(OUT.glob("fr*/runs/*/.cache")):
        rd = cache.parent
        if only and rd.name != only:
            continue
        try:
            ok = json.load(open(rd / "run_meta.json")).get("ok") is True
        except (OSError, ValueError):
            ok = False
        if not ok:                                             # still training, or an incomplete run
            continue
        why = problem(cache)
        if why:
            skipped += 1
            print("%s left alone: %s %s" % (time.strftime("%FT%T"), rd.name, why), flush=True)
            continue
        if not dry:
            shutil.rmtree(cache)
        n += 1
    if n or skipped:
        print("%s %s %d run caches, %d left alone" % (time.strftime("%FT%T"), "would remove" if dry else "removed", n, skipped),
              flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--loop", type=int, default=0, help="repeat every this many minutes")
    a = ap.parse_args()
    while True:
        sweep(a.only, a.dry_run)
        if not a.loop:
            return
        time.sleep(60 * a.loop)


if __name__ == "__main__":
    main()
