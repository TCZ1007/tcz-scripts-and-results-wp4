#!/usr/bin/env python
"""wp2-replica s03 (DECISIONS O9; new file): on va, verify the relayed Replica source files against tool's s01 extraction
manifest (logs/data/s01_extract_manifest_tool.txt, a byte copy of tool's logs/data/s01_extract_manifest.txt, relayed too).
  python scripts/s03_13_verify_sources.py      -> logs/data/s03_sources_verify.json; exit 0 iff all pass
Pass: the manifest copy has the s01 C-sorted sha256; data/raw/Replica holds exactly cam_params.json, and per scene
traj.txt + results/frame%06d.jpg + results/depth%06d.png of the selected raw frames n = 0, 10, ..., 1990 (803 files);
every file's sha256 and size equal its manifest line; every file is read-only. CPU only, standard library + v2_common.
"""
import hashlib
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v2_common as V  # noqa: E402

MAN = os.path.join(V.LOGS_DATA, "s01_extract_manifest_tool.txt")
MAN_CSORT_SHA256 = "2e72325d788c66fc9abb928534a035c43c3ddd0c8c22df0c89be497b69f4d7e1"   # s01 report (tool)


def main():
    lines = [l for l in open(MAN, "rb").read().split(b"\n") if l]
    csort = hashlib.sha256(b"".join(x + b"\n" for x in sorted(lines, key=lambda l: (l.split(None, 2)[2], l)))).hexdigest()
    man = {}
    for l in lines:
        sha, size, path = l.decode().split(None, 2)
        man[path[2:] if path.startswith("./") else path] = (sha, int(size))      # "Replica/..."
    want = ["Replica/cam_params.json"]
    for s in V.SCENES:
        want.append("Replica/%s/traj.txt" % s)
        for n in range(0, V.REPLICA_N_RAW, V.REPLICA_STEP):
            want += ["Replica/%s/results/frame%06d.jpg" % (s, n), "Replica/%s/results/depth%06d.png" % (s, n)]
    root = os.path.join(V.DATA, "raw")
    have = sorted(os.path.relpath(os.path.join(dp, f), root) for dp, _, fs in os.walk(root) for f in fs)
    bad, writable = [], []
    for p in want:
        fp = os.path.join(root, p)
        if not os.path.exists(fp) or p not in man or V.sha256_file(fp) != man[p][0] or os.path.getsize(fp) != man[p][1]:
            bad.append(p)
        elif os.stat(fp).st_mode & 0o222:
            writable.append(p)
    extra = sorted(set(have) - set(want))
    ok = csort == MAN_CSORT_SHA256 and not bad and not writable and not extra and len(want) == 803
    rec = {"rule": "O9: relayed source files = tool's s01 extraction (sha256 + size), exactly the selected set, read-only",
           "manifest": os.path.relpath(MAN, V.WS), "manifest_csort_sha256": csort, "expected_csort_sha256": MAN_CSORT_SHA256,
           "n_expected": len(want), "n_present": len(have), "bad": bad[:20], "n_bad": len(bad), "writable": writable[:20],
           "extra": extra[:20], "ok": ok, "host": V.host(), "created": V.now_iso()}
    V.write_json(os.path.join(V.LOGS_DATA, "s03_sources_verify.json"), rec)
    print("sources: ok=%s expected %d present %d bad %d writable %d extra %d manifest csort ok %s" % (
        ok, len(want), len(have), len(bad), len(writable), len(extra), csort == MAN_CSORT_SHA256))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
