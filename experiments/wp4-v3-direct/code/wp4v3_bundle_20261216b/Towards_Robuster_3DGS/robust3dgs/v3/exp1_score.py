"""P-score for experiment 1: render a historical model at the query pose of each branch (DECISIONS E5, E7, E8, S1, S2).

    python -m robust3dgs.v3.exp1_score --wp2-root <v2 condition workspace> --run-dir <historical run>
        --out-root <wp4v3/outputs/exp1/<scene>/<run_id>> --method fixed|H|HE
        [--split val | --split test --allow-test] [--pose-only] [--split-json <file>]

Branches: fixed -> U only (E6: T, R, S = U by construction); H / HE -> U, T, R, S.  The transform A_b of each branch is
read from <out-root>/A_b.npy, verified against A_index.json (sha256 of the .json and .npy, float64 hex of the JSON =
.npy bytes); the estimator's timing.json end time must be before this scorer's start (E5).
Query of branch b for held-out view v: A_b^-1 . G_v (G = split.json c2w_cv, metric OpenCV), U = G exactly; converted to
the model's scene frame with the old norm.json (T, s) by protocol.metric_to_scene64 and written into the dataparser
camera of the view (intrinsics, size).  Neutral exposure: the model's ``rgb`` is used unchanged (E8, no gain).
Per (branch, view): PSNR, SSIM, LPIPS (splatfacto's metrics, full image), depth on own support (reference > 0 and finite,
prediction finite, accumulation >= 0.5: MAE, RMSE, AbsRel, coverage), and for b != U the common-support MAE of b and U.
Trajectory (training cameras, scorer side, GT = pert.npz c2w_clean[kept]): unaligned centre RMSE and rotation error of
A_b.P, RPE lag 1/10, aligned ATE (diagnostic), E4c invariance (A_b.P vs P, <= 1e-9 m / deg).  Old P00 = stored v2 per-view
P00 PSNR (eval_v2/val_metrics.json), b - P00 per view; E7 identity check (|U - P00| <= 0.02 dB per view) where the v2
alignment was the identity.
Outputs in <out-root>/eval_v3/ (val) or <out-root>/sealed_v3/ (test, only with --allow-test):
  <split>_metrics.json, <split>_record.json, <split>_depth_<b>.npz, <split>_summary.json (written last).
--pose-only: no rendering, no torch / Nerfstudio import; writes <split>_pose_record.json only (offline checks, E4d).
--split-json: read held-out GT from this file instead of <wp2-root>/data/<scene>/split.json (GT-swap test E4d; recorded);
  refused unless its frame names and split labels equal the canonical split.json's (only poses may differ), so it cannot
  relabel test frames as val.
Stored P00 (eval_v2/<split>_metrics.json) is required: missing file or a view without a finite P00 PSNR fails the checks.
U renders the dataparser's own held-out camera unchanged (the original-G camera of v2's dataparser; equal to v2's P00
camera only where v2's alignment was the identity, otherwise v2 P00 used A_old^-1 G); its deviation from the recomputed
metric_to_scene64(G) is checked (<= 1e-5, float32 storage of transforms.json); T / R / S write their query camera.
--out-root must be a folder named like the run (<run_id>) under an allowed output root (WP4V3_OUT_ROOTS, ':'-separated;
default the wp4v3 outputs on both disks).  Never writes into the historical run folder.
Exit 0 if every check passes, 5 otherwise (or refused input), 6 if the E5 order is violated.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v2 import geometry as G2
from robust3dgs.v3 import exp1_math as M
from robust3dgs.v3.exp1_estimate import load_export, sha256_file
from robust3dgs.wp2 import protocol as P

EXPORT_VS_USED_TOL = 1e-5          # E1 scorer-side check
INVARIANCE_TOL = 1e-9              # E4c (m and deg)
U_CAMERA_TOL = 1e-5                # recomputed U scene camera vs the dataparser's float32 camera (sanity, not a frozen value)
OUT_ROOTS_DEFAULT = "/home/ryan/ws/vamr/wp4v3/outputs:/data/vamr/wp4v3/outputs"
P00_IDENTITY_TOL_DB = 0.02         # E7
CODE_ID = "robust3dgs.v3.exp1_score"


class OrderError(RuntimeError):
    pass


def branches_for(method: str):
    return ("U",) if method == "fixed" else M.BRANCHES


def read_A(est_dir: Path, branches):
    """A_b from the estimator's files, verified (sha256 of .json and .npy against A_index.json; JSON hex = .npy)."""
    idx_p = est_dir / "A_index.json"
    idx = json.loads(idx_p.read_bytes())
    A, shas, ok = {}, {}, True
    for b in branches:
        f = idx["files"][b]
        jb = (est_dir / f["json"]).read_bytes()
        nb = (est_dir / f["npy"]).read_bytes()
        js, ns = hashlib.sha256(jb).hexdigest(), hashlib.sha256(nb).hexdigest()
        a = np.load(est_dir / f["npy"], allow_pickle=False)
        doc = json.loads(jb)
        same = (js == f["json_sha256"] and ns == f["npy_sha256"] and a.dtype == np.float64 and a.shape == (4, 4)
                and doc["A_float64_hex"] == a.astype("<f8").tobytes().hex() and doc["branch"] == b)
        ok &= same
        A[b] = a
        shas[b] = {"json_sha256": js, "npy_sha256": ns, "verified": bool(same)}
    return A, idx, shas, bool(ok), sha256_file(idx_p)


