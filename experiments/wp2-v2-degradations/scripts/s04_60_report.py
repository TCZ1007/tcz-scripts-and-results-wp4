#!/usr/bin/env python
"""WP2 v2 report tables (EXPERIMENT_PLAN §6, §7.4, §11; s04, 2026-12-02). CPU only.
  python scripts/s04_60_report.py --scene fr3 --split val [--ws W]
  python scripts/s04_60_report.py --scene fr1 --split test           (only after manifest.lock.json + test_opened.json)
Writes outputs/<scene>/report_<split>/: levels.csv, per_view.csv, onset_collapse.{csv,md}, trajectory.csv,
interaction.csv (fr1), summary.md, scores_<split>.json (thresholds used + calibration sha256, checked by
s04_62_verify.py scores before the tables are written).
Rules: (a) with the LOCKED calibration (§6.5; global thresholds from val, never recomputed on test); poor needs q_low from
val_frozen.json (until it exists, poor/collapse are 'pending'); votes §6.3; onset/collapse §6.4; (b) §6.6; (c) §6.7;
interaction §7.4. Val tables come from eval/val_metrics.json; test tables only from outputs/test_opened/ (copies made by
open_test.py after the lock), never from sealed/.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402
import v2_score as SC  # noqa: E402


def load_val_frozen(ws):
    return RS.load_val_frozen(ws)


def tables_for(spec, att, split, ws):
    return RS.val_tables(spec, att, ws)[0] if split == "val" else RS.opened_test_tables(spec, att, ws)[0]


def clean_refs(cal, scene, arm, st, split, ws):
    if split == "val":
        return RS.clean_tables_from_cal(cal, scene, arm, st)
    refs = cal["scenes"][scene][arm][st]["refs"]
    return [tables_for(R.parse_run_id(r["run_id"]), r["attempt"], "test", ws)[st] for r in refs]


def split_views(scene, split):
    S = V.load_scene(scene)
    return [f["rgb"] for f in S["by_split"][split]]


def score_scene(scene, split, ws=None, cal=None, vf=None):
    """-> dict with per-run verdicts, per-level votes, onset/collapse, (b), (c), interaction; plus thresholds used"""
    cal = cal or RS.load_calibration(ws)
    vf_sha = None
    if vf is None:
        vf, vf_sha = load_val_frozen(ws)
    if split == "test" and vf is None:
        raise SystemExit("REFUSED: test scoring needs val_frozen.json (q_low etc. frozen on val, plan §6.5)")
    views = split_views(scene, split)
    levels_json = V.load_levels(scene)
    runs = RS.collect(ws, scene, role="main")
    out = {"scene": scene, "split": split, "calibration_sha256": cal["_sha256"], "val_frozen_sha256": vf_sha,
           "thresholds_used": {}, "runs": {}, "levels": [], "onset_collapse": [], "psnr_b": [], "per_view": [],
           "clean_baseline": {}}
    for arm in R.ARMS:
        for st in RS.SCORE_TYPES:
            thr = RS.thresholds(cal, scene, arm, st)
            out["thresholds_used"]["%s/%s" % (arm, st)] = {k: thr.get(k) for k in SC.GLOBAL_THRESHOLDS}
    clean_cache = {}
    for it in runs:
        spec = it["spec"]
        if it["final"] is None:
            continue
        att = it["final"]
        tabs = tables_for(spec, att, split, ws)
        meta = RS.run_meta(spec, att, ws)
        rr = {"run_id": spec["run_id"], "attempt": att, "arm": spec["arm"], "kind": spec["kind"], "k": spec["k"],
              "comps": spec["comps"], "seeds": meta["seeds"], "host": meta.get("host_key"), "verdict": {}}
        if spec["arm"] == "so3" and not spec["is_clean"] and not spec["pose_kind"]:
            raise SystemExit("REFUSED: so3 run of a non-pose kind %s (plan §7.3)" % spec["run_id"])
        for st in RS.SCORE_TYPES:
            key = (spec["arm"], st)
            if key not in clean_cache:
                clean_cache[key] = clean_refs(cal, scene, spec["arm"], st, split, ws)
            thr = RS.thresholds(cal, scene, spec["arm"], st)
            q_low = None
            if vf is not None and len(spec["kinds"]) == 1 and not spec["is_clean"]:
                q_low = (((vf.get("q_low") or {}).get(scene) or {}).get(spec["arm"]) or {}).get(spec["kind"], {}).get(st)
            if spec["is_clean"]:                          # clean refs: leave-one-out against the other 4 (plan §6.2)
                v = SC.clean_loo_verdict(tabs[st], clean_cache[key], spec["k"], views, thr)
            else:
                v = SC.run_verdict(tabs[st], clean_cache[key], views, thr, q_low=q_low)
            if split == "test":            # plan §6.5 / R23: exploratory relative column, never used for a verdict
                mk = ("mbar_test",) + key
                if mk not in clean_cache:
                    clean_cache[mk] = float(np.mean([SC.run_means(t, views)["m_ssim"] for t in clean_cache[key]]))
                v["poor_relative_exploratory"] = bool(v["class"] == "degraded" and
                                                      v["m_ssim"] - clean_cache[mk] <= thr["delta_poor"])
            rr["verdict"][st] = v
            for vw in views:
                out["per_view"].append(dict({"run_id": spec["run_id"], "attempt": att, "score_type": st, "view": vw},
                                            **{m: tabs[st][vw].get(m) for m in ("ssim", "psnr", "lpips", "mae", "rmse",
                                                                                  "absrel", "cov")}))
        out["runs"][spec["run_id"]] = rr
    for arm in R.ARMS:                                   # clean baselines of THIS split (val = calibration values)
        for st in RS.SCORE_TYPES:
            if (arm, st) not in clean_cache:
                clean_cache[(arm, st)] = clean_refs(cal, scene, arm, st, split, ws)
            ms = [SC.run_means(t, views) for t in clean_cache[(arm, st)]]
            out["clean_baseline"]["%s/%s" % (arm, st)] = {"m_bar": float(np.mean([m["m_ssim"] for m in ms])),
                                                          "psnr_mean": float(np.mean([m["psnr"] for m in ms])),
                                                          "lpips_mean": float(np.mean([m["lpips"] for m in ms]))}
    # ---- per (arm, kind, score type): level table, votes, onset/collapse, (b)
    for arm in R.ARMS:
        kinds = V.GEOM_KINDS if arm == "so3" else V.KINDS
        for kind in kinds:
            coarse = [float(x) for x in levels_json["kinds"][kind]["levels"]]
            group = [it for it in runs if it["spec"]["arm"] == arm and it["spec"]["kinds"] == [kind]]
            lvset = sorted(set(coarse) | {float(it["spec"]["comps"][0][1]) for it in group})
            for st in RS.SCORE_TYPES:
                thr = RS.thresholds(cal, scene, arm, st)
                cb = out["clean_baseline"]["%s/%s" % (arm, st)]
                lv_rows = []
                for lv in lvset:
                    reps = [it for it in group if float(it["spec"]["comps"][0][1]) == lv]
                    ok = [it for it in reps if it["final"] is not None]
                    vs = [out["runs"][it["spec"]["run_id"]]["verdict"][st] for it in ok]
                    metas = [RS.run_meta(it["spec"], it["final"], ws) for it in ok]
                    real = [RS.realized_of(m, kind) for m in metas]
                    if any(x is None for x in real):
                        raise SystemExit("REFUSED: realized severity missing in a run record of %s level %r" % (kind, lv))
                    vt = SC.vote([v["class"] for v in vs], [v["poor"] for v in vs])
                    dvt = SC.vote([v["depth_class"] for v in vs if v["depth_class"] is not None])
                    row = {"arm": arm, "kind": kind, "score_type": st, "level": lv, "coarse": lv in coarse,
                           "unit": V.UNIT_LONG[kind], "n_attempted": len(reps), "k_ok": [it["spec"]["k"] for it in ok],
                           "realized": real, "realized_min": min(real) if real else None,
                           "realized_max": max(real) if real else None, "q": [v["q"] for v in vs],
                           "classes": [v["class"] for v in vs], "poor_flags": [v["poor"] for v in vs],
                           "m_ssim": [v["m_ssim"] for v in vs], "psnr": [v["psnr"] for v in vs],
                           "lpips": [v["lpips"] for v in vs], "qd": [v["qd"] for v in vs],
                           "qd_mae_only": [v["qd_mae_only"] for v in vs], "depth_classes": [v["depth_class"] for v in vs],
                           "verdict": vt["verdict"], "n": vt["n"], "nS": vt["nS"], "nD": vt["nD"], "nP": vt["nP"],
                           "poor": vt["poor"], "poor_decidable": vt["poor_decidable"], "depth_verdict": dvt["verdict"],
                           "delta_ssim": (cb["m_bar"] - float(np.mean([v["m_ssim"] for v in vs]))) if vs else None,
                           "delta_psnr": (cb["psnr_mean"] - float(np.mean([v["psnr"] for v in vs]))) if vs else None,
                           "delta_lpips": (float(np.mean([v["lpips"] for v in vs])) - cb["lpips_mean"]) if vs else None}
                    lv_rows.append(row)
                out["levels"] += lv_rows
                if not group and arm == "so3":
                    continue
                oc = SC.onset_collapse([{"level": r["level"], "realized": r["realized"], "verdict": r["verdict"],
                                         "poor": r["poor"], "poor_decidable": r["poor_decidable"]} for r in lv_rows],
                                       ceiling=coarse[-1])
                dc = SC.onset_collapse([{"level": r["level"], "realized": r["realized"], "verdict": r["depth_verdict"],
                                         "poor": False, "poor_decidable": False} for r in lv_rows], ceiling=coarse[-1])
                b = SC.psnr_threshold([{"level": r["level"], "realized": r["realized"], "psnr": r["psnr"]} for r in lv_rows],
                                      cb["psnr_mean"])            # (b) against the clean refs of the same split
                out["onset_collapse"].append({"arm": arm, "kind": kind, "score_type": st, "unit": V.UNIT_LONG[kind],
                                              "ceiling": coarse[-1], **oc, "depth_onset": dc["onset"],
                                              "psnr_b": {k: b[k] for k in ("case", "l_tol", "crossing", "text")},
                                              "votes": [[r["level"], r["nS"], r["nD"], r["nP"], r["verdict"]] for r in lv_rows]})
                out["psnr_b"].append({"arm": arm, "kind": kind, "score_type": st, **b})
    out["interaction"] = interaction_table(scene, split, ws, cal, out) if scene == "fr1" else None
    out["trajectory"] = trajectory_rows(runs, ws)
    return out


def interaction_table(scene, split, ws, cal, scored):
    p = RS.outp(ws, "fr1", "joint_axes.json")
    if not os.path.exists(p):
        return None
    ax = V.read_json(p)
    st = RS.PRIMARY
    m_range = RS.thresholds(cal, "fr1", "fixed", st)["m_range"]

    def m_of(rid):
        r = scored["runs"].get(rid)
        return None if r is None else r["verdict"][st]["m_ssim"]

    cells = {}
    for pair in ax["pairs"]:
        A, B = pair["kinds"]
        for ia, la in (("lo", pair["axes"][A]["low"]), ("hi", pair["axes"][A]["high"])):
            for ib, lb in (("lo", pair["axes"][B]["low"]), ("hi", pair["axes"][B]["high"])):
                name = "%s=%s(%s)__%s=%s(%s)" % (A, la, ia, B, lb, ib)
                cells[name] = {}
                for k in (0, 1):
                    clean = R.make_run_id("fr1", [], k, "fixed")
                    cr = scored["runs"].get(clean)
                    seed = cr["seeds"]["machine"] if cr else None
                    cells[name][k] = {"clean": (seed if seed is not None else k, m_of(clean) if cr else None),
                                      "A": m_of(R.make_run_id("fr1", [(A, la)], k, "fixed")),
                                      "B": m_of(R.make_run_id("fr1", [(B, lb)], k, "fixed")),
                                      "AB": m_of(R.make_run_id("fr1", [(A, la), (B, lb)], k, "fixed"))}
                    if cr and cr["seeds"]["train_cameras_sampling"] != seed:
                        raise SC.ScoringError("clean run %s seeds differ" % clean)
    return {"m_range": m_range, "cells": SC.interaction(cells, m_range), "joint_axes_sha256": V.sha256_file(p)}


def trajectory_rows(runs, ws):
    rows = []
    for it in runs:
        if it["final"] is None:
            continue
        spec, att = it["spec"], it["final"]
        m = RS.run_meta(spec, att, ws)
        post = m.get("post") or {}
        tr = post.get("trajectory") or {}
        b, a = tr.get("before") or {}, tr.get("after") or {}
        rows.append({"run_id": spec["run_id"], "attempt": att, "arm": spec["arm"], "kind": spec["kind"], "k": spec["k"],
                     "host": m.get("host_key"), "slot": m.get("slot"), "ate_trans_cm_before": b.get("ate_trans_cm"),
                     "ate_rot_deg_before": b.get("ate_rot_deg"), "rpe_trans_cm_before": b.get("rpe_trans_cm"),
                     "rpe_rot_deg_before": b.get("rpe_rot_deg"), "ate_trans_cm_after": a.get("ate_trans_cm"),
                     "ate_rot_deg_after": a.get("ate_rot_deg"), "rpe_trans_cm_after": a.get("rpe_trans_cm"),
                     "rpe_rot_deg_after": a.get("rpe_rot_deg"), "align_branch": a.get("align_branch"),
                     "train_wall_s": (m.get("status") or {}).get("train_wall_s"),
                     "tb_train_total_s": post.get("tb_train_total_s"),
                     "vram_peak_MiB": (post.get("vram") or {}).get("peak_MiB"), "n_gaussians": post.get("n_gaussians")})
    return rows


def write_report(scene, split, sc, ws, subdir=None):
    d = RS.outp(ws, scene, subdir or "report_%s" % split)
    os.makedirs(d, exist_ok=True)
    V.write_json(os.path.join(d, "scores_%s.json" % split), {k: sc[k] for k in ("scene", "split", "calibration_sha256",
                                                                                "val_frozen_sha256", "thresholds_used",
                                                                                "runs")})
    RS.write_csv(os.path.join(d, "levels.csv"), sc["levels"])
    RS.write_csv(os.path.join(d, "per_view.csv"), sc["per_view"])
    oc_cols = ["arm", "kind", "score_type", "unit", "onset_case", "onset", "l_S", "l_D", "realized_S", "realized_D",
               "mixed_in_interval", "recovered_after_onset", "missing_levels", "collapse_case", "collapse", "l_P",
               "recovered_after_collapse", "depth_onset", "psnr_b", "votes", "ceiling"]
    RS.write_csv(os.path.join(d, "onset_collapse.csv"), sc["onset_collapse"], oc_cols)
    RS.write_csv(os.path.join(d, "trajectory.csv"), sc["trajectory"])
    lines = ["# %s %s: onset / collapse (plan §6.4; primary score = aligned)" % (scene, split), "",
             "| arm | kind | score | onset | collapse | (b) PSNR -1 dB | votes (level nS nD nP verdict) |", "|---|---|---|---|---|---|---|"]
    for r in sc["onset_collapse"]:
        b = r["psnr_b"]
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (r["arm"], r["kind"], r["score_type"], r["onset"], r["collapse"],
                     b["text"] + ("" if b.get("crossing") is None else " %.4g" % b["crossing"]),
                     "; ".join("%g %d/%d/%d %s" % tuple(v) for v in r["votes"])))
    with open(os.path.join(d, "onset_collapse.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    if sc.get("interaction"):
        rows = [{"cell": c, **v} for c, v in sc["interaction"]["cells"].items()]
        RS.write_csv(os.path.join(d, "interaction.csv"), rows, ["cell", "I", "complete", "interaction", "sign", "text", "m_range"])
    n_ok = sum(1 for r in sc["runs"].values())
    with open(os.path.join(d, "summary.md"), "w") as f:
        f.write("# %s %s summary\n\nruns scored: %d; calibration sha256 %s\n\nSee onset_collapse.md, levels.csv, "
                "trajectory.csv%s.\n" % (scene, split, n_ok, sc["calibration_sha256"],
                                         ", interaction.csv" if sc.get("interaction") else ""))
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", choices=R.SCENE_SHORT, required=True)
    ap.add_argument("--split", choices=("val", "test"), required=True)
    ap.add_argument("--ws")
    a = ap.parse_args()
    if a.split == "test" and not R.test_is_open(a.ws):
        raise SystemExit("REFUSED: the test split stays closed until manifest.lock.json + test_opened.json (plan §6.8)")
    sc = score_scene(a.scene, a.split, a.ws)
    import importlib
    verify = importlib.import_module("s04_62_verify")
    cal = RS.load_calibration(a.ws)
    errs = verify.scores_errors({k: sc[k] for k in ("scene", "split", "calibration_sha256", "val_frozen_sha256",
                                                     "thresholds_used", "runs")}, cal, ws=a.ws, workspace=True)
    if errs:
        raise SystemExit("REFUSED: score verification failed: %s" % errs[:5])
    d = write_report(a.scene, a.split, sc, a.ws)
    print("REPORT %s %s -> %s (%d runs)" % (a.scene, a.split, d, len(sc["runs"])))


if __name__ == "__main__":
    main()
