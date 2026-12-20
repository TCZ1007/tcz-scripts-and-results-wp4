#!/usr/bin/env python
"""s03 negative controls (EXPERIMENT_PLAN §10 s03 row): every control runs the REAL check script as a subprocess and must
be detected (exit != 0, and the intended item fails); every paired positive control must pass (exit 0).
  python scripts/s03_90_negctl.py fr3|fr1      -> logs/data/negctl/negctl_<scene>_<ts>.json; exit 0 iff all as expected
Controls
  RB1  s03_80_fixtures align / align_collinear --variant wrong (centres-only alignment)            expect exit 1
  RB2  s03_80_fixtures yaw --variant wrong (per-frame principal yaw)                                expect exit 1
  RB3  s03_80_fixtures coverage --variant wrong (source-depth validity as coverage)                 expect exit 1
       (+ the three correct variants, expect exit 0)
  RB5/N2  s03_20_norm.py <scene> --check --variant all_frames                                       expect exit 1 (+ correct: 0)
  D03  s03_30_check_data.py fr1 --only D03 --negctl swap_coeffs (fr1 only)                          expect exit 1
  PLY  (plan §2.5) pose_rot condition whose PLY was built with the CLEAN poses (builder hook, selftest group) -> check
       expect exit 1 with P03 failing; zero-perturbation generator (pose_trans level 0) -> PLY and transforms.json
       byte-identical to the clean condition (positive control) and its check passes
  P01  copy of a k=0 condition, one test frame's transform_matrix + 1e-4 (manifest hash updated)    expect P01 fail
  P02  copy, one training frame's depth reference swapped to another frame's depth                  expect P02 fail
  P03  copy of a noise condition, one pixel of one training image changed                           expect P03 fail
  P05  copy, pert_stats l_hat changed by 1 %                                                       expect P05 fail
Tampered copies live in data/<scene_dir>/selftest_negctl/ (never production).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402

GROUP = "selftest_negctl"


def run(args, tag):
    t = time.time()
    p = subprocess.run([sys.executable] + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True, cwd=V.WS)
    return {"tag": tag, "cmd": " ".join(args), "exit": p.returncode, "tail": p.stdout[-1500:], "s": round(time.time() - t, 1)}


_N = [0]


def fresh(path):
    """unique, not yet existing report path (never reads a stale report)"""
    _N[0] += 1
    root, ext = os.path.splitext(path)
    p = "%s_p%d_%d%s" % (root, os.getpid(), _N[0], ext)
    if os.path.exists(p):
        os.remove(p)
    return p


def run_json(args, tag, out):
    """run a check script that writes a structured JSON report to out (a fresh path); attach the report"""
    assert not os.path.exists(out)
    r = run(args, tag)
    r["report_file"] = os.path.relpath(out, V.WS)
    r["report"] = V.read_json(out) if os.path.exists(out) else None
    return r


def check_cond(cdir, tag):
    out = fresh(os.path.join(V.LOGS_DATA, "negctl", "%s_%s.json" % (tag, time.strftime("%Y%m%d_%H%M%S"))))
    r = run([os.path.join(V.HERE, "s03_70_check_condition.py"), cdir, "--out", out], tag)
    rep = V.read_json(out) if os.path.exists(out) else {}
    r["items"] = rep.get("items")
    r["errors"] = rep.get("errors")
    r["missing_items"] = rep.get("missing_items")
    r["report"] = os.path.relpath(out, V.WS)
    return r


def tamper_copy(src, name, fn):
    """copy src condition to selftest_negctl/<name>, apply fn(dir), refresh the manifest hashes (so only the content
    check can catch it), make read-only"""
    dst = os.path.join(os.path.dirname(os.path.dirname(src)), GROUP, name)
    if os.path.exists(dst):
        V.make_writable_tree(dst)
        shutil.rmtree(dst)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copytree(src, dst, symlinks=True)
    V.make_writable_tree(dst)
    what = fn(dst)
    man = V.read_json(os.path.join(dst, "CONDITION_MANIFEST.json"))
    for rel in list(man["files_sha256"]):
        man["files_sha256"][rel] = V.sha256_file(os.path.join(dst, rel))
    man["group"] = GROUP
    man["negative_control"] = what
    V.write_json(os.path.join(dst, "CONDITION_MANIFEST.json"), man)
    V.make_readonly_tree(dst)
    return dst


def first_cond(scene, kind):
    g = os.path.join(V.scene_dir(scene), "selftest_levels_k0")
    names = sorted(d for d in os.listdir(g) if d.startswith("%s_%s_" % (scene, kind)))
    if not names:
        raise RuntimeError("no %s condition in %s (run s03_50_levels.py first)" % (kind, g))
    lv = {n: V.read_json(os.path.join(g, n, "CONDITION_MANIFEST.json"))["components"][0]["level"] for n in names}
    return os.path.join(g, min(names, key=lambda n: lv[n]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=["fr1", "fr3"])
    a = ap.parse_args()
    scene = a.scene
    os.makedirs(os.path.join(V.LOGS_DATA, "negctl"), exist_ok=True)
    res = []

    def expect(r, code_nonzero, item=None, may_also_fail=(), report_ok=None):
        """negative: exit != 0 AND (condition checks) the intended item fails, every other item passes except the listed
        cascades, no exception, no missing item; (other checks) report_ok(report) must confirm the intended reason.
        positive: exit 0 AND (condition checks) every item passes."""
        r["expect"] = "exit != 0" if code_nonzero else "exit 0"
        ok = (r["exit"] != 0) if code_nonzero else (r["exit"] == 0)
        if r.get("items") is not None:
            clean = not r.get("errors") and not r.get("missing_items")
            if code_nonzero:
                r["expect"] += "; item %s fails, others pass (cascade allowed: %s), no errors" % (item, list(may_also_fail))
                others = {k: v for k, v in r["items"].items() if k != item and k not in may_also_fail}
                ok = ok and clean and r["items"].get(item) is False and all(others.values())
            else:
                r["expect"] += "; all items pass"
                ok = ok and clean and all(r["items"].values())
        if report_ok is not None:
            rep_ok = bool(r.get("report") is not None and report_ok(r["report"]))
            r["expect"] += "; report confirms the reason"
            ok = ok and rep_ok
        r["as_expected"] = bool(ok)
        res.append(r)
        print("%-28s exit=%d expected(%s) -> %s" % (r["tag"], r["exit"], r["expect"], "OK" if ok else "NOT AS EXPECTED"), flush=True)

    fx = os.path.join(V.HERE, "s03_80_fixtures.py")
    ts = time.strftime("%Y%m%d_%H%M%S")
    nd = os.path.join(V.LOGS_DATA, "negctl")
    for f in ("align", "align_collinear", "yaw", "coverage"):
        for v in ("correct", "wrong"):
            out = fresh(os.path.join(nd, "fixture_%s_%s_%s_%s.json" % (scene, f, v, ts)))
            r = run_json([fx, "--fixture", f, "--variant", v, "--out", out], "RB_%s_%s" % (f, v), out)
            want_pass = v == "correct"
            expect(r, not want_pass, report_ok=lambda rep, w=want_pass, ff=f, vv=v: rep["pass"] is w and rep["variant"] == vv
                   and rep["fixture"] == ff and isinstance(rep.get("details"), dict))
    nm = os.path.join(V.HERE, "s03_20_norm.py")
    for v in ("correct", "all_frames"):
        out = os.path.join(V.LOGS_DATA, "%s_norm_check%s.json" % (scene, "" if v == "correct" else "_" + v))
        if os.path.exists(out):
            os.remove(out)
        r = run_json([nm, scene, "--check", "--variant", v], "RB5_N2_%s" % v, out)
        if v == "correct":
            expect(r, False, report_ok=lambda rep: rep["unchanged"] is True and rep["unshifted_equals_norm_json"] is True)
        else:
            expect(r, True, report_ok=lambda rep: rep["unchanged"] is False and
                   (rep["invariant_T_bitwise"] is False or rep["invariant_scale_bitwise"] is False))
    if scene == "fr1":
        cd = os.path.join(V.HERE, "s03_30_check_data.py")
        for neg in (False, True):
            out = fresh(os.path.join(nd, "check_data_fr1_D03_%s_%s.json" % ("negctl" if neg else "positive", ts)))
            r = run_json([cd, "fr1", "--only", "D03", "--out", out] + (["--negctl", "swap_coeffs"] if neg else []),
                         "D03_swap_coeffs" if neg else "D03_positive", out)
            if neg:
                expect(r, True, report_ok=lambda rep: not rep["errors"] and rep["items"] == {"D03": False} and
                       rep["details"]["D03"]["map_check"]["pass"] is False)
            else:
                expect(r, False, report_ok=lambda rep: not rep["errors"] and rep["items"] == {"D03": True})
    # ---- plan §2.5: PLY with clean poses (negative) and zero-perturbation generator (positive)
    gdir = os.path.join(V.scene_dir(scene), GROUP)
    for n in ("%s_pose_rot_" % scene, "%s_pose_trans_0" % scene):
        if os.path.isdir(gdir):
            for d in os.listdir(gdir):
                if d.startswith(n):
                    V.make_writable_tree(os.path.join(gdir, d))
                    shutil.rmtree(os.path.join(gdir, d))
    rot = first_cond(scene, "pose_rot")
    lv_rot = V.read_json(os.path.join(rot, "CONDITION_MANIFEST.json"))["components"][0]["level"]
    lv_neg = max(lv_rot, 1.0)                     # a clearly non-zero rotation so clean-pose PLYs differ
    cneg, _ = VC.build_condition(scene, [("pose_rot", lv_neg)], 0, group=GROUP, hooks={"ply_poses": "clean"})
    expect(check_cond(cneg, "PLY_clean_poses_negctl"), True, "P03")
    for src, tag in ((rot, "positive_source_pose_rot"), (first_cond(scene, "noise"), "positive_source_noise")):
        expect(check_cond(src, tag), False)                       # the untampered sources pass every item
    czero, _ = VC.build_condition(scene, [("pose_trans", 0.0)], 0, group=GROUP, hooks={"allow_zero": True})
    clean = os.path.join(V.scene_dir(scene), "conditions", "%s_clean" % scene)
    same_ply = V.sha256_file(os.path.join(czero, "sparse_pc.ply")) == V.sha256_file(os.path.join(clean, "sparse_pc.ply"))
    same_tf = V.sha256_file(os.path.join(czero, "transforms.json")) == V.sha256_file(os.path.join(clean, "transforms.json"))
    r = check_cond(czero, "PLY_zero_generator_positive")
    r["ply_equals_clean"], r["transforms_equal_clean"] = same_ply, same_tf
    expect(r, False)
    r["as_expected"] = r["as_expected"] and same_ply and same_tf
    # ---- tampered copies
    def t_p01(d):
        tf = V.read_json(os.path.join(d, "transforms.json"))
        name = tf["test_filenames"][0]
        for fr in tf["frames"]:
            if fr["file_path"] == name:
                fr["transform_matrix"][0][3] += 1e-4
        V.write_json(os.path.join(d, "transforms.json"), tf)
        return "test frame %s transform_matrix[0][3] + 1e-4" % name

    def t_p02(d):
        tf = V.read_json(os.path.join(d, "transforms.json"))
        tr = [fr for fr in tf["frames"] if fr["file_path"] in set(tf["train_filenames"])]
        tr[0]["depth_file_path"] = tr[1]["depth_file_path"]
        V.write_json(os.path.join(d, "transforms.json"), tf)
        return "training frame %s depth reference -> %s" % (tr[0]["file_path"], tr[1]["depth_file_path"])

    def t_p05(d):
        st = V.read_json(os.path.join(d, "pert_stats.json"))
        k0 = list(st["components"])[0]
        st["components"][k0]["l_hat"] *= 1.01
        V.write_json(os.path.join(d, "pert_stats.json"), st)
        return "pert_stats l_hat x 1.01"

    noise = first_cond(scene, "noise")

    def t_p03(d):
        tf = V.read_json(os.path.join(d, "transforms.json"))
        p = os.path.join(d, tf["train_filenames"][0])
        im = V.read_rgb(p)
        im[10, 10, 0] = (int(im[10, 10, 0]) + 1) % 256
        V.write_rgb_png(p, im)
        return "pixel (10,10,R) of %s changed by 1" % tf["train_filenames"][0]

    # allowed cascades: a held-out matrix change is also seen by N1 (val/test c2w vs clean); one changed pixel of a noise
    # image also changes the noise std recomputed from the files (P05)
    for tag, src, fn, item, also in (("P01_tamper", rot, t_p01, "P01", ("N1",)), ("P02_tamper", rot, t_p02, "P02", ()),
                                     ("P03_tamper", noise, t_p03, "P03", ("P05",)), ("P05_tamper", rot, t_p05, "P05", ())):
        d = tamper_copy(src, os.path.basename(src) + "__" + tag, fn)
        expect(check_cond(d, tag), True, item, also)
    ok = all(r["as_expected"] for r in res)
    out = os.path.join(V.LOGS_DATA, "negctl", "negctl_%s_%s.json" % (scene, time.strftime("%Y%m%d_%H%M%S")))
    V.write_json(out, {"scene": scene, "all_as_expected": ok, "n": len(res), "n_as_expected": sum(r["as_expected"] for r in res),
                       "controls": res, "host": V.host(), "created": V.now_iso(), "scripts_sha256": V.script_hashes()})
    print("negative controls %s: %d/%d as expected -> %s" % (scene, sum(r["as_expected"] for r in res), len(res),
                                                            os.path.relpath(out, V.WS)))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
