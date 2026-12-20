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
s13 (2026-12-07, plan revision V2 §6, §8) adds, with open/extract unchanged:
  python scripts/open_test.py open-v2 [--ws W]       write outputs/test_opened_v2.json (time, manifest_v2.lock sha256,
                                                     calibration sha256); refuses unless the coarse test is open,
                                                     manifest_v2.lock.json exists and still matches the calibration, its
                                                     lock, val_frozen_v2.json and manifest.lock.json; exactly once
  python scripts/open_test.py extract-v2 [--ws W]    for every ok run of manifest_v2.lock.json on THIS host: read the test
                                                     metrics through v2_runs.read_sealed_bytes (refuses for a V2 run before
                                                     test_opened_v2.json), check the sha256 against manifest_v2, write
                                                     outputs/test_opened_v2/<run_id>__a<N>.json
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


def cmd_open_v2(a):
    """plan revision V2 §6 step 4"""
    ws = a.ws
    lp, tp = RS.outp(ws, V.MANIFEST_V2_LOCK), RS.outp(ws, V.TEST_OPENED_V2)
    if not R.test_is_open(ws):
        raise SystemExit("REFUSED: the coarse test is not open (V2 opens after it)")
    if not os.path.exists(lp):
        raise SystemExit("REFUSED: %s missing" % V.MANIFEST_V2_LOCK)
    if os.path.exists(tp):
        raise SystemExit("REFUSED: %s exists" % V.TEST_OPENED_V2)
    man = V.read_json(lp)
    cal = RS.load_calibration(ws)
    if man.get("calibration_sha256") != cal["_sha256"] or \
            man.get("calibration_lock_sha256") != V.sha256_file(RS.cal_paths(ws)[1]) or \
            man.get("val_frozen_v2_sha256") != V.sha256_file(RS.outp(ws, V.VAL_FROZEN_V2)) or \
            man.get("manifest_lock_sha256") != V.sha256_file(RS.outp(ws, "manifest.lock.json")):
        raise SystemExit("REFUSED: calibration, its lock, val_frozen_v2 or manifest.lock changed since the V2 lock")
    rec = {"time": V.now_iso(), "time_ns": time.time_ns(), "manifest_v2_lock_sha256": V.sha256_file(lp),
           "calibration_sha256": cal["_sha256"], "host": V.host(), "rule": "plan revision V2 §6 step 4"}
    if not (isinstance(man.get("created_ns"), int) and man["created_ns"] < rec["time_ns"]):
        raise SystemExit("REFUSED: V2 lock time is not strictly before now")
    try:                                                 # atomic exclusive creation: opened exactly once
        fd = os.open(tp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
    except FileExistsError:
        raise SystemExit("REFUSED: %s exists" % V.TEST_OPENED_V2)
    with os.fdopen(fd, "w") as f:
        json.dump(V._jsonable(rec), f, indent=1)
        f.write("\n")
    print("V2 TEST OPENED")


def cmd_extract_v2(a):
    """plan revision V2 §6 step 4: copies of the V2 runs' test metrics, checked against manifest_v2.lock.json"""
    ws = a.ws
    if not R.test_is_open_v2(ws):
        raise SystemExit("REFUSED: V2 test not opened")
    man = V.read_json(RS.outp(ws, V.MANIFEST_V2_LOCK))
    try:
        host = R.host_key(ws) if ws else R.host_key()
    except RuntimeError:                                  # not a host workspace: only the offline tests may go on
        if os.environ.get("WP2R_SYNTHETIC_WS") != "1":
            raise
        host = None
    od = RS.outp(ws, V.TEST_OPENED_V2_DIR)
    os.makedirs(od, exist_ok=True)
    n, bad = 0, []
    for r in man["runs"]:
        if r["status"] != "ok" or (host is not None and r.get("host") != host):
            continue
        spec = R.parse_run_id(r["run_id"])
        if not R.is_v2_spec(spec):
            raise SystemExit("REFUSED: %s in manifest_v2 is not a V2 run" % r["run_id"])
        rdir = R.run_dir(spec, r["attempt"], ws)
        name = "test_metrics.json"
        b = R.read_sealed_bytes(rdir, name, ws)
        want = (r.get("sealed_sha256") or {}).get(R.TEST_METRICS_KEY)
        if V.sha256_bytes(b) != want:
            bad.append(r["run_id"])
            continue
        out = os.path.join(od, "%s__a%d.json" % (r["run_id"], r["attempt"]))
        if os.path.exists(out):                          # resumable: an existing copy must equal the locked hash
            if V.sha256_file(out) != want:
                raise SystemExit("REFUSED: %s exists and differs from manifest_v2" % out)
            n += 1
            continue
        tmp = out + ".tmp_%d" % os.getpid()
        with open(tmp, "wb") as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, out)
        except FileExistsError:
            os.remove(tmp)
            if V.sha256_file(out) != want:
                raise SystemExit("REFUSED: %s exists and differs from manifest_v2" % out)
        else:
            os.remove(tmp)
        n += 1
    print("extracted %d V2 test metric files on %s; sha256 mismatches: %s" % (n, host, bad))
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("open", "extract", "open-v2", "extract-v2"):
        p = sub.add_parser(n)
        p.add_argument("--ws")
    a = ap.parse_args()
    {"open": cmd_open, "extract": cmd_extract, "open-v2": cmd_open_v2, "extract-v2": cmd_extract_v2}[a.cmd](a)


if __name__ == "__main__":
    main()
