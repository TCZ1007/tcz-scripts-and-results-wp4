"""s05 (EXPERIMENT_PLAN §4 s05): conditions, packages, match caches, pose graphs, trajectory metrics, Y packages (CPU).
Run on tool with bundle c on PYTHONPATH (env nerfstudio_wp2, CUDA hidden), through s05_data.sh:

    python s05_data.py <step> [--workers N]
steps (in this order):
  k12      full-name collision check of the 18 new condition folders (DECISIONS K12) + run/traj name check; refuses on a
           collision outside the s04 scratch tree
  gen      generator reproduction (K5) in group repro_s05 of the v3 generator workspace, then the 18 condition folders
           (group conditions) + every generator check (s03_70) + measured l_hat of every component
  pkg      frame pools; 26 N packages (18 new + 2 Clean + 4 drift + 2 R0 k1); 18 C packages (N13); K4 / N8 on Clean;
           N2 scan (package.verify_pkg) + an independent isolation scan of every package (file list, grep of the val/test
           frame names in every byte, held-out pose distance)
  match    the two match caches (one per scene; every package of a scene must map to the same cache key)
  solve    pose graphs (P-solve, sandboxed): Robust + Uniform on 24 core + 12 drift seed-cells, known start on 24 core
           cells (96); --only smoke = fr1 Clean k3 robust only
  traj     scorer side (P-score): R9 edge diagnostics + trajectory metrics of the 96, and the input X metrics (Frozen) of
           every N package
  ypkg     Y packages: robust on the 24 core cells (cloud Y), robust_origpc and robust_ks on Mixed k3-k5 (36) + scans
  stats    summary of the 96 (end states, fallback, components, accepted / rejected edges, edge errors, centre RMSE)
Results: /home/ryan/ws/vamr/wp4v3/outputs/s05/results/<step>.json; logs in outputs/s05/logs/.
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR

WS = Path("/home/ryan/ws/vamr/wp4v3")
GEN = WS / "data" / "gen_ws"
PKG = WS / "data" / "pkg"
OUT = WS / "outputs"
CACHE = OUT / "match_cache_v3"
S5 = OUT / "s05"
RES = S5 / "results"
LOGS = S5 / "logs"
W2 = Path("/home/ryan/ws/vamr/wp2v2/data")
V2C = Path("/home/ryan/ws/vamr/wp4v2/outputs/vamr/wp2v2/data")
SD = PR.SCENE_DIR
PY = sys.executable
SCENES = ("fr1", "fr3")
KS = (3, 4, 5)
MIXED = [("pose_rot", 2.0), ("pose_trans", 3.0)]                       # N7
L5_K1 = {("fr1", "rot"): "fr1_pose_rot_7p34deg_k1", ("fr3", "rot"): "fr3_pose_rot_4p44deg_k1",
         ("fr1", "trans"): "fr1_pose_trans_7p46cm_k1", ("fr3", "trans"): "fr3_pose_trans_12p6cm_k1"}
EXPECTED_NAMES = {  # DECISIONS N4
    "fr1": ["fr1_pose_rot_7p34deg_k%d", "fr1_pose_trans_7p46cm_k%d", "fr1_pose_rot_2deg__pose_trans_3cm_k%d"],
    "fr3": ["fr3_pose_rot_4p44deg_k%d", "fr3_pose_trans_12p6cm_k%d", "fr3_pose_rot_2deg__pose_trans_3cm_k%d"]}
DRIFT = {"fr1": ["fr1_drift_scale_1p62pct", "fr1_drift_yaw_0p165degpm"],
         "fr3": ["fr3_drift_scale_1p15pct", "fr3_drift_yaw_0p0981degpm"]}
R0_K1 = {"fr1": "fr1_pose_trans_7p46cm_k1", "fr3": "fr3_pose_trans_12p6cm_k1"}
REPRO = [("fr1", "fr1_pose_rot_7p34deg_k1"), ("fr3", "fr3_pose_trans_12p6cm_k1")]


# ------------------------------------------------------------------------------------------------ helpers
def sh(cmd, log, env=None):
    t0 = time.time()
    p = subprocess.run([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    Path(log).parent.mkdir(parents=True, exist_ok=True)
    Path(log).write_text("$ %s\n%s\n# exit %d, %.1f s\n" % (" ".join(map(str, cmd)), p.stdout, p.returncode, time.time() - t0))
    print("$ %s -> exit %d (%.1f s)" % (" ".join(map(str, cmd))[:200], p.returncode, time.time() - t0), flush=True)
    return p.returncode, p.stdout


def wsd(scene):
    return W2 / SD[scene]


def comps_of(kind_key, scene):
    if kind_key == "mixed":
        return list(MIXED)
    man = PR.read_json(V2C / SD[scene] / "conditions" / L5_K1[(scene, kind_key)] / "CONDITION_MANIFEST.json")
    return [(c["kind"], c["level"]) for c in man["components"]]


def new_conditions():
    """the 18 new folders: (scene, condition key, comps, k, name)."""
    V, VC, _ = PR.wp2gen()
    rows = []
    for scene in SCENES:
        for ci, ck in enumerate(("rot", "trans", "mixed")):
            comps = comps_of(ck, scene)
            for k in KS:
                name = V.cond_name(scene, VC.normalize_comps(comps), k)
                if name != EXPECTED_NAMES[scene][ci] % k:
                    raise SystemExit("name %s != DECISIONS N4 %s" % (name, EXPECTED_NAMES[scene][ci] % k))
                rows.append({"scene": scene, "cond": ck, "comps": comps, "k": k, "name": name})
    return rows


def new_dir(r):
    return GEN / "data" / SD[r["scene"]] / "conditions" / r["name"]


def core_cells():
    """24 core seed-cells: (scene, cond key, N package, k, C package or None)."""
    out = []
    for scene in SCENES:
        for k in KS:
            out.append({"scene": scene, "cond": "clean", "pkg": "%s_clean" % scene, "k": k, "cpkg": None})
        for r in new_conditions():
            if r["scene"] == scene:
                base, _ = PK.cond_base(r["name"])
                out.append({"scene": scene, "cond": r["cond"], "pkg": r["name"], "k": r["k"], "cpkg": "%s_k%d_C" % (base, r["k"])})
    return out


def drift_cells():
    return [{"scene": s, "cond": "drift_scale" if "scale" in d else "drift_yaw", "pkg": d, "k": k, "cpkg": None}
            for s in SCENES for d in DRIFT[s] for k in KS]


def n_packages():
    """26 N packages: (scene, condition folder)."""
    rows = [(r["scene"], new_dir(r)) for r in new_conditions()]
    for s in SCENES:
        rows.append((s, V2C / SD[s] / "conditions" / ("%s_clean" % s)))
        rows += [(s, V2C / SD[s] / "conditions" / d) for d in DRIFT[s]]
        rows.append((s, V2C / SD[s] / "conditions" / R0_K1[s]))
    return rows


def traj_dir(scene, name):
    return OUT / scene / "traj" / name


def traj_jobs():
    jobs = []
    for c in core_cells() + drift_cells():
        base, _ = PK.cond_base(c["pkg"])
        for mode in ("robust", "uniform"):
            jobs.append(dict(c, mode=mode, solve_pkg=c["pkg"], name="%s_k%d_%s" % (base, c["k"], mode)))
    for c in core_cells():
        base, _ = PK.cond_base(c["pkg"])
        jobs.append(dict(c, mode="robust_ks", solve_pkg=c["cpkg"] or c["pkg"], name="%s_k%d_robust_ks" % (base, c["k"])))
    return jobs


def save(step, res):
    RES.mkdir(parents=True, exist_ok=True)
    res.update(step=step, bundle=str(PR.bundle_root()), time=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    PR.write_json(RES / ("%s.json" % step), res)


# ------------------------------------------------------------------------------------------------ k12
def step_k12(a):
    names = [r["name"] for r in new_conditions()]
    roots = ["/home/ryan/ws/vamr", "/data/vamr", "/data/vamr-va"]
    expr = []
    for n in names:
        expr += ["-name", n, "-o"]
    cmd = ["find", "-H"] + roots + ["-type", "d", "("] + expr[:-1] + [")", "-print", "-prune"]
    t0 = time.time()
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    hits = sorted(set(p.stdout.split()))
    scratch_prefix = ("/data/vamr/wp4v3/outputs/s04_scratch/", "/home/ryan/ws/vamr/wp4v3/outputs/s04_scratch/",
                      "/data/vamr/wp4v3/outputs/s04_dev/", "/home/ryan/ws/vamr/wp4v3/outputs/s04_dev/")
    scratch = [h for h in hits if h.startswith(scratch_prefix)]
    real = [h for h in hits if not h.startswith(scratch_prefix)]
    runs = []
    for s in SCENES:
        for d in ("runs", "traj"):
            p2 = OUT / s / d
            if p2.exists():
                runs += [str(x) for x in p2.iterdir()]
    pkgs = [str(x) for x in PKG.iterdir()] if PKG.exists() else []
    res = {"names": names, "n_names": len(names), "roots": roots, "find_wall_s": round(time.time() - t0, 1),
           "find_stderr_tail": p.stderr.strip()[-500:], "hits_scratch_s04": scratch, "hits_collision": real,
           "existing_runs_or_traj": runs, "existing_pkg_entries": pkgs, "gen_ws_exists": GEN.exists()}
    res["pass"] = not real and not runs and not pkgs and not GEN.exists()
    save("k12", res)
    return res["pass"]


# ------------------------------------------------------------------------------------------------ gen
def step_gen(a):
    V, VC, _ = PR.wp2gen()
    if not (GEN / "scripts").exists():
        raise SystemExit("generator workspace %s missing: run s04_gen_ws.sh first" % GEN)
    res = {"reproduction": [], "conditions": []}
    for scene, name in REPRO:
        old = V2C / SD[scene] / "conditions" / name
        man = PR.read_json(old / "CONDITION_MANIFEST.json")
        comps = [(c["kind"], c["level"]) for c in man["components"]]
        k = int(man["k"])
        new = GEN / "data" / SD[scene] / "repro_s05" / name
        if not new.exists():
            sh([PY, GEN / "scripts" / "s03_60_make_condition.py", scene] + sum([["--comp", "%s=%r" % c] for c in comps], []) +
               ["--k", k, "--group", "repro_s05"], LOGS / ("gen_repro_%s.txt" % name))
        ih_old, _ = V.input_hash(str(old), "fixed", k, k)
        ih_new, _ = V.input_hash(str(new), "fixed", k, k)
        same = {f: PR.sha256_file(old / f) == PR.sha256_file(new / f) for f in ("transforms.json", "sparse_pc.ply", "pert.npz")}
        res["reproduction"].append({"scene": scene, "name": name, "input_hash_existing": ih_old, "input_hash_rebuilt": ih_new,
                                    "equal": ih_old == ih_new, "files_bytes_equal": same})
    if not all(r["equal"] for r in res["reproduction"]):
        res["pass"] = False
        save("gen", res)
        raise SystemExit("K5 reproduction failed: no v3 condition folder generated")
    for r in new_conditions():
        d = new_dir(r)
        if not d.exists():
            rc, out = sh([PY, GEN / "scripts" / "s03_60_make_condition.py", r["scene"]] +
                         sum([["--comp", "%s=%r" % c] for c in r["comps"]], []) + ["--k", r["k"], "--group", "conditions"],
                         LOGS / ("gen_%s.txt" % r["name"]))
            if rc != 0:
                res["conditions"].append({"name": r["name"], "make_exit": rc})
                continue
        cj = RES / "gencheck" / ("%s.json" % r["name"])
        cj.parent.mkdir(parents=True, exist_ok=True)
        rc, _ = sh([PY, GEN / "scripts" / "s03_70_check_condition.py", d, "--out", cj], LOGS / ("gencheck_%s.txt" % r["name"]))
        chk = PR.read_json(cj)
        st = PR.read_json(d / "pert_stats.json")
        man = PR.read_json(d / "CONDITION_MANIFEST.json")
        comps = {kd: {"request": v.get("request"), "l_hat": v.get("l_hat"), "unit": v.get("unit")}
                 for kd, v in (st.get("components") or {}).items()}
        res["conditions"].append({"scene": r["scene"], "cond": r["cond"], "k": r["k"], "name": r["name"], "dir": str(d),
                                  "check_exit": rc, "checks_ok": rc == 0 and chk["ok"], "items": chk["items"],
                                  "components": comps, "n_train_kept": man.get("n_train_kept"),
                                  "cloud_sha256": man["pointcloud"]["sha256"]})
    res["n_ok"] = sum(1 for c in res["conditions"] if c.get("checks_ok"))
    res["pass"] = res["n_ok"] == 18 and len(res["conditions"]) == 18
    save("gen", res)
    return res["pass"]


# ------------------------------------------------------------------------------------------------ pkg
def stems_heldout(scene):
    split = PK.scene_split(wsd(scene))
    held = [f for f in split["frames"] if f["split"] in ("val", "test")]
    stems = sorted({os.path.basename(f[k]).rsplit(".", 1)[0] for f in held for k in ("rgb", "depth")})
    G = np.array([f["c2w_cv"] for f in held], dtype=np.float64)
    return stems, G


def iso_scan(pkg_dir: Path, scene: str) -> dict:
    """independent isolation scan of <pkg>/train (scripted grep + pose distance), separate from package.verify_pkg."""
    train = pkg_dir / "train"
    stems, Gh = stems_heldout(scene)
    files, links, sub = [], [], []
    for dp, dns, fns in os.walk(str(train)):
        for n in dns + fns:
            if os.path.islink(os.path.join(dp, n)):
                links.append(n)
        sub += dns
        files += fns
    allowed = set(PR.TRAIN_PKG_FILES) | (set(PR.Y_PKG_EXTRA) if (train / "Y.npz").exists() else set())
    pat = S5 / "tmp" / ("stems_%s.txt" % scene)
    pat.parent.mkdir(parents=True, exist_ok=True)
    pat.write_text("\n".join(stems) + "\n")
    g = subprocess.run(["grep", "-r", "-a", "-l", "-F", "-f", str(pat), str(train)], stdout=subprocess.PIPE, text=True)
    hits = g.stdout.split()
    g2 = subprocess.run(["grep", "-r", "-a", "-l", "-i", "-E", "groundtruth|split\\.json|norm\\.json|pert\\.npz|/score/|sealed",
                         str(train)], stdout=subprocess.PIPE, text=True)
    dmin = float("inf")
    for f in ("X.npz", "Y.npz"):
        if (train / f).exists():
            z = np.load(str(train / f), allow_pickle=False)
            A = np.asarray(z[f[0]], dtype=np.float64)
            dmin = min(dmin, float(np.abs(A[:, None, :3, :4] - Gh[None, :, :3, :4]).max(axis=(2, 3)).min()))
    ok = (set(files) == allowed and not links and not sub and g.returncode == 1 and not hits and dmin > 1e-6)
    return {"pkg": pkg_dir.name, "files": sorted(files), "allowed_exact": set(files) == allowed, "symlinks": links,
            "subdirs": sub, "grep_heldout_names_exit": g.returncode, "grep_heldout_hits": hits,
            "grep_gt_paths_hits": g2.stdout.split(), "min_heldout_metric_pose_distance": dmin, "n_stems": len(stems),
            "pass": bool(ok)}


def scan_all(pkgs):
    rows = []
    for scene, name in pkgs:
        d = PKG / scene / name
        v = PK.verify_pkg(d, wsd(scene))
        i = iso_scan(d, scene)
        man = PR.read_json(d / "train" / "PKG_MANIFEST.json")
        rows.append({"scene": scene, "pkg": name, "kind": man["kind"], "verify_pass": v["pass"], "verify_problems": v["problems"],
                     "iso_pass": i["pass"], "iso": i, "manifest_sha256": PR.sha256_file(d / "train" / "PKG_MANIFEST.json"),
                     "pass": v["pass"] and i["pass"]})
    return rows


def step_pkg(a):
    res = {"pools": {}, "builds": [], "clean": {}}
    for scene in SCENES:
        pool = PKG / scene / PR.POOL_DIR
        if not pool.exists():
            PK.build_pool(scene, wsd(scene), PKG)
        res["pools"][scene] = PK.check_pool(pool, PK.scene_split(wsd(scene)))
    jobs_n = [(s, d) for s, d in n_packages() if not (PKG / s / d.name).exists()]

    def build(cmd, log):
        rc, out = sh(cmd, log)
        return {"cmd": " ".join(map(str, cmd[2:])), "exit": rc, "tail": out.strip()[-300:]}

    with ThreadPoolExecutor(a.workers) as ex:
        res["builds"] += list(ex.map(lambda sd: build([PY, "-m", "robust3dgs.v3.package", "cell", "--scene", sd[0], "--cond-dir", sd[1],
                                                      "--wp2-scene-dir", wsd(sd[0]), "--pkg-root", PKG],
                                                     LOGS / ("pkg_N_%s.txt" % sd[1].name)), jobs_n))
    jobs_c = [r for r in new_conditions() if not (PKG / r["scene"] / ("%s_k%d_C" % (PK.cond_base(r["name"])[0], r["k"]))).exists()]
    with ThreadPoolExecutor(a.workers) as ex:
        res["builds"] += list(ex.map(lambda r: build([PY, "-m", "robust3dgs.v3.package", "cinput", "--scene", r["scene"], "--cond-dir",
                                                     new_dir(r), "--wp2-scene-dir", wsd(r["scene"]), "--pkg-root", PKG, "--k", r["k"]],
                                                    LOGS / ("pkg_C_%s.txt" % r["name"])), jobs_c))
    for scene in SCENES:                                                           # K4 + N8 on Clean (blocking)
        clean = V2C / SD[scene] / "conditions" / ("%s_clean" % scene)
        tr = PKG / scene / ("%s_clean" % scene) / "train"
        old = PR.read_json(wsd(scene) / "norm.json")
        T_new, s_new = PK.load_norm_cell(tr / "norm_cell.json")
        T_old = np.frombuffer(bytes.fromhex(old["T_float32_hex"]), dtype=np.float32).reshape(3, 4)
        res["clean"][scene] = {"K4_T_bitwise": T_new.tobytes() == T_old.tobytes(), "K4_s_bitwise": repr(s_new) == repr(float(old["scale"])),
                               "s_new": repr(s_new), "s_old": repr(float(old["scale"])),
                               "N8_cloud_bytes_equal": (tr / "sparse_pc.ply").read_bytes() == (clean / "sparse_pc.ply").read_bytes()}
        res["clean"][scene]["pass"] = all(v for k, v in res["clean"][scene].items() if k.startswith(("K4", "N8")))
    pk = [(s, d.name) for s, d in n_packages()] + [(r["scene"], "%s_k%d_C" % (PK.cond_base(r["name"])[0], r["k"])) for r in new_conditions()]
    res["scans"] = scan_all(pk)
    res["n_N"] = sum(1 for r in res["scans"] if r["kind"] == "N")
    res["n_C"] = sum(1 for r in res["scans"] if r["kind"] == "C")
    res["n_scan_pass"] = sum(1 for r in res["scans"] if r["pass"])
    res["pass"] = (all(p["pass"] for p in res["pools"].values()) and all(b["exit"] == 0 for b in res["builds"]) and
                   all(c["pass"] for c in res["clean"].values()) and res["n_N"] == 26 and res["n_C"] == 18 and res["n_scan_pass"] == 44)
    save("pkg", res)
    return res["pass"]


# ------------------------------------------------------------------------------------------------ match
def step_match(a):
    from robust3dgs.v3 import match_v3 as MV

    res = {"scenes": {}}
    for scene in SCENES:
        pool = PKG / scene / PR.POOL_DIR
        names = [n for n in os.listdir(str(PKG / scene)) if n != PR.POOL_DIR and not n.startswith(".")]
        keys = {n: MV.cache_key(MV.cache_inputs(PKG / scene / n / "train", pool, scene)) for n in sorted(names)}
        rc, out = sh([PY, "-m", "robust3dgs.v3.psolve", "match", "--pkg-root", PKG, "--scene", scene, "--pkg", "%s_clean" % scene,
                      "--cache-root", CACHE, "--wp2-scene-dir", wsd(scene)], LOGS / ("match_%s.txt" % scene))
        key = keys["%s_clean" % scene]
        cdir = CACHE / key
        meta = PR.read_json(cdir / "meta.json") if (cdir / "meta.json").exists() else {}
        chk = PR.read_json(cdir / "access" / "check.json") if (cdir / "access" / "check.json").exists() else {}
        res["scenes"][scene] = {"exit": rc, "key": key, "all_packages_same_key": len(set(keys.values())) == 1,
                                "n_packages": len(keys), "access_pass": chk.get("pass"), "n_violations": chk.get("n_violations"),
                                "meta_keys": sorted(meta)[:30], "tail": out.strip()[-400:]}
    res["pass"] = all(v["exit"] == 0 and v["all_packages_same_key"] and v["access_pass"] for v in res["scenes"].values())
    save("match", res)
    return res["pass"]


# ------------------------------------------------------------------------------------------------ solve
def solve_one(j):
    td = traj_dir(j["scene"], j["name"])
    if (td / "psolve_meta.json").exists() and PR.read_json(td / "psolve_meta.json").get("exit") == 0:
        return dict(name=j["name"], exit=0, reused=True)
    if td.exists():
        aside = td.parent / ("%s.attempt_%d" % (td.name, int(time.time())))
        td.rename(aside)
    rc, out = sh([PY, "-m", "robust3dgs.v3.psolve", "solve", "--pkg-root", PKG, "--scene", j["scene"], "--pkg", j["solve_pkg"],
                  "--k", j["k"], "--mode", j["mode"], "--cache-root", CACHE, "--out", OUT, "--wp2-scene-dir", wsd(j["scene"])],
                 LOGS / ("psolve_%s.txt" % j["name"]))
    if not td.exists():
        return dict(name=j["name"], exit=rc, error="traj dir %s not created" % td, tail=out.strip()[-400:])
    return dict(name=j["name"], exit=rc, reused=False, tail=out.strip()[-300:])


def step_solve(a):
    jobs = traj_jobs()
    if a.only == "smoke":
        jobs = [j for j in jobs if j["scene"] == "fr1" and j["pkg"] == "fr1_clean" and j["k"] == 3 and j["mode"] == "robust"]
    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        rows = list(ex.map(solve_one, jobs))
    res = {"n_jobs": len(jobs), "rows": rows, "wall_s": round(time.time() - t0, 1),
           "n_exit0": sum(1 for r in rows if r["exit"] == 0)}
    res["pass"] = res["n_exit0"] == len(jobs)
    save("solve" if a.only != "smoke" else "solve_smoke", res)
    return res["pass"]


# ------------------------------------------------------------------------------------------------ traj
def step_traj(a):
    rows = []

    def one(j):
        td = traj_dir(j["scene"], j["name"])
        if (td / "eval_v3" / "edges.json").exists() and (td / "eval_v3" / "traj_metrics.json").exists():
            return {"name": j["name"], "exit": 0, "reused": True}
        rc, out = sh([PY, "-m", "robust3dgs.v3.score_v3", "traj", "--traj-dir", td, "--pkg-root", PKG, "--wp2-scene-dir", wsd(j["scene"])],
                     LOGS / ("traj_%s.txt" % j["name"]))
        return {"name": j["name"], "exit": rc, "tail": out.strip()[-200:]}

    with ThreadPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one, traj_jobs()))
    inp = []
    for scene, d in n_packages():
        o = OUT / scene / "traj_X" / ("%s.json" % d.name)
        o.parent.mkdir(parents=True, exist_ok=True)
        rc, _ = sh([PY, "-m", "robust3dgs.v3.score_v3", "input", "--pkg-root", PKG, "--scene", scene, "--pkg", d.name, "--out", o],
                   LOGS / ("trajX_%s.txt" % d.name))
        inp.append({"scene": scene, "pkg": d.name, "exit": rc, "file": str(o)})
    res = {"traj": rows, "input_X": inp, "n_traj_ok": sum(1 for r in rows if r["exit"] == 0),
           "n_input_ok": sum(1 for r in inp if r["exit"] == 0)}
    res["pass"] = res["n_traj_ok"] == 96 and res["n_input_ok"] == 26
    save("traj", res)
    return res["pass"]


# ------------------------------------------------------------------------------------------------ ypkg
def ypkg_jobs():
    jobs = []
    for c in core_cells():
        base, _ = PK.cond_base(c["pkg"])
        jobs.append((c["scene"], c["pkg"], traj_dir(c["scene"], "%s_k%d_robust" % (base, c["k"])), "%s_k%d_robust" % (base, c["k"]), "y"))
        if c["cond"] == "mixed":
            jobs.append((c["scene"], c["pkg"], traj_dir(c["scene"], "%s_k%d_robust" % (base, c["k"])),
                         "%s_k%d_robust_origpc" % (base, c["k"]), "x"))
            jobs.append((c["scene"], c["cpkg"], traj_dir(c["scene"], "%s_k%d_robust_ks" % (base, c["k"])),
                         "%s_k%d_robust_ks" % (base, c["k"]), "y"))
    return jobs


def step_ypkg(a):
    builds = []
    jobs = ypkg_jobs()
    if a.only == "smoke":
        jobs = [j for j in jobs if j[3] == "fr1_clean_k3_robust"]

    def one(j):
        scene, ncell, sdir, name, cloud = j
        if (PKG / scene / name).exists():
            return {"name": name, "exit": 0, "reused": True}
        rc, out = sh([PY, "-m", "robust3dgs.v3.package", "ypkg", "--scene", scene, "--n-cell", ncell, "--solve-dir", sdir,
                      "--pkg-root", PKG, "--name", name, "--cloud", cloud], LOGS / ("pkg_Y_%s.txt" % name))
        return {"name": name, "exit": rc, "tail": out.strip()[-300:]}

    with ThreadPoolExecutor(a.workers) as ex:
        builds = list(ex.map(one, jobs))
    scans = scan_all([(j[0], j[3]) for j in jobs])
    res = {"n_jobs": len(jobs), "builds": builds, "scans": scans, "n_scan_pass": sum(1 for s in scans if s["pass"])}
    res["pass"] = all(b["exit"] == 0 for b in builds) and res["n_scan_pass"] == len(jobs)
    save("ypkg" if a.only != "smoke" else "ypkg_smoke", res)
    return res["pass"]


# ------------------------------------------------------------------------------------------------ stats
def step_stats(a):
    rows = []
    for j in traj_jobs():
        td = traj_dir(j["scene"], j["name"])
        rec = PR.read_json(td / "solve_record.json")
        pm = PR.read_json(td / "psolve_meta.json")
        ed = PR.read_json(td / "eval_v3" / "edges.json")
        tm = PR.read_json(td / "eval_v3" / "traj_metrics.json")
        comp = PR.read_json(td / "components.json")
        cost = PR.read_json(td / "cost.json") if (td / "cost.json").exists() else {}
        n_fb = int(round(rec["fallback_fraction"] * PR.N_SPLIT[j["scene"]][0]))
        rows.append({"scene": j["scene"], "cond": j["cond"], "k": j["k"], "mode": j["mode"], "name": j["name"],
                     "package": j["solve_pkg"], "exit": pm["exit"], "access_pass": pm["access_check_pass"],
                     "end_state": rec["end_state"], "iterations": rec["iterations"], "converged": rec["converged"],
                     "initial_cost": rec["initial_cost"], "final_cost": rec["final_cost"],
                     "fallback_fraction": rec["fallback_fraction"], "fallback_frames": n_fb,
                     "n_candidate_edges": rec["n_candidate_edges"], "n_accepted_edges": rec["n_accepted_edges"],
                     "rejected_by_reason": rec["rejected_by_reason"], "components": comp["n_components"],
                     "components_more_than_one": comp["more_than_one"],
                     "edge_err_trans_cm_median": ed["trans_err_cm"]["median"], "edge_err_trans_cm_p90": ed["trans_err_cm"]["p90"],
                     "edge_err_rot_deg_median": ed["rot_err_deg"]["median"], "edge_err_rot_deg_p90": ed["rot_err_deg"]["p90"],
                     "Y_centre_rmse_cm": tm["Y"]["all"]["centre_rmse_cm"], "Y_rot_err_mean_deg": tm["Y"]["all"]["rot_err_mean_deg"],
                     "Y_centre_rmse_cm_frames_1_on": tm["Y"]["frames_1_on"]["centre_rmse_cm"],
                     "X_centre_rmse_cm": tm["X"]["all"]["centre_rmse_cm"], "X_rot_err_mean_deg": tm["X"]["all"]["rot_err_mean_deg"],
                     "Y_rpe1_trans_cm": tm["Y"]["all"].get("rpe1_trans_rms_cm"), "Y_aligned_ate_cm": tm["Y"]["aligned_ate_cm_diag"],
                     "solve_total_wall_s": cost.get("solve_total_wall_s"), "pose_graph_wall_s": cost.get("pose_graph_wall_s"),
                     "edges_wall_s": cost.get("edges_wall_s")})
    agg = {}
    for scene in SCENES:
        for mode in ("robust", "uniform", "robust_ks"):
            rr = [r for r in rows if r["scene"] == scene and r["mode"] == mode]
            nc = sum(r["n_candidate_edges"] for r in rr)
            na = sum(r["n_accepted_edges"] for r in rr)
            rej = {}
            for r in rr:
                for kk, v in r["rejected_by_reason"].items():
                    rej[kk] = rej.get(kk, 0) + v
            agg["%s_%s" % (scene, mode)] = {
                "n": len(rr), "accepted_fraction": na / nc if nc else None, "n_candidates": nc, "n_accepted": na,
                "rejected_by_reason": rej, "fallback_frames_total": sum(r["fallback_frames"] for r in rr),
                "fallback_frames_max": max((r["fallback_frames"] for r in rr), default=None),
                "end_states": {s: sum(1 for r in rr if r["end_state"] == s) for s in ("converged", "stalled", "max_iter", "solver_failed")},
                "components_gt1": sum(1 for r in rr if r["components_more_than_one"]),
                "access_pass": sum(1 for r in rr if r["access_pass"]),
                "clean_centre_rmse_cm": {r["k"]: r["Y_centre_rmse_cm"] for r in rr if r["cond"] == "clean"},
                "clean_X_centre_rmse_cm": {r["k"]: r["X_centre_rmse_cm"] for r in rr if r["cond"] == "clean"}}
    xin = {}
    for scene, d in n_packages():
        f = OUT / scene / "traj_X" / ("%s.json" % d.name)
        x = PR.read_json(f)["X"]["all"]
        xin[d.name] = {"centre_rmse_cm": x["centre_rmse_cm"], "rot_err_mean_deg": x["rot_err_mean_deg"]}
    res = {"rows": rows, "aggregate": agg, "frozen_X": xin, "n": len(rows),
           "n_end_state_recorded": sum(1 for r in rows if r["end_state"] in ("converged", "stalled", "max_iter", "solver_failed")),
           "n_access_pass": sum(1 for r in rows if r["access_pass"])}
    res["pass"] = res["n"] == 96 and res["n_end_state_recorded"] == 96 and res["n_access_pass"] == 96
    save("stats", res)
    return res["pass"]


STEPS = {"k12": step_k12, "gen": step_gen, "pkg": step_pkg, "match": step_match, "solve": step_solve, "traj": step_traj,
         "ypkg": step_ypkg, "stats": step_stats}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=list(STEPS))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    t0 = time.time()
    ok = STEPS[a.step](a)
    print("== s05 %s%s: %s (%.0f s)" % (a.step, " " + a.only if a.only else "", "PASS" if ok else "FAIL", time.time() - t0), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
