#!/usr/bin/env python
# WP2 v2 (s04, 2026-12-02) copy of the audited pilot file /home/ryan/ws/vamr/wp2/scripts/ns_runpy.py
# (sha256 477e66693cf96626e3f079d3fc92410f79bdcf0c3e6b43bba65557e4d25c335c, itself a copy of WP1/nerfstudio-reproduce ns_runpy.py). Changes: the
# guard is v2_runs.require_ws_and_devnull (cwd = wp2v2 workspace, stdin /dev/null) instead of the pilot's collect_run; only
# ns-train is allowed (no ns-eval in WP2 v2, plan §6.8). Everything else is unchanged.
"""Run a nerfstudio console entry point (ns-train / ns-eval) unchanged, in-process, and record
PyTorch's CUDA allocator peaks when it finishes (also on exception/OOM).
Adapted (copied, then changed) from /home/ryan/ws/vamr/3dgs/scripts/gs_runpy.py; that file is not touched.

Usage: python scripts/ns_runpy.py --stats OUT.json -- ns-train <args...>
       python scripts/ns_runpy.py --stats OUT.json -- ns-eval  <args...>

`ns-train` is the console script for nerfstudio.scripts.train:entrypoint, `ns-eval` for
nerfstudio.scripts.eval:entrypoint (pyproject.toml). The generated console script does
`from <module> import entrypoint; sys.exit(entrypoint())` with sys.argv = [<script>, args...]; we do exactly
that (sys.argv[0] = the console-script name). Nothing in nerfstudio is modified or monkey-patched.
Refuses to start unless cwd = workspace root (config.yml stores relative paths) and stdin = /dev/null.
torch.cuda.max_memory_allocated/reserved are process-lifetime peaks (never reset here): they cover the whole
stage including nerfstudio's in-training evaluations. They exclude the CUDA context and non-PyTorch
allocations (gsplat uses the torch allocator); nvidia-smi sampling (done by the caller) measures the whole device.
On an exception the Trainer.train frame's local `step` is read from the traceback (read-only introspection).
Note: with one device nerfstudio's launch() catches KeyboardInterrupt itself and returns normally; the
collector detects that from the missing "Training Finished" banner / final checkpoint.
"""
import argparse
import importlib
import json
import os
import sys
import time
import traceback

ENTRY = {"ns-train": "nerfstudio.scripts.train"}


def failing_step(tb):
    it = None
    while tb is not None:
        f = tb.tb_frame
        if f.f_code.co_name == "train" and "step" in f.f_locals and "self" in f.f_locals:
            try:
                it = int(f.f_locals["step"])
            except Exception:
                pass
        tb = tb.tb_next
    return it


def torch_stats():
    import torch
    if not (torch.cuda.is_available() and torch.cuda.is_initialized()):
        return None
    ms = torch.cuda.memory_stats()
    t = {
        "device": torch.cuda.get_device_name(0),
        "max_memory_allocated_bytes": torch.cuda.max_memory_allocated(),
        "max_memory_reserved_bytes": torch.cuda.max_memory_reserved(),
        "memory_allocated_at_exit_bytes": torch.cuda.memory_allocated(),
        "memory_reserved_at_exit_bytes": torch.cuda.memory_reserved(),
        "num_alloc_retries": ms.get("num_alloc_retries"),
        "num_ooms": ms.get("num_ooms"),
    }
    for k in ("max_memory_allocated", "max_memory_reserved"):
        t[k + "_MiB"] = round(t[k + "_bytes"] / 2 ** 20, 1)
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", required=True, help="where to write the torch memory JSON")
    ap.add_argument("cmd", nargs=argparse.REMAINDER, help="-- ns-train|ns-eval <args...>")
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd or cmd[0] not in ENTRY:
        ap.error("command must be one of %s" % sorted(ENTRY))
    stats_path = os.path.abspath(a.stats)
    module = ENTRY[cmd[0]]
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import v2_runs as vr                # guard only; no side effects
    vr.require_ws_and_devnull()
    for m in ("v2_runs", "v2_common"):
        sys.modules.pop(m, None)
    sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here]   # console script has no scripts/ on path
    sys.argv = list(cmd)

    rec = {"entry": cmd[0], "module": module, "argv": sys.argv[:], "cwd": os.getcwd(), "start_epoch": time.time()}
    status, exit_code, exc_text, reraise = "ok", 0, None, None
    try:
        rc = importlib.import_module(module).entrypoint()
        if rc not in (None, 0):
            raise SystemExit(rc)
    except SystemExit as e:
        code = e.code
        if code is None:
            exit_code = 0
        elif isinstance(code, int):
            exit_code = code
        else:
            exit_code, exc_text = 1, str(code)
        status = "ok" if exit_code == 0 else "sys_exit"
    except KeyboardInterrupt as e:
        status, exit_code, reraise = "interrupted", 130, e
    except BaseException as e:                  # includes torch.cuda.OutOfMemoryError
        status, exit_code = "exception", 1
        exc_text = "".join(traceback.format_exception(type(e), e, e.__traceback__))
        rec["is_oom"] = "out of memory" in str(e).lower() or type(e).__name__ == "OutOfMemoryError"
        rec["failing_step"] = failing_step(e.__traceback__)
    finally:
        rec.update(end_epoch=time.time(), status=status, exit_code=exit_code, exception=exc_text)
        try:
            rec["torch"] = torch_stats()
        except Exception as e:                  # never mask the stage's own result
            rec["torch"], rec["torch_error"] = None, repr(e)
        os.makedirs(os.path.dirname(stats_path), exist_ok=True)
        with open(stats_path, "w") as f:
            json.dump(rec, f, indent=2)
        if exc_text:
            sys.stderr.write(exc_text.rstrip("\n") + "\n")
        sys.stderr.write("[ns_runpy] %s status=%s exit=%d step=%s torch=%s\n" % (
            cmd[0], status, exit_code, rec.get("failing_step"),
            {k: v for k, v in (rec.get("torch") or {}).items() if k.endswith("MiB")}))
        sys.stderr.flush()
    if reraise is not None:
        raise reraise
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
