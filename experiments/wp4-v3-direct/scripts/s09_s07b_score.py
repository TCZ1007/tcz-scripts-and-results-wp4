"""s09 copy of s07b_score.py (test once, S4; O12): only the split is a parameter (--split val|test, test needs
--allow-test; test reads the s06 test files <run>/sealed_v3/test_* instead of eval_v3/val_*); computation unchanged.

s07b scorer for one s06 core model (added analysis O12): branches T and R (and U for the 6 recheck models) on val,
with the s06 scoring code of bundle d (robust3dgs.v3.score_v3: same delivery checks, score package, query construction,
neutral exposure E8, render_views metrics and own-support depth) and the A files of s07b_estimate (E5: read only).

    python s07b_score.py --run-dir <outputs/<scene>/runs/<run>> --est-dir <outputs/s07b/<scene>/<run>/est>
        --out-dir <outputs/s07b/<scene>/<run>/eval> --pkg-root <data/pkg> --wp2-scene-dir <wp2v2/data/<scene dir>>
        --branches T,R | U,T,R

Query of branch b for val view v: A_b^-1 G_v (metric), then to the cell's scene frame with norm_cell (score_v3.scene_query).
Never writes into the s06 run folder (no cost.json update, unlike score_v3 run); reads the s06 U scores
(<run>/eval_v3/val_metrics.json, val_summary.json, val_depth_U.npz) read-only for b - U and the common-support depth
comparison (S2 per view: intersection of the own supports of b and U; run value = mean over views with non-empty support).
Checks before any render (else the record lists them, nothing is rendered, exit 5): delivery hashes (score_v3.verify_delivery),
norm_cell = score package, G and names = split.json (val), training names = score package, U query recomputation,
A files verified against A_index.json (exp1_score.read_A), E5 order (estimator end < scorer start), slim.ckpt and P export
hashes = the estimator's inputs, delivered cameras = export P bitwise, E4c relative-motion invariance of A_b.P (<= 1e-9),
s06 U files present with the same views and query hash.  After rendering: finite scores; U recheck (if U requested):
max |PSNR_U(new) - PSNR_U(s06)| over views <= 1e-6 dB.
Outputs in --out-dir: val_metrics.json, val_record.json, val_summary.json, val_depth_<b>.npz.  Exit 0 if every check
passes, 5 otherwise.  (s09: --split test --allow-test.)"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_math as M
from robust3dgs.v3 import exp1_score as XS
from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import score_v3 as SV

CODE_ID = "wp4v3/scripts/s09_s07b_score.py"
U_RECHECK_TOL_DB = 1e-6
E4C_TOL = 1e-9
EXPORT = "v2rec/cameras/step-030000.npz"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--est-dir", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--pkg-root", required=True, type=Path)
    ap.add_argument("--wp2-scene-dir", required=True, type=Path)
    ap.add_argument("--branches", default="T,R")
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--allow-test", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    split = a.split
    if split == "test" and not a.allow_test:
        raise SystemExit("the test split is scored once at the end (DECISIONS S4): --allow-test only then")
    rdir, est, out = a.run_dir.resolve(), a.est_dir.resolve(), a.out_dir.resolve()
    branches = [b for b in a.branches.split(",") if b]
    if branches not in (["T", "R"], ["U", "T", "R"]):
        raise SystemExit("--branches must be T,R or U,T,R")
    if out.exists() and any(out.iterdir()):
        raise SystemExit("refused: %s exists and is not empty (one scoring per model)" % out)
    out.mkdir(parents=True, exist_ok=True)
    rec = {"code": CODE_ID, "run_id": rdir.name, "split": split, "branches": branches, "start_unix": t0}
    chk = {}
    dv = SV.verify_delivery(rdir)
    chk["delivery"] = {"pass": dv["pass"], "checks": dv["checks"]}
    meta, pkg = dv["meta"], dv["pkg"]
    scene, n_cell = meta["scene"], meta["n_cell"]
    rec.update({"scene": scene, "n_cell": n_cell, "method": meta.get("method")})
    doc, z = SV.score_pkg(a.pkg_root, scene, n_cell)
    T, s = PK.load_norm_cell(pkg / "norm_cell.json")
    split_doc = PR.read_json(a.wp2_scene_dir / "split.json")
    chk["norm_cell_equals_score_pkg"] = {"pass": doc["norm_cell_sha256"] == dv["delivery"]["norm_cell_sha256"]}
    chk["G_equals_split_json"] = SV.check_G_against_split(z, split_doc, split)
    G = np.asarray(z["G_%s" % split], dtype=np.float64)
    names = [str(x) for x in z["names_%s" % split]]
    fr = {f["rgb"]: f for f in split_doc["frames"]}
    cam_d = np.load(str(rdir / "delivery" / "cameras_final.npz"), allow_pickle=False)
    Pm = np.asarray(cam_d["c2w_metric_cv"], dtype=np.float64)
    Gtr = np.asarray(z["G_train"], dtype=np.float64)
    chk["train_names"] = {"pass": [SV.PR_name(x) for x in cam_d["names"]] == [str(x) for x in z["names_train"]]}
    # A files (E5) and their link to this model
    A, idx, shas, a_ok, idx_sha = XS.read_A(est, ["U", "T", "R"])
    chk["A_files_verified"] = {"pass": bool(a_ok), "shas": shas, "A_index_sha256": idx_sha}
    chk["A_U_identity"] = {"pass": A["U"].tobytes() == np.eye(4).tobytes()}
    tim = PR.read_json(est / "timing.json")
    chk["estimator_before_scorer"] = {"estimator_end_unix": tim["end_unix"], "scorer_start_unix": t0,
                                      "pass": tim["end_unix"] < t0}
    ck_sha = PR.sha256_file(rdir / "slim.ckpt")
    chk["ckpt_sha256_equal_estimator"] = {"slim_ckpt_sha256": ck_sha,
                                          "pass": ck_sha == idx["inputs"]["slim_ckpt_sha256"] == dv["delivery"]["slim_ckpt_sha256"]}
    ex = rdir / EXPORT
    chk["export_sha256_equal_estimator"] = {"pass": PR.sha256_file(ex) == idx["inputs"]["p_npz_sha256"]
                                            and idx["inputs"]["p_npz"] == str(ex)}
    chk["delivered_equals_export_P"] = {"pass": bool(np.array_equal(Pm, np.load(str(ex), allow_pickle=False)["c2w_metric_cv"]))}
    inv = {b: M.invariance_check(A[b], Pm, Gtr) for b in ("T", "R")}
    worst = max(v for d in inv.values() for v in d.values())
    chk["E4c_invariance"] = {"branches": inv, "worst": worst, "tolerance": E4C_TOL, "pass": worst <= E4C_TOL}
    # s06 U (read only)
    e6 = rdir / ("eval_v3" if split == "val" else "sealed_v3")
    s6m, s6s, s6r = (PR.read_json(e6 / ("%s_%s.json" % (split, x))) for x in ("metrics", "summary", "record"))
    zu = np.load(str(e6 / ("%s_depth_U.npz" % split)), allow_pickle=False)
    chk["s06_U_present"] = {"pass": bool(s6s.get("checks_pass")) and s6m["views"] == names and [str(x) for x in zu["views"]] == names
                            and s6r["query_hash"]["G_metric_sha256"] == chk["G_equals_split_json"]["G_metric_sha256"],
                            "%s_metrics_sha256" % split: PR.sha256_file(e6 / ("%s_metrics.json" % split)),
                            "%s_summary_sha256" % split: PR.sha256_file(e6 / ("%s_summary.json" % split)),
                            "%s_depth_U_sha256" % split: PR.sha256_file(e6 / ("%s_depth_U.npz" % split))}
    Q, S_q = {}, {}
    rec["views"] = names
    rec["query_hash"] = {"G_metric_sha256": PR.arr_sha(G), "n": len(names)}
    rec["A"] = {b: A[b].tolist() for b in ("U", "T", "R")}
    rec["A_index"] = {"path": str(est / "A_index.json"), "sha256": idx_sha, "R_fallback_T": bool(idx["R_fallback_T"])}
    for b in ["U", "T", "R"]:
        Q[b] = G.copy() if b == "U" else np.einsum("ij,njk->nik", np.linalg.inv(A[b]), G)
        S_q[b] = SV.scene_query(Q[b], T, s)
        rec["query_hash"]["scene_%s_sha256" % b] = PR.arr_sha(S_q[b])
    dq = float(np.abs(S_q["U"] - SV.scene_query_independent(G, T, s)).max())
    chk["U_query_recomputed"] = {"max_abs": dq, "tolerance": SV.QUERY_RECOMPUTE_TOL, "pass": dq <= SV.QUERY_RECOMPUTE_TOL}
    chk["U_query_equals_s06"] = {"pass": rec["query_hash"]["scene_U_sha256"] == s6r["query_hash"]["scene_U_sha256"]}
    # trajectory of the training cameras moved by A_b (S1; unaligned vs G_train), and of P itself (= U)
    rec["trajectory"] = {b: {"all": M.unaligned_metrics(M.apply_A(A[b], Pm), Gtr),
                             "frames_1_on": M.unaligned_metrics(M.apply_A(A[b], Pm)[1:], Gtr[1:])} for b in ("U", "T", "R")}
    rec["checks"] = chk
    if not all(v["pass"] for v in chk.values()):
        return SV._refuse(out, split, rec, chk, "pre-render checks failed")
    print("%s: pre-render checks PASS (%d)" % (rdir.name, len(chk)), flush=True)
    # render
    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    P.register_method_env()
    cfg = E.find_config(rdir)
    t_r = time.time()
    config, pipeline, step = load_pipeline(cfg, rdir / "slim.ckpt", "val")
    chk["dataparser_scale"] = {"pass": float(pipeline.datamanager.train_dataset._dataparser_outputs.dataparser_scale) == float(s)}
    rec["step"], rec["n_gaussians"] = step, int(pipeline.model.num_points)
    if not chk["dataparser_scale"]["pass"]:
        return SV._refuse(out, split, rec, chk, "dataparser scale differs from s_cell")
    tables, sup, err = {}, {}, {}
    for b in branches:
        cams = SV.make_cameras(S_q[b], doc["intrinsics"])
        tables[b], sup[b], err[b] = SV.render_views(pipeline, cams, Path(doc["frames_dir"]), names,
                                                    [fr[n]["depth"] for n in names], s)
        np.savez_compressed(out / ("%s_depth_%s.npz" % (split, b)), views=np.array(names), support=sup[b], abs_err_m=err[b])
    import torch

    rec["render_wall_s"] = round(time.time() - t_r, 2)
    rec["peak_gpu_mem_allocated_mb"] = float(torch.cuda.max_memory_allocated()) / 2 ** 20
    U6 = s6m["branches"]["U"]
    summ = {"run_id": rdir.name, "scene": scene, "n_cell": n_cell, "method": meta.get("method"), "split": split,
            "n_views": len(names), "branches": branches, "R_fallback_T": bool(idx["R_fallback_T"]),
            "U_s06": {k: s6s["U"][k] for k in ("psnr", "ssim", "lpips", "depth_mae_mean_own", "coverage_mean")},
            "trajectory": {b: {"centre_rmse_cm": rec["trajectory"][b]["all"]["centre_rmse_cm"],
                               "rot_err_mean_deg": rec["trajectory"][b]["all"]["rot_err_mean_deg"],
                               "centre_rmse_cm_frames_1_on": rec["trajectory"][b]["frames_1_on"]["centre_rmse_cm"]}
                           for b in ("U", "T", "R")},
            "A": {b: {"rot_deg": M.angle_deg(A[b][:3, :3]), "trans_cm": (A[b][:3, 3] * 100.0).tolist(),
                      "trans_norm_cm": float(np.linalg.norm(A[b][:3, 3])) * 100.0} for b in ("T", "R")}}
    for b in branches:
        v = tables[b]
        d = {k: mean([v[n][k] for n in names]) for k in ("psnr", "ssim", "lpips")}
        d["depth_mae_mean_own"] = mean([v[n]["mae"] for n in names])
        d["coverage_mean"] = mean([v[n]["cov"] for n in names])
        d["n_views_no_support"] = int(sum(v[n]["n_sup"] == 0 for n in names))
        d["finite"] = bool(all(v[n]["psnr"] is not None and v[n]["ssim"] is not None for n in names))
        chk["finite_%s" % b] = {"pass": d["finite"]}
        if b != "U":
            d["dpsnr_vs_U_s06"] = float(np.mean([v[n]["psnr"] - U6[n]["psnr"] for n in names]))
            d["dssim_vs_U_s06"] = float(np.mean([v[n]["ssim"] - U6[n]["ssim"] for n in names]))
            d["dlpips_vs_U_s06"] = float(np.mean([v[n]["lpips"] - U6[n]["lpips"] for n in names]))
            d["dcoverage_vs_U_s06_pp"] = (d["coverage_mean"] - s6s["U"]["coverage_mean"]) * 100.0
            cs = SV.common_support(zu["support"], zu["abs_err_m"], sup[b], err[b], names)   # a = U (s06), b = branch
            d["common_support_vs_U_s06"] = {k: cs[k] for k in ("mae_a_m", "mae_b_m", "mae_b_minus_a_m", "n_views_used",
                                                               "n_views_missing")}
        summ[b] = d
    if "U" in branches:
        dd = max(abs(tables["U"][n]["psnr"] - U6[n]["psnr"]) for n in names)
        chk["U_recheck_vs_s06"] = {"max_abs_db": dd, "tolerance_db": U_RECHECK_TOL_DB, "pass": dd <= U_RECHECK_TOL_DB,
                                   "max_abs_ssim": max(abs(tables["U"][n]["ssim"] - U6[n]["ssim"]) for n in names),
                                   "support_equal": bool(np.array_equal(sup["U"], zu["support"]))}
    summ["checks_failed"] = [k for k, v in chk.items() if not v["pass"]]
    summ["checks_pass"] = not summ["checks_failed"]
    rec["checks"] = chk
    rec["wall_s"] = round(time.time() - t0, 2)
    PR.write_json(out / ("%s_metrics.json" % split), {"split": split, "views": names, "branches": tables,
                                                      "exposure": "neutral (model rgb, no gain; E8)"})
    PR.write_json(out / ("%s_record.json" % split), rec)
    PR.write_json(out / ("%s_summary.json" % split), summ)
    print("%s %s: %s checks %s" % (rdir.name, split, "  ".join("%s %.3f" % (b, summ[b]["psnr"]) for b in branches),
                                   "PASS" if summ["checks_pass"] else "FAIL %s" % summ["checks_failed"]))
    return 0 if summ["checks_pass"] else 5


if __name__ == "__main__":
    sys.exit(main())
