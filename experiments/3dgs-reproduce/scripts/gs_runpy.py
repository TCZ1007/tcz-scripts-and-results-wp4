#!/usr/bin/env python
"""Run an official 3DGS entry point (train.py / render.py / metrics.py) unchanged, in-process via
runpy, and record PyTorch's CUDA allocator peaks when it finishes (also on exception/OOM).

Usage: python scripts/gs_runpy.py --stats OUT.json [--repo DIR] -- train.py <official args...>

Nothing in the official code is modified or monkey-patched. The script runs as __main__ with
cwd = repo root, sys.argv / sys.path[0] / __file__ as `python train.py <args>` from the repo root
would set them (the wrapper's own directory is removed from sys.path).
torch.cuda.max_memory_allocated/reserved are process-lifetime peaks (never reset here), so they cover
the whole stage including the 7k/30k test evaluations. They exclude the CUDA context and non-PyTorch
allocations; nvidia-smi sampling (done by the caller) measures whole-device usage.
On an exception the official `training` frame's local `iteration` is read from the traceback
(read-only introspection) so an OOM is attributed to the exact iteration.
"""
import argparse
import json
import os
import runpy
import sys
import time
import traceback

DEFAULT_REPO = "/home/ryan/ws/vamr/3dgs/gaussian-splatting"


def failing_iteration(tb):
    it = None
    while tb is not None:
        f = tb.tb_frame
        if f.f_code.co_name == "training" and "iteration" in f.f_locals:
            try:
                it = int(f.f_locals["iteration"])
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
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("cmd", nargs=argparse.REMAINDER, help="-- <script.py> <args...>")
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        ap.error("missing script after --")
    stats_path = os.path.abspath(a.stats)
    repo = os.path.abspath(a.repo)

    os.chdir(repo)
    sys.path[0] = repo                  # replaces the wrapper dir; what `python train.py` sets
    sys.argv = [cmd[0]] + cmd[1:]

    rec = {"script": cmd[0], "argv": sys.argv[:], "cwd": repo, "start_epoch": time.time()}
    status, exit_code, exc_text, reraise = "ok", 0, None, None
    real_stdout = sys.stdout                  # train.py's safe_state() replaces sys.stdout
    try:
        runpy.run_path(cmd[0], run_name="__main__")
    except SystemExit as e:
        code = e.code
        if code is None:
            exit_code = 0
        elif isinstance(code, int):
            exit_code = code
        else:                                   # sys.exit("message"): python prints it, exit 1
            exit_code, exc_text = 1, str(code)
        status = "ok" if exit_code == 0 else "sys_exit"
    except KeyboardInterrupt as e:
        status, exit_code, reraise = "interrupted", 130, e
    except Exception as e:                      # includes CUDA OOM (RuntimeError in torch 1.12)
        status, exit_code = "exception", 1
        exc_text = "".join(traceback.format_exception(type(e), e, e.__traceback__))
        rec["is_oom"] = "out of memory" in str(e).lower()
        rec["failing_iteration"] = failing_iteration(e.__traceback__)
    finally:
        rec.update(end_epoch=time.time(), status=status, exit_code=exit_code, exception=exc_text)
        try:
            rec["torch"] = torch_stats()
        except Exception as e:                  # never mask the stage's own result
            rec["torch"], rec["torch_error"] = None, repr(e)
        os.makedirs(os.path.dirname(stats_path), exist_ok=True)
        with open(stats_path, "w") as f:
            json.dump(rec, f, indent=2)
        sys.stdout = real_stdout
        if exc_text:
            sys.stderr.write(exc_text.rstrip("\n") + "\n")
        sys.stderr.write("[gs_runpy] %s status=%s exit=%d iter=%s torch=%s\n" % (
            cmd[0], status, exit_code, rec.get("failing_iteration"),
            {k: v for k, v in (rec.get("torch") or {}).items() if k.endswith("MiB")}))
        sys.stderr.flush()
    if reraise is not None:
        raise reraise
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
