#!/usr/bin/env python
"""s03 gate 7 (plan §10 s03 row): run the production condition checker (s03_70, every item incl. N1) as a subprocess on
the clean condition and on every k=0 level condition of every kind (data/<scene_dir>/selftest_levels_k0/, built by
s03_50_levels.py); for fr1 also build and check one k=0 condition of each plan §7.4 joint pair (levels l_2 of both axes)
in data/fr1_desk/selftest_joint/. Selftest only (never production). Also re-checks that a second build of the clean
condition (selftest group) gives a byte-identical PLY and transforms.json.
  python scripts/s03_91_selftest_checks.py fr3|fr1  -> logs/data/selftest_checks_<scene>_<ts>.json; exit 0 iff all pass
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402


def check(cdir, ts, i):
    out = os.path.join(V.LOGS_DATA, "checks", "%s_%s_%03d.json" % (os.path.basename(cdir), ts, i))
    t = time.time()
    p = subprocess.run([sys.executable, os.path.join(V.HERE, "s03_70_check_condition.py"), cdir, "--out", out],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    rep = V.read_json(out) if os.path.exists(out) else {}
    r = {"cond": os.path.relpath(cdir, V.WS), "exit": p.returncode, "ok": rep.get("ok") is True and p.returncode == 0,
         "items": rep.get("items"), "report": os.path.relpath(out, V.WS), "s": round(time.time() - t, 1)}
    print("%-70s exit=%d ok=%s %s (%.0f s)" % (os.path.basename(cdir), p.returncode, r["ok"], r["items"], r["s"]), flush=True)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=["fr1", "fr3"])
    a = ap.parse_args()
    scene = a.scene
    ts = time.strftime("%Y%m%d_%H%M%S")
    L = V.load_levels(scene)                                # verifies levels.lock.json
    sd = V.scene_dir(scene)
    res = []
    i = 0
    dirs = [os.path.join(sd, "conditions", "%s_clean" % scene)]
    g = os.path.join(sd, "selftest_levels_k0")
    dirs += [os.path.join(g, d) for d in sorted(os.listdir(g)) if not d.startswith(".")]
    expected = set()
    for kind, rec in L["kinds"].items():
        for lv in rec["levels"]:
            expected.add(V.cond_name(scene, [(kind, lv)], 0))
    missing = sorted(expected - {os.path.basename(d) for d in dirs})
    # clean condition built a second time (selftest group): PLY and transforms.json byte-identical
    gd = os.path.join(sd, "selftest_rebuild")
    if os.path.exists(gd):
        V.make_writable_tree(gd)
        shutil.rmtree(gd)
    c2, _ = VC.build_condition(scene, [], 0, group="selftest_rebuild")
    c1 = dirs[0]
    same = {f: V.sha256_file(os.path.join(c1, f)) == V.sha256_file(os.path.join(c2, f)) for f in ("sparse_pc.ply", "transforms.json")}
    if scene == "fr1":
        gj = os.path.join(sd, "selftest_joint")
        if os.path.exists(gj):
            V.make_writable_tree(gj)
            shutil.rmtree(gj)
        for ka, kb in V.JOINT_PAIRS:
            cj, _ = VC.build_condition(scene, [(ka, L["kinds"][ka]["levels"][2]), (kb, L["kinds"][kb]["levels"][2])], 0,
                                       group="selftest_joint")
            dirs.append(cj)
    for d in dirs:
        i += 1
        res.append(check(d, ts, i))
    ok = all(r["ok"] for r in res) and not missing and all(same.values())
    kinds_ok = {k: any(r["ok"] and ("_%s_" % k) in os.path.basename(r["cond"]) for r in res) for k in V.KINDS}
    out = os.path.join(V.LOGS_DATA, "selftest_checks_%s_%s.json" % (scene, ts))
    V.write_json(out, {"scene": scene, "all_ok": ok, "n_checked": len(res), "n_ok": sum(r["ok"] for r in res),
                       "missing_level_conditions": missing, "clean_rebuild_identical": same, "kinds_with_passing_k0": kinds_ok,
                       "checks": res, "levels_lock_sha256": V.sha256_file(V.P(scene, "levels.lock.json")),
                       "host": V.host(), "created": V.now_iso(), "scripts_sha256": V.script_hashes()})
    print("selftest checks %s: %d/%d ok, missing %s, clean rebuild identical %s -> %s" % (
        scene, sum(r["ok"] for r in res), len(res), missing, same, os.path.relpath(out, V.WS)))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
