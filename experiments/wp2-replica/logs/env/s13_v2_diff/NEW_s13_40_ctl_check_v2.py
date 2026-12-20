#!/usr/bin/env python
"""wp2-replica s13 (2026-12-07): environment-drift gate of plan revision V2 §4.3, run in s14 after the two ctl_v2 runs.
CPU only.  python scripts/s13_40_ctl_check_v2.py [--ws W]
Per scene: control <scene>_clean_k0_fixed__ctl_v2 (final ok attempt) vs the reference <scene>_clean_k0_fixed (the
calibration's seed-0 fixed clean reference, its val metrics file sha256 = the calibration record), validation, primary
score, eval/val_metrics.json summary:
  |PSNR_ctl - PSNR_ref| <= max(V.CTL_V2_PSNR_TOL_MIN_DB, max - min of the 5 fixed clean refs' PSNR)
  |SSIM_ctl - SSIM_ref| <= max(V.CTL_V2_SSIM_TOL_MIN, max - min of the 5 fixed clean refs' SSIM)
Record only: LPIPS difference, (a) q and class of the control against the 5 refs with the locked thresholds
(v2_score.run_verdict), input hash of the control = the reference's. Writes outputs/ctl_check_v2.json (read-only, refuses
to overwrite) holding the sha256 of every val metrics file used; v2_queue.v2_ctl_gate reads it before s14 is built or run.
Exit 0 iff both scenes pass. Nothing of the coarse grid is written or changed.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402
import v2_score as SC  # noqa: E402


def ctl_verdict(psnr_ctl, psnr_ref, ssim_ctl, ssim_ref, refs_psnr, refs_ssim):
    """plan revision V2 §4.3 -> (ok, d_psnr, tol_psnr, d_ssim, tol_ssim)"""
    tol_p = max(V.CTL_V2_PSNR_TOL_MIN_DB, max(refs_psnr) - min(refs_psnr))
    tol_s = max(V.CTL_V2_SSIM_TOL_MIN, max(refs_ssim) - min(refs_ssim))
    dp, ds = psnr_ctl - psnr_ref, ssim_ctl - ssim_ref
    return bool(abs(dp) <= tol_p and abs(ds) <= tol_s), dp, tol_p, ds, tol_s


def summ(spec, att, ws):
    p = os.path.join(R.run_dir(spec, att, ws), "eval", "val_metrics.json")
    return V.read_json(p)["summary"][RS.PRIMARY], V.sha256_file(p)


def check_scene(cal, scene, ws):
    ctl = R.make_spec(scene, [], 0, V.V2_ARM, V.CTL_V2_ROLE)
    ref = R.make_spec(scene, [], 0, V.V2_ARM)
    rc = {"control": ctl["run_id"], "reference": ref["run_id"], "ok": False, "files": []}
    a_ctl = RS.final_attempt(ctl, ws)
    if a_ctl is None:
        rc["why"] = "control has no successful attempt"
        return rc
    refs = cal["scenes"][scene][V.V2_ARM][RS.PRIMARY]["refs"]
    vals = []
    for r in refs:
        s, sha = summ(R.parse_run_id(r["run_id"]), r["attempt"], ws)
        if sha != r["val_metrics_sha256"]:
            rc["why"] = "clean ref %s val metrics differ from the calibration record" % r["run_id"]
            return rc
        vals.append((r, s, sha))
    if len(vals) != 5:
        rc["why"] = "%d clean refs in the calibration (5 expected)" % len(vals)
        return rc
    k0 = [x for x in vals if x[0]["run_id"] == ref["run_id"]]
    if len(k0) != 1:
        rc["why"] = "reference %s not among the calibration refs" % ref["run_id"]
        return rc
    sc_ctl, sha_ctl = summ(ctl, a_ctl, ws)
    sc_ref = k0[0][1]
    ps = [x[1]["psnr_mean"] for x in vals]
    ss = [x[1]["ssim_mean"] for x in vals]
    ok, dp, tol_p, ds, tol_s = ctl_verdict(sc_ctl["psnr_mean"], sc_ref["psnr_mean"], sc_ctl["ssim_mean"],
                                           sc_ref["ssim_mean"], ps, ss)
    views = [f["rgb"] for f in V.load_scene(scene)["by_split"]["val"]]
    tabs, _ = RS.val_tables(ctl, a_ctl, ws)
    thr = RS.thresholds(cal, scene, V.V2_ARM, RS.PRIMARY)
    v = SC.run_verdict(tabs[RS.PRIMARY], RS.clean_tables_from_cal(cal, scene, V.V2_ARM, RS.PRIMARY), views, thr)
    m_ctl = RS.run_meta(ctl, a_ctl, ws)
    m_ref = RS.run_meta(ref, k0[0][0]["attempt"], ws)
    rc.update({"control_attempt": a_ctl, "reference_attempt": k0[0][0]["attempt"],
               "psnr_ctl": sc_ctl["psnr_mean"], "psnr_ref": sc_ref["psnr_mean"], "d_psnr_db": dp, "tol_psnr_db": tol_p,
               "ssim_ctl": sc_ctl["ssim_mean"], "ssim_ref": sc_ref["ssim_mean"], "d_ssim": ds, "tol_ssim": tol_s,
               "refs_psnr": ps, "refs_ssim": ss,
               "record_only": {"d_lpips": sc_ctl.get("lpips_mean", float("nan")) - sc_ref.get("lpips_mean", float("nan")),
                               "q": v["q"], "class": v["class"], "q_min": thr["q_min"],
                               "input_hash_equal_to_reference": m_ctl.get("input_hash") == m_ref.get("input_hash")},
               "files": [[ctl["run_id"], a_ctl, sha_ctl]] + [[x[0]["run_id"], x[0]["attempt"], x[2]] for x in vals]})
    rc["ok"] = ok
    rc["why"] = "ok" if rc["ok"] else "|dPSNR| %.4f > %.4f or |dSSIM| %.6f > %.6f" % (abs(dp), tol_p, abs(ds), tol_s)
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws")
    a = ap.parse_args()
    p = RS.outp(a.ws, V.CTL_CHECK_V2)
    if os.path.exists(p):
        raise SystemExit("REFUSED: %s exists (a repeated control needs an orchestrator decision)" % p)
    cal = RS.load_calibration(a.ws)
    scenes = {sc: check_scene(cal, sc, a.ws) for sc in R.SCENE_SHORT}
    ok = all(r["ok"] for r in scenes.values())
    out = {"ok": ok, "why": "; ".join("%s: %s" % (s, r["why"]) for s, r in scenes.items()), "scenes": scenes,
           "calibration_sha256": cal["_sha256"], "rule": "plan revision V2 §4.3", "host": V.host(), "time": V.now_iso()}
    try:
        sha = V.write_json_new(p, out)
    except FileExistsError:
        raise SystemExit("REFUSED: %s exists (a repeated control needs an orchestrator decision)" % p)
    print("ctl_v2 check: %s (%s) -> %s sha256 %s" % ("PASS" if ok else "FAIL", out["why"], p, sha))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
