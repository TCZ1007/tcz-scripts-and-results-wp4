#!/usr/bin/env python
"""s00 (WP4 v3): read-only inventory of the experiment-1 models and of the seed / first-frame facts. CPU, numpy only.

    source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2
    python -I /home/ryan/ws/vamr/wp4v3/scripts/s00_inventory.py

Reads (never writes) WP4 v2 (`wp4v2/outputs/<scene>/runs/<run>/`), WP4 v2's condition workspace
(`wp4v2/outputs/vamr/wp2v2/data/`), WP2 v2 (`wp2v2/data`, `/data/vamr/wp2v2`), the va archive and round 1 (`wp4/outputs`).
Writes only into /home/ryan/ws/vamr/wp4v3/data/:
  exp1_inventory.tsv            72 rows = {fixed, H, HE} x {fr1, fr3} x {k1, k2} x 6 conditions (plan §2.2)
  exp1_inventory_summary.json   counts, per-row problems, column legend
  k345_occupancy.json           every condition folder / run folder whose name ends in _k3/_k4/_k5 (full name), and the
                                names WP4 v3 will create, with collisions
  drift_first_frame.json        first training frame input error (centre cm, rotation deg) of every condition folder of the
                                experiment-1 levels and of the drift folders (plan §1.3, §2.1 "S")
"""
import glob
import hashlib
import json
import os
import re
import sys
import time

import numpy as np

V2 = "/home/ryan/ws/vamr/wp4v2/outputs"
V2WS = V2 + "/vamr/wp2v2"                                   # WP4 v2's condition workspace (--wp2-root of the v2 scorer)
OUT = "/home/ryan/ws/vamr/wp4v3/data"
SCENES = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
COND = {  # label -> condition base per scene (plan §0 / §2.2; WP4 v2 confirmation cells)
    "Clean": {"fr1": "fr1_clean", "fr3": "fr3_clean"},
    "Rotation L5": {"fr1": "fr1_pose_rot_7p34deg", "fr3": "fr3_pose_rot_4p44deg"},
    "Translation L5": {"fr1": "fr1_pose_trans_7p46cm", "fr3": "fr3_pose_trans_12p6cm"},
    "Scale L4": {"fr1": "fr1_drift_scale_1p62pct", "fr3": "fr3_drift_scale_1p15pct"},
    "Yaw L4": {"fr1": "fr1_drift_yaw_0p165degpm", "fr3": "fr3_drift_yaw_0p0981degpm"},
    "Exposure L5": {"fr1": "fr1_exposure_1p27ev", "fr3": "fr3_exposure_1p19ev"},
}
METHODS = ("fixed", "H", "HE")
KS = (1, 2)
ROOTS = {  # condition-folder roots to scan for k3-k5 (WP2 tool, WP2 va archive, round 1, WP4 v2)
    "wp2v2_tool": "/data/vamr/wp2v2/data",
    "wp2v2_va_archive": "/data/vamr-va/vamr/wp2v2/data",
    "wp4_r1": "/data/vamr/wp4/outputs/vamr/wp2v2/data",
    "wp4v2": "/data/vamr/wp4v2/outputs/vamr/wp2v2/data",
    "wp2v2_attempt1": "/data/vamr/wp2v2_attempt1_20261202/data",
    "wp2replica_va_archive": "/data/vamr-va/vamr/wp2replica/data",
}
RUN_ROOTS = {"wp2v2_tool": "/data/vamr/wp2v2/outputs", "wp2v2_va_archive": "/data/vamr-va/vamr/wp2v2/outputs",
             "wp4_r1": "/data/vamr/wp4/outputs", "wp4v2": "/data/vamr/wp4v2/outputs"}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def sha_text(lines):
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def name_key(p):
    return "/".join(str(p).replace("\\", "/").rstrip("/").split("/")[-2:])


def angle_deg(R):
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1.0) / 2.0, -1.0, 1.0))))


def cond_dir(scene, base, k):
    d = V2WS + "/data/" + SCENES[scene] + "/conditions/"
    for n in (base + "_k%d" % k, base):
        if os.path.isfile(d + n + "/transforms.json"):
            return d + n
    return None