def held_out(split_doc: dict, split: str):
    fr = [f for f in split_doc["frames"] if f["split"] == split]
    return [f["rgb"] for f in fr], np.array([f["c2w_cv"] for f in fr], dtype=np.float64), fr


def query_poses(A_b: np.ndarray, G: np.ndarray) -> np.ndarray:
    """A_b^-1 . G (metric); U (A bitwise identity) -> G itself."""
    if A_b.tobytes() == np.eye(4).tobytes():
        return G.copy()
    return np.einsum("ij,njk->nik", np.linalg.inv(A_b), G)


def own_support(dep, gtd, acc) -> np.ndarray:
    """S2 own support: reference > 0 and finite, prediction finite, accumulation finite and >= 0.5."""
    return np.isfinite(gtd) & (gtd > 0) & np.isfinite(dep) & np.isfinite(acc) & (acc >= P.DEPTH_ACC_MIN)


def common_support_mae(sup_b, err_b, sup_U, err_U):
    """S2 paired comparison: (n, MAE of b, MAE of U) on the intersection of both own supports (nan if empty)."""
    c = np.asarray(sup_b, bool) & np.asarray(sup_U, bool)
    if not c.any():
        return 0, float("nan"), float("nan")
    return int(c.sum()), float(np.asarray(err_b)[c].astype(np.float64).mean()), float(np.asarray(err_U)[c].astype(np.float64).mean())


def set_query_camera(cam, b: str, q: np.ndarray) -> float:
    """camera of branch b for one view: U keeps the dataparser camera (original G) unchanged; T / R / S get their query q
    (scene GL 3x4, cast to the camera dtype).  Returns max |camera used - q| (U: recomputed-vs-dataparser deviation)."""
    import torch

    if b != "U":
        cam.camera_to_worlds[0] = torch.from_numpy(q).to(cam.camera_to_worlds.dtype).to(cam.camera_to_worlds.device)
    used = cam.camera_to_worlds[0].detach().cpu().double().numpy()
    return float(np.abs(used - q).max())


def check_split_override(canonical: dict, override: dict) -> None:
    """the override may change poses only: same frames, same order, same split labels and file names."""
    key = lambda d: [(f["rgb"], f.get("depth"), f["split"]) for f in d["frames"]]
    if key(canonical) != key(override):
        raise SplitOverrideError("--split-json differs from the canonical split.json in frames / names / split labels")


class SplitOverrideError(RuntimeError):
    pass


def arr_sha(a) -> str:
    return hashlib.sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest()


