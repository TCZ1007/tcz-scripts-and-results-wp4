#!/usr/bin/env python
"""WP2 v2 clean checks, calibration and cross-host check (EXPERIMENT_PLAN §6.5, §8.2, §8.3; s04, 2026-12-02). CPU only.
  check-clean [--scene S] [--ws W]      §8.3 on every successful clean reference (fixed: va main + tool __xhost; so3: va)
                                        -> outputs/check_clean/<run_id>.json; exit 1 if any fails (stop and report)
  calibrate [--ws W]                    §6.5: needs, per scene, the 5 fixed + 5 so3 va clean refs (seeds 0-4) successful
                                        and clean-checked -> outputs/calibration/calibration.json + calibration.lock.json
                                        (read-only; refuses to overwrite; written before any perturbed run is scored)
  crosshost --scene S [--ws W]          §8.2: the 5 tool __xhost fixed clean refs scored as perturbed runs with the va
                                        calibration -> outputs/crosshost_<scene>.json (pass/fail recorded; fail -> the
                                        scene runs only on va)
Reads only eval/val_metrics.json, run_meta.json, status.json (never sealed/).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_evlib as E  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402
import v2_score as SC  # noqa: E402


def clean_spec(scene, k, arm, role="main"):
    return R.make_spec(scene, [], k, arm, role)


def cmd_check_clean(a):
    ws = a.ws
    bad, n = [], 0
    for sc in ([a.scene] if a.scene else R.SCENE_SHORT):
        for it in RS.collect(ws, sc, role=None):
            spec = it["spec"]
            if not spec["is_clean"] or spec["role"] not in ("main", "xhost") or it["final"] is None:
                continue
            _, d = RS.val_tables(spec, it["final"], ws)
            res = E.clean_check(d["summary"]["aligned"])
            res.update(run_id=spec["run_id"], attempt=it["final"], score_type="aligned (primary)",
                       val_metrics_sha256=V.sha256_file(os.path.join(R.run_dir(spec, it["final"], ws), "eval",
                                                                     "val_metrics.json")),
                       host=RS.run_meta(spec, it["final"], ws).get("host_key"), checked=V.now_iso())
            V.write_json(RS.outp(ws, "check_clean", spec["run_id"] + ".json"), res)
            n += 1
            print("%-34s %s %s" % (spec["run_id"], "PASS" if res["ok"] else "FAIL", res["values"]))
            if not res["ok"]:
                bad.append(spec["run_id"])
    print("clean checks: %d run(s), %d failed %s" % (n, len(bad), bad))
    sys.exit(1 if bad or n == 0 else 0)


def gather_refs(ws, scene, arm, role="main", need_check=True):
    refs = []
    for k in range(SC.N_CLEAN):
        spec = clean_spec(scene, k, arm, role)
        att = RS.final_attempt(spec, ws)
        if att is None:
            raise SystemExit("REFUSED: %s has no successful attempt (plan §8.5: clean refs must be completed)" % spec["run_id"])
        meta = RS.run_meta(spec, att, ws)
        if meta["seeds"] != {"machine": k, "train_cameras_sampling": k}:
            raise SystemExit("REFUSED: %s seeds %s != %d" % (spec["run_id"], meta["seeds"], k))
        if role == "main" and meta.get("host_key") != "va":
            raise SystemExit("REFUSED: calibration ref %s not trained on va (plan §6.5/§8.1)" % spec["run_id"])
        if need_check:
            cp = RS.outp(ws, "check_clean", spec["run_id"] + ".json")
            vm = V.sha256_file(os.path.join(R.run_dir(spec, att, ws), "eval", "val_metrics.json"))
            if not os.path.exists(cp) or not V.read_json(cp).get("ok") or V.read_json(cp).get("attempt") != att or \
                    V.read_json(cp).get("val_metrics_sha256") != vm:
                raise SystemExit("REFUSED: %s has no passing clean check for attempt %d and the current val metrics"
                                 % (spec["run_id"], att))
        tables, d = RS.val_tables(spec, att, ws)
        refs.append({"spec": spec, "attempt": att, "tables": tables, "views": d["views"], "meta": meta,
                     "val_metrics_sha256": V.sha256_file(os.path.join(R.run_dir(spec, att, ws), "eval", "val_metrics.json"))})
    views = refs[0]["views"]
    if any(r["views"] != views for r in refs):
        raise SystemExit("REFUSED: clean refs disagree on the val view list")
    S = V.load_scene(scene)
    if views != [f["rgb"] for f in S["by_split"]["val"]]:
        raise SystemExit("REFUSED: val view list != split.json")
    return refs, views


def cmd_calibrate(a):
    ws = a.ws
    cp, lp = RS.cal_paths(ws)
    if os.path.exists(cp) or os.path.exists(lp):
        raise SystemExit("REFUSED: calibration exists (read-only after s06)")
    rules_sha = RS.write_rules(ws)
    out = {"split": "val", "rule": "EXPERIMENT_PLAN §6.2/§6.5/§6.7", "scenes": {}, "rules_sha256": rules_sha,
           "scripts_sha256": V.script_hashes(), "host": V.host(), "created": V.now_iso()}
    for scene in R.SCENE_SHORT:
        out["scenes"][scene] = {}
        for arm in R.ARMS:
            refs, views = gather_refs(ws, scene, arm)
            out["scenes"][scene][arm] = {}
            for st in RS.SCORE_TYPES:
                tabs = [r["tables"][st] for r in refs]
                cal = SC.calibrate(tabs, views)
                out["scenes"][scene][arm][st] = {
                    "calibration": cal, "tables": tabs,
                    "refs": [{"run_id": r["spec"]["run_id"], "attempt": r["attempt"], "seed": r["spec"]["k"],
                              "host": r["meta"].get("host_key"), "hostname": r["meta"].get("hostname"),
                              "val_metrics_sha256": r["val_metrics_sha256"]} for r in refs]}
                c = cal
                print("%s %-5s %-9s q_LOO=%s q_min=%.4f w=%.4f m_min=%.4f m_range=%.5f c_poor=%.4f qd_min=%s" % (
                    scene, arm, st, [round(x, 4) for x in c["q_loo"]], c["q_min"], c["w"], c["m_min"], c["m_range"],
                    c["c_poor"], c["qd_min"]))
    sha = V.write_json(cp, out, readonly=True)
    V.write_json(lp, {"calibration_sha256": sha, "rules_sha256": rules_sha, "host": V.host(), "created": V.now_iso()},
                 readonly=True)
    RS.load_calibration(ws)
    print("CALIBRATION LOCKED sha256=%s" % sha)


def cmd_crosshost(a):
    ws = a.ws
    cal = RS.load_calibration(ws)
    st = RS.PRIMARY
    thr = RS.thresholds(cal, a.scene, "fixed", st)
    clean = RS.clean_tables_from_cal(cal, a.scene, "fixed", st)
    views = thr["views"]
    refs, _ = gather_refs(ws, a.scene, "fixed", role="xhost", need_check=True)
    rows, classes, psnr = [], [], []
    for r in refs:
        if r["meta"].get("host_key") != "tool":
            raise SystemExit("REFUSED: %s not trained on tool" % r["spec"]["run_id"])
        v = SC.run_verdict(r["tables"][st], clean, views, thr)
        classes.append(v["class"])
        psnr.append(v["psnr"])
        kk = r["spec"]["k"]
        va_ref = cal["scenes"][a.scene]["fixed"][st]["refs"][kk]
        va_spec = R.parse_run_id(va_ref["run_id"])
        va_meta = RS.run_meta(va_spec, va_ref["attempt"], ws)

        def mae(t):
            x = [t[vw]["mae"] for vw in views if SC.isfin(t[vw].get("mae"))]
            return float(np.mean(x)) if x else float("nan")

        g_tool = (r["meta"].get("post") or {}).get("n_gaussians")
        g_va = (va_meta.get("post") or {}).get("n_gaussians")
        rows.append({"run_id": r["spec"]["run_id"], "seed": kk, "q": v["q"], "class": v["class"],
                     "psnr": v["psnr"], "m_ssim": v["m_ssim"], "same_seed_va_run": va_ref["run_id"],
                     "diff_tool_minus_va": {"psnr": v["psnr"] - thr["psnr_per_run"][kk], "ssim": v["m_ssim"] - thr["m"][kk],
                                            "depth_mae_m": mae(r["tables"][st]) - mae(clean[kk]),
                                            "n_gaussians": (g_tool - g_va) if (g_tool is not None and g_va is not None)
                                            else None},
                     "note": "record only, no gate (plan §8.2)"})
    vt = SC.vote(classes)
    lo = thr["psnr_min"] - thr["psnr_range"]
    hi = thr["psnr_max"] + thr["psnr_range"]
    mean_psnr = float(np.mean(psnr))
    stable_ok = vt["verdict"] == "stable" and vt["nS"] >= 4
    psnr_ok = lo <= mean_psnr <= hi
    res = {"scene": a.scene, "rule": "plan §8.2: >= 4 of 5 stable (reproducibly stable) and tool mean val PSNR in "
                                     "[va min - range, va max + range]", "rows": rows, "vote": vt,
           "tool_mean_psnr": mean_psnr, "va_band": [lo, hi], "stable_ok": stable_ok, "psnr_ok": psnr_ok,
           "pass": bool(stable_ok and psnr_ok), "calibration_sha256": cal["_sha256"], "created": V.now_iso()}
    V.write_json(RS.outp(ws, "crosshost_%s.json" % a.scene), res)
    RS.append_decision({"type": "crosshost", "scene": a.scene, "pass": res["pass"], "nS": vt["nS"],
                        "tool_mean_psnr": mean_psnr, "va_band": [lo, hi]}, ws)
    print("CROSSHOST %s: %s (nS=%d, tool mean PSNR %.3f in [%.3f, %.3f]: %s)" % (
        a.scene, "PASS" if res["pass"] else "FAIL -> scene runs only on va", vt["nS"], mean_psnr, lo, hi, psnr_ok))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check-clean")
    p.add_argument("--scene", choices=R.SCENE_SHORT)
    p.add_argument("--ws")
    p = sub.add_parser("calibrate")
    p.add_argument("--ws")
    p = sub.add_parser("crosshost")
    p.add_argument("--scene", choices=R.SCENE_SHORT, required=True)
    p.add_argument("--ws")
    a = ap.parse_args()
    {"check-clean": cmd_check_clean, "calibrate": cmd_calibrate, "crosshost": cmd_crosshost}[a.cmd](a)


if __name__ == "__main__":
    main()
