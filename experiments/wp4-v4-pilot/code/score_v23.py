#!/usr/bin/env python3
"""Scoring of the final experiment, validation views only (FROZEN_RULES_v4_pose.md 23.6-23.8, 23.12).  The test split is
never rendered here.  Run through code/score_v23.sh (bundle environment; pauses the GPU queue while it renders).

    python score_v23.py score --subs 1a[,1c,...]   official val scoring (score_v3: N, SSIM, LPIPS, depth MAE) of every
                                                   trained run of the sub-phases, then P (scripts/expo_metering_probe.py,
                                                   section 13, unchanged) for the configurations with the exposure gain
    python score_v23.py table [--subs ...]         comparisons of 23.7 on the cells that have all three seeds; partial
                                                   cells are listed with their deltas and "pending"
                                                   -> outputs/final_v23/tables/final_v23.{json,md}
    python score_v23.py test --final [--part main] [--dry-run]   23.2 / 23.8 / 23.44: the test split, every run once.  --part main:
                                                   the runs of the main text (the queue of the appendix is paused);
                                                   without it: the rest, at the very end.  Refuses while a prep, another
                                                   scoring or (at the end) a queue runs, or a row of the part is still
                                                   trainable or has no validation score; official test
                                                   scoring (sealed_v3/) and P on the test views of every trained run that
                                                   has no test score yet, then -> tables/final_v23_test.{json,md}

PSNR used for verdicts: P for configurations with the per-frame gain (frozen, b6, e1h, e1hqs, e1s, e1qs, b3, nf, nf_depth,
frozen_depth, robust, ext), N for plain, e1s_plain, robust_plain (section 15).  Trajectory metrics are computed here from the training
input poses of each run (Y or X) against the reference (the Clean condition's X, which equals the reference bitwise).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(os.environ.get("V23_SPEC_DIR", HERE))))
import final_v23 as FV  # noqa: E402
import v23_spec as SP  # noqa: E402

B, OLD, BQ = "b6", "e1h", "e1hqs"            # 23.42: Method B (not told the form of the drift); OLD = Method B before it, which
#                                              knew the form (23.25; the same poses without drift); BQ = its analysis arm; e1s = the
#                                              fixed limits, trained on 1a before 23.25 and kept as the comparison
GAIN = {"frozen", B, OLD, BQ, "e1s", "e1qs", "b3", "nf", "nf_depth", "frozen_depth", "robust", "ext", "ext_depth"} | set(SP.A_VARIANTS)  # 23.16, 23.47
PLAIN = {"plain", "e1s_plain", "robust_plain"}
PROBE = Path(os.environ.get("V23_PROBE", HERE.parent / "scripts" / "expo_metering_probe.py"))
TTO_SCRIPT = Path(os.environ.get("V23_TTO", HERE.parent / "scripts" / "tto_v23.py"))
TTO_DIR = FV.FINAL / "tto"
EXPOP = FV.FINAL / "expoP"
EXPOP_TEST = FV.FINAL / "expoP_test"         # 23.2: test views, written once at the very end
EXPOP_V1 = FV.FINAL / "expoP_v1_input_poses"  # 23.19: P metered at the input poses X (before the fix), kept for the record
TABLES = FV.FINAL / "tables"
ALL_SUBS = ["1a", "1b", "1c", "1d", "2", "2x", "3", "4", "5", "6"]
MAIN_STAGES = ["robust", "combined", "exposure", "levels", "b6_strong", "b6_levels", "followup", "a_levels"]   # 23.44: main text


# ------------------------------------------------------------------------------------------------ run inventory
def resolve(k: int, s: str, cid: str, m: str, depth: int = 0):
    """run dir of (seed, scene, condition, config), following reuse (23.4); None if not trained yet"""
    if depth > 3:
        raise RuntimeError("reuse chain too long")
    try:
        st, _, rd = FV.row_state(s, cid, k, m)
    except Exception:                                          # noqa: BLE001  (package not built yet)
        return None
    if st == "done":
        return rd
    if st.startswith("reuse:"):
        return resolve(k, s, cid, st.split(":", 1)[1], depth + 1)
    return None


def cells(subs):
    out = []
    for sub in subs:
        for cid, m in FV.plan_rows(sub):
            if (cid, m) not in out:
                out.append((cid, m))
    return out


def official_ok(rd: Path, split: str = "val") -> bool:
    p = rd / ("eval_v3" if split == "val" else "sealed_v3") / ("%s_summary.json" % split)
    return p.exists() and FV.rj(p).get("checks_pass") is True


# ------------------------------------------------------------------------------------------------ scoring (GPU)
def pause_queue() -> None:
    FV.PAUSE.write_text("score_v23 %s\n" % time.strftime("%Y-%m-%dT%H:%M:%S"))
    while subprocess.run(["pgrep", "-f", "robust3dgs.v3.train_v3"], stdout=subprocess.DEVNULL).returncode == 0:
        time.sleep(15)


def cmd_score(subs) -> None:
    todo_off, todo_p = [], []
    for cid, m in cells(subs):
        for k in SP.SEEDS:
            for s in SP.SCENES:
                rd = resolve(k, s, cid, m)
                if rd is None:
                    continue
                if not official_ok(rd) and rd not in todo_off:
                    todo_off.append(rd)
                if m in GAIN and not (EXPOP / ("%s.json" % rd.name)).exists() and rd not in todo_p:
                    todo_p.append(rd)
    print("official to score: %d; P to compute: %d" % (len(todo_off), len(todo_p)), flush=True)
    if not todo_off and not todo_p:
        return
    pause_queue()
    try:
        for rd in todo_off:
            s = rd.parent.parent.name
            FV.sh([FV.PY, "-m", "robust3dgs.v3.score_v3", "run", "--run-dir", rd, "--pkg-root", FV.PKG,
                   "--wp2-scene-dir", FV.sd(s), "--split", "val", "--extra-exposure"], "score_%s" % rd.name)
            if not official_ok(rd):
                raise SystemExit("STOP: official scoring of %s did not pass its checks" % rd.name)
        EXPOP.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(todo_p), 8):
            batch = todo_p[i:i + 8]
            FV.sh([FV.PY, PROBE, "--pkg-root", FV.PKG, "--wp2-data", FV.WP2, "--out", EXPOP] + batch,
                  "expoP_%s" % batch[0].name)
    finally:
        if FV.PAUSE.exists():
            FV.PAUSE.unlink()


def p_metering_changes(rd: Path) -> bool:
    """23.19: True when the fixed probe meters this run elsewhere than X.npz (Y package, or a pose optimiser)"""
    m = FV.rj(rd / "run_meta.json")
    a = m["argv"]
    mode = a[a.index("--pipeline.model.camera-optimizer.mode") + 1] if "--pipeline.model.camera-optimizer.mode" in a else "off"
    return m.get("package_kind") == "Y" or mode != "off"


def cmd_migrate_p() -> None:
    """23.19, once: move the P records metered at the input poses of the runs the fix changes to expoP_v1_input_poses/
    (kept, reported next to the fixed values); `score` then recomputes them with the fixed probe"""
    EXPOP_V1.mkdir(parents=True, exist_ok=True)
    moved, kept = [], 0
    for p in sorted(EXPOP.glob("*.json")):
        if p.name == "probe_summary.json":
            continue
        doc = FV.rj(p)
        if "metering_poses" in doc:                            # already from the fixed probe
            kept += 1
            continue
        rd = FV.OUT / doc["scene"] / "runs" / doc["run"]
        if not p_metering_changes(rd):
            kept += 1
            continue
        dest = EXPOP_V1 / p.name
        if dest.exists():
            raise SystemExit("STOP: %s exists already" % dest)
        p.rename(dest)
        moved.append(doc["run"])
    rec = EXPOP_V1 / "MOVED.json"
    old = FV.rj(rec)["moved"] if rec.exists() else []
    json.dump({"rule": "FROZEN_RULES_v4_pose.md 23.19", "moved": old + [{"run": r, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
                                                                       for r in moved]}, open(rec, "w"), indent=1)
    print("23.19: moved %d P records metered at X to %s; %d unchanged" % (len(moved), EXPOP_V1, kept))


def cmd_p_check(ref: Path) -> None:
    """23.10 item 5 / 23.19: the probe as it is now must reproduce ref (outputs/expo_probe/) bitwise on the 8 k4, k5 Frozen
    runs (pauses the GPU queue); STOP otherwise"""
    refs = sorted(ref.glob("k[45]/fr*_k[45]_frozen.json"))
    if len(refs) != 8:
        raise SystemExit("STOP: expected 8 Frozen reference records under %s, found %d" % (ref, len(refs)))
    runs = [FV.OUT / f.stem[:3] / "runs" / f.stem for f in refs]
    tmp = FV.FINAL / "p_check" / time.strftime("%Y%m%dT%H%M%S")
    tmp.mkdir(parents=True)
    pause_queue()
    try:
        FV.sh([FV.PY, PROBE, "--pkg-root", FV.PKG, "--wp2-data", FV.WP2, "--out", tmp] + runs, "pcheck_%s" % tmp.name)
    finally:
        if FV.PAUSE.exists():
            FV.PAUSE.unlink()
    rows, bad = [], 0
    for f in refs:
        a, b = FV.rj(f), FV.rj(tmp / f.name)
        same = a["val"] == b["val"] and a["C"] == b["C"] and all(
            a["per_view"][v]["gain_P"] == b["per_view"][v]["gain_P"] and a["per_view"][v]["P"] == b["per_view"][v]["P"]
            for v in a["per_view"])
        bad += not same
        rows.append({"run": f.stem, "bitwise": same, "metering_poses": b.get("metering_poses")})
        print("%-40s bitwise %s  (%s)" % (f.stem, same, b.get("metering_poses")))
    json.dump({"rule": "FROZEN_RULES_v4_pose.md 23.10 item 5, 23.19", "ref": str(ref), "rows": rows, "failed": bad},
              open(tmp / "p_check.json", "w"), indent=1)
    print("P reproduced bitwise: %d / %d" % (len(refs) - bad, len(refs)))
    if bad:
        raise SystemExit("STOP: the probe no longer reproduces %d of the reference P records" % bad)


def cmd_test(final: bool, dry_run: bool, part: str = "all") -> None:
    """23.2 / 23.8 / 23.44: the test split, every run once.  part "main": the runs of the main text, after their trainings and
    verdicts, the queue of the appendix is paused; part "all": the rest, after every training"""
    main_part = part == "main"
    busy = [p for p in ("final_v23.py prep", "run_final_prep.sh") + (() if main_part else ("final_v23.py train",))
            if subprocess.run(["pgrep", "-f", p], stdout=subprocess.DEVNULL).returncode == 0]
    others = [q for q in subprocess.run(["pgrep", "-f", "score_v23.py"], capture_output=True, text=True).stdout.split()
              if int(q) != os.getpid()]
    if others:
        busy.append("another score_v23.py")
    rows = FV.stage_rows(MAIN_STAGES, SP.SEEDS) if main_part else FV.all_rows(ALL_SUBS, SP.SEEDS)
    states, waiting, unscored = {}, [], []
    for sub, k, s, cid, m in rows:
        try:
            st = FV.row_state(s, cid, k, m)[0].split(":")[0]
        except Exception:                                      # noqa: BLE001  (package not built)
            st = "wait"
        states[st] = states.get(st, 0) + 1
        if st == "wait":
            waiting.append("%s k%d %s %s %s" % (sub, k, s, cid, m))
        rd = resolve(k, s, cid, m)
        if rd is not None and not (official_ok(rd) and (m not in GAIN or (EXPOP / ("%s.json" % rd.name)).exists())):
            unscored.append(rd.name)
    print("rows:", states, flush=True)
    for w in waiting:
        print("  never trained (input not ready):", w)
    problems = ["%s still running" % busy] if busy else []
    if states.get("ready"):
        problems.append("%d rows are still trainable" % states["ready"])
    if main_part and waiting:                                  # the main text has to be complete
        problems.append("%d rows wait for their input" % len(waiting))
    if unscored:                                               # the verdicts come from the validation split, before the test split
        problems.append("%d runs have no validation score" % len(set(unscored)))
    if not final:
        problems.append("pass --final to confirm that these trainings and verdicts are final (23.8, 23.44)")
    for q in problems:
        print("STOP:", q, flush=True)
    if problems and not dry_run:
        raise SystemExit(1)
    todo_off, todo_p = [], []
    for cid, m in dict.fromkeys((r[3], r[4]) for r in rows):
        for k in SP.SEEDS:
            for s in SP.SCENES:
                rd = resolve(k, s, cid, m)
                if rd is None:
                    continue
                if not official_ok(rd, "test") and rd not in todo_off:
                    todo_off.append(rd)
                if m in GAIN and not (EXPOP_TEST / ("%s.json" % rd.name)).exists() and rd not in todo_p:
                    todo_p.append(rd)
    print("test: official to score %d; P to compute %d" % (len(todo_off), len(todo_p)), flush=True)
    if dry_run:
        for rd in todo_off:
            print("  official", rd.name)
        return
    pause_queue()
    try:
        for rd in todo_off:
            s = rd.parent.parent.name
            FV.sh([FV.PY, "-m", "robust3dgs.v3.score_v3", "run", "--run-dir", rd, "--pkg-root", FV.PKG,
                   "--wp2-scene-dir", FV.sd(s), "--split", "test", "--allow-test", "--extra-exposure"],
                  "scoretest_%s" % rd.name)
            if not official_ok(rd, "test"):
                raise SystemExit("STOP: official test scoring of %s did not pass its checks" % rd.name)
        EXPOP_TEST.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(todo_p), 8):
            batch = todo_p[i:i + 8]
            FV.sh([FV.PY, PROBE, "--pkg-root", FV.PKG, "--wp2-data", FV.WP2, "--out", EXPOP_TEST, "--split", "test",
                   "--allow-test"] + batch, "expoPtest_%s" % batch[0].name)
    finally:
        if FV.PAUSE.exists():
            FV.PAUSE.unlink()
    cmd_table(ALL_SUBS, "test")


TTO_SETS = [(SP.EXT_SET, ("frozen", B)),                          # 23.6
            (SP.EXT_SET, ("ext",)), (SP.A_SET, ("nf", "nf_depth", "nf_depth_e")),   # 23.20 (report only)
            (["yaw4", "dtr4"], (OLD,))]                           # 23.42 (report only)


def tto_runs():
    """23.6: Frozen and B on Clean, the three L5 jitters and the two L4 drifts (B equal to Frozen = the same run);
    23.20: the external pipeline on its six conditions, Method A (H, H+Depth, H+Depth+E) on Clean and the L5 jitters"""
    out = []
    for cids, cfgs in TTO_SETS:
        for cid in cids:
            for m in cfgs:
                for k in SP.SEEDS:
                    for s in SP.SCENES:
                        rd = resolve(k, s, cid, m)
                        if rd is not None and rd not in out:
                            out.append(rd)
    return out


def cmd_tto() -> None:
    todo = [rd for rd in tto_runs() if not (TTO_DIR / ("%s.json" % rd.name)).exists()
            and (EXPOP / ("%s.json" % rd.name)).exists()]
    print("TTO to run: %d" % len(todo), flush=True)
    if not todo:
        return
    pause_queue()
    try:
        TTO_DIR.mkdir(parents=True, exist_ok=True)
        for rd in todo:
            FV.sh([FV.PY, TTO_SCRIPT, "--pkg-root", FV.PKG, "--wp2-data", FV.WP2, "--expoP", EXPOP, "--out", TTO_DIR, rd],
                  "tto_%s" % rd.name)
    finally:
        if FV.PAUSE.exists():
            FV.PAUSE.unlink()


def timing() -> dict:
    """23.6: wall time per stage (medians over the records on disk)"""
    st = {}

    def add(key, v):
        if v is not None:
            st.setdefault(key, []).append(float(v))
    for s in SP.SCENES:
        for rd in (FV.OUT / s / "runs").glob("*"):
            if (rd / "run_meta.json").exists():
                m = FV.rj(rd / "run_meta.json")
                if m.get("ok") and m.get("max_iters") == 30000:
                    add("training (%s)" % m["method"], m.get("pmap_wall_s"))
        for d in (FV.OUT / s / "traj").glob("*"):
            if (d / "cost.json").exists() and (d / "solve_record.json").exists():
                c, mode = FV.rj(d / "cost.json"), FV.rj(d / "solve_record.json").get("mode")
                add("solve total (%s)" % mode, c.get("solve_total_wall_s"))
                add("gap edges (matching + RANSAC)", c.get("gap_edges_wall_s"))
                add("back end (%s)" % mode, c.get("backend_wall_s"))
    for d in (FV.OUT / "match_cache_v3").glob("*/meta.json"):
        add("match cache build", FV.rj(d).get("build_time_s"))
    for d in (FV.OUT / "loop_cache_v4p").glob("*/meta.json"):
        add("loop match cache build", FV.rj(d).get("build_time_s"))
    for p in EXPOP.glob("*.json"):
        add("P (metering + GP, val render)", FV.rj(p).get("wall_s"))
    for p in TTO_DIR.glob("*.json"):
        add("TTO (all val views, 300 steps)", FV.rj(p).get("wall_s"))
    for p in FV.EXT_RUNS.glob("*/*/result/ext_record.json"):
        add("external ORB-SLAM3 run (%s)" % p.parts[-4], FV.rj(p).get("wall_s"))
    return {k: {"median_s": float(np.median(v)), "n": len(v)} for k, v in sorted(st.items())}


# ------------------------------------------------------------------------------------------------ metrics
def so3_angle_deg(R: np.ndarray) -> np.ndarray:
    c = np.clip((np.trace(R, axis1=1, axis2=2) - 1.0) / 2.0, -1.0, 1.0)
    return np.degrees(np.arccos(c))


def umeyama_se3(src: np.ndarray, dst: np.ndarray):
    mu_s, mu_d = src.mean(0), dst.mean(0)
    H = (src - mu_s).T @ (dst - mu_d)
    U, _, Vt = np.linalg.svd(H)
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    return R, mu_d - R @ mu_s


_G = {}


def reference(s: str):
    if s not in _G:
        n = np.load(str(FV.PKG / s / ("%s_clean" % s) / "train" / "X.npz"), allow_pickle=False)
        _G[s] = (np.asarray(n["X"], dtype=np.float64), [str(x) for x in n["names"]])
    return _G[s]


def input_poses(rd: Path):
    """the run's final training poses (delivery/cameras_final.npz: after pose optimisation for A / A+D, the input
    otherwise); fallback: Y of its Y package, else X of its N package"""
    cf = rd / "delivery" / "cameras_final.npz"
    if cf.exists():
        z = np.load(str(cf), allow_pickle=False)
        return np.asarray(z["c2w_metric_cv"], dtype=np.float64), [str(x) for x in z["names"]]
    man = FV.rj(rd / "run_meta.json")
    s = rd.parent.parent.name
    pkg = man.get("pkg") or man.get("package")
    n = np.load(str(FV.PKG / s / pkg / "train" / "X.npz"), allow_pickle=False)
    names = [str(x) for x in n["names"]]
    pm = FV.rj(FV.PKG / s / pkg / "train" / "PKG_MANIFEST.json")
    if pm["kind"] == "Y":
        y = np.load(str(FV.PKG / s / pkg / "train" / "Y.npz"), allow_pickle=False) \
            if (FV.PKG / s / pkg / "train" / "Y.npz").exists() else None
        P = np.asarray(y["Y"], dtype=np.float64) if y is not None else np.asarray(n["X"], dtype=np.float64)
    else:
        P = np.asarray(n["X"], dtype=np.float64)
    return P, names


def traj_metrics(rd: Path) -> dict:
    s = rd.parent.parent.name
    G, gn = reference(s)
    P, pn = input_poses(rd)
    # cameras_final.npz names the frames by their full pool path, the reference by rgb/<ts>.png: compare the last two
    # path parts (the frame's own name), and put the run's poses in the reference order
    key = lambda n: "/".join(str(n).replace("\\", "/").split("/")[-2:])  # noqa: E731
    pos = {key(n): i for i, n in enumerate(pn)}
    if sorted(pos) != sorted(key(n) for n in gn) or len(pos) != len(pn):
        raise RuntimeError("%s: training frame names differ from the reference" % rd.name)
    P = P[[pos[key(n)] for n in gn]]
    dC = np.linalg.norm(P[:, :3, 3] - G[:, :3, 3], axis=1) * 100.0
    ang = so3_angle_deg(np.einsum("nji,njk->nik", G[:, :3, :3], P[:, :3, :3]))
    R, t = umeyama_se3(P[:, :3, 3], G[:, :3, 3])
    ate = np.linalg.norm((P[:, :3, 3] @ R.T + t) - G[:, :3, 3], axis=1) * 100.0
    return {"centre_rmse_cm": float(np.sqrt((dC ** 2).mean())), "rot_rms_deg": float(np.sqrt((ang ** 2).mean())),
            "ate_se3_cm": float(np.sqrt((ate ** 2).mean()))}


def metrics(rd: Path, m: str, split: str = "val") -> dict | None:
    if not official_ok(rd, split):
        return None
    off = FV.rj(rd / ("eval_v3" if split == "val" else "sealed_v3") / ("%s_summary.json" % split))["U"]
    out = {"run": rd.name, "N_psnr": off["psnr"], "N_ssim": off["ssim"], "N_lpips": off["lpips"],
           "depth_mae_m": off.get("depth_mae_mean_own")}
    if m in GAIN:
        p = (EXPOP if split == "val" else EXPOP_TEST) / ("%s.json" % rd.name)
        if not p.exists():
            return None
        v = FV.rj(p)[split]["P"]
        out.update(psnr=v["psnr"], ssim=v["ssim"], lpips=v["lpips"], score="P")
        p1 = EXPOP_V1 / ("%s.json" % rd.name)                  # 23.19: the value before the fix, where it differs
        out["psnr_v1"] = FV.rj(p1)["val"]["P"]["psnr"] if (split == "val" and p1.exists()) else out["psnr"]
    else:
        out.update(psnr=off["psnr"], ssim=off["ssim"], lpips=off["lpips"], score="N")
        out["psnr_v1"] = out["psnr"]
    try:
        out.update(traj_metrics(rd))
    except Exception as e:                                    # noqa: BLE001
        out["traj_error"] = str(e)
    return out


# ------------------------------------------------------------------------------------------------ verdicts (23.7)
def verdict(d: dict) -> dict:
    """d = {scene: {k: delta}} -> 23.7 wording; needs all 3 seeds in both scenes"""
    full = all(len(d.get(s, {})) == len(SP.SEEDS) for s in SP.SCENES)
    med = {s: float(np.median(list(d[s].values()))) for s in SP.SCENES if d.get(s)}
    out = {"median": med, "complete": full}
    if not full:
        out["verdict"] = "pending"
        return out
    vals = [v for s in SP.SCENES for v in d[s].values()]
    if all(v > 0 for v in vals) and all(med[s] >= 0.3 for s in SP.SCENES):
        v = "holds"
    elif all(v < 0 for v in vals) and all(med[s] <= -0.3 for s in SP.SCENES):
        v = "holds in reverse"
    elif all(med[s] >= -0.2 for s in SP.SCENES):
        v = "maintained"
    else:
        v = "undecided"
    k6 = max(SP.SEEDS)
    if v == "maintained":
        out["k6_confirms"] = all(d[s][k6] >= -0.2 for s in SP.SCENES)
    elif v in ("holds", "holds in reverse"):
        out["k6_confirms"] = True
    else:
        mean45 = {s: float(np.mean([d[s][k] for k in SP.SEEDS if k != k6])) for s in SP.SCENES}
        out["k6_confirms"] = all(np.sign(d[s][k6]) == np.sign(mean45[s]) for s in SP.SCENES)
    out["verdict"] = v
    return out


def deltas(M: dict, a: tuple, b: tuple, key: str = "psnr") -> dict:
    """M[(cid, cfg, scene, k)] -> metrics; a, b = (cid, cfg); delta = a - b"""
    d = {}
    for s in SP.SCENES:
        for k in SP.SEEDS:
            ma, mb = M.get((a[0], a[1], s, k)), M.get((b[0], b[1], s, k))
            if ma and mb and ma.get(key) is not None and mb.get(key) is not None:
                d.setdefault(s, {})[k] = ma[key] - mb[key]
    return d


def noamp_row(M: dict, combo: str, pose: str, photo: str, B: str = B) -> dict:
    """23.7 item 6 for one combination (pose-only and photometric-only reference cells at the same level)"""
    g_combo, g_pose = deltas(M, (combo, B), (combo, "frozen")), deltas(M, (pose, B), (pose, "frozen"))
    c1 = {s: float(np.median([g_combo[s][k] - g_pose[s][k] for k in SP.SEEDS if k in g_combo.get(s, {}) and
                              k in g_pose.get(s, {})])) for s in SP.SCENES
          if any(k in g_combo.get(s, {}) and k in g_pose.get(s, {}) for k in SP.SEEDS)}
    row = {"combo": combo, "c1_pose_gain_diff_median": c1}
    if photo == "exp5":
        e_combo, e_only = deltas(M, (combo, "frozen"), (combo, "plain")), deltas(M, (photo, "frozen"), (photo, "plain"))
        row["c2_expo_gain_diff_median"] = {s: float(np.median([e_combo[s][k] - e_only[s][k] for k in SP.SEEDS
                                                               if k in e_combo.get(s, {}) and k in e_only.get(s, {})]))
                                           for s in SP.SCENES if any(k in e_combo.get(s, {}) and k in e_only.get(s, {})
                                                                     for k in SP.SEEDS)}
    tc = {}
    for key in ("centre_rmse_cm", "rot_rms_deg"):
        dd = deltas(M, (combo, B), (pose, B), key)
        tc[key] = {s: float(np.median(list(v.values()))) for s, v in dd.items() if v}
    row["c3_traj_diff_median"] = tc
    complete = all(len(g_combo.get(s, {})) == 3 and len(g_pose.get(s, {})) == 3 for s in SP.SCENES)
    if photo == "exp5":                                       # criterion 2 needs plain in every seed too; until then: pending
        complete = complete and all(len(e_combo.get(s, {})) == 3 and len(e_only.get(s, {})) == 3 for s in SP.SCENES)
    ok1 = complete and all(abs(v) <= 0.3 for v in c1.values())
    ok2 = photo != "exp5" or (complete and len(row.get("c2_expo_gain_diff_median", {})) == 2 and
                              all(abs(v) <= 0.3 for v in row["c2_expo_gain_diff_median"].values()))
    ok3 = complete and all(abs(v) <= 0.1 for v in tc.get("centre_rmse_cm", {}).values()) and \
        all(abs(v) <= 0.1 for v in tc.get("rot_rms_deg", {}).values()) and len(tc.get("centre_rmse_cm", {})) == 2
    row["verdict"] = ("pending" if not complete else ("not amplified" if ok1 and ok2 and ok3 else "amplified"))
    return row


def cmd_table(subs, split: str = "val") -> None:
    M, runs = {}, {}
    for cid, m in cells(ALL_SUBS):
        for k in SP.SEEDS:
            for s in SP.SCENES:
                rd = resolve(k, s, cid, m)
                if rd is None:
                    continue
                mm = metrics(rd, m, split)
                if mm:
                    M[(cid, m, s, k)] = mm
    comps = []

    def add(group, name, a, b, rule=True):
        d = deltas(M, a, b)
        if not any(d.values()):
            return
        r = {"group": group, "name": name, "a": a, "b": b, "deltas": d}
        r.update(verdict(d) if rule else {"verdict": "report only", "median": {s: float(np.median(list(v.values())))
                                                                               for s, v in d.items() if v}})
        d1 = deltas(M, a, b, "psnr_v1")                        # 23.19: P before the fix (input-pose metering)
        if d1 != d:
            v1 = verdict(d1) if rule else {"verdict": "report only"}
            r["before_23_19"] = {"deltas": d1, "median": {s: float(np.median(list(v.values()))) for s, v in d1.items() if v},
                                 "verdict": v1["verdict"], "k6_confirms": v1.get("k6_confirms")}
        comps.append(r)

    for cid in SP.ALL33 + SP.SCALE + [r[0] for r in FV.noamp_rows()]:                 # 23.18: follow-up cells per level
        add("1 B vs Frozen", cid, (cid, B), (cid, "frozen"))
    for cid in [c for c in SP.PHASES["1a"] + SP.PHASES["1c"] if SP.has_drift(c)]:       # 23.42: what knowing the form of the drift would give
        add("1 form of the drift known (report, 23.42)", "%s: form known - Frozen" % cid, (cid, OLD), (cid, "frozen"), rule=False)
        add("1 form of the drift known (report, 23.42)", "%s: B - form known" % cid, (cid, B), (cid, OLD), rule=False)
    for cid in SP.PHASES["1a"]:                                # 23.25: what the fixed limits gave, and what the change of the decision does
        add("1 fixed limits (report, 23.25)", "%s: fixed limits - Frozen" % cid, (cid, "e1s"), (cid, "frozen"), rule=False)
        add("1 fixed limits (report, 23.25)", "%s: left-out loops - fixed limits" % cid, (cid, OLD), (cid, "e1s"), rule=False)
    for cid in SP.A_SET:
        for o in ("nf", "nf_depth", "robust"):
            add("2 B vs other pose methods", "%s: B - %s" % (cid, o), (cid, B), (cid, o))
        add("3 depth loss", "%s: A+D - A" % cid, (cid, "nf_depth"), (cid, "nf"))
        add("3 depth loss", "%s: A+D - Frozen+D" % cid, (cid, "nf_depth"), (cid, "frozen_depth"))
        add("3 depth loss", "%s: Frozen+D - Frozen" % cid, (cid, "frozen_depth"), (cid, "frozen"))
    for cid in SP.EXT_SET:
        add("2 B vs other pose methods", "%s: B - external" % cid, (cid, B), (cid, "ext"))
    # 23.16 / 23.17: the strongest Method A (H+Depth+E), and Method A at L3 / L4
    for cid in SP.A_SET + SP.A_L34:
        add("2 B vs other pose methods", "%s: B - A (H+Depth+E)" % cid, (cid, B), (cid, "nf_depth_e"))
    for cid in SP.A_L34:
        add("2 B vs other pose methods", "%s: B - A" % cid, (cid, B), (cid, "nf"))
    for cid in SP.A_SET + SP.A_L34:
        rep = "8 Method A variants (report)"
        add(rep, "%s: A+D - A" % cid, (cid, "nf_depth"), (cid, "nf"), rule=False) if cid in SP.A_L34 else None
        add(rep, "%s: H+Depth+E - H+E" % cid, (cid, "nf_depth_e"), (cid, "nf_e"), rule=False)
        add(rep, "%s: H+E - H" % cid, (cid, "nf_e"), (cid, "nf"), rule=False)
        add(rep, "%s: H+Depth+E - H+Depth" % cid, (cid, "nf_depth_e"), (cid, "nf_depth"), rule=False)
    for cid in SP.A_SET:
        for v, nm in (("nfL_depth_e", "L"), ("nfS_depth_e", "S"), ("nfD_depth_e", "D")):
            add("8 Method A variants (report)", "%s: %s+Depth+E - H+Depth+E" % (cid, nm), (cid, v), (cid, "nf_depth_e"),
                rule=False)
    for cid in SP.A_DRIFT:                                     # 23.46: added after every test scoring, reported separately
        rep = "9 Method A under drift (23.46)"
        add(rep, "%s: B - H+Depth+E" % cid, (cid, B), (cid, "nf_depth_e"))
        add(rep, "%s: H+Depth+E - Frozen" % cid, (cid, "nf_depth_e"), (cid, "frozen"))
    for cid in ("exp3", "exp4", "exp5", "clean"):
        add("4 exposure", "%s: Frozen (gain, P) - plain (N)" % cid, (cid, "frozen"), (cid, "plain"))
    for cid in SP.PLAIN_SET:
        add("4 exposure (report)", "%s: B - B plain" % cid, (cid, B), (cid, "e1s_plain"), rule=False)
        add("4 exposure (report)", "%s: Robust - Robust plain" % cid, (cid, "robust"), (cid, "robust_plain"), rule=False)
    add("5 blur", "blur6 Frozen - clean Frozen", ("blur6", "frozen"), ("clean", "frozen"), rule=False)
    for cid in SP.ALL33:
        if SP.has_jitter(cid):
            add("7 analysis arm (report)", "%s: e1hqs - B" % cid, (cid, BQ), (cid, B), rule=False)
    for cid in SP.B3_SET:
        add("7 B3s vs B3 (report)", "%s: B - B3" % cid, (cid, B), (cid, "b3"), rule=False)
    # 6. no-amplification test (23.7 item 6); 23.18: the L3 / L4 follow-up of failed combinations, report only
    amp = [noamp_row(M, combo, pose, photo) for combo, pose, photo in SP.NOAMP]
    for combo, pose, photo in SP.NOAMP:                        # 23.42: the verdicts of the earlier Method B, which fixed the follow-up list
        if SP.has_drift(combo):
            r = noamp_row(M, combo, pose, photo, OLD)
            amp.append(dict(r, combo=combo + " (form of the drift known)", verdict="report only: " + r["verdict"]))
    for cid, pose, photo in FV.noamp_rows():
        r = noamp_row(M, cid, pose, photo)
        r["verdict"] = "report only (23.18 follow-up)" if r["verdict"] != "pending" else "pending"
        amp.append(r)
    # jitter decisions (23.7 item 8): B's own (23.25), and the fixed limits' on the inputs that were solved with them
    def decisions(mode):
        out = []
        for p in sorted(FV.CELLCHK.glob("*_%s.json" % mode)):
            r = FV.rj(p)
            if r["cid"] in SP.SCALE:                           # 23.45: reported separately, not in these counts
                continue
            cs = SP.comps("fr1", r["cid"])
            inj = {"rot": any(c[0] == "pose_rot" for c in cs), "trans": any(c[0] == "pose_trans" for c in cs)}
            row = {"cell": r["cell"], "cid": r["cid"], "k": r["k"], "injected": inj, "ratio_rot": r["ratio_rot"],
                   "ratio_trans": r["ratio_trans"], "drift_branch": r["drift_branch"]}
            if mode == B:
                part = r["part"] if r["decision"] == "corrects jitter" else ""
                det = {"rot": "r" in part, "trans": "p" in part}
                row.update(decision=r["decision"], gain_rot=r["gains"]["jitter_rot"], gain_trans=r["gains"]["jitter_pos"])
            else:
                det = {"rot": (r["ratio_rot"] or 0) > 4.0, "trans": (r["ratio_trans"] or 0) > 4.0}
            out.append(dict(row, detected=det, correct=inj == det))
        return out
    jd, jd_fixed = decisions(B), decisions("e1s")
    # staggered 3 x 3 at the trajectory level (23.3 / 23.7 item 7): B's solve output, no training
    stag = []
    for lr in (3, 4, 5):
        for lt in (3, 4, 5):
            cid = "mix%d" % lr if lr == lt else "rot%d+trans%d" % (lr, lt)
            for s in SP.SCENES:
                for k in SP.SEEDS:
                    try:
                        d = FV.traj_dir(s, cid, k, OLD)        # no drift: b6 gives the same poses (23.42)
                    except Exception:                          # noqa: BLE001  (package not built yet)
                        continue
                    if not FV.solve_ok(d):
                        continue
                    G, gn = reference(s)
                    Y = FV.load_Y(d)
                    rec = FV.rj(d / "solve_record.json")
                    jt, held = rec["jitter_test"], rec["heldout"]
                    part = held["part"] if held["decision"] == "corrects jitter" else ""
                    dC = np.linalg.norm(Y[:, :3, 3] - G[:, :3, 3], axis=1) * 100.0
                    ang = so3_angle_deg(np.einsum("nji,njk->nik", G[:, :3, :3], Y[:, :3, :3]))
                    stag.append({"rot_level": lr, "trans_level": lt, "scene": s, "k": k, "ratio_rot": jt["ratio_rot"],
                                 "ratio_trans": jt["ratio_trans"], "gain_rot": held.get("jitter_rot"),
                                 "gain_trans": held.get("jitter_pos"), "jitter_rot": "r" in part,
                                 "jitter_trans": "p" in part, "centre_rmse_cm": float(np.sqrt((dC ** 2).mean())),
                                 "rot_rms_deg": float(np.sqrt((ang ** 2).mean()))})
    tto = []
    for cids, cfgs in TTO_SETS:
        for cid, m in [(c, x) for c in cids for x in cfgs]:
            for s in SP.SCENES:
                for k in SP.SEEDS:
                    rd = resolve(k, s, cid, m)
                    if rd is not None and (TTO_DIR / ("%s.json" % rd.name)).exists():
                        t = FV.rj(TTO_DIR / ("%s.json" % rd.name))
                        tto.append({"cid": cid, "config": m, "scene": s, "k": k, "run": rd.name, "before": t["before"],
                                    "after": t["after"], "median_rot_change_deg": t["median_rot_change_deg"],
                                    "median_trans_change_cm": t["median_trans_change_cm"]})
    # 23.20: B minus each other method before and after TTO (paired by scene and seed; report only)
    tto_b = []
    by = {(r["cid"], r["config"], r["scene"], r["k"]): r for r in tto}
    for cids, cfgs in TTO_SETS[1:] + [(SP.EXT_SET, ("frozen",))]:
        for cid, m in [(c, x) for c in cids for x in cfgs]:
            row = {"cid": cid, "other": m}
            for when in ("before", "after"):
                row[when] = {s: float(np.median(v)) for s in SP.SCENES
                             if (v := [by[(cid, B, s, k)][when]["psnr"] - by[(cid, m, s, k)][when]["psnr"] for k in SP.SEEDS
                                       if (cid, B, s, k) in by and (cid, m, s, k) in by])}
                row["n_" + when] = sum(1 for s in SP.SCENES for k in SP.SEEDS if (cid, B, s, k) in by and (cid, m, s, k) in by)
            if row["n_before"]:
                tto_b.append(row)
    TABLES.mkdir(parents=True, exist_ok=True)
    if split != "val":
        tto = []                                # TTO is a validation-only literature protocol (23.6)
    doc = {"split": split, "tto": tto, "tto_b_minus": tto_b if split == "val" else [], "timing": timing(),
           "rule": ("FROZEN_RULES_v4_pose.md 23.6-23.8, 23.12 (validation; interim until every sub-phase is scored)"
                    if split == "val" else "FROZEN_RULES_v4_pose.md 23.2, 23.8 (test split, scored once after every "
                    "training and every verdict; reported, the verdicts stay those of the validation split)"),
           "written": time.strftime("%Y-%m-%dT%H:%M:%S"), "metrics": {"|".join(map(str, k)): v for k, v in M.items()},
           "comparisons": comps, "no_amplification": amp, "jitter_decisions": jd, "jitter_decisions_fixed_limits": jd_fixed,
           "staggered_3x3": stag, "method_b": B, "method_b_form_known": OLD}
    stem = "final_v23" if split == "val" else "final_v23_%s" % split
    json.dump(doc, open(TABLES / ("%s.json" % stem), "w"), indent=1)
    write_md(doc, M, stem)
    print("tables written: %d metric rows, %d comparisons" % (len(M), len(comps)))


def fmt(x, nd=2):
    return "–" if x is None else ("%+.*f" % (nd, x))


def write_md(doc, M, stem: str = "final_v23") -> None:
    L = ["# Final experiment (rules section 23), %s, %s" % ({"val": "validation", "test": "TEST split (scored once; the "
         "verdicts are those of the validation split)"}[doc.get("split", "val")], doc["written"]), "",
         "PSNR deltas in dB; P for gain configurations, N for plain ones. Verdicts only where all 3 seeds exist in both "
         "scenes (holds / holds in reverse / maintained / undecided; 'k6 ok' = k6 confirms the direction). B = b6 (not "
         "told the form of the drift, rule 23.42); e1h = Method B before that, with a constant-rate model of the drift (rule 23.25), the same without drift; e1s = the same corrections with the fixed limits, trained on 1a only.", ""]
    group = None
    for c in doc["comparisons"]:
        if c["group"] != group:
            group = c["group"]
            L += ["", "## " + group, "", "| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |",
                  "|---|---|---|---|---|"]
        cells_ = []
        for s in SP.SCENES:
            cells_.append(" / ".join(fmt(c["deltas"].get(s, {}).get(k)) for k in SP.SEEDS))
        med = " / ".join(fmt(c["median"].get(s)) for s in SP.SCENES)
        v = c["verdict"] + ("" if "k6_confirms" not in c else (", k6 ok" if c["k6_confirms"] else ", k6 NOT ok"))
        L.append("| %s | %s | %s | %s | %s |" % (c["name"], cells_[0], cells_[1], med, v))
    ch = [c for c in doc["comparisons"] if "before_23_19" in c]
    if ch:
        L += ["", "## P before and after the metering fix (rule 23.19, post hoc)", "",
              "Before the fix the training views of Y-package runs (B, analysis arm, B3, Robust, external) and of Method A were "
              "metered at the input poses X instead of the poses the model was trained with. Verdicts above use the fixed P.", "",
              "| comparison | median before fr1 / fr3 | verdict before | median after fr1 / fr3 | verdict after |", "|---|---|---|---|---|"]
        for c in ch:
            b = c["before_23_19"]
            vb = b["verdict"] + ("" if b.get("k6_confirms") is None else (", k6 ok" if b["k6_confirms"] else ", k6 NOT ok"))
            va = c["verdict"] + ("" if "k6_confirms" not in c else (", k6 ok" if c["k6_confirms"] else ", k6 NOT ok"))
            L.append("| %s | %s | %s | %s | %s |" % (c["name"], " / ".join(fmt(b["median"].get(s)) for s in SP.SCENES), vb,
                                                    " / ".join(fmt(c["median"].get(s)) for s in SP.SCENES), va))
    L += ["", "## 6 no-amplification test (L5)", "", "| combination | pose gain diff (median fr1 / fr3) | exposure gain diff | "
          "trajectory diff cm / deg | verdict |", "|---|---|---|---|---|"]
    for a in doc["no_amplification"]:
        c1 = " / ".join(fmt(a["c1_pose_gain_diff_median"].get(s)) for s in SP.SCENES)
        c2 = " / ".join(fmt(a.get("c2_expo_gain_diff_median", {}).get(s)) for s in SP.SCENES) if "c2_expo_gain_diff_median" in a else "n/a"
        tc = a["c3_traj_diff_median"]
        c3 = " / ".join("%s cm, %s deg" % (fmt(tc.get("centre_rmse_cm", {}).get(s)), fmt(tc.get("rot_rms_deg", {}).get(s)))
                        for s in SP.SCENES)
        L.append("| %s | %s | %s | %s | %s |" % (a["combo"], c1, c2, c3, a["verdict"]))
    L += ["", "## Per-run metrics", "", "| condition | config | scene | k | PSNR | score | N | SSIM | LPIPS | depth MAE mm | "
          "centre RMSE cm | rot RMS deg | ATE SE(3) cm |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for (cid, m, s, k), v in sorted(M.items(), key=lambda kv: (SP.ALL33.index(kv[0][0]) if kv[0][0] in SP.ALL33 else 99,
                                                                 kv[0][1], kv[0][2], kv[0][3])):
        L.append("| %s | %s | %s | %d | %.2f | %s | %.2f | %.3f | %.3f | %s | %s | %s | %s |" % (
            cid, m, s, k, v["psnr"], v["score"], v["N_psnr"], v["ssim"], v["lpips"],
            "–" if v.get("depth_mae_m") is None else "%.1f" % (1000 * v["depth_mae_m"]),
            "%.2f" % v["centre_rmse_cm"] if "centre_rmse_cm" in v else "–",
            "%.2f" % v["rot_rms_deg"] if "rot_rms_deg" in v else "–", "%.2f" % v["ate_se3_cm"] if "ate_se3_cm" in v else "–"))
    odd = [(k, v["depth_mae_m"]) for k, v in M.items() if (v.get("depth_mae_m") or 0) > 1.5]     # 23.21: wrong depth unit gave 4.5-7.6 m
    L += ["", "## Sanity check of the depth error (23.21)", "", "Runs with a depth MAE above 1.5 m: %s" % (
        "none" if not odd else "; ".join("%s %s %s k%d %.1f m" % (k[0], k[1], k[2], k[3], d) for k, d in sorted(odd)))]
    for title, jd in (("B: left-out loops, rule 23.25; jitter below about L3.6 is not corrected on purpose", doc["jitter_decisions"]),
                      ("fixed limits, e1s solves of phase 1", doc["jitter_decisions_fixed_limits"])):
        L += ["", "## Jitter decisions (%s)" % title, "", "%d cells, decision = injected jitter in %d; the others:" % (
            len(jd), sum(r["correct"] for r in jd)), ""]
        for r in jd:
            if not r["correct"]:
                g = "" if r.get("gain_rot") is None else "; loops agree better by %.1f %% rot, %.1f %% trans" % (
                    100 * r["gain_rot"], 100 * r["gain_trans"])
                L.append("- %s: injected %s, detected %s (ratio rot %.2f, trans %.2f%s)" % (
                    r["cell"], r["injected"], r["detected"], r["ratio_rot"] or 0, r["ratio_trans"] or 0, g))
    if doc.get("tto"):
        L += ["", "## Literature protocol: test-time pose optimisation (report only)", "",
              "| condition | config | scene | k | PSNR before | PSNR after | SSIM after | LPIPS after | median change deg / cm |",
              "|---|---|---|---|---|---|---|---|---|"]
        for r in doc["tto"]:
            L.append("| %s | %s | %s | %d | %.2f | %.2f | %.3f | %.3f | %.2f / %.2f |" % (
                r["cid"], r["config"], r["scene"], r["k"], r["before"]["psnr"], r["after"]["psnr"], r["after"]["ssim"],
                r["after"]["lpips"], r["median_rot_change_deg"], r["median_trans_change_cm"]))
    if doc.get("tto_b_minus"):
        L += ["", "## TTO: B minus each method, before and after (23.20, report only; median over seeds)", "",
              "| condition | B minus | before fr1 / fr3 | after fr1 / fr3 | pairs |", "|---|---|---|---|---|"]
        for r in doc["tto_b_minus"]:
            L.append("| %s | %s | %s | %s | %d |" % (r["cid"], r["other"], " / ".join(fmt(r["before"].get(s)) for s in SP.SCENES),
                                                   " / ".join(fmt(r["after"].get(s)) for s in SP.SCENES), r["n_after"]))
    if doc.get("timing"):
        L += ["", "## Wall time per stage (median, s; Intel Core Ultra 9 275HX, RTX 5070 Ti Laptop; CPU stages often ran "
              "in parallel with training)", "", "| stage | median s | n |", "|---|---|---|"]
        for k, v in doc["timing"].items():
            L.append("| %s | %.1f | %d |" % (k, v["median_s"], v["n"]))
    if doc.get("staggered_3x3"):
        L += ["", "## Staggered jitter 3 x 3 (trajectory level, B's solves)", "",
              "| rot level | trans level | scene | k | ratio rot / trans | detected rot / trans | centre RMSE cm | rot RMS deg |",
              "|---|---|---|---|---|---|---|---|"]
        for r in doc["staggered_3x3"]:
            L.append("| L%d | L%d | %s | %d | %.2f / %.2f | %s / %s | %.2f | %.2f |" % (
                r["rot_level"], r["trans_level"], r["scene"], r["k"], r["ratio_rot"], r["ratio_trans"], r["jitter_rot"],
                r["jitter_trans"], r["centre_rmse_cm"], r["rot_rms_deg"]))
    (TABLES / ("%s.md" % stem)).write_text("\n".join(L) + "\n")


def main(argv) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["score", "table", "tto", "test", "migrate_p", "p_check"])
    ap.add_argument("--ref", default=None, help="p_check only: the reference folder (outputs/expo_probe)")
    ap.add_argument("--subs", default=",".join(ALL_SUBS))
    ap.add_argument("--final", action="store_true", help="test only: confirms that every training and verdict is final")
    ap.add_argument("--part", choices=["main", "all"], default="all",
                    help="test only: main = the runs of the main text, all = everything that has no test score yet (23.44)")
    ap.add_argument("--dry-run", action="store_true", help="test only: list what would be scored, render nothing")
    a = ap.parse_args(argv)
    subs = a.subs.split(",")
    if a.cmd == "score":
        cmd_score(subs)
    elif a.cmd == "tto":
        cmd_tto()
    elif a.cmd == "test":
        cmd_test(a.final, a.dry_run, a.part)
    elif a.cmd == "migrate_p":
        cmd_migrate_p()
    elif a.cmd == "p_check":
        cmd_p_check(Path(a.ref))
    else:
        cmd_table(subs)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