def prepare(a, t_start: float) -> dict:
    """Everything except rendering (pure numpy): A files, order, poses, GT, queries, trajectory metrics, checks."""
    rdir, wp2, est = a.run_dir, a.wp2_root, a.out_root
    br = branches_for(a.method)
    meta = json.loads((rdir / "run_meta.json").read_text())
    scene, cond_rel = meta["scene"], meta["cond_dir"]
    if meta["method"] != a.method:
        raise RuntimeError("run_meta method %r != --method %r" % (meta["method"], a.method))
    A, idx, a_shas, a_ok, idx_sha = read_A(est, M.BRANCHES)       # all four are verified, only `br` are rendered
    timing = json.loads((est / "timing.json").read_text())
    if not timing["end_unix"] < t_start:
        raise OrderError("estimator end %.3f is not before scorer start %.3f (E5)" % (timing["end_unix"], t_start))
    ckpt_sha = sha256_file(rdir / "slim.ckpt")
    rec = {"code": CODE_ID, "run_dir": str(rdir), "run_id": rdir.name, "scene": scene, "condition": cond_rel,
           "method": a.method, "split": a.split, "branches": list(br), "checks": {}}
    chk = rec["checks"]
    chk["A_files_verified"] = {"pass": a_ok, "files": a_shas, "A_index_sha256": idx_sha}
    chk["estimator_before_scorer"] = {"pass": True, "estimator_end_unix": timing["end_unix"], "scorer_start_unix": t_start}
    chk["ckpt_sha256_equal_estimator"] = {"pass": ckpt_sha == idx["inputs"]["slim_ckpt_sha256"], "slim_ckpt_sha256": ckpt_sha}
    if a.method == "fixed":
        chk["E6"] = {"pass": bool(idx.get("E6") and idx["E6"]["pass"]), "E6": idx.get("E6")}
    rec["R_fallback_T"] = bool(idx.get("R_fallback_T", False))

    exp_p = rdir / "v2rec" / "cameras" / M.EXPORT_NAME
    Pm, Xm, names, _ = load_export(exp_p)
    chk["export_sha256_equal_estimator"] = {"pass": sha256_file(exp_p) == idx["inputs"]["export_npz_sha256"]}
    # E1 scorer-side check: export P vs v2's P_used (eval_v2/val_exp1_cameras.npz, its own name order)
    e = np.load(rdir / "eval_v2" / "val_exp1_cameras.npz", allow_pickle=False)
    tn = [str(x) for x in e["train_names"]]
    o = [tn.index(n) for n in names]
    d_used = float(np.abs(Pm - np.asarray(e["P_used"], dtype=np.float64)[o]).max())
    d_in = float(np.abs(Xm - np.asarray(e["P_input"], dtype=np.float64)[o]).max())
    chk["export_vs_P_used"] = {"max_abs": d_used, "max_abs_input": d_in, "tolerance": EXPORT_VS_USED_TOL,
                               "pass": d_used <= EXPORT_VS_USED_TOL and d_in <= EXPORT_VS_USED_TOL and sorted(tn) == sorted(names)}

    T34, s = P.load_norm(wp2, scene)
    chk["norm_scale_equal_run_meta"] = {"pass": float(s) == float(meta["norm_scale"]), "s": s}
    canon_path = P.scene_dir(wp2, scene) / "split.json"
    split_path = Path(a.split_json) if a.split_json else canon_path
    split_doc = json.loads(split_path.read_text())
    if a.split_json:
        check_split_override(json.loads(canon_path.read_text()), split_doc)
    rec["split_json"] = {"path": str(split_path), "sha256": sha256_file(split_path), "override": bool(a.split_json)}
    frames = {f["rgb"]: f for f in split_doc["frames"]}
    pert = np.load(wp2 / cond_rel / "pert.npz", allow_pickle=False)
    train_split = [f["rgb"] for f in split_doc["frames"] if f["split"] == "train"]
    kept = [int(x) for x in pert["kept_positions"]] if "kept_positions" in pert.files else list(range(len(train_split)))
    kept_names = [train_split[p] for p in kept]
    if kept_names != names:
        raise RuntimeError("export names != pert kept training names (order or set)")
    Q = np.asarray(pert["c2w_clean"], dtype=np.float64)[kept]
    Xp = np.asarray(pert["c2w_input"], dtype=np.float64)[kept]
    chk["export_input_vs_pert_input"] = {"max_abs": float(np.abs(Xm - Xp).max()), "tolerance": EXPORT_VS_USED_TOL,
                                         "pass": float(np.abs(Xm - Xp).max()) <= EXPORT_VS_USED_TOL}

    hnames, Gh, _ = held_out(split_doc, a.split)
    rec["views"] = hnames
    rec["query_hash"] = {"G_metric_sha256": arr_sha(Gh), "n": len(hnames)}
    S_q, M_q = {}, {}
    for b in M.BRANCHES:
        M_q[b] = query_poses(A[b], Gh)
        S_q[b] = P.metric_to_scene64(M_q[b], T34, s)
        rec["query_hash"]["scene_%s_sha256" % b] = arr_sha(S_q[b])
    chk["U_query_equals_G_bitwise"] = {"pass": M_q["U"].tobytes() == Gh.tobytes()}

    traj, inv = {}, {}
    for b in M.BRANCHES:
        AP = M.apply_A(A[b], Pm)
        t = M.unaligned_metrics(AP, Q)
        al = G2.trajectory_metrics(AP, Q)
        t["aligned_ate_cm_diag"] = al["ate_cm"]
        t["aligned_rot_err_mean_deg_diag"] = al["rot_err_mean_deg"]
        traj[b] = t
        iv = M.invariance_check(A[b], Pm, Q)
        iv["pass"] = all(v <= INVARIANCE_TOL for v in iv.values())
        inv[b] = iv
    rec["trajectory"] = traj
    rec["trajectory_input"] = M.unaligned_metrics(Xm, Q)
    chk["E4c_invariance"] = {"tolerance": INVARIANCE_TOL, "branches": inv, "pass": all(v["pass"] for v in inv.values())}
    rec["A"] = {b: A[b].tolist() for b in M.BRANCHES}

    eval_dir = rdir / ("eval_v2" if a.split == "val" else "sealed_v2")
    p00 = None
    mp = eval_dir / ("%s_metrics.json" % a.split)
    if not mp.exists():                                             # fail closed: R - P00 and E7 need the stored P00
        chk["P00_present"] = {"pass": False, "path": str(mp), "reason": "missing"}
    else:
        sm = json.loads(mp.read_text())
        cell = sm.get("cells", {}).get("P00", {})
        vals = {n: cell.get(n, {}).get("psnr") for n in hnames}
        complete = all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in vals.values())
        p00 = {n: float(v) for n, v in vals.items()} if complete else None
        rec["P00_stored"] = {"path": str(mp), "sha256": sha256_file(mp), "aligned_is_identity": bool(sm["aligned_is_identity"]),
                             "views_equal": sorted(sm["views"]) == sorted(hnames)}
        chk["P00_present"] = {"pass": complete and rec["P00_stored"]["views_equal"], "path": str(mp),
                              "n_missing_or_nonfinite": sum(1 for v in vals.values()
                                                            if not (isinstance(v, (int, float)) and math.isfinite(float(v))))}
        rec["E7_applicable"] = bool(sm["aligned_is_identity"])
    return {"rec": rec, "A": A, "S_q": S_q, "T34": T34, "s": s, "frames": frames, "names": hnames, "p00": p00,
            "scene": scene, "branches": br}


