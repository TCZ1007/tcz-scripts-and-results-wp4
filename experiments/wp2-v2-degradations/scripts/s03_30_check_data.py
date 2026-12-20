#!/usr/bin/env python
"""Data checks D01-D08 (plan §2.2, as WP1 D01-D08; fr1 adds the undistortion check D03) -> data/<scene_dir>/check_data.json.
  python scripts/s03_30_check_data.py fr3|fr1
  python scripts/s03_30_check_data.py fr1 --only D03 --negctl swap_coeffs   NEGATIVE CONTROL: the map is built with the
         coefficients in the wrong order (k1, k2, k3, p1, p2); D03 must fail -> exit 1 (report in logs/data/, not check_data.json)
D01 raw data: fr1 archive bytes/sha256/tar list/tree digest (RAW_CHECK.json + tree digest re-computed), duration 23.40 +- 0.5 s;
    fr3 WP1 raw tree digest = WP1 DATA_MANIFEST, duration recorded
D02 association + selection: fr1 selected in [200, 400] (association fraction recorded only); fr3 re-association = WP1 selection
D03 poses: tum_lib known answers, rotation defects of every pose; fr1: undistortion map vs an independent numpy implementation of
    the OpenCV distortion model at 1000 deterministic output pixels (<= 0.01 px), undist.json and frame files consistent
D04 two-frame point-cloud consistency (tum_lib, RECORD ONLY, WP1 R1)
D05 every selected frame: RGB uint8 x3, depth uint16, size = intrinsics, PIL and cv2 read equal
D06 split disjoint/complete, counts = frozen rule, sha256 of frame files = split.json (fr3: test = WP1 test list)
D07 clean PLY only from training frames (manifest), rebuilt here byte-identical (third build), header count
D08 mean valid-depth fraction (0.1-5.0 m) over selected frames >= 0.5
"""
import argparse
import os
import sys
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import tum_lib as tl  # noqa: E402
import v2_common as V  # noqa: E402

ITEMS = ("D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08")


def distort_points_numpy(xn, yn, D):
    """independent implementation of the OpenCV distortion model (k1, k2, p1, p2, k3)"""
    k1, k2, p1, p2, k3 = D
    r2 = xn * xn + yn * yn
    radial = 1 + k1 * r2 + k2 * r2 * r2 + k3 * r2 * r2 * r2
    xd = xn * radial + 2 * p1 * xn * yn + p2 * (r2 + 2 * xn * xn)
    yd = yn * radial + p1 * (r2 + 2 * yn * yn) + 2 * p2 * xn * yn
    return xd, yd


def d03_map_check(swap=False):
    """plan §2.2 D03: map (cv2, from the frozen K, D) vs the independent model at 1000 grid points of the output image"""
    import cv2
    K = np.array([[V.FR1_K[0], 0, V.FR1_K[2]], [0, V.FR1_K[1], V.FR1_K[3]], [0, 0, 1.0]])
    D = np.array(V.FR1_D)
    Dmap = np.array([D[0], D[1], D[4], D[2], D[3]]) if swap else D           # negative control: (k1, k2, k3, p1, p2)
    Kn, roi = cv2.getOptimalNewCameraMatrix(K, Dmap, (640, 480), 0)
    m1, m2 = cv2.initUndistortRectifyMap(K, Dmap, None, Kn, (640, 480), cv2.CV_32FC1)
    x0, y0, w, h = [int(v) for v in roi]
    nx, ny = V.D03_N_POINTS
    gx = np.unique(np.rint(np.linspace(0, w - 1, nx)).astype(int))
    gy = np.unique(np.rint(np.linspace(0, h - 1, ny)).astype(int))
    X, Y = np.meshgrid(gx + x0, gy + y0)                                     # full-image output pixel coordinates
    xn = (X - Kn[0, 2]) / Kn[0, 0]
    yn = (Y - Kn[1, 2]) / Kn[1, 1]
    xd, yd = distort_points_numpy(xn, yn, D)                                 # always the CORRECT order here
    u = K[0, 0] * xd + K[0, 2]
    v = K[1, 1] * yd + K[1, 2]
    err = np.hypot(m1[Y, X] - u, m2[Y, X] - v)
    return {"n_points": int(err.size), "max_err_px": float(err.max()), "mean_err_px": float(err.mean()),
            "pass": bool(err.size == nx * ny and err.max() <= V.D03_MAP_TOL_PX), "roi": [x0, y0, w, h],
            "map_coefficients_order": "WRONG (k1,k2,k3,p1,p2) — negative control" if swap else "OpenCV (k1,k2,p1,p2,k3)"}