def inventory():
    rows, problems = [], {}
    for label, per in COND.items():
        for scene in ("fr1", "fr3"):
            for k in KS:
                for m in METHODS:
                    base = per[scene]
                    rid = "%s_k%d_%s" % (base, k, m)
                    rdir = "%s/%s/runs/%s" % (V2, scene, rid)
                    r = {"scene": scene, "condition": label, "cond_base": base, "k": k, "method": m, "run_id": rid,
                         "run_dir": rdir}
                    bad = []
                    meta_p, ck = rdir + "/run_meta.json", rdir + "/slim.ckpt"
                    meta = json.load(open(meta_p)) if os.path.isfile(meta_p) else None
                    if meta is None:
                        bad.append("run_meta.json missing")
                    r["ckpt"] = ck if os.path.isfile(ck) else ""
                    r["ckpt_bytes"] = os.path.getsize(ck) if os.path.isfile(ck) else ""
                    if os.path.isfile(ck):
                        sha = sha256_file(ck)
                        r["ckpt_sha256"] = sha
                        want = (meta or {}).get("slim", {}).get("slim_sha256")
                        r["ckpt_sha256_eq_run_meta"] = bool(want == sha)
                        if want != sha:
                            bad.append("slim.ckpt sha256 != run_meta slim_sha256")
                        r["step"] = (meta or {}).get("slim", {}).get("step", "")
                    else:
                        r.update(ckpt_sha256="", ckpt_sha256_eq_run_meta="", step="")
                        bad.append("slim.ckpt missing")
                    cfg = glob.glob(rdir + "/ns/*/*/run/config.yml")
                    r["config_yml"] = cfg[0] if len(cfg) == 1 else ""
                    if len(cfg) != 1:
                        bad.append("config.yml count %d" % len(cfg))
                    dpt = glob.glob(rdir + "/ns/*/*/run/dataparser_transforms.json")
                    r["dataparser_transforms"] = dpt[0] if len(dpt) == 1 else ""
                    if meta:
                        r["train_exit"] = meta.get("train_exit")
                        r["record_problems"] = len(meta.get("record_problems") or [])
                        r["bundle"] = meta.get("code", {}).get("bundle")
                        r["cond_dir_meta"] = meta.get("cond_dir")
                        r["wp2_root_meta"] = meta.get("cwd")
                        r["norm_scale"] = meta.get("norm_scale")
                        r["flags"] = json.dumps(meta.get("flags"), sort_keys=True)
                        r["epi_lambda"] = (meta.get("epipolar") or {}).get("lambda", "")
                        if meta.get("train_exit") != 0 or meta.get("record_problems"):
                            bad.append("train_exit %r / record_problems %r" % (meta.get("train_exit"), meta.get("record_problems")))
                    cd = cond_dir(scene, base, k)
                    r["cond_dir"] = cd or ""
                    if cd is None:
                        bad.append("condition folder missing")
                    # poses: final export (v2rec) and the scorer's own copy (eval_v2)
                    ex = rdir + "/v2rec/cameras/step-030000.npz"
                    e1 = rdir + "/eval_v2/val_exp1_cameras.npz"
                    rec = rdir + "/eval_v2/val_record.json"
                    r["input_poses"] = ex + ":c2w_input_metric_cv" if os.path.isfile(ex) else ""
                    r["final_poses"] = ex + ":c2w_metric_cv" if os.path.isfile(ex) else ""
                    r["final_poses_scene_gl"] = ex + ":c2w_scene_gl" if os.path.isfile(ex) else ""
                    r["exports"] = ",".join(os.path.basename(x)[5:11] for x in sorted(glob.glob(rdir + "/v2rec/cameras/step-*.npz")))
                    r["eval_v2_val_record"] = "present" if os.path.isfile(rec) else "missing"
                    r["eval_v2_val_exp1_cameras"] = "present" if os.path.isfile(e1) else "missing"
                    r["sealed_v2_test_record"] = "present" if os.path.isfile(rdir + "/sealed_v2/test_record.json") else "missing"
                    if not os.path.isfile(ex):
                        bad.append("v2rec final export missing")
                    if not os.path.isfile(rec):
                        bad.append("eval_v2/val_record.json missing")
                    if os.path.isfile(ex) and os.path.isfile(e1) and cd:
                        z = np.load(ex, allow_pickle=False)
                        e = np.load(e1, allow_pickle=False)
                        nm = [name_key(x) for x in z["names"]]
                        tn = [str(x) for x in e["train_names"]]
                        o = [nm.index(n) for n in tn]
                        r["n_train"] = len(tn)
                        r["train_names_sha256"] = sha_text(tn)
                        r["train_names_time_ordered"] = bool(all(float(a[4:-4]) < float(b[4:-4]) for a, b in zip(tn, tn[1:])))
                        r["export_order_eq_eval_order"] = bool(nm == tn)
                        d_in = float(np.abs(z["c2w_input_metric_cv"][o] - e["P_input"]).max())
                        d_used = float(np.abs(z["c2w_metric_cv"][o] - e["P_used"]).max())
                        r["max_abs_export_vs_eval_input"] = d_in
                        r["max_abs_export_vs_eval_used"] = d_used
                        pz = np.load(cd + "/pert.npz", allow_pickle=False) if os.path.isfile(cd + "/pert.npz") else None
                        if pz is not None:
                            kept = [int(x) for x in pz["kept_positions"]]
                            r["max_abs_eval_input_vs_pert_input"] = float(np.abs(e["P_input"] - pz["c2w_input"][kept]).max())
                        else:
                            r["max_abs_eval_input_vs_pert_input"] = ""
                        moved = np.linalg.norm(e["P_used"][:, :3, 3] - e["P_input"][:, :3, 3], axis=1)
                        r["final_minus_input_centre_max_cm"] = float(moved.max() * 100.0)
                        r["fixed_P_eq_X_bitwise"] = bool(np.array_equal(e["P_used"], e["P_input"]))
                        if d_in > 1e-6 or d_used > 1e-5:
                            bad.append("export vs eval poses differ (%.2g, %.2g)" % (d_in, d_used))
                        if m == "fixed" and not r["fixed_P_eq_X_bitwise"]:
                            bad.append("fixed: P_used != P_input")
                    if os.path.isfile(rec):
                        R = json.load(open(rec))
                        r["align_branch"] = R["alignment"]["info"]["branch"]
                        r["refined"] = R["alignment"]["refined"]
                        r["val_checks_pass"] = json.load(open(rdir + "/eval_v2/val_summary.json")).get("checks_pass") \
                            if os.path.isfile(rdir + "/eval_v2/val_summary.json") else ""
                    r["units"] = "metric m, OpenCV c2w (x right, y down, z fwd), TUM world; scene GL = T.c2w_gl, centre x s"
                    r["status"] = "present" if not bad else "missing"
                    rows.append(r)
                    if bad:
                        problems[rid] = bad
    return rows, problems