def render(a, st: dict) -> dict:
    """GPU part: per view and branch render at the query, neutral exposure; metrics and depth (own / common support)."""
    import torch
    from PIL import Image

    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.wp2 import evaluate as E

    P.register_method_env()
    rdir, wp2 = a.run_dir.resolve(), a.wp2_root.resolve()
    cfg = E.find_config(rdir)
    os.chdir(str(wp2))
    config, pipeline, step = load_pipeline(cfg, rdir / "slim.ckpt", a.split)
    model, dm = pipeline.model, pipeline.datamanager
    rec, s, br = st["rec"], st["s"], st["branches"]
    if float(dm.train_dataset._dataparser_outputs.dataparser_scale) != float(s):
        raise RuntimeError("dataparser scale differs from norm.json")
    dpo = dm.dataparser.get_dataparser_outputs(split=a.split)
    dnames = [P.name_key(x) for x in dpo.image_filenames]
    rec["checks"]["names_equal_split"] = {"pass": sorted(dnames) == sorted(st["names"])}
    cams = dpo.cameras
    sdir = P.scene_dir(wp2, st["scene"])
    rec["step"], rec["n_gaussians"] = step, int(model.num_points)
    dev = torch.device("cuda")
    tables = {b: {} for b in br}
    shape = np.array(Image.open(sdir / "frames" / st["frames"][st["names"][0]]["depth"])).shape
    nV = len(st["names"])
    sup = {b: np.zeros((nV,) + shape, bool) for b in br}
    err = {b: np.full((nV,) + shape, np.nan, np.float32) for b in br}
    cam_used_dev, u_dev = 0.0, 0.0
    for i, n in enumerate(st["names"]):
        j = dnames.index(n)
        gt = np.array(Image.open(sdir / "frames" / n))[..., :3]
        gtd = P.gt_depth_m(np.array(Image.open(sdir / "frames" / st["frames"][n]["depth"])))
        ref = np.isfinite(gtd) & (gtd > 0)
        for b in br:
            cam = cams[j:j + 1].to(dev)
            d = set_query_camera(cam, b, st["S_q"][b][i])
            if b == "U":
                u_dev = max(u_dev, d)
            else:
                cam_used_dev = max(cam_used_dev, d)
            with torch.no_grad():
                out = model.get_outputs_for_camera(camera=cam)          # neutral exposure: rgb unchanged (E8)
                m, _ = model.get_image_metrics_and_images(out, {"image": torch.from_numpy(gt)})
            dep = (out["depth"][..., 0].float() / s).detach().cpu().numpy().astype(np.float64)
            acc = out["accumulation"][..., 0].float().detach().cpu().numpy().astype(np.float64)
            dm_ = P.depth_metrics(dep, gtd, acc)
            sp = own_support(dep, gtd, acc)
            sup[b][i] = sp
            err[b][i][sp] = np.abs(dep[sp] - gtd[sp]).astype(np.float32)
            tables[b][n] = {"psnr": float(m["psnr"]), "ssim": float(m["ssim"]), "lpips": float(m["lpips"]),
                            "mae": dm_["mae"], "rmse": dm_["rmse"], "absrel": dm_["absrel"], "cov": dm_["cov"],
                            "n_sup": dm_["n_sup"]}
        for b in br:
            if b == "U":
                continue
            cs = common_support_mae(sup[b][i], err[b][i], sup["U"][i], err["U"][i])
            tables[b][n]["cs_n"], tables[b][n]["cs_mae"], tables[b][n]["cs_mae_U"] = cs
    rec["checks"]["camera_written"] = {"max_abs_float32_cast": cam_used_dev, "pass": cam_used_dev <= 1e-6}
    rec["checks"]["U_camera_is_dataparser_vs_recomputed"] = {"max_abs": u_dev, "tolerance": U_CAMERA_TOL,
                                                             "pass": u_dev <= U_CAMERA_TOL}
    return {"tables": tables, "sup": sup, "err": err}