def run(scene, R, only=None):
    S = V.load_scene(scene)
    frames = S["frames"]
    intr = S["intrinsics"]
    raw = V.raw_dir(scene)
    want = only or ITEMS

    def put(key, ok, **det):
        R["items"][key] = bool(R["items"].get(key, True) and ok)
        R["details"].setdefault(key, {}).update(det)

    # D01
    if "D01" in want:
        digest, files = tl.tree_digest(raw)
        gt = tl.read_tum_list(os.path.join(raw, "groundtruth.txt"))
        dur = gt[-1][0] - gt[0][0]
        if scene == "fr1":
            import subprocess
            rc = V.read_json(V.P("fr1", "RAW_CHECK.json"))
            tgz = os.path.join(V.scene_dir("fr1"), "_dl", V.FR1_TGZ["name"])
            size, sha = os.path.getsize(tgz), V.sha256_file(tgz)                 # re-verified live, not copied
            lst = subprocess.run(["tar", "-tzf", tgz], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            put("D01", rc.get("ok") is True and size == V.FR1_TGZ["bytes"] and sha == V.FR1_TGZ["sha256"] and
                lst.returncode == 0 and digest == V.FR1_TGZ["tree_digest"] and
                abs(dur - V.FR1_DURATION_S) <= V.FR1_DURATION_TOL_S, tree_digest=digest, raw_check_ok=rc.get("ok"),
                tgz_sha256=sha, tgz_bytes=size, tar_list_exit=lst.returncode,
                tar_list_entries=len([x for x in lst.stdout.decode().splitlines() if x]), gt_duration_s=dur, n_files=len(files))
        else:
            man = V.read_json(V.WP1_FR3_MANIFEST)
            put("D01", digest == man["files_digest_sha256"], tree_digest=digest, wp1_manifest_digest=man["files_digest_sha256"],
                gt_duration_s=dur, n_files=len(files))
    # D02
    if "D02" in want:
        a = S["association"]
        if scene == "fr1":
            put("D02", V.FR1_SEL_MIN <= S["n_frames"] <= V.FR1_SEL_MAX and a["selected"] == S["n_frames"], **a)
        else:
            put("D02", a["reassociation_equals_wp1_selection"] is True and S["n_frames"] == a["wp1_selected"] == 249, **a)
    # D03
    if "D03" in want:
        ka = tl.d03_known_answer_checks()
        ka_ok = len(ka) > 0 and all(ok is True for _, ok, _ in ka)
        defects = [tl.rotation_defect(np.array(f["c2w_cv"])[:3, :3]) for f in frames]
        mo, md = max(d[0] for d in defects), max(d[1] for d in defects)
        # pose matrices come from normalised quaternions (tum_lib), so the 1e-6 bound of WP1's D03 applies
        put("D03", ka_ok and mo < 1e-6 and md < 1e-6, tum_lib_known_answers=ka, max_orthogonality_defect=mo, max_det_defect=md)
        if scene == "fr1":
            mc = d03_map_check(swap=R.get("negctl") == "swap_coeffs")
            put("D03", mc["pass"], map_check=mc)
            if R.get("negctl") is None:
                u = V.read_json(V.P("fr1", "undist.json"))
                ok = u["intrinsics_out"] == intr and u["output_size_wh"] == [intr["w"], intr["h"]] and \
                    all(u["files_sha256"][f[k]] == f[k + "_sha256"] for f in frames for k in ("rgb", "depth"))
                # re-undistort 3 deterministic frames from the raw files: bitwise equal to the stored frames
                import importlib
                prep = importlib.import_module("s03_10_prepare_scene")
                par = prep.undist_params()
                import cv2
                same = []
                for f in [frames[0], frames[len(frames) // 2], frames[-1]]:
                    for key, nearest in (("rgb", False), ("depth", True)):
                        src = cv2.imread(os.path.join(raw, f[key]), cv2.IMREAD_UNCHANGED)
                        got = cv2.imread(V.frame_path(scene, f[key]), cv2.IMREAD_UNCHANGED)
                        same.append(bool(np.array_equal(prep.undistort(src, par, nearest), got)))
                put("D03", ok and all(same) and par["intr"] == intr, undist_json_consistent=ok, reundistort_3_frames_equal=same)
    # D04 (record only)
    if "D04" in want:
        try:
            c2ws = S["c2w_all"]
            dep = lambda i: V.read_depth_u16(V.frame_path(scene, frames[i]["depth"])).astype(np.float64) / V.DEPTH_PNG_PER_METRE
            pairs, info = tl.find_d04_pairs(c2ws, dep, intr=intr)
            pos = [tl.pair_consistency(dep(p["i"]), dep(p["j"]), c2ws[p["i"]], c2ws[p["j"]], intr) for p in pairs]
            neg = [tl.d04_negative_controls(V.read_depth_u16(V.frame_path(scene, frames[p["i"]]["depth"])).astype(np.float64),
                                            V.read_depth_u16(V.frame_path(scene, frames[p["j"]]["depth"])).astype(np.float64),
                                            c2ws[p["i"]], c2ws[p["j"]], intr) for p in pairs]
            rec = tl.d04_record(pairs, pos, neg)
            # record only (WP1 R1): the numbers never gate, but D04 must really have run (executed_ok)
            put("D04", rec["executed_ok"] is True, record_only=True, pairs=pairs, pair_info=info,
                positive=[{k: p[k] for k in ("n", "median", "p90", "empty_overlap")} for p in pos], summary=rec)
        except Exception:
            put("D04", False, record_only=True, error=traceback.format_exc()[-1500:])
    # D05
    if "D05" in want:
        from PIL import Image
        import cv2
        bad = []
        for f in frames:
            pr = os.path.join(V.scene_dir(scene), "frames", f["rgb"])
            pd = os.path.join(V.scene_dir(scene), "frames", f["depth"])
            a_pil = np.array(Image.open(pr))
            a_cv = cv2.imread(pr, cv2.IMREAD_UNCHANGED)
            d_pil = np.array(Image.open(pd))
            d_cv = cv2.imread(pd, cv2.IMREAD_UNCHANGED)
            ok = (a_pil.dtype == np.uint8 and a_pil.shape == (intr["h"], intr["w"], 3) and a_cv is not None and
                  np.array_equal(a_pil, a_cv[:, :, ::-1]) and d_cv is not None and d_cv.dtype == np.uint16 and
                  d_cv.shape == (intr["h"], intr["w"]) and np.array_equal(d_pil.astype(np.int64), d_cv.astype(np.int64)))
            if not ok:
                bad.append(f["rgb"])
        put("D05", not bad, n_frames=len(frames), bad=bad[:10], intrinsics=intr, depth_unit="uint16, 5000 = 1 m")
    # D06
    if "D06" in want:
        vm, tm = V.SCENES[scene]["val_mod"], V.SCENES[scene]["test_mod"]
        exp = ["val" if i % 8 == vm else ("test" if i % 8 == tm else "train") for i in range(len(frames))]
        ok = [f["split"] for f in frames] == exp and [f["i"] for f in frames] == list(range(len(frames)))
        names = [f["rgb"] for f in frames]
        ok = ok and len(set(names)) == len(names)
        ts = [float(f["rgb_ts"]) for f in frames]
        ok = ok and tl.strictly_increasing(ts)
        shas = all(V.sha256_file(V.frame_path(scene, f[k])) == f[k + "_sha256"] for f in frames for k in ("rgb", "depth"))
        counts = {s: exp.count(s) for s in ("train", "val", "test")}
        det = {"counts": counts, "frame_files_sha256_ok": shas}
        if scene == "fr3":
            rows = [l.rstrip("\n").split("\t") for l in open(V.WP1_FR3_SPLIT) if l.strip() and not l.startswith("#")]
            wp1_test = [r[2] for r in rows if r[0] == "test"]
            our_test = [f["rgb"] for f in frames if f["split"] == "test"]
            det["test_equals_wp1_test"] = wp1_test == our_test
            ok = ok and det["test_equals_wp1_test"] and counts == {"train": 186, "val": 31, "test": 32}
        put("D06", ok and shas, **det)
    # D07
    if "D07" in want:
        import v2_cond as VC
        cdir = os.path.join(V.scene_dir(scene), "conditions", "%s_clean" % scene)
        man = V.read_json(os.path.join(cdir, "CONDITION_MANIFEST.json"))
        ctx = VC.scene_context(scene)
        train = ctx["train"]

        def it():
            for p in range(ctx["n_train"]):
                yield VC.clean_rgb(scene, train[p]), VC.clean_depth_u16(scene, train[p]), ctx["c2w_train"][p]
        b, prec = VC.ply_bytes(ctx["T"], it, intr)
        fb = open(os.path.join(cdir, "sparse_pc.ply"), "rb").read()
        tf = V.read_json(os.path.join(cdir, "transforms.json"))
        put("D07", b == fb and man["pointcloud"]["built_twice_identical"] is True and man["pointcloud"]["n_frames"] == len(train)
            and prec["n_frames"] == len(train) and tf["train_filenames"] == [VC.frames_relpath(f["rgb"]) for f in train],
            third_build_identical=b == fb, n_points=prec["n_final"], n_frames=prec["n_frames"], n_train=len(train),
            ply_sha256=V.sha256_bytes(fb), record=prec)
    # D08
    if "D08" in want:
        fr = []
        for f in frames:
            d = V.read_depth_u16(V.frame_path(scene, f["depth"])).astype(np.float64) / V.DEPTH_PNG_PER_METRE
            fr.append(float(((d >= V.DEPTH_MIN_M) & (d <= V.DEPTH_MAX_M)).mean()))
        put("D08", float(np.mean(fr)) >= V.D08_MIN_VALID_DEPTH, mean_valid_depth_frac=float(np.mean(fr)),
            min_frame=float(np.min(fr)), range_m=[V.DEPTH_MIN_M, V.DEPTH_MAX_M])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=["fr1", "fr3"])
    ap.add_argument("--only", action="append")
    ap.add_argument("--negctl", choices=["swap_coeffs"])
    ap.add_argument("--out", help="report path for --only/--negctl runs (default logs/data/<scene>_check_data_...json)")
    a = ap.parse_args()
    if a.out and not (a.only or a.negctl):
        ap.error("--out only with --only/--negctl (the full run writes data/<scene_dir>/check_data.json)")
    if a.negctl and (a.scene != "fr1" or a.only != ["D03"]):
        ap.error("--negctl swap_coeffs needs fr1 --only D03")
    t0 = time.time()
    R = {"scene": a.scene, "start": V.now_iso(), "host": V.host(), "items": {}, "details": {}, "errors": [], "negctl": a.negctl}
    try:
        run(a.scene, R, a.only)
    except Exception:
        R["errors"].append(traceback.format_exc()[-4000:])
    want = a.only or list(ITEMS)
    R["missing_items"] = sorted(set(want) - set(R["items"]))
    R["ok"] = not R["errors"] and not R["missing_items"] and all(R["items"].get(k) for k in want)
    R["wall_s"] = round(time.time() - t0, 1)
    R["scripts_sha256"] = V.script_hashes()
    if a.out:
        out = a.out
    elif a.only or a.negctl:
        out = os.path.join(V.LOGS_DATA, "%s_check_data_%s%s_%s.json" % (a.scene, "_".join(a.only or []),
                                                                       "_negctl_" + a.negctl if a.negctl else "",
                                                                       time.strftime("%Y%m%d_%H%M%S")))
    else:
        out = V.P(a.scene, "check_data.json")
        if os.path.exists(out):
            os.chmod(out, 0o644)
    V.write_json(out, R)
    print("check_data %s: ok=%s items=%s errors=%d -> %s" % (a.scene, R["ok"], R["items"], len(R["errors"]), os.path.relpath(out, V.WS)))
    for e in R["errors"]:
        print(e[-1500:])
    sys.exit(0 if R["ok"] else 1)


if __name__ == "__main__":
    main()
