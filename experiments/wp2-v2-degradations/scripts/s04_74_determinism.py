#!/usr/bin/env python
"""WP2 v2 cross-host data determinism (EXPERIMENT_PLAN §8.2 last item, §8.1, S02-17; s04, 2026-12-02; run in s05). CPU.
  python scripts/s04_74_determinism.py build              on EACH host: the representative conditions (every kind, each
                                                          scene, lowest and highest coarse level, k = 0, plus the clean
                                                          condition) into data/<scene>/selftest_xhost/, then every file's
                                                          sha256 -> logs/env/determinism_<host>.sha256 (sorted, LC_ALL=C order)
  python scripts/s04_74_determinism.py compare --other F  on tool, with va's list copied to F: per-file comparison ->
                                                          logs/env/crosshost_determinism.json, verdict IDENTICAL | DIFFERENT
                                                          (differences listed: file, both sha256)
  python scripts/s04_74_determinism.py pixdiff --other-root D   for the differing files also present under D (a copy of
                                                          va's files): max |pixel diff| and fraction of differing values
                                                          (images), max |diff| of arrays in .npz / numbers in .json
Byte identity is required (no tolerance). DIFFERENT -> all condition data are generated on va only and copied (plan §8.2).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import v2_common as V  # noqa: E402
import v2_runs as R  # noqa: E402

GROUP = "selftest_xhost"


def rep_conditions():
    out = []
    for sc in R.SCENE_SHORT:
        L = V.load_levels(sc)
        out.append((sc, []))
        for kind in V.KINDS:
            lv = L["kinds"][kind]["levels"]
            for x in (lv[0], lv[-1]):
                out.append((sc, [(kind, x)]))
    return out


def list_files():
    rows = []
    for sc in R.SCENE_SHORT:
        g = os.path.join(V.scene_dir(sc), GROUP)
        if not os.path.isdir(g):
            continue
        for dp, dns, fns in os.walk(g):
            dns.sort()
            for fn in sorted(fns):
                if fn == "CONDITION_MANIFEST.json":
                    continue                    # host name, time and wall_s differ by design; its files_sha256 are covered
                p = os.path.join(dp, fn)
                rows.append((os.path.relpath(p, V.WS), V.sha256_file(p)))
    rows.sort(key=lambda r: r[0].encode())
    return rows


def cmd_build(a):
    import v2_cond as VC
    host = R.host_key()
    for sc, comps in rep_conditions():
        out = os.path.join(V.scene_dir(sc), GROUP, V.cond_name(sc, comps, 0))
        if os.path.exists(out):
            print("exists %s" % out)
            continue
        VC.build_condition(sc, comps, 0, group=GROUP)
    rows = list_files()
    p = os.path.join(V.WS, "logs", "env", "determinism_%s.sha256" % host)
    with open(p, "w") as f:
        for rel, sha in rows:
            f.write("%s  %s\n" % (sha, rel))
    print("%d files listed -> %s (sha256 of the list %s)" % (len(rows), p, V.sha256_file(p)))


def cmd_compare(a):
    mine = {}
    for line in open(os.path.join(V.WS, "logs", "env", "determinism_%s.sha256" % R.host_key())):
        sha, rel = line.rstrip("\n").split("  ", 1)
        mine[rel] = sha
    other = {}
    for line in open(a.other):
        sha, rel = line.rstrip("\n").split("  ", 1)
        other[rel] = sha
    diff = sorted(r for r in set(mine) | set(other) if mine.get(r) != other.get(r))
    res = {"n_files_here": len(mine), "n_files_other": len(other), "n_differ": len(diff),
           "differences": [{"file": r, "here": mine.get(r), "other": other.get(r)} for r in diff[:200]],
           "verdict": "IDENTICAL" if not diff and mine else "DIFFERENT", "other_list": a.other,
           "other_list_sha256": V.sha256_file(a.other), "created": V.now_iso(), "host": V.host(),
           "rule": "plan §8.2: byte identity, no tolerance; DIFFERENT -> conditions only generated on va and copied"}
    V.write_json(os.path.join(V.WS, "logs", "env", "crosshost_determinism.json"), res)
    print("cross-host determinism: %s (%d files, %d differ)" % (res["verdict"], len(mine), len(diff)))
    sys.exit(0 if res["verdict"] == "IDENTICAL" else 1)


def cmd_pixdiff(a):
    import numpy as np
    res = V.read_json(os.path.join(V.WS, "logs", "env", "crosshost_determinism.json"))
    out = []
    for d in res["differences"]:
        p1, p2 = os.path.join(V.WS, d["file"]), os.path.join(a.other_root, d["file"])
        rec = {"file": d["file"]}
        if not (os.path.exists(p1) and os.path.exists(p2)):
            rec["note"] = "not present on both sides"
        elif p1.endswith(".png"):
            x1 = V.read_rgb(p1).astype(np.int64)
            x2 = V.read_rgb(p2).astype(np.int64)
            rec.update(max_abs_px=int(np.abs(x1 - x2).max()), frac_differ=float((x1 != x2).mean()))
        elif p1.endswith(".npz"):
            z1, z2 = np.load(p1), np.load(p2)
            rec["max_abs"] = {k: float(np.abs(z1[k].astype(np.float64) - z2[k].astype(np.float64)).max())
                              for k in z1.files if z1[k].dtype.kind in "fiu" and k in z2.files and z1[k].shape == z2[k].shape}
        out.append(rec)
    res["pixdiff"] = out
    V.write_json(os.path.join(V.WS, "logs", "env", "crosshost_determinism.json"), res)
    print(json.dumps(out, indent=1)[:4000])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    p = sub.add_parser("compare")
    p.add_argument("--other", required=True)
    p = sub.add_parser("pixdiff")
    p.add_argument("--other-root", required=True)
    a = ap.parse_args()
    {"build": cmd_build, "compare": cmd_compare, "pixdiff": cmd_pixdiff}[a.cmd](a)


if __name__ == "__main__":
    main()
