#!/usr/bin/env python3
"""Self-test of the WP4 v4 generator extension (FROZEN_RULES_v4_pose.md 23.3) on a generator copy, before any section 23
condition is generated.  No method, no training, no score.

  (a) regeneration: existing conditions rebuilt with the extended generator into group selftest_regen23 must equal the
      existing folders file by file (CONDITION_MANIFEST.json aside: it carries host, time and generator hashes; its
      files_sha256 must be equal);
  (b) combinations into group selftest_combo23: build, run the condition checker, and cross-check the poses against the
      existing single conditions (drift part = the single drift condition's input poses; rotations = R_drift Exp(r) with
      the single rotation condition's r; centres = C_drift + t with the single translation condition's t; exposure-only
      images = the single exposure condition's images), all bitwise.

    cd ~/wp2_local && <wp2-replica-cpu python> gen_v23_selftest.py --gen <generator dir> --out <json>
"""
import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--gen", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--keep", action="store_true", help="keep the selftest condition folders")
A = ap.parse_args()
sys.path.insert(0, A.gen)
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402

SD = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
REGEN = [("fr1", "v4p", [("pose_rot", 7.34)], 4), ("fr1", "v4p", [("drift_trans", 1.98)], 4),
         ("fr1", "v4p", [("pose_rot", 2.0), ("pose_trans", 3.0)], 4), ("fr3", "v4p", [("pose_rot", 2.0), ("pose_trans", 3.0)], 4),
         ("fr1", "v4p", [("exposure", 1.27)], 4)]
# combos: (scene, comps, k, {part: (group, single condition name)}) for the cross-check
COMBOS = [
    ("fr1", [("pose_rot", 7.34), ("pose_trans", 7.46), ("drift_trans", 1.98)], 4,
     {"drift": ("v4p", "fr1_drift_trans_1p98cm_k4"), "rot": ("v4p", "fr1_pose_rot_7p34deg_k4"),
      "trans": ("v4p", "fr1_pose_trans_7p46cm_k4")}),
    ("fr1", [("pose_rot", 7.34), ("pose_trans", 7.46), ("drift_yaw", 0.165)], 4,
     {"drift": ("conditions", "fr1_drift_yaw_0p165degpm"), "rot": ("v4p", "fr1_pose_rot_7p34deg_k4"),
      "trans": ("v4p", "fr1_pose_trans_7p46cm_k4")}),
    ("fr3", [("pose_rot", 4.44), ("pose_trans", 12.6), ("drift_yaw", 0.0981)], 5,
     {"drift": ("v4p", "fr3_drift_yaw_0p0981degpm"), "rot": ("v4p", "fr3_pose_rot_4p44deg_k5"),
      "trans": ("v4p", "fr3_pose_trans_12p6cm_k5")}),
    ("fr3", [("drift_yaw", 0.0981), ("exposure", 1.19)], 4,
     {"drift": ("v4p", "fr3_drift_yaw_0p0981degpm"), "exposure": ("v4p", "fr3_exposure_1p19ev_k4")}),
    ("fr3", [("pose_rot", 4.44), ("pose_trans", 12.6), ("blur", 0.0321)], 4,
     {"rot": ("v4p", "fr3_pose_rot_4p44deg_k4"), "trans": ("v4p", "fr3_pose_trans_12p6cm_k4"),
      "blur": ("v4p", "fr3_blur_0p0321s")}),
    ("fr1", [("pose_rot", 1.8), ("pose_trans", 1.74), ("drift_trans", 1.98), ("exposure", 0.406), ("blur", 0.00851)], 4,
     {"drift": ("v4p", "fr1_drift_trans_1p98cm_k4")}),
]


def files_of(d):
    out = {}
    for dp, _, fns in os.walk(d):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), d)
            if rel != "CONDITION_MANIFEST.json":
                out[rel] = os.path.join(dp, fn)
    return out


def rm_group(scene, group):
    g = os.path.join(V.DATA, SD[scene], group)
    if os.path.isdir(g):
        V.make_writable_tree(g)
        shutil.rmtree(g)


def npz(d):
    return dict(np.load(os.path.join(d, "pert.npz")))


