#!/usr/bin/env python
"""M-data checks D01-D08 (EXPERIMENT_PLAN §4, §12 item 4), including the three D04 negative controls.
Plan revision R1 (§15): D04 is RECORD ONLY; its entry is required only to have executed (3 pairs, non-empty positives).
Every check prints PASS/FAIL and the evidence; the JSON report goes to logs/data/11_check_tum_conversion[_B].json.
Exit 0 iff all of D01-D08 pass. Thresholds come from scripts/tum_lib.py (plan §3/§4 frozen constants) and are never
edited to make a check pass (a relaxation must be a plan revision).
  conda activate nerfstudio_wp1; cd /home/ryan/ws/vamr/wp1; python scripts/11_check_tum_conversion.py [--split A|B] </dev/null
Written for this workspace (no file copied).
"""
import argparse
import csv
import json
import math
import os
import stat
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tum_lib as t  # noqa: E402

WS = "/home/ryan/ws/vamr/wp1"
RAW = "%s/data/tum/%s" % (WS, t.SEQ)
MANIFEST = "%s/data/tum/DATA_MANIFEST.json" % WS
NS_DIR = "%s/data/tum_ns/%s_s%d" % (WS, t.SEQ_SHORT, t.STEP)
D08_MEAN_VALID_MIN = 0.5                       # plan §4 D08 gate
D02_ASSOC_FRAC_MIN = 0.95                      # plan §4 D02 gate
D05_INTR_TOL = 0.0                             # plan §4 D05: exactly equal
D07_BBOX_MARGIN_M = 5.0                        # plan §4 D07
D07_PLY_TOL_COLOR = 0                          # colours are stored exactly


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["A", "B"], default="A")
    a = ap.parse_args()
    sfx = a.split
    tf_name = "transforms.json" if sfx == "A" else "transforms_B.json"
    ply_name = "init_points_%s.ply" % sfx
    cm_name = "CONVERT_MANIFEST.json" if sfx == "A" else "CONVERT_MANIFEST_B.json"
    idx_name = "frames_index.csv" if sfx == "A" else "frames_index_B.csv"
    split_path = "%s/outputs/SPLIT_%s_%s.txt" % (WS, t.SEQ_SHORT, sfx)
    res, report = [], {"split": sfx, "date": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "checks": {}}
    record_only = set()          # plan §15 (R1): D04 is record only; its entry only requires that it executed

    def add(cid, ok, info):
        ok = bool(ok)
        res.append((cid, ok))
        if cid in record_only:
            report["checks"][cid] = {"pass": None, "record_only": True, "executed_ok": ok, "info": info}
            print("%s %s | %s" % ("RECORD(executed)" if ok else "FAIL(not executed)", cid, json.dumps(info, default=str)[:900]))
        else:
            report["checks"][cid] = {"pass": ok, "info": info}
            print("%s %s | %s" % ("PASS" if ok else "FAIL", cid, json.dumps(info, default=str)[:900]))

    man = json.load(open(MANIFEST))
    cm = json.load(open(os.path.join(NS_DIR, cm_name)))
    tf = json.load(open(os.path.join(NS_DIR, tf_name)))
    frames = tf["frames"]
    n_sel = len(frames)

    # ------------------------------------------------------------------ D01 download and manifest
    digest, files = t.tree_digest(RAW)                       # raises on any symlink (file or directory) in the tree
    writable = t.tree_writable_entries(RAW)                  # root, directories and files
    mst = os.stat(MANIFEST).st_mode & 0o777
    tgz = os.path.realpath(os.path.join(WS, man["tgz"]["path"]) if not os.path.isabs(man["tgz"]["path"]) else man["tgz"]["path"])
    dur = man["streams"]["rgb"]["duration_s"]
    d01 = {
        "tgz_bytes": man["tgz"]["bytes"], "content_length": man["tgz"]["content_length_head"], "frozen_bytes": t.TGZ_EXPECTED_BYTES,
        "tar_list_exit": man["tgz"]["tar_list_exit"], "rgb_duration_s": dur, "gt_duration_s": man["streams"]["groundtruth"]["duration_s"],
        "depth_duration_s": man["streams"]["depth"]["duration_s"], "manifest_mode": oct(mst), "n_writable_files": len(writable),
        "digest_recomputed": digest, "digest_manifest": man["files_digest_sha256"], "n_files": len(files), "writable_entries": writable[:5],
        "tgz_path": tgz, "tgz_exists": os.path.isfile(tgz)}
    if d01["tgz_exists"]:                                    # re-verify the archive now (not only the stored results)
        d01["tgz_bytes_now"] = os.path.getsize(tgz)
        d01["tgz_sha256_rechecked"] = t.sha256_file(tgz) == man["tgz"]["sha256"]
        d01["gzip_t_exit_now"] = subprocess.run(["gzip", "-t", tgz]).returncode
        tl_ = subprocess.run(["tar", "-tzf", tgz], stdout=subprocess.PIPE, universal_newlines=True)
        d01["tar_tzf_exit_now"] = tl_.returncode
        members = [m for m in tl_.stdout.splitlines() if m and not m.endswith("/")]
        d01["tar_n_file_members_now"] = len(members)
        root_ = t.SEQ + "/"
        d01["tar_all_members_under_sequence_root"] = all(m.startswith(root_) for m in members)
        d01["tar_members_equal_tree"] = d01["tar_all_members_under_sequence_root"] and \
            sorted(m[len(root_):] for m in members) == sorted(man["file_sha256"])
    d01_ok = (d01["tgz_exists"] and man["tgz"]["bytes"] == man["tgz"]["content_length_head"] == t.TGZ_EXPECTED_BYTES == d01["tgz_bytes_now"]
              and man["tgz"]["tar_list_exit"] == 0 and d01["tgz_sha256_rechecked"] and d01["gzip_t_exit_now"] == 0
              and d01["tar_tzf_exit_now"] == 0 and d01["tar_members_equal_tree"]
              and abs(dur - t.SEQ_DURATION_S) <= t.SEQ_DURATION_TOL_S and (mst & 0o222) == 0 and not writable
              and (os.stat(os.path.dirname(tgz)).st_mode & 0o222) == 0 and (os.stat(tgz).st_mode & 0o222) == 0
              and digest == man["files_digest_sha256"] and files == man["file_sha256"])
    add("D01_download_and_manifest", d01_ok, d01)

    # ------------------------------------------------------------------ D02 association
    c = cm["counts"]
    rgb_all = t.read_tum_list(RAW + "/rgb.txt")
    dep_all = t.read_tum_list(RAW + "/depth.txt")
    gt_all = t.read_tum_list(RAW + "/groundtruth.txt")
    gt_ts_set = {g[1] for g in gt_all}
    dep_ts_set = {d[1] for d in dep_all}
    sel_rgb_ts = [f["file_path"].split("/")[-1][:-4] for f in frames]
    rgb_ts_f = [float(x) for x in sel_rgb_ts]
    # independent re-association from the raw text files; the full (rgb, depth, gt) triple list must equal the conversion
    a1 = t.associate_one_to_one([r[0] for r in rgb_all], [d[0] for d in dep_all], t.MAX_DT_DEPTH_S)
    rwd = [i for i, _, _ in a1]
    a2 = t.associate_one_to_one([rgb_all[i][0] for i in rwd], [g[0] for g in gt_all], t.MAX_DT_GT_S)
    dmap = {i: j for i, j, _ in a1}
    triples = sorted(((rgb_all[rwd[k]][1], dep_all[dmap[rwd[k]]][1], gt_all[ig][1]) for k, ig, _ in a2), key=lambda x: float(x[0]))
    sel_triples = [triples[i] for i in t.select_indices(len(triples), t.STEP)]
    conv_triples = [(s["rgb_ts"], s["depth_ts"], s["gt_ts"]) for s in cm["selected_frames"]]
    tf_pairs = [(f["file_path"], f["depth_file_path"]) for f in frames]
    reassoc = {"N": len(triples), "dropped_no_depth": len(rgb_all) - len(a1), "dropped_no_gt": len(a1) - len(a2),
               "selected_triples_equal_conversion": sel_triples == conv_triples,
               "transforms_paths_equal_triples": tf_pairs == [("rgb/%s.png" % r, "depth/%s.png" % d) for r, d, _ in sel_triples]}
    reassoc["counts_equal_conversion"] = (reassoc["N"] == c["associated_N"] and reassoc["dropped_no_depth"] == c["dropped_rgb_no_depth"]
                                          and reassoc["dropped_no_gt"] == c["dropped_rgb_no_groundtruth"])
    dt_re_ok = True
    for s in cm["selected_frames"]:
        dd = float(s["depth_ts"]) - float(s["rgb_ts"])
        dg = float(s["gt_ts"]) - float(s["rgb_ts"])
        dt_re_ok &= abs(dd) < t.MAX_DT_DEPTH_S and abs(dg) < t.MAX_DT_GT_S and s["gt_ts"] in gt_ts_set and s["depth_ts"] in dep_ts_set
    d02 = {"rgb_total": c["rgb"], "associated_N": c["associated_N"], "associated_over_rgb": c["associated_over_rgb"],
           "dropped_no_depth": c["dropped_rgb_no_depth"], "dropped_no_gt": c["dropped_rgb_no_groundtruth"], "selected": n_sel,
           "dt_selected": cm["dt_selected"], "dt_all_associated": cm["dt_all_associated"], "pose_time_error_bound": cm["pose_time_error_bound"],
           "timestamps_strictly_increasing_selected": t.strictly_increasing(rgb_ts_f), "unique_selected": len(set(sel_rgb_ts)) == n_sel,
           "streams_strictly_increasing": [man["streams"][k]["strictly_increasing"] for k in ("rgb", "depth", "groundtruth")],
           "selected_dt_recomputed_from_files_ok": dt_re_ok, "independent_reassociation": reassoc}
    d02_ok = (c["associated_over_rgb"] >= D02_ASSOC_FRAC_MIN and t.N_ASSOC_MIN <= c["associated_N"] <= t.N_ASSOC_MAX
              and t.N_SEL_MIN <= n_sel <= t.N_SEL_MAX and d02["timestamps_strictly_increasing_selected"] and d02["unique_selected"]
              and all(d02["streams_strictly_increasing"]) and dt_re_ok and n_sel == len(t.select_indices(c["associated_N"], t.STEP))
              and all(math.isfinite(x) for k in ("depth", "groundtruth") for x in cm["dt_selected"][k].values())
              and reassoc["selected_triples_equal_conversion"] and reassoc["transforms_paths_equal_triples"] and reassoc["counts_equal_conversion"])
    add("D02_association", d02_ok, d02)

    # ------------------------------------------------------------------ D03 pose conversion
    ka = t.d03_known_answer_checks()
    defects = [t.rotation_defect(t.quat_to_rot(*[float(x) for x in g[2][3:7]])) for g in gt_all]
    gt_by_ts = {g[1]: g for g in gt_all}
    max_written_err, max_rot_err = 0.0, 0.0
    for s, f in zip(cm["selected_frames"], frames):
        g = gt_by_ts[s["gt_ts"]][2]
        want_cv = t.pose_c2w(*[float(x) for x in g[:7]])
        got_cv = t.gl_to_cv(np.array(f["transform_matrix"]))
        max_written_err = max(max_written_err, float(np.abs(want_cv - got_cv).max()))
        Rg = np.array(f["transform_matrix"])[:3, :3]
        max_rot_err = max(max_rot_err, t.rotation_defect(Rg)[0])
    d03 = {"known_answer": [(n, ok, i) for n, ok, i in ka], "gt_rows": len(gt_all), "gt_max_RtR_defect": max(d[0] for d in defects),
           "gt_max_det_defect": max(d[1] for d in defects), "written_vs_groundtruth_max_abs_err": max_written_err,
           "written_gl_rotation_max_RtR_defect": max_rot_err}
    d03_ok = (all(ok for _, ok, _ in ka) and d03["gt_max_RtR_defect"] < 1e-6 and d03["gt_max_det_defect"] < 1e-6
              and max_written_err < 1e-9 and max_rot_err < 1e-6)
    add("D03_pose_conversion", d03_ok, d03)

    # ------------------------------------------------------------------ D04 back-projection consistency + negative controls
    import cv2
    depth_u16 = {}

    def dep_u16(k):
        if k not in depth_u16:
            depth_u16[k] = cv2.imread(os.path.join(RAW, frames[k]["depth_file_path"]), cv2.IMREAD_ANYDEPTH)
        return depth_u16[k]

    c2ws = np.array([t.gl_to_cv(np.array(f["transform_matrix"])) for f in frames])          # from the WRITTEN transforms.json
    pairs, pinfo = t.find_d04_pairs(c2ws, lambda k: dep_u16(k) / t.DEPTH_PNG_PER_METRE)
    pos, neg, ros, neg_diag = [], [], [], []
    for p in pairs:
        i, j = p["i"], p["j"]
        di, dj = dep_u16(i), dep_u16(j)
        pos.append(t.pair_consistency(di / t.DEPTH_PNG_PER_METRE, dj / t.DEPTH_PNG_PER_METRE, c2ws[i], c2ws[j]))
        neg.append(t.d04_negative_controls(di, dj, c2ws[i], c2ws[j]))
        ros.append(t.pair_consistency(di / t.DEPTH_PNG_PER_METRE, dj / t.DEPTH_PNG_PER_METRE, c2ws[i], c2ws[j], t.ROS_INTR))
    rec = t.d04_record(pairs, pos, neg)
    d04 = {"pair_search": pinfo, "pairs": pairs, "positive": pos, "negative_controls": neg, "ros_default_intrinsics_sensitivity_record_only": ros,
           "rule": "plan revision R1 (EXPERIMENT_PLAN §15): D04 is RECORD ONLY; only 'executed_ok' is required",
           "thresholds_used_for_the_recorded_rules": {"median_max_m": t.D04_MEDIAN_MAX_M, "p90_max_m": t.D04_P90_MAX_M,
                                                      "n1_n2_median_min_m": t.D04_NEG_N1_N2_MEDIAN_MIN_M, "n3_median_gt_m_v0": t.D04_NEG_N3_MEDIAN_MIN_M,
                                                      "n3_p90_gt_m_draft": t.D04_NEG_N3_P90_MIN_M, "visibility_tol_m": t.D04_VISIBILITY_TOL_M},
           "record": rec}
    record_only.add("D04_backprojection_consistency")
    add("D04_backprojection_consistency", rec["executed_ok"], d04)

    # ------------------------------------------------------------------ D05 intrinsics and units
    from PIL import Image
    top_ok = all(tf[k] == v for k, v in (("fl_x", t.INTR["fx"]), ("fl_y", t.INTR["fy"]), ("cx", t.INTR["cx"]), ("cy", t.INTR["cy"]),
                                         ("w", t.INTR["w"]), ("h", t.INTR["h"]))) and tf["camera_model"] == "PINHOLE" \
        and not any(k in tf for k in ("k1", "k2", "k3", "p1", "p2", "distortion_params"))
    bad_rgb, bad_dep = [], []
    for f in frames:
        pr = np.array(Image.open(os.path.join(RAW, f["file_path"])))
        cr = cv2.cvtColor(cv2.imread(os.path.join(RAW, f["file_path"]), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
        if not (pr.shape == (t.INTR["h"], t.INTR["w"], 3) and pr.dtype == np.uint8 and np.array_equal(pr, cr)):
            bad_rgb.append(f["file_path"])
        pdp = np.array(Image.open(os.path.join(RAW, f["depth_file_path"])))
        cdp = cv2.imread(os.path.join(RAW, f["depth_file_path"]), cv2.IMREAD_ANYDEPTH)
        if not (pdp.shape == (t.INTR["h"], t.INTR["w"]) and pdp.dtype == np.uint16 and cdp is not None and cdp.dtype == np.uint16
                and np.array_equal(pdp, cdp)):
            bad_dep.append(f["depth_file_path"])
    src = cm["intrinsics"]
    d05 = {"transforms_top_level_equal_to_plan": top_ok, "bad_rgb": bad_rgb[:5], "n_bad_rgb": len(bad_rgb), "bad_depth": bad_dep[:5],
           "n_bad_depth": len(bad_dep), "intrinsics_source_entry": {"source": src.get("source"), "url": (src.get("docs_evidence") or {}).get("url"),
                                                                       "row": (src.get("docs_evidence") or {}).get("intrinsics_row_fr3_rgb"),
                                                                       "undistorted": (src.get("docs_evidence") or {}).get("undistorted_sentence")},
           "depth_unit_scale_factor_expected": t.DEPTH_UNIT_SCALE_FACTOR, "depth_unit_is_1_over_5000": abs(t.DEPTH_UNIT_SCALE_FACTOR * t.DEPTH_PNG_PER_METRE - 1) < 1e-12}
    ev = src.get("docs_evidence") or {}
    d05["docs_evidence_fields_present"] = {k: bool(ev.get(k)) for k in ("intrinsics_row_fr3_rgb", "undistorted_sentence",
                                                                         "depth_scale_sentence", "registered_sentence")}
    d05_ok = top_ok and not bad_rgb and not bad_dep and bool(src.get("source")) and bool(ev.get("url")) and ev.get("fetched") is True \
        and all(d05["docs_evidence_fields_present"].values()) and "535.4" in ev["intrinsics_row_fr3_rgb"] \
        and "539.2" in ev["intrinsics_row_fr3_rgb"] and "320.1" in ev["intrinsics_row_fr3_rgb"] and "247.6" in ev["intrinsics_row_fr3_rgb"] \
        and "5000" in ev["depth_scale_sentence"] and d05["depth_unit_is_1_over_5000"] and src["values"] == t.INTR
    add("D05_intrinsics_and_units", d05_ok, d05)

    # ------------------------------------------------------------------ D06 split
    rows = [l.rstrip("\n").split("\t") for l in open(split_path) if l.strip() and not l.startswith("#")]
    sp_train = [r[2] for r in rows if r[0] == "train"]
    sp_test = [r[2] for r in rows if r[0] == "test"]
    all_paths = [f["file_path"] for f in frames]
    test_ts = {p.split("/")[-1][:-4] for p in tf["test_filenames"]}
    ply_src = set(cm["ply"]["source_frame_timestamps"])
    want_labels = t.split_A(n_sel) if sfx == "A" else t.split_B(n_sel)
    d06 = {"n_train": len(tf["train_filenames"]), "n_test": len(tf["test_filenames"]), "n_sel": n_sel,
           "expected_n_test_A": math.ceil(n_sel / t.SPLIT_A_MODULUS), "disjoint": not set(tf["train_filenames"]) & set(tf["test_filenames"]),
           "union_equals_all": sorted(tf["train_filenames"] + tf["test_filenames"]) == sorted(all_paths),
           "split_file_equals_transforms_lists": sp_train == tf["train_filenames"] and sp_test == tf["test_filenames"],
           "val_equals_test": tf["val_filenames"] == tf["test_filenames"], "ply_sources_intersect_test": sorted(ply_src & test_ts),
           "labels_equal_rule": [("test" if p in set(tf["test_filenames"]) else "train") for p in all_paths] == want_labels,
           "frame_paths_sorted_equals_time_order": sorted(all_paths) == all_paths, "split_file_sha256_matches_manifest":
               t.sha256_file(split_path) == cm["sha256"]["split_file"]}
    d06_ok = (d06["disjoint"] and d06["union_equals_all"] and d06["split_file_equals_transforms_lists"] and d06["val_equals_test"]
              and not d06["ply_sources_intersect_test"] and d06["labels_equal_rule"] and d06["frame_paths_sorted_equals_time_order"]
              and d06["split_file_sha256_matches_manifest"]
              and (d06["n_test"] == d06["expected_n_test_A"] if sfx == "A" else d06["n_test"] > 0) and cm["ply"]["n_source_frames"] == len(tf["train_filenames"]))
    add("D06_split", d06_ok, d06)

    # ------------------------------------------------------------------ D07 PLY reproducible and sane
    plyp = os.path.join(NS_DIR, ply_name)
    xyz, rgbp = t.read_ply(plyp)
    gt_pos = np.array([[float(x) for x in g[2][:3]] for g in gt_all])
    lo, hi = gt_pos.min(0) - D07_BBOX_MARGIN_M, gt_pos.max(0) + D07_BBOX_MARGIN_M
    d07 = {"sha256_build1": cm["sha256"]["ply"], "sha256_build2": cm["sha256"]["ply_rebuild"], "sha256_file_now": t.sha256_file(plyp),
           "n_points": int(len(xyz)), "n_after_voxel": cm["ply"]["n_after_voxel"], "cap_applied": cm["ply"]["cap_applied"], "max_points": t.PLY_MAX_POINTS,
           "colors_uint8": rgbp.dtype == np.uint8 and rgbp.shape == (len(xyz), 3), "bbox_min": xyz.min(0).tolist(), "bbox_max": xyz.max(0).tolist(),
           "gt_bbox_expanded_min": lo.tolist(), "gt_bbox_expanded_max": hi.tolist(), "all_finite": bool(np.isfinite(xyz).all())}
    d07_ok = (d07["sha256_build1"] == d07["sha256_build2"] == d07["sha256_file_now"] and 0 < d07["n_points"] <= t.PLY_MAX_POINTS
              and d07["colors_uint8"] and d07["all_finite"] and bool((xyz.min(0) >= lo).all() and (xyz.max(0) <= hi).all())
              and d07["n_points"] == cm["ply"]["n_final"])
    add("D07_ply_reproducible", d07_ok, d07)

    # ------------------------------------------------------------------ D08 depth validity
    vf, oor, g4, gz = [], [], [], []
    for k in range(n_sel):
        d = dep_u16(k).astype(np.float64) / t.DEPTH_PNG_PER_METRE
        inr = (d >= t.DEPTH_MIN_M) & (d <= t.DEPTH_MAX_M)
        vf.append(float(inr.mean()))
        oor.append(float(((d > 0) & ~inr).mean()))
        g4.append(float((d > 4.0).mean()))
        gz.append(float((d == 0).mean()))
    idx_rows = list(csv.DictReader(open(os.path.join(NS_DIR, idx_name))))
    idx_vf = [float(r["valid_frac"]) for r in idx_rows]
    d08 = {"valid_frac_mean": float(np.mean(vf)), "valid_frac_min": float(np.min(vf)), "valid_frac_max": float(np.max(vf)),
           "out_of_range_frac_mean": float(np.mean(oor)), "gt_zero_frac_mean": float(np.mean(gz)), "frac_over_4m_mean": float(np.mean(g4)),
           "gate_mean_valid_min": D08_MEAN_VALID_MIN, "frames_index_matches_recompute": bool(np.allclose(idx_vf, vf, atol=1e-5)) and len(idx_rows) == n_sel,
           "range_m": [t.DEPTH_MIN_M, t.DEPTH_MAX_M]}
    add("D08_depth_validity", d08["valid_frac_mean"] >= D08_MEAN_VALID_MIN and d08["frames_index_matches_recompute"], d08)

    report["all_pass"] = all(ok for _, ok in res) and len(res) == 8      # D04 counts only as executed_ok (R1)
    os.makedirs(WS + "/logs/data", exist_ok=True)
    # one report per run, never overwritten (the failed first run is kept as evidence for revision R1)
    out = "%s/logs/data/11_check_tum_conversion%s_%s.json" % (WS, "" if sfx == "A" else "_B", time.strftime("%Y%m%d_%H%M%S"))
    if os.path.exists(out):
        sys.exit("refusing to overwrite " + out)
    with open(out, "w") as f:
        json.dump(report, f, indent=1, default=str)
    print("\nM-data checks: %s  (%s)  report: %s" % ("ALL PASS" if report["all_pass"] else "FAILED", ", ".join(
        "%s=%s" % (c_[:3], ("R" if o else "F") if c_ in record_only else ("P" if o else "F")) for c_, o in res), out))
    sys.exit(0 if report["all_pass"] else 1)


if __name__ == "__main__":
    main()
