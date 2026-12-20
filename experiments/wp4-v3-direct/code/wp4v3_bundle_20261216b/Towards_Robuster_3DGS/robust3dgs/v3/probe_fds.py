"""Negative control (N1, descriptors): inside the sandbox, list this process's open descriptors and read stdin.

    python -m robust3dgs.v3.probe_fds

Exit 0 if the only descriptors are 0 (/dev/null), 1 and 2 (pipes) -- apart from the descriptor of /proc/self/fd opened
for the listing and at most one transient duplicate made by the listing itself (closed again before readlink: ENOENT,
recorded) -- and stdin reads as empty; 1 if any other descriptor is inherited (e.g. the strace log or a host file)
or stdin delivers data.  Prints the descriptor table (JSON) to stdout."""
from __future__ import annotations

import errno
import json
import os
import sys


def main() -> int:
    d = os.open("/proc/self/fd", os.O_RDONLY | os.O_DIRECTORY)
    table, transient = {}, []
    for n in os.listdir(d):
        fd = int(n)
        if fd == d:
            continue
        try:
            table[fd] = os.readlink("/proc/self/fd/%d" % fd)
        except OSError as e:
            if e.errno == errno.ENOENT:
                transient.append(fd)                       # the listing's own duplicate, already closed
            else:
                table[fd] = "error %s" % e.errno
    os.close(d)
    data = os.read(0, 1)
    ok = (sorted(table) == [0, 1, 2] and table[0] == "/dev/null" and table[1].startswith("pipe:")
          and table[2].startswith("pipe:") and data == b"" and len(transient) <= 1)
    print(json.dumps({"fds": table, "transient_closed": transient, "stdin_bytes": len(data), "ok": ok}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