def main():
    rep = {"rule": "FROZEN_RULES_v4_pose.md 23.3 generator self-test", "generator": A.gen, "regen": [], "combos": [],
           "ok": True}
    for scene in SD:
        for g in ("selftest_regen23", "selftest_combo23"):
            rm_group(scene, g)
    # (a) regeneration
    for scene, group, comps, k in REGEN:
        t0 = time.time()
        out, man = VC.build_condition(scene, comps, k, group="selftest_regen23", log=lambda *a, **kw: None)
        name = os.path.basename(out)
        ref = os.path.join(V.DATA, SD[scene], group, name)
        fa, fb = files_of(out), files_of(ref)
        same_set = set(fa) == set(fb)
        diff = [r for r in sorted(set(fa) & set(fb)) if not filecmp.cmp(fa[r], fb[r], shallow=False)]
        man_ref = V.read_json(os.path.join(ref, "CONDITION_MANIFEST.json"))
        ok = same_set and not diff and man["files_sha256"] == man_ref["files_sha256"]
        rep["regen"].append({"name": name, "n_files": len(fa), "same_file_set": same_set, "n_differ": len(diff),
                             "differ": diff[:10], "manifest_files_sha256_equal": man["files_sha256"] == man_ref["files_sha256"],
                             "ok": ok, "wall_s": round(time.time() - t0, 1)})
        rep["ok"] &= ok
        print("regen %-50s %s (%d files, %.0f s)" % (name, "EQUAL" if ok else "DIFFERS %s" % diff[:5], len(fa),
                                                     time.time() - t0), flush=True)
    # (b) combinations
    for scene, comps, k, refs in COMBOS:
        t0 = time.time()
        out, man = VC.build_condition(scene, comps, k, group="selftest_combo23", log=lambda *a, **kw: None)
        name = os.path.basename(out)
        chk = os.path.join(os.path.dirname(A.out), "check_%s.json" % name)
        rc = subprocess.run([sys.executable, os.path.join(A.gen, "s03_70_check_condition.py"), out, "--out", chk],
                            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT).returncode
        chk_ok = rc == 0 and V.read_json(chk).get("ok") is True
        P = npz(out)
        X = P["c2w_input"]
        cross = {}
        if "drift" in refs:
            D = npz(os.path.join(V.DATA, SD[scene], *refs["drift"]))["c2w_input"]
        else:
            D = P["c2w_clean"]
        R_exp, C_exp = D[:, :3, :3], D[:, :3, 3]
        kinds = [c[0] for c in comps]
        if "pose_rot" in kinds:                  # the single condition's draws if it exists, else this condition's own
            r = npz(os.path.join(V.DATA, SD[scene], *refs["rot"]))["pose_rot__r_rad"] if "rot" in refs else P["pose_rot__r_rad"]
            R_exp = np.array([R_exp[j] @ V.exp_so3(r[j]) for j in range(len(r))])
            if "rot" in refs:
                cross["rot_draws_equal"] = bool(np.array_equal(r, P["pose_rot__r_rad"]))
        if "pose_trans" in kinds:
            t = npz(os.path.join(V.DATA, SD[scene], *refs["trans"]))["pose_trans__t_m"] if "trans" in refs else P["pose_trans__t_m"]
            C_exp = C_exp + t
            if "trans" in refs:
                cross["trans_draws_equal"] = bool(np.array_equal(t, P["pose_trans__t_m"]))
        if any(x in V.GEOM_KINDS for x in kinds):
            cross["rotations_equal"] = bool(np.array_equal(X[:, :3, :3], R_exp))
            cross["centres_equal"] = bool(np.array_equal(X[:, :3, 3], C_exp))
        img_ref = [x for x in ("exposure", "blur") if x in refs]
        if img_ref:
            ref_dir = os.path.join(V.DATA, SD[scene], *refs[img_ref[0]])
            fa, fb = files_of(out), files_of(ref_dir)
            rgb = sorted(r for r in fa if r.startswith("rgb" + os.sep))
            cross["images_equal_single_%s" % img_ref[0]] = bool(rgb) and all(
                r in fb and filecmp.cmp(fa[r], fb[r], shallow=False) for r in rgb)
        ok = chk_ok and all(cross.values())
        st = V.read_json(os.path.join(out, "pert_stats.json"))["components"]
        rep["combos"].append({"name": name, "checker_ok": chk_ok, "cross": cross, "ok": ok,
                              "l_hat": {kd: st[kd]["l_hat"] for kd in st}, "wall_s": round(time.time() - t0, 1)})
        rep["ok"] &= ok
        print("combo %-70s checker %s cross %s (%.0f s)" % (name, chk_ok, cross, time.time() - t0), flush=True)
        print("      l_hat %s" % {kd: round(st[kd]["l_hat"], 5) for kd in st}, flush=True)
    if not A.keep:
        for scene in SD:
            for g in ("selftest_regen23", "selftest_combo23"):
                rm_group(scene, g)
    json.dump(rep, open(A.out, "w"), indent=1)
    print("ALL OK" if rep["ok"] else "FAILED")
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
