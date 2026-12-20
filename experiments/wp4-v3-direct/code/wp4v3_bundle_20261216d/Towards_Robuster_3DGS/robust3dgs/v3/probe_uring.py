"""Negative control (N1, unsupported I/O): inside the sandbox, call io_uring_setup (the start of any io_uring file access,
which a pathname trace would not show).

    python -m robust3dgs.v3.probe_uring

The sandbox traces io_uring_setup / io_uring_enter / io_uring_register (and open_by_handle_at, recvmsg, recvmmsg) and the
checker FAILs on any of them.  Exit 0 once the call was attempted (whatever its result, printed), 2 if it could not be made."""
from __future__ import annotations

import ctypes
import json
import sys

SYS_IO_URING_SETUP = 425             # x86_64


def main() -> int:
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        params = ctypes.create_string_buffer(120)
        r = libc.syscall(SYS_IO_URING_SETUP, 4, params)
        print(json.dumps({"io_uring_setup": int(r), "errno": ctypes.get_errno()}))
        return 0
    except Exception as e:                                         # noqa: BLE001
        print("probe_uring: %r" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