def k345():
    out = {"condition_folders": {}, "run_folders": {}}
    for tag, root in ROOTS.items():
        found = sorted(set(os.path.basename(p) for p in glob.glob(root + "/*/*/*_k[345]")))
        out["condition_folders"][tag] = {"root": root, "exists": os.path.isdir(root), "names": found}
    rx = re.compile(r"_k[345](_|$)")
    for tag, root in RUN_ROOTS.items():
        names = set()
        for p in glob.glob(root + "/*/runs/*") + glob.glob(root + "/*/*/runs/*"):
            b = os.path.basename(p)
            if rx.search(b):
                names.add(b)
        out["run_folders"][tag] = {"root": root, "exists": os.path.isdir(root), "names": sorted(names)}
    # names WP4 v3 would create (plan §1.3: Clean, Rotation L5, Translation L5, Mixed 2 deg + 3 cm; drifts trajectory only),
    # by WP2's cond_name rule (v2_common.cond_name: random kinds get _k<k>, stack order pose_rot before pose_trans)
    planned = []
    for s, rot, trn in (("fr1", "7p34deg", "7p46cm"), ("fr3", "4p44deg", "12p6cm")):
        for k in (3, 4, 5):
            planned += ["%s_pose_rot_%s_k%d" % (s, rot, k), "%s_pose_trans_%s_k%d" % (s, trn, k),
                        "%s_pose_rot_2deg__pose_trans_3cm_k%d" % (s, k)]
    used = set()
    for v in out["condition_folders"].values():
        used.update(v["names"])
    out["planned_v3_condition_names"] = planned
    out["planned_name_collisions"] = sorted(set(planned) & used)
    out["k4_k5_used"] = sorted(n for n in used if re.search(r"_k[45]$", n))
    out["k3_used"] = sorted(n for n in used if n.endswith("_k3"))
    return out


def first_frames():
    """first training frame input error, every condition folder of the six experiment-1 cells (all k found) in WP4 v2's
    workspace and in WP2 (tool + va archive)"""
    res = []
    seen = set()
    for tag in ("wp4v2", "wp2v2_tool", "wp2v2_va_archive"):
        root = ROOTS[tag]
        for label, per in COND.items():
            for scene, base in per.items():
                for cd in sorted(glob.glob("%s/%s/conditions/%s*" % (root, SCENES[scene], base))):
                    b = os.path.basename(cd)
                    if not (b == base or re.fullmatch(re.escape(base) + r"_k\d+", b)):
                        continue
                    if not os.path.isfile(cd + "/pert.npz"):
                        continue
                    z = np.load(cd + "/pert.npz", allow_pickle=False)
                    kept = [int(x) for x in z["kept_positions"]]
                    X, Q = z["c2w_input"][kept[0]], z["c2w_clean"][kept[0]]
                    row = {"root": tag, "folder": b, "condition": label, "scene": scene, "first_frame": str(z["train_rgb"][kept[0]]),
                           "centre_err_cm": float(np.linalg.norm(X[:3, 3] - Q[:3, 3]) * 100.0),
                           "rot_err_deg": angle_deg(Q[:3, :3].T @ X[:3, :3]),
                           "bitwise_equal": bool(np.array_equal(X, Q)),
                           "pert_npz_sha256": sha256_file(cd + "/pert.npz")}
                    key = (b, row["pert_npz_sha256"])
                    row["duplicate_of_earlier_root"] = key in seen
                    seen.add(key)
                    res.append(row)
    drift = [r for r in res if r["condition"] in ("Scale L4", "Yaw L4")]
    return {"rows": res, "drift_all_first_frame_bitwise_clean": bool(drift) and all(r["bitwise_equal"] for r in drift),
            "n_drift_folders": len(drift)}


