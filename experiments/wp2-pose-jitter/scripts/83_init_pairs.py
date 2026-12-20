#!/usr/bin/env python3
"""WP2 INIT pairing table (plan §8 "报告"; s07 brief items 4 + 6). Deterministic, read-only on all inputs; writes only
logs/train/init_pairs.{json,csv} and logs/train/init_pairing_check.json (or the --out-prefix variants). CPU only.

For every INIT run (row with init = true in scan_summary.json) the paired clean-cloud run is the same name without the
'init_' prefix: same (family, level, draw 0), init = false. Refuses (exit 1, nothing written) unless, for every pair:
  - both rows exist in scan_summary.json, the pair has the same family / level / unit, draw 0 and init false/true;
  - the row values used here equal the run's own logs/train/<run>/summary.json (PSNR, SSIM, LPIPS, depth L1,
    gaussians, train wall) — the table is copied from 81's output, this re-checks it at the source;
  - noise.npz of both conditions: every array identical (np.array_equal + same dtype/shape), in particular c2w_cv_pert
    (the training poses), and transforms.json of both conditions byte-identical (sha256) -> same perturbed poses;
  - init_points.ply differs (sha256) between the two (only the point cloud was swapped) and the INIT condition manifest
    has pointcloud.built_twice_identical = true with two equal build sha256 values, and its P07 check passed
    (summary.plan_checks P01_P05_P07_P09_P10_preflight = true).
Deltas = INIT - clean (positive dPSNR = INIT higher PSNR). Level range = scan_summary group of the clean level (init
false): n, PSNR min-max, depth L1 min-max over all draws (n = 1 -> single value).

Negative controls: --npz-override RUN=PATH (tampered noise.npz copy), --pair-override INIT=CLEANRUN (wrong pairing),
--summary-override RUN=PATH (tampered summary copy) must each make the script refuse.
Usage: python scripts/83_init_pairs.py [--ws WS] [--scan logs/train/scan_summary.json] [--out-prefix logs/train/init_pairs]
       [--check-out logs/train/init_pairing_check.json] [--npz-override ...] [--pair-override ...] [--summary-override ...]
Exit 0 = written; 1 = refused; 2 = usage error.
"""
import argparse, csv, hashlib, io, json, os, sys

import numpy as np

DEFAULT_WS = "/home/ryan/ws/vamr/wp2"
COLS = ["init_run", "clean_run", "family", "level", "unit", "draw", "level_n", "level_draws",
        "PSNR_init", "PSNR_clean", "dPSNR_init_minus_clean_dB",
        "SSIM_init", "SSIM_clean", "dSSIM_init_minus_clean",
        "LPIPS_init", "LPIPS_clean", "dLPIPS_init_minus_clean",
        "depthL1_init_m", "depthL1_clean_m", "dDepthL1_init_minus_clean_m",
        "gaussians_init", "gaussians_clean", "dGaussians_init_minus_clean",
        "train_wall_init_s", "train_wall_clean_s", "dTrainWall_init_minus_clean_s",
        "level_PSNR_min", "level_PSNR_max", "level_depthL1_min_m", "level_depthL1_max_m",
        "init_points_n", "init_cap_applied", "init_n_after_voxel", "init_n_minus_wp1", "init_built_twice_identical",
        "poses_identical_to_pair"]
METRIC_SRC = {"PSNR": "unified_PSNR", "SSIM": "unified_SSIM", "LPIPS_VGG": "unified_LPIPS_VGG",
              "gaussians_final": "final_gaussians_checkpoint"}


class Refuse(Exception):
    pass


def rj(p):
    with open(p) as f:
        return json.load(f)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def kv(lst, name):
    out = {}
    for o in lst:
        if "=" not in o:
            raise SystemExit("bad %s %r" % (name, o))
        k, v = o.split("=", 1)
        out[k] = v
    return out


