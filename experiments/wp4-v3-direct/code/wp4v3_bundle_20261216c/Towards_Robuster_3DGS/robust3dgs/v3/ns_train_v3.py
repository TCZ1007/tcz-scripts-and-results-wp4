"""ns-train for WP4 v3 runs (P-map, inside the sandbox): v2's in-process launcher plus the v3 record patches.

    python -m robust3dgs.v3.ns_train_v3 --r3dgs-cost-file <json> [--lock-first-frame] <ns-train arguments...>

* N11: the v2 recorder's export list (``robust3dgs.v2.record.export_points``, looked up at recorder construction) is
  replaced by ``proto.export_points_v3`` = round({0, .01, .05, .1, .3, 1} x run length): after 0, 300, 1500, 3000, 9000,
  30000 completed iterations for a full run.
* N12 (``--lock-first-frame``, method cl only): ``robust3dgs.v3.lock.install()`` before the model is built.
* cost: as ``robust3dgs.adapters.ns_train`` (peak GPU memory allocated / reserved, process wall time) at exit.
Then Nerfstudio's normal ``ns-train`` entry point runs in this process.
"""
from __future__ import annotations

import atexit
import json
import sys
import time


def main() -> None:
    argv = sys.argv[1:]
    cost_file, lock = None, False
    while argv and argv[0] in ("--r3dgs-cost-file", "--lock-first-frame"):
        if argv[0] == "--r3dgs-cost-file":
            cost_file, argv = argv[1], argv[2:]
        else:
            lock, argv = True, argv[1:]
    start = time.time()

    from robust3dgs.v2 import record as R
    from robust3dgs.v3 import proto as PR

    R.export_points = PR.export_points_v3
    if lock:
        from robust3dgs.v3 import lock as L

        L.install()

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
                       "process_time_s": time.time() - start, "v3_exports": "proto.export_points_v3",
                       "lock_first_frame": lock}, fh)

    atexit.register(dump)
    sys.argv = ["ns-train"] + argv
    from nerfstudio.scripts.train import entrypoint

    entrypoint()


if __name__ == "__main__":
    main()
