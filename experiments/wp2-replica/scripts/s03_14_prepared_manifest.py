#!/usr/bin/env python
"""wp2-replica s03 (DECISIONS O9; new file): manifest of the prepared scene folders, to show that va's re-run of
s03_10_prepare_replica.py on the relayed sources equals tool's products.
  python scripts/s03_14_prepared_manifest.py write              -> logs/data/s03_prepared_manifest_<host>.json
  python scripts/s03_14_prepared_manifest.py compare A.json B.json   exit 0 iff equal -> logs/data/s03_prepared_compare.json
Per scene: sha256 of every file under frames/ and raw_tum/ (path-sorted, LC_ALL=C order = Python byte order of ASCII
paths); split.json, views.json, prepare.json as canonical JSON after dropping the keys created / host / scripts_sha256 /
split_lock_sha256 (time and host only; the same keys s03_12_prepare_determinism.sh drops); sha256 of SPLIT_v2.txt; the
split.lock.json entry of SPLIT_v2.txt. CPU only.
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v2_common as V  # noqa: E402

DROP = {"created", "host", "scripts_sha256", "split_lock_sha256"}


def norm(o):
    if isinstance(o, dict):
        return {k: norm(v) for k, v in o.items() if k not in DROP}
    if isinstance(o, list):
        return [norm(x) for x in o]
    return o


def manifest():
    out = {"rule": __doc__.split("\n")[0], "scenes": {}}
    for s in V.SCENES:
        A = V.scene_dir(s)
        r = {}
        for sub in ("frames", "raw_tum"):
            files = sorted(os.path.relpath(os.path.join(dp, f), A) for dp, _, fs in os.walk(os.path.join(A, sub)) for f in fs)
            r[sub] = [[p, V.sha256_file(os.path.join(A, p))] for p in files]
        for f in ("split.json", "views.json", "prepare.json"):
            r[f] = hashlib.sha256(V.canon_json(norm(V.read_json(os.path.join(A, f)))).encode()).hexdigest()
        r["SPLIT_v2.txt"] = V.sha256_file(os.path.join(A, "SPLIT_v2.txt"))
        r["split.lock.json:SPLIT_v2.txt"] = V.read_json(os.path.join(A, "split.lock.json"))["files"].get("SPLIT_v2.txt")
        out["scenes"][s] = r
    return out


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "write":
        m = manifest()
        m.update(host=V.host(), created=V.now_iso())
        p = os.path.join(V.LOGS_DATA, "s03_prepared_manifest_%s.json" % V.host())
        V.write_json(p, m)
        print("wrote %s (%s)" % (p, {s: {k: (len(v) if isinstance(v, list) else v[:12]) for k, v in r.items()}
                                     for s, r in m["scenes"].items()}))
        return 0
    if len(sys.argv) == 4 and sys.argv[1] == "compare":
        a, b = V.read_json(sys.argv[2]), V.read_json(sys.argv[3])
        res = {"a": sys.argv[2], "b": sys.argv[3], "a_host": a.get("host"), "b_host": b.get("host"), "scenes": {}}
        ok = set(a["scenes"]) == set(b["scenes"]) == set(V.SCENES)
        for s in V.SCENES:
            ra, rb = a["scenes"].get(s, {}), b["scenes"].get(s, {})
            d = {k: ra.get(k) == rb.get(k) for k in sorted(set(ra) | set(rb))}
            d["n_frames_files"] = len(ra.get("frames", []))
            sel = ["%06d" % n for n in range(0, V.REPLICA_N_RAW, V.REPLICA_STEP)]          # 200 selected frames (C4)
            exp_frames = sorted(["frames/depth/depth%s.png" % n for n in sel] + ["frames/rgb/frame%s.png" % n for n in sel])
            d["frames_paths_expected"] = sorted(f[0] for f in ra.get("frames", [])) == exp_frames
            d["raw_tum_paths_expected"] = sorted(f[0] for f in ra.get("raw_tum", [])) == [
                "raw_tum/depth.txt", "raw_tum/groundtruth.txt", "raw_tum/rgb.txt"]
            res["scenes"][s] = d
            ok = ok and all(v for k, v in d.items() if k != "n_frames_files") and d["n_frames_files"] == 400
        res["equal"] = ok
        res["created"] = V.now_iso()
        V.write_json(os.path.join(V.LOGS_DATA, "s03_prepared_compare.json"), res)
        print("prepared manifests equal: %s %s" % (ok, res["scenes"]))
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
