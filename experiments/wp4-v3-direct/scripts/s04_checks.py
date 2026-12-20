"""s04 real-data checks of the new-protocol code (CPU; no 3DGS training, scratch only).  Run on tool with the bundle on
PYTHONPATH (env nerfstudio_wp2), via s04_checks.sh:

    python s04_checks.py <step> --scratch <dir>      steps: gen | pkg | psolve | config | negctl | all

Scratch root (default /data/vamr/wp4v3/outputs/s04_scratch): gen_ws/ (generator workspace, group scratch_s04 only),
pkg/ (packages), match_cache/, traj/, negctl/, config_diff/; results JSON in <scratch>/results/<step>.json.

gen     K5 reproduction (fr1_pose_rot_7p34deg_k1, fr3_pose_trans_12p6cm_k1 rebuilt in scratch_s04; input_hash(fixed,1,1)
        equal to the existing WP2 folder's); Mixed pose_rot 2.0 + pose_trans 3.0 k3 on fr1 and fr3 (scratch_s04) + every
        generator check (s03_70: FILES, ID, P01, P02 joint, P03, P05, PLY, N1); guard: fr3 pose_rot + blur still refused
pkg     pools; N cells of both Clean conditions (K4: T, s bitwise = norm.json; N8: cloud bytes = WP2 sparse_pc.ply;
        transforms.json training matrices = WP2 Clean transforms.json); N + C (N13) of the rebuilt k1 rotation condition
        and the fr1 / fr3 Mixed scratch conditions; package scan (N2) on all; no-C refusal for Clean
psolve  match + robust / uniform / robust_ks solves on the fr1 Mixed scratch cell (sandboxed, access checks), Y packages
        (cloud Y and X) + scan, scorer-side trajectory metrics and edge diagnostics (R9) of each solve
config  N6: frozen vs round-1 exp_linear config.yml, nf vs v2 H config.yml (only package / eval / export keys differ)
r8      R8 known-answer cases (a)-(g) on the fr1 reference training trajectory -> results/pose_graph_known_answer.json
negctl  N1 (a)-(g) for the P-solve and P-map profiles + positive control (the psolve step's access checks)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR

WS = Path("/home/ryan/ws/vamr/wp4v3")
W2 = Path("/home/ryan/ws/vamr/wp2v2/data")
V2C = Path("/home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2/data")
SD = PR.SCENE_DIR
PY = sys.executable
REPRO = [("fr1", "fr1_pose_rot_7p34deg_k1"), ("fr3", "fr3_pose_trans_12p6cm_k1")]
MIXED = [("pose_rot", 2.0), ("pose_trans", 3.0)]                       # N7
MIXED_K = 3
REF_FROZEN = Path("/home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_clean_k0_exp_linear")
REF_H = Path("/home/ryan/ws/vamr/wp4v2/outputs/fr1/runs/fr1_clean_k1_H")


def sh(cmd, log=None, check=False, env=None):
    t0 = time.time()
    p = subprocess.run([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    if log is not None:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text("$ %s\n%s\n# exit %d, %.1f s\n" % (" ".join(map(str, cmd)), p.stdout, p.returncode, time.time() - t0))
    print("$ %s -> exit %d (%.1f s)" % (" ".join(map(str, cmd))[:220], p.returncode, time.time() - t0))
    if check and p.returncode != 0:
        print(p.stdout[-3000:])
        raise SystemExit("command failed")
    return p.returncode, p.stdout


def gen_ws(scr):
    return scr / "gen_ws"


def scene_dir_w2(scene):
    return W2 / SD[scene]


def cond_path(scr, scene, group, name):
    return gen_ws(scr) / "data" / SD[scene] / group / name


# ------------------------------------------------------------------------------------------------ gen
def step_gen(scr):
    V, VC, _ = PR.wp2gen()
    G = gen_ws(scr)
    if not G.exists():
        raise SystemExit("gen workspace %s missing: run s04_gen_ws.sh first" % G)
    res = {"reproduction": [], "mixed": [], "guard": None}
    for scene, name in REPRO:
        old = V2C / SD[scene] / "conditions" / name
        man = PR.read_json(old / "CONDITION_MANIFEST.json")
        comps = [(c["kind"], c["level"]) for c in man["components"]]
        k = int(man["k"])
        new = cond_path(scr, scene, "scratch_s04", name)
        if not new.exists():
            rc, out = sh([PY, G / "scripts" / "s03_60_make_condition.py", scene] +
                         sum([["--comp", "%s=%r" % c] for c in comps], []) + ["--k", k, "--group", "scratch_s04"],
                         scr / "logs" / ("gen_%s.txt" % name), check=True)
        ih_old, _ = V.input_hash(str(old), "fixed", k, k)
        ih_new, _ = V.input_hash(str(new), "fixed", k, k)
        same = {f: PR.sha256_file(old / f) == PR.sha256_file(new / f) for f in ("transforms.json", "sparse_pc.ply", "pert.npz")}
        rc, out = sh([PY, G / "scripts" / "s03_70_check_condition.py", new, "--out", scr / "results" / ("gencheck_%s.json" % name)],
                     scr / "logs" / ("gencheck_%s.txt" % name))
        res["reproduction"].append({"scene": scene, "name": name, "existing": str(old), "existing_resolved": str(old.resolve()),
                                    "components": comps, "k": k, "input_hash_existing": ih_old, "input_hash_rebuilt": ih_new,
                                    "equal": ih_old == ih_new, "files_bytes_equal": same, "generator_checks_ok": rc == 0})
    for scene in ("fr1", "fr3"):
        name = V.cond_name(scene, VC.normalize_comps(MIXED), MIXED_K)
        new = cond_path(scr, scene, "scratch_s04", name)
        if not new.exists():
            sh([PY, G / "scripts" / "s03_60_make_condition.py", scene] + sum([["--comp", "%s=%r" % c] for c in MIXED], []) +
               ["--k", MIXED_K, "--group", "scratch_s04"], scr / "logs" / ("gen_%s.txt" % name), check=True)
        out_json = scr / "results" / ("gencheck_%s.json" % name)
        rc, _ = sh([PY, G / "scripts" / "s03_70_check_condition.py", new, "--out", out_json], scr / "logs" / ("gencheck_%s.txt" % name))
        chk = PR.read_json(out_json)
        st = PR.read_json(new / "pert_stats.json")
        res["mixed"].append({"scene": scene, "name": name, "dir": str(new), "checks_ok": rc == 0 and chk["ok"], "items": chk["items"],
                             "p02_details": chk["details"].get("P02"), "pert_stats_keys": sorted(st)[:40],
                             "pert_stats_components": st.get("components")})
    rc, out = sh([PY, G / "scripts" / "s03_60_make_condition.py", "fr3", "--comp", "pose_rot=2.0", "--comp", "blur=0.01", "--k", "3",
                  "--group", "scratch_s04"], scr / "logs" / "gen_guard_fr3_rot_blur.txt")
    res["guard"] = {"fr3 pose_rot+blur": {"exit": rc, "refused": rc != 0 and "joint conditions exist only for fr1" in out}}
    res["pass"] = (all(r["equal"] and r["generator_checks_ok"] for r in res["reproduction"]) and
                   all(m["checks_ok"] for m in res["mixed"]) and res["guard"]["fr3 pose_rot+blur"]["refused"])
    return res


# ------------------------------------------------------------------------------------------------ pkg
def pkg_root(scr):
    return scr / "pkg"


def ensure_pool(scr, scene):
    pool = pkg_root(scr) / scene / PR.POOL_DIR
    if not pool.exists():
        PK.build_pool(scene, scene_dir_w2(scene), pkg_root(scr))
    return PK.check_pool(pool, PK.scene_split(scene_dir_w2(scene)))


def ensure_cell(scr, scene, cond_dir):
    root = pkg_root(scr) / scene / cond_dir.name
    if not root.exists():
        PK.build_cell(scene, cond_dir, scene_dir_w2(scene), pkg_root(scr))
    return root


def mixed_dir(scr, scene):
    V, VC, _ = PR.wp2gen()
    return cond_path(scr, scene, "scratch_s04", V.cond_name(scene, VC.normalize_comps(MIXED), MIXED_K))


def step_pkg(scr):
    V, VC, _ = PR.wp2gen()
    res = {"pools": {}, "clean": {}, "cells": [], "scans": []}
    for scene in ("fr1", "fr3"):
        res["pools"][scene] = ensure_pool(scr, scene)
        clean = V2C / SD[scene] / "conditions" / ("%s_clean" % scene)
        root = ensure_cell(scr, scene, clean)
        tr = root / "train"
        nd = PR.read_json(tr / "norm_cell.json")
        old = PR.read_json(scene_dir_w2(scene) / "norm.json")
        T_new, s_new = PK.load_norm_cell(tr / "norm_cell.json")
        T_old = np.frombuffer(bytes.fromhex(old["T_float32_hex"]), dtype=np.float32).reshape(3, 4) if "T_float32_hex" in old else None
        s_old = float(old["scale"])
        k4 = {"T_bitwise": T_old is not None and T_new.tobytes() == T_old.tobytes(), "s_bitwise": repr(s_new) == repr(s_old),
              "s_new": repr(s_new), "s_old": repr(s_old), "norm_json_keys": sorted(old)}
        b_new = (tr / "sparse_pc.ply").read_bytes()
        b_old = (clean / "sparse_pc.ply").read_bytes()
        n8 = {"bytes_equal": b_new == b_old, "sha_new": PR.sha256_bytes(b_new), "sha_old": PR.sha256_bytes(b_old),
              "n_bytes": len(b_new)}
        tf_new = PR.read_json(tr / "transforms.json")
        tf_old = PR.read_json(clean / "transforms.json")
        old_by = {f["file_path"].split("frames/", 1)[1]: f["transform_matrix"] for f in tf_old["frames"]}
        new_by = {f["file_path"].split(PR.POOL_DIR + "/", 1)[1]: f["transform_matrix"] for f in tf_new["frames"]}
        tf_eq = all(new_by[n] == old_by[n] for n in new_by)
        tf_cmp = {"n": len(new_by), "matrices_equal_to_wp2_clean": tf_eq,
                  "max_abs_diff": float(max(np.abs(np.array(new_by[n]) - np.array(old_by[n])).max() for n in new_by)),
                  "applied_transform_equal": tf_new.get("applied_transform") == tf_old.get("applied_transform"),
                  "intrinsics_equal": all(tf_new.get(k) == tf_old.get(k) for k in ("fl_x", "fl_y", "cx", "cy", "w", "h"))}
        try:
            PK.build_cinput(scene, clean, scene_dir_w2(scene), pkg_root(scr), 3)
            c_refused = False
        except RuntimeError as e:
            c_refused = "X^C = X bitwise" in str(e)
        res["clean"][scene] = {"K4": k4, "N8": n8, "transforms": tf_cmp, "C_refused_for_clean": c_refused,
                               "pass": k4["T_bitwise"] and k4["s_bitwise"] and n8["bytes_equal"] and tf_eq and c_refused}
        res["scans"].append(PK.verify_pkg(root, scene_dir_w2(scene)))
    cells = [("fr1", cond_path(scr, "fr1", "scratch_s04", "fr1_pose_rot_7p34deg_k1"), 1),
             ("fr1", mixed_dir(scr, "fr1"), MIXED_K), ("fr3", mixed_dir(scr, "fr3"), MIXED_K)]
    for scene, cdir, k in cells:
        root = ensure_cell(scr, scene, cdir)
        base, _ = PK.cond_base(cdir.name)
        croot = pkg_root(scr) / scene / ("%s_k%d_C" % (base, k))
        if not croot.exists():
            PK.build_cinput(scene, cdir, scene_dir_w2(scene), pkg_root(scr), k)
        n_tr, c_tr = root / "train", croot / "train"
        nx = np.load(str(n_tr / "X.npz"))
        cx = np.load(str(c_tr / "X.npz"))
        pert = np.load(str(cdir / "pert.npz"))
        clean0 = np.asarray(pert["c2w_clean"], dtype=np.float64)[0]
        cman = PR.read_json(c_tr / "PKG_MANIFEST.json")
        n13 = {"rows_1_on_bitwise": bool(np.array_equal(cx["X"][1:], nx["X"][1:])),
               "row0_clean_bitwise": bool(np.array_equal(cx["X"][0], clean0)),
               "row0_changed": bool(not np.array_equal(cx["X"][0], nx["X"][0])),
               "norm_cell_bytes_equal": (n_tr / "norm_cell.json").read_bytes() == (c_tr / "norm_cell.json").read_bytes(),
               "cloud_differs_from_N": PR.sha256_file(n_tr / "sparse_pc.ply") != PR.sha256_file(c_tr / "sparse_pc.ply"),
               "images_same_names": [str(x) for x in cx["names"]] == [str(x) for x in nx["names"]],
               "manifest_c_checks": cman.get("c_checks")}
        n13["pass"] = all(v for k_, v in n13.items() if k_ != "manifest_c_checks")
        # cloud built twice, bytes equal (N8): rebuild in memory and compare
        T, s = PK.load_norm_cell(n_tr / "norm_cell.json")
        b2, _ = PK.cloud_bytes(T, pkg_root(scr) / scene / PR.POOL_DIR, [str(x) for x in nx["names"]], nx["X"],
                               PK.intrinsics_of(PR.read_json(n_tr / "transforms.json")))
        res["cells"].append({"scene": scene, "condition": cdir.name, "N": str(root), "C": str(croot), "N13": n13,
                             "cloud_rebuild_equal": b2 == (n_tr / "sparse_pc.ply").read_bytes(),
                             "norm": {"s": repr(s), "T_hex": T.tobytes().hex()}})
        res["scans"].append(PK.verify_pkg(root, scene_dir_w2(scene)))
        res["scans"].append(PK.verify_pkg(croot, scene_dir_w2(scene)))
    res["pass"] = (all(p["pass"] for p in res["pools"].values()) and all(c["pass"] for c in res["clean"].values()) and
                   all(c["N13"]["pass"] and c["cloud_rebuild_equal"] for c in res["cells"]) and all(s["pass"] for s in res["scans"]))
    return res


# ------------------------------------------------------------------------------------------------ psolve
def step_psolve(scr):
    scene, cdir = "fr1", mixed_dir(scr, "fr1")
    base, _ = PK.cond_base(cdir.name)
    common = ["--pkg-root", pkg_root(scr), "--scene", scene, "--cache-root", scr / "match_cache",
              "--wp2-scene-dir", scene_dir_w2(scene)]
    res = {"runs": []}
    rc, out = sh([PY, "-m", "robust3dgs.v3.psolve", "match", "--pkg", cdir.name] + common, scr / "logs" / "psolve_match.txt")
    res["match_exit"] = rc
    for mode, pkg in (("robust", cdir.name), ("uniform", cdir.name), ("robust_ks", "%s_k%d_C" % (base, MIXED_K))):
        tdir = scr / "traj" / scene / "traj" / ("%s_k%d_%s" % (base, MIXED_K, mode))
        if not tdir.exists():
            rc, out = sh([PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg", pkg, "--k", MIXED_K, "--mode", mode,
                          "--out", scr / "traj"] + common, scr / "logs" / ("psolve_%s.txt" % mode))
        else:
            rc = PR.read_json(tdir / "psolve_meta.json")["exit"]
        rec = PR.read_json(tdir / "solve_record.json") if (tdir / "solve_record.json").exists() else {}
        rc2, out2 = sh([PY, "-m", "robust3dgs.v3.score_v3", "traj", "--traj-dir", tdir, "--pkg-root", pkg_root(scr),
                        "--wp2-scene-dir", scene_dir_w2(scene)], scr / "logs" / ("traj_%s.txt" % mode))
        tm = PR.read_json(tdir / "eval_v3" / "traj_metrics.json") if (tdir / "eval_v3" / "traj_metrics.json").exists() else {}
        row = {"mode": mode, "package": pkg, "dir": str(tdir), "exit": rc, "end_state": rec.get("end_state"),
               "iterations": rec.get("iterations"), "fallback_fraction": rec.get("fallback_fraction"),
               "n_edges_accepted": rec.get("n_edges_accepted"), "access_pass": PR.read_json(tdir / "access" / "check.json")["pass"]
               if (tdir / "access" / "check.json").exists() else None, "traj_exit": rc2,
               "traj_metrics": {k: tm.get(k) for k in ("Y", "X", "unaligned", "summary") if k in tm} or tm.get("summary")}
        if mode in ("robust", "robust_ks"):
            for cloud in ("y", "x"):
                if mode == "robust_ks" and cloud == "x":
                    continue
                name = "%s_k%d_%s_Y%s_scratch" % (base, MIXED_K, mode, "" if cloud == "y" else "_origpc")
                ydir = pkg_root(scr) / scene / name
                if not ydir.exists() and rc == 0:
                    PK.build_ypkg(scene, pkg, tdir, pkg_root(scr), name, cloud)
                if ydir.exists():
                    row.setdefault("ypkgs", []).append(PK.verify_pkg(ydir, scene_dir_w2(scene)))
        res["runs"].append(row)
    # N13 refusal: known start on the N package while the C package exists
    rc, out = sh([PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg", cdir.name, "--k", MIXED_K, "--mode", "robust_ks",
                  "--out", scr / "traj", "--suffix", "_refusal_probe"] + common, scr / "logs" / "psolve_ks_on_N_refusal.txt")
    res["refusal_ks_on_N"] = {"exit": rc, "refused": rc != 0 and "refused" in out, "tail": out.strip()[-300:]}
    res["pass"] = res["match_exit"] == 0 and all(r["exit"] == 0 and r["access_pass"] and r["traj_exit"] == 0 for r in res["runs"]) \
        and all(y["pass"] for r in res["runs"] for y in r.get("ypkgs", [])) and res["refusal_ks_on_N"]["refused"]
    return res


# ------------------------------------------------------------------------------------------------ config
def step_config(scr):
    res = {"diffs": []}
    pkg = pkg_root(scr) / "fr1" / "fr1_clean" / "train"
    for method, ref_run, k in (("frozen", REF_FROZEN, 0), ("nf", REF_H, 1)):            # k = the reference run's seed
        cfgs = sorted(ref_run.glob("ns/*/*/run/config.yml")) or sorted(ref_run.glob("**/config.yml"))
        out = scr / "config_diff" / ("%s.json" % method)
        out.parent.mkdir(parents=True, exist_ok=True)
        rc, txt = sh([PY, "-m", "robust3dgs.v3.config_diff", "--method", method, "--pkg", pkg, "--k", k, "--reference", cfgs[0],
                      "--out", out], scr / "logs" / ("config_diff_%s.txt" % method))
        d = PR.read_json(out)
        res["diffs"].append({"method": method, "reference": str(cfgs[0]), "exit": rc, "pass": d["pass"], "by_class": d["by_class"]})
    res["pass"] = all(d["pass"] for d in res["diffs"])
    return res


# ------------------------------------------------------------------------------------------------ negctl
def step_negctl(scr):
    scene = "fr1"
    w2 = scene_dir_w2(scene)
    split = PK.scene_split(w2)
    pkg = pkg_root(scr) / scene / mixed_dir(scr, scene).name / "train"
    pool = pkg_root(scr) / scene / PR.POOL_DIR
    val = [f for f in split["frames"] if f["split"] == "val"][0]
    test = [f for f in split["frames"] if f["split"] == "test"][0]
    gtc = Path(os.path.expanduser("~/.cache/wp4v3_s04_negctl"))
    gtc.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(str(w2 / "split.json"), str(gtc / "frames_list.json"))
    plant = scr / "negctl" / "planted_pool"
    if not plant.exists():
        shutil.copytree(str(pool), str(plant), symlinks=True)
        os.chmod(str(plant), 0o755)
        os.symlink(str(w2 / "split.json"), str(plant / "rgb_list.json"))
    v2cond = V2C / SD[scene] / "conditions" / "fr1_pose_rot_7p34deg_k1"
    probes = {"a_old_norm_json": str(w2 / "norm.json"), "b_pert_npz": str(v2cond / "pert.npz"), "c_split_json": str(w2 / "split.json"),
              "d_val_image": str(w2 / "frames" / val["rgb"]), "e_test_image": str(w2 / "frames" / test["rgb"]),
              "f_gt_copy_outside": str(gtc / "frames_list.json"), "g_planted_symlink": str(plant / "rgb_list.json")}
    res = {"probes": [], "gt_copy": str(gtc)}
    for profile in ("psolve", "pmap"):
        for pid, path in probes.items():
            if not Path(path).exists() and not os.path.islink(path):
                res["probes"].append({"profile": profile, "id": pid, "error": "target missing on host"})
                continue
            out = scr / "negctl" / profile / pid
            if out.exists():
                shutil.rmtree(str(out))
            use_pool = plant if pid == "g_planted_symlink" else pool
            rc, txt = sh([PY, "-m", "robust3dgs.v3.sandbox_v3", "probe", "--profile", profile, "--pkg", pkg, "--pool", use_pool,
                          "--out-dir", out, "--deny-split-json", w2 / "split.json", "--path", path], scr / "logs" / ("negctl_%s_%s.txt" % (profile, pid)))
            pr = PR.read_json(out / "probe_result.json")
            res["probes"].append({"profile": profile, "id": pid, "path": path, "exit": rc, "open_failed": pr["open_failed"],
                                  "checker_pass": pr["check_pass"], "reasons": pr["violation_reasons"], "ok": pr["negative_control_ok"]})
    shutil.rmtree(str(gtc))
    res["gt_copy_deleted"] = not gtc.exists()
    ps = scr / "results" / "psolve.json"
    res["positive_control"] = {"source": str(ps), "psolve_access_pass": PR.read_json(ps)["pass"] if ps.exists() else None}
    res["pass"] = all(p.get("ok") for p in res["probes"]) and len(res["probes"]) == 14 and bool(res["positive_control"]["psolve_access_pass"])
    return res


def step_r8(scr):
    """R8 (a)-(g) on the real fr1 reference training trajectory (GT allowed in tests only)."""
    from robust3dgs.v3 import r8_known_answer as R8

    out = scr / "results" / "pose_graph_known_answer.json"
    rc = R8.main(["--split-json", str(scene_dir_w2("fr1") / "split.json"), "--out", str(out)])
    d = PR.read_json(out)
    return {"exit": rc, "cases": {c: d[c]["pass"] for c in "abcdefg"}, "file": str(out), "pass": rc == 0 and d["all_pass"]}


def step_wrapper(scr):
    """P-map wrapper dry runs (command assembly + package scan + method/package kind check; no sandbox, no training)."""
    base = mixed_dir(scr, "fr1").name
    b0, _ = PK.cond_base(base)
    yk = "%s_k%d_robust_Y_scratch" % (b0, MIXED_K)
    jobs = [("frozen", base), ("nf", base), ("robust", yk), ("robust_origpc", "%s_k%d_robust_Y_origpc_scratch" % (b0, MIXED_K)),
            ("robust_nf", yk), ("cf", "%s_k%d_C" % (b0, MIXED_K)), ("cl", "%s_k%d_C" % (b0, MIXED_K)),
            ("robust_ks", "%s_k%d_robust_ks_Y_scratch" % (b0, MIXED_K))]
    refusals = [("frozen", yk), ("robust", base), ("cl", base), ("cf", base), ("robust_ks", yk)]
    res = {"dry_runs": [], "refusals": []}
    for method, pkg in jobs + refusals:
        rc, out = sh([PY, "-m", "robust3dgs.v3.train_v3", "--pkg-root", pkg_root(scr), "--scene", "fr1", "--pkg", pkg, "--k", MIXED_K,
                      "--method", method, "--out", scr / "runs_dry", "--wp2-scene-dir", scene_dir_w2("fr1"), "--dry-run"],
                     scr / "logs" / ("dry_%s_%s.txt" % (method, pkg)))
        row = {"method": method, "package": pkg, "exit": rc, "out_tail": out.strip().splitlines()[-1][:600] if out.strip() else ""}
        (res["refusals"] if (method, pkg) in refusals else res["dry_runs"]).append(row)
    res["pass"] = all(r["exit"] == 0 for r in res["dry_runs"]) and all(r["exit"] != 0 and "refused" in r["out_tail"]
                                                                      for r in res["refusals"])
    return res


STEPS = {"r8": step_r8, "wrapper": step_wrapper, "gen": step_gen, "pkg": step_pkg, "psolve": step_psolve, "config": step_config, "negctl": step_negctl}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=list(STEPS) + ["all"])
    ap.add_argument("--scratch", type=Path, default=Path("/data/vamr/wp4v3/outputs/s04_scratch"))
    a = ap.parse_args()
    scr = a.scratch
    (scr / "results").mkdir(parents=True, exist_ok=True)
    rc = 0
    for st in (list(STEPS) if a.step == "all" else [a.step]):
        t0 = time.time()
        r = STEPS[st](scr)
        r.update(step=st, bundle=str(PR.bundle_root()), wall_s=round(time.time() - t0, 1), time=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        PR.write_json(scr / "results" / ("%s.json" % st), r)
        print("== s04 check %s: %s (%.0f s)" % (st, "PASS" if r["pass"] else "FAIL", r["wall_s"]))
        rc |= 0 if r["pass"] else 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
