"""Thin wrapper around ``ns-train`` that also records in-process cost.

    python -m robust3dgs.adapters.ns_train --r3dgs-cost-file <json> <ns-train arguments...>

Runs Nerfstudio's normal training entry point in this process and, on exit,
writes the peak GPU memory PyTorch allocated plus wall-clock time.  Works for
every Nerfstudio-based method in whichever environment it is installed.
"""
from __future__ import annotations

import atexit
import json
import sys
import time


def main() -> None:
    cost_file = None
    argv = sys.argv[1:]
    if argv and argv[0] == "--r3dgs-cost-file":
        cost_file, argv = argv[1], argv[2:]
    sys.argv = ["ns-train"] + argv
    start = time.time()

    def dump() -> None:
        if not cost_file:
            return
        try:
            import torch

            peak = torch.cuda.max_memory_allocated() / 2**20 if torch.cuda.is_available() else None
            reserved = torch.cuda.max_memory_reserved() / 2**20 if torch.cuda.is_available() else None
        except Exception:
            peak = reserved = None
        with open(cost_file, "w") as fh:
            json.dump({"peak_gpu_mem_allocated_mb": peak, "peak_gpu_mem_reserved_mb": reserved,
                       "process_time_s": time.time() - start}, fh)

    atexit.register(dump)
    from nerfstudio.scripts.train import entrypoint

    entrypoint()


if __name__ == "__main__":
    main()