def summarise(a, st: dict, rd: dict) -> dict:
    tables, br, names, p00 = rd["tables"], st["branches"], st["names"], st["p00"]
    rec = st["rec"]

    def mean(b, k, nan=False):
        v = [tables[b][n][k] for n in names]
        return float(np.nanmean(v) if nan else np.mean(v))

    summ = {"run_id": rec["run_id"], "method": a.method, "split": a.split, "branches": list(br), "n_views": len(names),
            "R_fallback_T": rec["R_fallback_T"]}
    for b in br:
        d = {"psnr": mean(b, "psnr"), "ssim": mean(b, "ssim"), "lpips": mean(b, "lpips"), "mae": mean(b, "mae", True),
             "cov": mean(b, "cov", True), "trajectory": rec["trajectory"][b]}
        if b != "U":
            d["dpsnr_vs_U"] = float(np.mean([tables[b][n]["psnr"] - tables["U"][n]["psnr"] for n in names]))
            d["dssim_vs_U"] = float(np.mean([tables[b][n]["ssim"] - tables["U"][n]["ssim"] for n in names]))
            ok = [n for n in names if tables[b][n]["cs_n"] > 0]
            d["common_support"] = {"mae_b": float(np.mean([tables[b][n]["cs_mae"] for n in ok])) if ok else float("nan"),
                                   "mae_U": float(np.mean([tables[b][n]["cs_mae_U"] for n in ok])) if ok else float("nan"),
                                   "n_views": len(ok), "n_views_empty": len(names) - len(ok)}
            d["common_support"]["dmae_b_minus_U_m"] = d["common_support"]["mae_b"] - d["common_support"]["mae_U"]
        if p00 is not None:
            d["minus_P00_db"] = float(np.mean([tables[b][n]["psnr"] - p00[n] for n in names]))
        summ[b] = d
    chk = rec["checks"]
    finite = all(math.isfinite(tables[b][n]["psnr"]) and math.isfinite(tables[b][n]["ssim"]) for b in br for n in names)
    chk["scores_finite"] = {"pass": finite}
    if p00 is not None and rec.get("E7_applicable"):
        dmax = max(abs(tables["U"][n]["psnr"] - p00[n]) for n in names)
        chk["E7_U_equals_P00_identity"] = {"max_abs_db": dmax, "tolerance_db": P00_IDENTITY_TOL_DB,
                                           "pass": dmax <= P00_IDENTITY_TOL_DB}
    summ["checks_pass"] = all(v["pass"] for v in chk.values())
    summ["checks_failed"] = [k for k, v in chk.items() if not v["pass"]]
    return summ