def check_source(ws, row, sov, errs):
    run = row["run"]
    s = rj(sov.get(run, os.path.join(ws, "logs/train", run, "summary.json")))
    if s.get("run") != run:
        errs.append("%s: summary.run=%r" % (run, s.get("run")))
    if s.get("all_checks_pass") is not True or s.get("failed_checks"):
        errs.append("%s: all_checks_pass=%r failed=%r" % (run, s.get("all_checks_pass"), s.get("failed_checks")))
    for k, sk in METRIC_SRC.items():
        if row[k] != s.get(sk):
            errs.append("%s: %s scan=%r summary=%r" % (run, k, row[k], s.get(sk)))
    if row["depth_L1_m"] != s.get("depth", {}).get("frame_mean_L1"):
        errs.append("%s: depth_L1 scan=%r summary=%r" % (run, row["depth_L1_m"], s.get("depth", {}).get("frame_mean_L1")))
    if row["train_wall_s"] != s.get("stage_wall_s", {}).get("train"):
        errs.append("%s: train_wall scan=%r summary=%r" % (run, row["train_wall_s"], s.get("stage_wall_s", {}).get("train")))
    return s


def pose_check(ws, init_run, clean_run, nov):
    pi = nov.get(init_run, os.path.join(ws, "data/conditions", init_run, "noise.npz"))
    pc = nov.get(clean_run, os.path.join(ws, "data/conditions", clean_run, "noise.npz"))
    a, b = np.load(pi), np.load(pc)
    keys = {}
    for k in sorted(set(a.files) | set(b.files)):
        if k not in a.files or k not in b.files:
            keys[k] = False
            continue
        x, y = a[k], b[k]
        keys[k] = bool(x.dtype == y.dtype and x.shape == y.shape and np.array_equal(x, y))
    cp = keys.get("c2w_cv_pert", False)
    rec = {"init_run": init_run, "clean_run": clean_run, "npz_init": os.path.relpath(pi, ws), "npz_clean": os.path.relpath(pc, ws),
           "npz_sha256_init": sha(pi), "npz_sha256_clean": sha(pc), "arrays_equal": keys,
           "c2w_cv_pert_bitwise_equal": cp,
           "c2w_cv_pert_bytes_sha256_init": hashlib.sha256(np.ascontiguousarray(a["c2w_cv_pert"]).tobytes()).hexdigest() if "c2w_cv_pert" in a.files else None,
           "c2w_cv_pert_bytes_sha256_clean": hashlib.sha256(np.ascontiguousarray(b["c2w_cv_pert"]).tobytes()).hexdigest() if "c2w_cv_pert" in b.files else None,
           "c2w_cv_pert_shape": list(a["c2w_cv_pert"].shape) if "c2w_cv_pert" in a.files else None}
    ti, tc = (os.path.join(ws, "data/conditions", r, "transforms.json") for r in (init_run, clean_run))
    rec["transforms_sha256_init"], rec["transforms_sha256_clean"] = sha(ti), sha(tc)
    li, lc = (os.path.join(ws, "data/conditions", r, "init_points.ply") for r in (init_run, clean_run))
    rec["ply_sha256_init"], rec["ply_sha256_clean"] = sha(li), sha(lc)
    rec["all_npz_arrays_equal"] = all(keys.values())
    rec["transforms_identical"] = rec["transforms_sha256_init"] == rec["transforms_sha256_clean"]
    rec["ply_differs"] = rec["ply_sha256_init"] != rec["ply_sha256_clean"]
    rec["ok"] = bool(cp and rec["all_npz_arrays_equal"] and rec["transforms_identical"] and rec["ply_differs"])
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", default=DEFAULT_WS)
    ap.add_argument("--scan", default="logs/train/scan_summary.json")
    ap.add_argument("--out-prefix", default="logs/train/init_pairs")
    ap.add_argument("--check-out", default="logs/train/init_pairing_check.json")
    ap.add_argument("--npz-override", action="append", default=[], metavar="RUN=PATH")
    ap.add_argument("--pair-override", action="append", default=[], metavar="INIT=CLEAN")
    ap.add_argument("--summary-override", action="append", default=[], metavar="RUN=PATH")
    a = ap.parse_args()
    ws = a.ws
    nov = {k: os.path.abspath(v) for k, v in kv(a.npz_override, "--npz-override").items()}
    sov = {k: os.path.abspath(v) for k, v in kv(a.summary_override, "--summary-override").items()}
    pov = kv(a.pair_override, "--pair-override")
    try:
        scan = rj(os.path.join(ws, a.scan))
        rows = {r["run"]: r for r in scan["runs"]}
        groups = {(g["family"], g["init"], g["level"]): g for g in scan["groups"]}
        inits = sorted((r for r in scan["runs"] if r["init"]), key=lambda r: ({"rot": 0, "trn": 1}[r["family"]], r["level"]))
        if not inits:
            raise Refuse("no INIT rows in %s" % a.scan)
        errs, pairs, checks = [], [], []
        for ri in inits:
            iname = ri["run"]
            cname = pov.get(iname, iname[len("init_"):])
            rc = rows.get(cname)
            if rc is None:
                errs.append("%s: paired run %s not in scan summary" % (iname, cname)); continue
            for k in ("family", "level", "unit"):
                if ri[k] != rc[k]:
                    errs.append("%s vs %s: %s differs (%r vs %r)" % (iname, cname, k, ri[k], rc[k]))
            if ri["draw"] != 0 or rc["draw"] != 0:
                errs.append("%s vs %s: draw %r / %r (plan §8: draw 0 only)" % (iname, cname, ri["draw"], rc["draw"]))
            if rc["init"] is not False or ri["init"] is not True:
                errs.append("%s vs %s: init flags %r / %r" % (iname, cname, ri["init"], rc["init"]))
            si = check_source(ws, ri, sov, errs)
            check_source(ws, rc, sov, errs)
            if si.get("plan_checks", {}).get("P01_P05_P07_P09_P10_preflight") is not True:
                errs.append("%s: P07 preflight check not true" % iname)
            man = rj(os.path.join(ws, "data/conditions", iname, "CONDITION_MANIFEST.json"))
            pc = man.get("pointcloud") or {}
            bs = pc.get("build_sha256_world_ply") or []
            twice = pc.get("built_twice_identical") is True and len(bs) == 2 and bs[0] == bs[1]
            if not twice:
                errs.append("%s: point cloud not built twice identically (%r)" % (iname, bs))
            pr = pose_check(ws, iname, cname, nov)
            pr.update({"pointcloud": {k: pc.get(k) for k in ("n_frames", "n_raw_points", "n_after_voxel", "cap_applied", "n_final",
                                                              "built_twice_identical", "build_sha256_world_ply", "n_points_wp1", "n_minus_wp1")},
                       "P07_preflight_pass": si.get("plan_checks", {}).get("P01_P05_P07_P09_P10_preflight")})
            checks.append(pr)
            if not pr["ok"]:
                errs.append("%s vs %s: pose/ply check failed (c2w_cv_pert equal %s, all arrays %s, transforms %s, ply differs %s)" % (
                    iname, cname, pr["c2w_cv_pert_bitwise_equal"], pr["all_npz_arrays_equal"], pr["transforms_identical"], pr["ply_differs"]))
            g = groups.get((rc["family"], False, rc["level"]))
            if g is None:
                errs.append("%s: no clean group for level %r" % (cname, rc["level"])); continue
            pairs.append({
                "init_run": iname, "clean_run": cname, "family": ri["family"], "level": ri["level"], "unit": ri["unit"], "draw": 0,
                "level_n": g["n"], "level_draws": g["draws"],
                "PSNR_init": ri["PSNR"], "PSNR_clean": rc["PSNR"], "dPSNR_init_minus_clean_dB": ri["PSNR"] - rc["PSNR"],
                "SSIM_init": ri["SSIM"], "SSIM_clean": rc["SSIM"], "dSSIM_init_minus_clean": ri["SSIM"] - rc["SSIM"],
                "LPIPS_init": ri["LPIPS_VGG"], "LPIPS_clean": rc["LPIPS_VGG"], "dLPIPS_init_minus_clean": ri["LPIPS_VGG"] - rc["LPIPS_VGG"],
                "depthL1_init_m": ri["depth_L1_m"], "depthL1_clean_m": rc["depth_L1_m"],
                "dDepthL1_init_minus_clean_m": ri["depth_L1_m"] - rc["depth_L1_m"],
                "gaussians_init": ri["gaussians_final"], "gaussians_clean": rc["gaussians_final"],
                "dGaussians_init_minus_clean": ri["gaussians_final"] - rc["gaussians_final"],
                "train_wall_init_s": ri["train_wall_s"], "train_wall_clean_s": rc["train_wall_s"],
                "dTrainWall_init_minus_clean_s": ri["train_wall_s"] - rc["train_wall_s"],
                "level_PSNR_min": g["PSNR"]["min"], "level_PSNR_max": g["PSNR"]["max"],
                "level_depthL1_min_m": g["depth_L1_m"]["min"], "level_depthL1_max_m": g["depth_L1_m"]["max"],
                "init_points_n": pc.get("n_final"), "init_cap_applied": pc.get("cap_applied"),
                "init_n_after_voxel": pc.get("n_after_voxel"), "init_n_minus_wp1": pc.get("n_minus_wp1"),
                "init_built_twice_identical": twice, "poses_identical_to_pair": pr["ok"]})
        if errs:
            raise Refuse("\n".join(errs))
    except Refuse as e:
        print("REFUSED:\n" + str(e), file=sys.stderr); return 1
    except (OSError, KeyError, ValueError) as e:
        print("REFUSED (missing/invalid input): %r" % (e,), file=sys.stderr); return 1
    out = {"generator": "scripts/83_init_pairs.py", "scan_summary": a.scan, "scan_summary_sha256": sha(os.path.join(ws, a.scan)),
           "definitions": {"d*_init_minus_clean": "INIT run value - paired clean-cloud run value (same family, level, draw 0, same perturbed poses)",
                           "level_*": "scan_summary group of the clean level (init false): n draws and min/max over them",
                           "poses_identical_to_pair": "see init_pairing_check.json"},
           "n_pairs": len(pairs), "pairs": pairs}
    prefix = os.path.join(ws, a.out_prefix)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLS)
    for p in pairs:
        w.writerow([repr(p[k]) if isinstance(p[k], float) else (" ".join(map(str, p[k])) if isinstance(p[k], list) else p[k]) for k in COLS])
    with open(prefix + ".json", "w") as f:
        f.write(json.dumps(out, indent=1) + "\n")
    with open(prefix + ".csv", "w") as f:
        f.write(buf.getvalue())
    with open(os.path.join(ws, a.check_out), "w") as f:
        f.write(json.dumps({"generator": "scripts/83_init_pairs.py", "all_ok": all(c["ok"] for c in checks), "pairs": checks}, indent=1) + "\n")
    print("wrote %s.{json,csv} and %s: %d pairs" % (prefix, a.check_out, len(pairs)))
    for p in pairs:
        print("%-20s vs %-15s n=%d dPSNR %+.3f dB dSSIM %+.4f dLPIPS %+.4f dDepthL1 %+.4f m dGauss %+d poses_equal %s" % (
            p["init_run"], p["clean_run"], p["level_n"], p["dPSNR_init_minus_clean_dB"], p["dSSIM_init_minus_clean"],
            p["dLPIPS_init_minus_clean"], p["dDepthL1_init_minus_clean_m"], p["dGaussians_init_minus_clean"], p["poses_identical_to_pair"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
