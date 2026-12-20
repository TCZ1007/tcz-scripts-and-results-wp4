#!/usr/bin/env python
"""wp2-replica s03 (EXPERIMENT_PLAN §2.8; new file, replaces v2 D01-D08): data checks R01-R09 -> data/<scene>/check_data.json.
  python scripts/s03_30_check_replica.py room0|office0 [--only R0x ...] [--out F]
  python scripts/s03_30_check_replica.py room0|office0 --o8-host tool|va   (DECISIONS O8 / S03-2: the item set of that host,
         tool R01 R02 R03 R04 R08 R09 (raw sources present), va R05 R06 R07 R09 -> data/<scene>/check_data_<host>.json)
R01 (O8: tool's verified copy is the data source) archive sha256 = plan §2.1 and `unzip -t` of every entry without error
    (logs/data/s03_sha256_crosscheck.json, written by s03_unzip_test_tool.sh on tool) + data/_dl/Replica.zip.sha256; the
    extraction manifest C-sorted by path (LC_ALL=C sort -k3) has the sha256 of the s01 report
R02 2000 frames + traj.txt 2000 lines x 16 values, last row 0 0 0 1, |R^T R - I| <= 1e-9, det in [1-1e-9, 1+1e-9]
R03 pose convention re-check: s01_data_facts.py (same bytes as on tool) re-run here -> winner "opencv" and one_sided
    (both scenes); the result JSON equals tool's (logs/data/s01_data_facts_tool.json) except started/host/elapsed_s and the
    host's vamr root in absolute paths (S03-4)
R04 selected frames: source RGB uint8 x3 1200x680 (PIL), source depth uint16 680x1200 with PIL == cv2; frames/ PNG pixels ==
    PIL decode of the JPEG (cv2 and PIL read of the PNG); re-encoded depth == rint(raw/6553.5*5000), error <= 1.0e-4 m + 1e-9,
    same non-zero set; raw_tum/groundtruth.txt round trip (tum_lib.pose_c2w) vs traj.txt <= 1e-12
R05 split: 200 frames, 150/25/25, disjoint and complete, rule test i%8==0 / val i%8==4, i = 0..199, n = 10 i
R06 clean PLY only from training frames, built twice identical (manifest), rebuilt here byte-identical, points > 0
R07 mean over the selected frames of the 0.1-5.0 m valid-depth fraction >= 0.5 (v2 D08 gate); > 5 m fraction recorded
R08 depth scale sweep (s01 method, R03's re-run) minimal at multiplier 1.0; z-depth residual < ray-length residual
R09 adapter invariants through the inherited readers (plan §2.8, P1-1; the source-file part only where data/raw holds the
    source images, i.e. on tool under O8 — recorded as source_files_checked): v2_common.load_scene (lock verified): frames ordered
    i = 0..199, frames[i]["i"] == i, n = 10 i; frame_path files exist with the recorded sha256; src_rgb/src_depth =
    results/frame%06d.jpg / depth%06d.png (n) with the recorded sha256; c2w_all[i] == traj.txt row 10 i (element-wise,
    same parse); float(rgb_ts) == float(gt_ts) == float of the rgb.txt and groundtruth.txt timestamp of row 10 i; groundtruth.txt
    2000 rows, strictly increasing, row n time == float(tau_n); v2_pert.Trajectory (v2_cond.gt_trajectory) at rgb_ts vs c2w_cv
    <= 1e-12 with 0 clamped queries
CPU only (R06 imports torch through v2_cond for the normalization only; never gsplat).
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import tum_lib as tl  # noqa: E402
import v2_common as V  # noqa: E402

ITEMS = ("R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09")
O8_ITEMS = {"tool": ("R01", "R02", "R03", "R04", "R08", "R09"), "va": ("R05", "R06", "R07", "R09")}   # O8, S03-2
TOOL_MANIFEST_CSORT_SHA256 = "2e72325d788c66fc9abb928534a035c43c3ddd0c8c22df0c89be497b69f4d7e1"   # s01 report (tool)
ROT_TOL = 1e-9
POSE_TOL = 1e-12
FACTS_SCRIPT = os.path.join(V.HERE, "s01_data_facts.py")
FACTS_SHA256 = "8d4316512e263c8aa5fceba2540fb09fc1ddebed584f3afc2e96aea57ff8f9a8"                 # s01 (tool = va)
FACTS_TOOL = os.path.join(V.LOGS_DATA, "s01_data_facts_tool.json")
FACTS_VA = os.path.join(V.LOGS_DATA, "s03_data_facts_rerun_%s.json" % V.host())        # re-run on this host
HOST_ROOTS = ("/home/ryan/ws/vamr", "/mnt/public/users/va/vamr")
N_SEL = 200                                                                                        # plan §2.3
RGB_SHAPE, DEPTH_SHAPE = (680, 1200, 3), (680, 1200)                                               # plan §2.8 R04 (literal)
ZIP_ENTRIES = 32035                                                                                # s01: Replica.zip.list
_FACTS = {}


def csort_manifest_sha(path):
    """sha256 of the manifest lines sorted like LC_ALL=C sort -k3 (byte order of the path field, then the whole line)"""
    L = [l for l in open(path, "rb").read().split(b"\n") if l]
    s = sorted(L, key=lambda l: (l.split(None, 2)[2], l))
    return hashlib.sha256(b"".join(x + b"\n" for x in s)).hexdigest(), len(L)


def read_traj(scene):
    rows = []
    for line in open(os.path.join(V.src_dir(scene), "traj.txt")):
        if line.strip():
            rows.append([float(x) for x in line.split()])
    return rows


def normalize_facts(o):
    if isinstance(o, dict):
        return {k: normalize_facts(v) for k, v in o.items() if k not in ("started", "host", "elapsed_s")}
    if isinstance(o, list):
        return [normalize_facts(v) for v in o]
    if isinstance(o, str):
        for r in HOST_ROOTS:
            o = o.replace(r, "<VAMR>")
        return o
    return o


def diff_paths(a, b, p="", out=None, cap=20):
    out = [] if out is None else out
    if len(out) >= cap:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(p + "/" + k + " (missing)")
            else:
                diff_paths(a[k], b[k], p + "/" + k, out, cap)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            diff_paths(x, y, "%s[%d]" % (p, i), out, cap)
    elif a != b:
        out.append("%s: %r != %r" % (p, str(a)[:60], str(b)[:60]))
    return out


def facts_rerun():
    """R03/R08 share one re-run of s01_data_facts.py on this host's extracted data (CPU); always regenerated in this
    process (an older file is overwritten, C2 fix 3)"""
    if "F" not in _FACTS:
        if os.path.exists(FACTS_VA):
            os.remove(FACTS_VA)
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="")
        raw = os.path.realpath(os.path.join(V.WS, "data", "raw"))          # C8: the facts traversal stays in data/raw
        if raw != os.path.join(os.path.realpath(V.WS), "data", "raw"):
            raise RuntimeError("data/raw resolves outside the workspace: %s" % raw)
        p = subprocess.run([sys.executable, "-I", FACTS_SCRIPT, "--raw", "data/raw", "--v2data",
                            os.path.join(V.VAMR, "wp2v2", "data"), "--out", FACTS_VA], cwd=V.WS, env=env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        if p.returncode != 0:
            raise RuntimeError("s01_data_facts.py failed: %s" % p.stdout[-2000:])
        _FACTS["F"] = V.read_json(FACTS_VA)
    return _FACTS["F"]


def run(scene, R, only):
    want = set(only or ITEMS)
    intr = None

    def put(item, ok, **det):
        R["items"][item] = bool(ok)
        R["details"][item] = det

    S = None
    if want & {"R04", "R05", "R06", "R07", "R09"}:
        S = V.load_scene(scene)
        intr = S["intrinsics"]
    frames = S["frames"] if S else None
    if S is not None and (len(frames) != N_SEL or [f["i"] for f in frames] != list(range(N_SEL))):
        raise RuntimeError("split.json has %d frames / indices not 0..%d (C2 fix 1)" % (len(frames), N_SEL - 1))
    # ---------------------------------------------------------------- R01
    if "R01" in want:
        cc = os.path.join(V.LOGS_DATA, "s03_sha256_crosscheck.json")
        rec = V.read_json(cc) if os.path.exists(cc) else {}
        shf = os.path.join(V.DATA, "_dl", "Replica.zip.sha256")
        sh_file = open(shf).read().split()[0] if os.path.exists(shf) else None
        man = os.path.join(V.LOGS_DATA, "s01_extract_manifest.txt")
        msha, mlines = csort_manifest_sha(man) if os.path.exists(man) else (None, 0)
        ok = (rec.get("sha256") == V.REPLICA_ZIP_SHA256 and rec.get("equal") is True and rec.get("unzip_t_ok") is True
              and rec.get("unzip_t_n_ok") == ZIP_ENTRIES
              and sh_file == V.REPLICA_ZIP_SHA256 and msha == TOOL_MANIFEST_CSORT_SHA256)
        put("R01", ok, crosscheck=rec, sha256_file=sh_file, expected=V.REPLICA_ZIP_SHA256, manifest_csort_sha256=msha,
            manifest_lines=mlines, tool_manifest_csort_sha256=TOOL_MANIFEST_CSORT_SHA256)
    # ---------------------------------------------------------------- R02
    if "R02" in want:
        res = os.path.join(V.src_dir(scene), "results")
        names = os.listdir(res)
        jpg = sorted(n for n in names if n.startswith("frame") and n.endswith(".jpg"))
        png = sorted(n for n in names if n.startswith("depth") and n.endswith(".png"))
        exp_j = ["frame%06d.jpg" % n for n in range(V.REPLICA_N_RAW)]
        exp_p = ["depth%06d.png" % n for n in range(V.REPLICA_N_RAW)]
        T = read_traj(scene)
        n16 = all(len(r) == 16 for r in T)
        M = np.array([r for r in T if len(r) == 16], dtype=np.float64).reshape(-1, 4, 4)
        last = bool(np.all(M[:, 3, :] == np.array([0.0, 0.0, 0.0, 1.0])))
        Rm = M[:, :3, :3]
        orth = float(np.abs(np.einsum("nji,njk->nik", Rm, Rm) - np.eye(3)).max())
        det = np.linalg.det(Rm)
        ok = (jpg == exp_j and png == exp_p and len(T) == V.REPLICA_N_RAW and n16 and last and orth <= ROT_TOL
              and float(det.min()) >= 1 - ROT_TOL and float(det.max()) <= 1 + ROT_TOL)
        put("R02", ok, n_jpg=len(jpg), n_png=len(png), names_exact=jpg == exp_j and png == exp_p, n_traj=len(T),
            all_16=n16, last_row_0001=last, max_abs_RtR_minus_I=orth, det_min=float(det.min()), det_max=float(det.max()),
            other_files=sorted(set(names) - set(jpg) - set(png))[:10])
    # ---------------------------------------------------------------- R03 / R08
    if want & {"R03", "R08"}:
        F = facts_rerun()
        sc = F["scenes"][scene]
        if "R03" in want:
            v = sc["pose_convention"]["verdict"]
            tool = V.read_json(FACTS_TOOL)
            same_script = V.sha256_file(FACTS_SCRIPT) == FACTS_SHA256 == F.get("script_sha256") == tool.get("script_sha256")
            d = diff_paths(normalize_facts(F), normalize_facts(tool))
            ok = v["winner"] == "opencv" and v["one_sided"] is True and same_script and not d
            put("R03", ok, winner=v["winner"], one_sided=v["one_sided"], wins=v.get("wins_depth_all_offsets"),
                same_script=same_script, facts_va=os.path.relpath(FACTS_VA, V.WS), equal_to_tool_json=not d,
                first_differences=d, compared_without=["started", "host", "elapsed_s", "host vamr root in paths (S03-4)"])
        if "R08" in want:
            pc = sc["pose_convention"]
            sw = next(v for k, v in pc.items() if k.startswith("depth_scale_sweep"))
            dk = next(v for k, v in pc.items() if k.startswith("depth_kind_check"))
            best = min(sw, key=lambda m: sw[m])
            zr = next(v for k, v in dk["z"].items() if k.startswith("depth_res_median_m"))
            rr = next(v for k, v in dk["ray"].items() if k.startswith("depth_res_median_m"))
            put("R08", float(best) == 1.0 and zr < rr, sweep=sw, argmin=best, z_residual_m=zr, ray_residual_m=rr)
    # ---------------------------------------------------------------- R04
    if "R04" in want:
        import cv2
        from PIL import Image
        bad = []
        max_err = 0.0
        src = V.src_dir(scene)
        for f in frames:
            sj, sdp = os.path.join(src, f["src_rgb"]), os.path.join(src, f["src_depth"])
            with Image.open(sj) as im:
                ok_mode = im.mode == "RGB"
                jpg = np.asarray(im.convert("RGB"))
            pr, pd = V.frame_path(scene, f["rgb"]), V.frame_path(scene, f["depth"])
            png_cv = V.read_rgb(pr)
            with Image.open(pr) as im:
                png_pil = np.asarray(im)
            raw_cv = cv2.imread(sdp, cv2.IMREAD_UNCHANGED)
            with Image.open(sdp) as im:
                raw_pil = np.asarray(im)
            d16 = V.read_depth_u16(pd)
            ok = (ok_mode and jpg.dtype == np.uint8 and jpg.shape == RGB_SHAPE and np.array_equal(png_cv, jpg)
                  and np.array_equal(png_pil, jpg) and raw_cv is not None and raw_cv.dtype == np.uint16
                  and raw_cv.shape == DEPTH_SHAPE and np.array_equal(raw_pil.astype(np.int64), raw_cv.astype(np.int64))
                  and d16.shape == DEPTH_SHAPE and d16.dtype == np.uint16)
            exp = np.rint(raw_cv.astype(np.float64) / V.REPLICA_DEPTH_SCALE * V.DEPTH_PNG_PER_METRE).astype(np.uint16)
            nz = raw_cv > 0
            err = float(np.abs(d16.astype(np.float64)[nz] / V.DEPTH_PNG_PER_METRE
                               - raw_cv.astype(np.float64)[nz] / V.REPLICA_DEPTH_SCALE).max()) if nz.any() else 0.0
            max_err = max(max_err, err)
            ok = ok and np.array_equal(d16, exp) and np.array_equal(nz, d16 > 0) and err <= V.DEPTH_REENC_TOL_M
            if not ok:
                bad.append(f["rgb"])
        gt = tl.read_tum_list(os.path.join(V.raw_dir(scene), "groundtruth.txt"))
        T = np.array(read_traj(scene), dtype=np.float64).reshape(-1, 4, 4)
        rt = max(float(np.abs(tl.pose_c2w(*[float(x) for x in r[2][:7]]) - T[n]).max()) for n, r in enumerate(gt))
        intr_ok = {k: intr.get(k) for k in ("w", "h", "fx", "fy", "cx", "cy")} == {
            "w": 1200, "h": 680, "fx": 600.0, "fy": 600.0, "cx": 599.5, "cy": 339.5}
        put("R04", not bad and len(frames) == N_SEL and intr_ok and rt <= POSE_TOL and len(gt) == len(T) == V.REPLICA_N_RAW,
            n_frames=len(frames), split_intrinsics_as_s01=intr_ok, bad=bad[:10],
            depth_reencoding_max_abs_err_m=max_err, tol_m=V.DEPTH_REENC_TOL_M, groundtruth_round_trip_max_abs=rt,
            pose_tol=POSE_TOL)
    # ---------------------------------------------------------------- R05
    if "R05" in want:
        vm, tm = V.SCENES[scene]["val_mod"], V.SCENES[scene]["test_mod"]
        exp = ["val" if i % 8 == vm else ("test" if i % 8 == tm else "train") for i in range(200)]
        ok = len(frames) == 200 and [f["split"] for f in frames] == exp and [f["i"] for f in frames] == list(range(200))
        ok = ok and [f["n"] for f in frames] == [10 * i for i in range(200)]
        names = [f["rgb"] for f in frames]
        counts = {s: sum(1 for f in frames if f["split"] == s) for s in ("train", "val", "test")}
        ok = ok and len(set(names)) == len(names) and counts == {"train": 150, "val": 25, "test": 25}
        ok = ok and S["counts"] == counts and {(f["i"]) for f in frames} == set(range(200))
        put("R05", ok, counts=counts, rule="test i%%8==%d, val i%%8==%d" % (tm, vm))
    # ---------------------------------------------------------------- R06 (v2 D07)
    if "R06" in want:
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
        put("R06", b == fb and man["pointcloud"]["built_twice_identical"] is True and man["pointcloud"]["n_frames"] == len(train)
            and prec["n_frames"] == len(train) and prec["n_final"] > 0
            and tf["train_filenames"] == [VC.frames_relpath(f["rgb"]) for f in train],
            third_build_identical=b == fb, n_points=prec["n_final"], n_frames=prec["n_frames"], n_train=len(train),
            ply_sha256=V.sha256_bytes(fb), record=prec)
    # ---------------------------------------------------------------- R07 (v2 D08)
    if "R07" in want:
        fr, gt5 = [], []
        for f in frames:
            d = V.read_depth_u16(V.frame_path(scene, f["depth"])).astype(np.float64) / V.DEPTH_PNG_PER_METRE
            fr.append(float(((d >= V.DEPTH_MIN_M) & (d <= V.DEPTH_MAX_M)).mean()))
            nz = d > 0
            gt5.append(float((d > V.DEPTH_MAX_M).sum()) / max(1, int(nz.sum())))
        put("R07", float(np.mean(fr)) >= V.D08_MIN_VALID_DEPTH, mean_valid_depth_frac=float(np.mean(fr)),
            min_frame=float(np.min(fr)), range_m=[V.DEPTH_MIN_M, V.DEPTH_MAX_M],
            record_mean_frac_nonzero_gt_5m=float(np.mean(gt5)), record_max_frame_frac_nonzero_gt_5m=float(np.max(gt5)))
    # ---------------------------------------------------------------- R09
    if "R09" in want:
        import v2_cond as VC
        det = {}
        ok = len(frames) == N_SEL and [f["i"] for f in frames] == list(range(N_SEL)) and \
            all(frames[i]["i"] == i for i in range(N_SEL))
        ok = ok and all(f["n"] == 10 * f["i"] for f in frames)
        det["order"] = ok
        files_ok = True
        src_present = os.path.isdir(os.path.join(V.src_dir(scene), "results"))
        for f in frames:
            for k in ("rgb", "depth"):
                p = V.frame_path(scene, f[k])
                files_ok = files_ok and os.path.exists(p) and V.sha256_file(p) == f[k + "_sha256"]
            files_ok = files_ok and f["src_rgb"] == "results/frame%06d.jpg" % f["n"] and \
                f["src_depth"] == "results/depth%06d.png" % f["n"]
            if src_present:
                files_ok = files_ok and V.sha256_file(os.path.join(V.src_dir(scene), f["src_rgb"])) == f["src_rgb_sha256"] \
                    and V.sha256_file(os.path.join(V.src_dir(scene), f["src_depth"])) == f["src_depth_sha256"]
        det["files"] = files_ok
        det["source_files_checked"] = src_present
        T = np.array(read_traj(scene), dtype=np.float64).reshape(-1, 4, 4)
        pose_eq = all(np.array_equal(S["c2w_all"][f["i"]], T[f["n"]]) for f in frames)
        det["c2w_equals_traj_row"] = pose_eq
        rgbl = tl.read_tum_list(os.path.join(V.raw_dir(scene), "rgb.txt"))
        gtl = tl.read_tum_list(os.path.join(V.raw_dir(scene), "groundtruth.txt"))
        ts_ok = len(gtl) == V.REPLICA_N_RAW and len(rgbl) == V.REPLICA_N_RAW and \
            all(gtl[n][0] == float(V.replica_ts(n)) and gtl[n][1] == V.replica_ts(n) for n in range(len(gtl))) and \
            all(b[0] > a_[0] for a_, b in zip(gtl, gtl[1:]))
        ts_ok = ts_ok and all(float(f["rgb_ts"]) == float(f["gt_ts"]) == rgbl[f["n"]][0] == gtl[f["n"]][0] for f in frames)
        det["timestamps"] = ts_ok
        traj = VC.gt_trajectory(scene)
        perr, nclamp = 0.0, 0
        for f in frames:
            Rr, C, nc = traj.poses([float(f["rgb_ts"])])
            M = np.eye(4)
            M[:3, :3], M[:3, 3] = Rr[0], C[0]
            perr = max(perr, float(np.abs(M - S["c2w_all"][f["i"]]).max()))
            nclamp += nc
        det["trajectory_pose_max_abs"] = perr
        det["trajectory_n_clamped"] = nclamp
        put("R09", ok and files_ok and pose_eq and ts_ok and perr <= POSE_TOL and nclamp == 0, **det)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=list(V.SCENES))
    ap.add_argument("--only", action="append")
    ap.add_argument("--out", help="report path for --only runs (default logs/data/<scene>_check_data_...json)")
    ap.add_argument("--o8-host", choices=sorted(O8_ITEMS))
    a = ap.parse_args()
    if a.out and not a.only:
        ap.error("--out only with --only (the full run writes data/<scene>/check_data.json)")
    if a.o8_host and a.only:
        ap.error("--o8-host and --only are exclusive")
    if a.o8_host:
        a.only = list(O8_ITEMS[a.o8_host])
    t0 = time.time()
    R = {"scene": a.scene, "start": V.now_iso(), "host": V.host(), "items": {}, "details": {}, "errors": [],
         "o8_host": a.o8_host}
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
    elif a.o8_host:
        out = V.P(a.scene, "check_data_%s.json" % a.o8_host)
        if os.path.exists(out):
            os.chmod(out, 0o644)
    elif a.only:
        out = os.path.join(V.LOGS_DATA, "%s_check_data_%s_%s.json" % (a.scene, "_".join(a.only), time.strftime("%Y%m%d_%H%M%S")))
    else:
        out = V.P(a.scene, "check_data.json")
        if os.path.exists(out):
            os.chmod(out, 0o644)
    V.write_json(out, R)
    print("check_replica %s: ok=%s items=%s errors=%d -> %s" % (a.scene, R["ok"], R["items"], len(R["errors"]),
                                                                os.path.relpath(out, V.WS)))
    for e in R["errors"]:
        print(e[-1500:])
    sys.exit(0 if R["ok"] else 1)


if __name__ == "__main__":
    main()