def write_json(path: Path, doc) -> None:
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w") as fh:
        json.dump(doc, fh, indent=1)
    os.replace(str(tmp), str(path))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--wp2-root", required=True, type=Path)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--out-root", required=True, type=Path, help="model folder with the estimator's A files")
    ap.add_argument("--method", required=True, choices=["fixed", "H", "HE"])
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--allow-test", action="store_true")
    ap.add_argument("--pose-only", action="store_true")
    ap.add_argument("--split-json", default=None)
    a = ap.parse_args(argv)
    t_start = time.time()
    if a.split == "test" and not a.allow_test:
        raise SystemExit("the test split is scored once at the end (DECISIONS S4): pass --allow-test only then")
    a.run_dir, a.wp2_root, a.out_root = a.run_dir.resolve(), a.wp2_root.resolve(), a.out_root.resolve()
    if str(a.out_root).startswith(str(a.run_dir) + os.sep) or a.out_root == a.run_dir:
        raise SystemExit("refused: never write into the historical run folder")
    roots = [Path(r).resolve() for r in os.environ.get("WP4V3_OUT_ROOTS", OUT_ROOTS_DEFAULT).split(":") if r]
    if a.out_root.name != a.run_dir.name or not any(str(a.out_root).startswith(str(r) + os.sep) for r in roots):
        raise SystemExit("refused: --out-root must be <allowed root>/.../%s (allowed roots %s)" % (a.run_dir.name, roots))
    out_dir = a.out_root / ("eval_v3" if a.split == "val" else "sealed_v3")
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        st = prepare(a, t_start)
    except OrderError as e:
        print("E5 order violated: %s" % e, file=sys.stderr)
        return 6
    except SplitOverrideError as e:
        print("refused: %s" % e, file=sys.stderr)
        return 5
    rec = st["rec"]
    if a.pose_only:
        rec["wall_s"] = round(time.time() - t_start, 2)
        ok = all(v["pass"] for v in rec["checks"].values())
        rec["checks_pass"] = ok
        write_json(out_dir / ("%s_pose_record.json" % a.split), rec)
        print("%s pose-only: checks %s" % (rec["run_id"], "PASS" if ok else "FAIL %s" % [k for k, v in rec["checks"].items() if not v["pass"]]))
        return 0 if ok else 5
    rd = render(a, st)
    summ = summarise(a, st, rd)
    for b in st["branches"]:
        np.savez_compressed(out_dir / ("%s_depth_%s.npz" % (a.split, b)), views=np.array(st["names"]), support=rd["sup"][b],
                            abs_err_m=rd["err"][b])
    write_json(out_dir / ("%s_metrics.json" % a.split), {"split": a.split, "views": st["names"], "branches": rd["tables"],
                                                          "P00_stored": st["p00"], "exposure": "neutral (model rgb, no gain)"})
    import torch

    rec["peak_gpu_mem_allocated_mb"] = float(torch.cuda.max_memory_allocated()) / 2 ** 20
    rec["wall_s"] = round(time.time() - t_start, 2)
    write_json(out_dir / ("%s_record.json" % a.split), rec)
    write_json(out_dir / ("%s_summary.json" % a.split), summ)          # last: marks a complete score
    print("%s  %s  checks %s" % (rec["run_id"], "  ".join("%s %.2f" % (b, summ[b]["psnr"]) for b in st["branches"]),
                                 "PASS" if summ["checks_pass"] else "FAIL %s" % summ["checks_failed"]))
    return 0 if summ["checks_pass"] else 5


if __name__ == "__main__":
    sys.exit(main())
