"""Negative-control probe (N1): try to open one path for reading inside the sandbox.

    python -m robust3dgs.v3.probe_open <path>

Exit 0 if the open failed with ENOENT / EACCES / ENOTDIR / ELOOP (the path is not readable: required), 1 if it opened
(isolation broken), 2 on any other error."""
from __future__ import annotations

import errno
import sys


def main(argv=None) -> int:
    path = (argv or sys.argv[1:])[0]
    try:
        with open(path, "rb") as fh:
            fh.read(16)
    except OSError as e:
        ok = e.errno in (errno.ENOENT, errno.EACCES, errno.ENOTDIR, errno.ELOOP)
        print("probe %s: %s (%s)" % (path, errno.errorcode.get(e.errno, e.errno), "not readable" if ok else "other error"))
        return 0 if ok else 2
    print("probe %s: OPENED" % path)
    return 1


if __name__ == "__main__":
    sys.exit(main())