def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    rows, problems = inventory()
    cols = ["scene", "condition", "cond_base", "k", "method", "run_id", "status", "run_dir", "ckpt", "ckpt_bytes", "ckpt_sha256",
            "ckpt_sha256_eq_run_meta", "step", "config_yml", "dataparser_transforms", "bundle", "flags", "epi_lambda",
            "train_exit", "record_problems", "cond_dir", "cond_dir_meta", "wp2_root_meta", "norm_scale", "units",
            "input_poses", "final_poses", "final_poses_scene_gl", "exports", "n_train", "train_names_sha256",
            "train_names_time_ordered", "export_order_eq_eval_order", "max_abs_export_vs_eval_input",
            "max_abs_export_vs_eval_used", "max_abs_eval_input_vs_pert_input", "fixed_P_eq_X_bitwise",
            "final_minus_input_centre_max_cm", "eval_v2_val_record", "eval_v2_val_exp1_cameras", "align_branch", "refined",
            "val_checks_pass", "sealed_v2_test_record"]
    with open(OUT + "/exp1_inventory.tsv", "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join("" if r.get(c) is None else str(r.get(c, "")) for c in cols) + "\n")
    summ = {"created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "script": os.path.abspath(__file__),
            "script_sha256": sha256_file(os.path.abspath(__file__)), "n_rows": len(rows),
            "n_present": sum(r["status"] == "present" for r in rows), "n_missing": sum(r["status"] != "present" for r in rows),
            "per_method": {m: sum(r["status"] == "present" and r["method"] == m for r in rows) for m in METHODS},
            "problems": problems,
            "n_val_record": sum(r["eval_v2_val_record"] == "present" for r in rows),
            "n_sealed_v2_test_record": sum(r["sealed_v2_test_record"] == "present" for r in rows),
            "legend": {"status": "present = run_meta ok (train_exit 0, no record problems), slim.ckpt sha256 = run_meta, one "
                                 "config.yml, condition folder, final export, eval_v2/val_record.json, export poses = eval poses",
                       "input_poses/final_poses": "<npz>:<key>, metric OpenCV c2w, order = 'names' in that npz (time order)",
                       "train_names_sha256": "sha256 of the newline-joined training names (eval_v2 train_names, kept order)"}}
    json.dump(summ, open(OUT + "/exp1_inventory_summary.json", "w"), indent=1)
    occ = k345()
    json.dump(occ, open(OUT + "/k345_occupancy.json", "w"), indent=1)
    ff = first_frames()
    json.dump(ff, open(OUT + "/drift_first_frame.json", "w"), indent=1)
    print("inventory: %d rows, %d present, %d missing; per method %s; val_record %d" % (
        len(rows), summ["n_present"], summ["n_missing"], summ["per_method"], summ["n_val_record"]))
    if problems:
        print("problems:", json.dumps(problems, indent=1))
    print("k3-k5 condition folders:", {t: v["names"] for t, v in occ["condition_folders"].items()})
    print("k3-k5 run folders:", {t: len(v["names"]) for t, v in occ["run_folders"].items()})
    print("planned name collisions:", occ["planned_name_collisions"], "| k4/k5 used:", occ["k4_k5_used"])
    for r in ff["rows"]:
        if not r["duplicate_of_earlier_root"]:
            print("first frame %-16s %-36s centre %.3f cm  rot %.3f deg  bitwise %s" % (
                r["root"], r["folder"], r["centre_err_cm"], r["rot_err_deg"], r["bitwise_equal"]))
    print("drift first frame bitwise clean in all %d drift folders: %s" % (ff["n_drift_folders"], ff["drift_all_first_frame_bitwise_clean"]))
    print("wall %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    sys.exit(main())
