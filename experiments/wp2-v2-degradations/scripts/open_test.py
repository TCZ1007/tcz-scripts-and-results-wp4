#!/usr/bin/env python
"""WP2 v2 test opening (EXPERIMENT_PLAN §6.8, s11; s04, 2026-12-02). CPU only. The ONLY script that reads sealed/.
  python scripts/open_test.py open [--ws W]          write outputs/test_opened.json (time, manifest.lock sha256,
                                                     calibration sha256); refuses unless manifest.lock.json exists and
                                                     the calibration lock still matches
  python scripts/open_test.py extract [--ws W]       for every ok run of the manifest whose sealed/ is on THIS host: read
                                                     sealed/test_metrics.json through v2_runs.read_sealed_bytes (refuses
                                                     before test_opened.json), check its sha256 against the manifest, write
                                                     outputs/test_opened/<run_id>__a<N>.json (the copies s04_60_report reads)
Timestamps manifest.lock < test_opened < any test result file are checked in s11.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402


def cmd_open(a):
    ws = a.ws
    lp, tp = RS.outp(ws, "manifest.lock.json"), RS.outp(ws, "test_opened.json")
    if not os.path.exists(lp):
        raise SystemExit("REFUSED: manifest.lock.json missing")
    if os.path.exists(tp):
        raise SystemExit("REFUSED: test_opened.json exists")
    man = V.read_json(lp)
    cal = RS.load_calibration(ws)
    if man["calibration_sha256"] != cal["_sha256"] or man["val_frozen_sha256"] != V.sha256_file(RS.outp(ws, "val_frozen.json")) \
            or man["calibration_lock_sha256"] != V.sha256_file(RS.cal_paths(ws)[1]):
        raise SystemExit("REFUSED: calibration, its lock or val_frozen changed since the manifest lock")
    rec = {"time": V.now_iso(), "time_ns": time.time_ns(), "manifest_lock_sha256": V.sha256_file(lp),
           "calibration_sha256": cal["_sha256"], "host": V.host()}
    if not (isinstance(man.get("created_ns"), int) and man["created_ns"] < rec["time_ns"]):
        raise SystemExit("REFUSED: manifest lock time is not strictly before now")
    try:                                                 # atomic exclusive creation: the test is opened exactly once
        fd = os.open(tp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
    except FileExistsError:
        raise SystemExit("REFUSED: test_opened.json exists")
    with os.fdopen(fd, "w") as f:
        json.dump(V._jsonable(rec), f, indent=1)
        f.write("\n")
    print("TEST OPENED")


def cmd_extract(a):
    ws = a.ws
    if not R.test_is_open(ws):
        raise SystemExit("REFUSED: test not opened")
    man = V.read_json(RS.outp(ws, "manifest.lock.json"))
    host = R.host_key(ws) if ws else R.host_key()
    od = RS.outp(ws, "test_opened")
    os.makedirs(od, exist_ok=True)
    n, bad = 0, []
    for r in man["runs"]:
        if r["status"] != "ok" or r.get("host") != host:
            continue
        spec = R.parse_run_id(r["run_id"])
        rdir = R.run_dir(spec, r["attempt"], ws)
        name = "test_metrics.json"
        b = R.read_sealed_bytes(rdir, name, ws)
        want = (r.get("sealed_sha256") or {}).get(os.path.join(R.SEALED, name))
        if V.sha256_bytes(b) != want:
            bad.append(r["run_id"])
            continue
        out = os.path.join(od, "%s__a%d.json" % (r["run_id"], r["attempt"]))
        if os.path.exists(out):                          # resumable: an existing copy must equal the locked hash
            if V.sha256_file(out) != want:
                raise SystemExit("REFUSED: %s exists and differs from the manifest" % out)
            n += 1
            continue
        tmp = out + ".tmp_%d" % os.getpid()               # atomic: a crash never leaves a partial copy under the name
        with open(tmp, "wb") as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, out)                             # exclusive: fails if another extraction created it meanwhile
        except FileExistsError:
            os.remove(tmp)
            if V.sha256_file(out) != want:
                raise SystemExit("REFUSED: %s exists and differs from the manifest" % out)
        else:
            os.remove(tmp)
        n += 1
    print("extracted %d test metric files on %s; sha256 mismatches: %s" % (n, host, bad))
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("open", "extract"):
        p = sub.add_parser(n)
        p.add_argument("--ws")
    a = ap.parse_args()
    {"open": cmd_open, "extract": cmd_extract}[a.cmd](a)


if __name__ == "__main__":
    main()
