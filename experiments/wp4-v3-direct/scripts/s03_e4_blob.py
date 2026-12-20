"""s03 O7: identify the Gaussians behind the E4 blob of fr1 Translation L5 k1 H, val view 9, and compare their bundle-b
map transform (float32 values written into the model) with an independent float64 transform.  Read-only: no bundle
change, no branch score read; GPU only for the renders below.

    python s03_e4_blob.py [run_id] [val index]   -> outputs/exp1/checks/e4_blob/<run_id>_v<i>.json (+ .png)

1. Render (bundle b code path, as exp1_explicit): Q = original map at A_R^-1 G; M = map moved by A_R (apply_to_model) at
   G.  Blob = largest 8-connected component of {per-pixel max-channel |dRGB| > 1/255}.
2. Attribution with gsplat's own projection meta of each render (model.info: means2d, conics, opacities, isect_offsets,
   flatten_ids, tile_size): for every blob pixel, replay gsplat 1.4's classic forward loop (rasterize_to_pixels_fwd.cu:
   px = j + 0.5, sigma = 0.5 (a dx^2 + c dy^2) + b dx dy, alpha = min(0.999, o exp(-sigma)), skip sigma < 0 or
   alpha < 1/255, stop when T (1 - alpha) <= 1e-4) in float32, giving each Gaussian's weight w = alpha T per pixel in
   both renders.  Check: sum of weights = the rendered accumulation at those pixels.  Ranking: sum over blob pixels of
   |w_Q - w_M|; selected = the smallest top set covering 95 % of the total, at least 1, at most 20 (also listed: the
   top 20 by w_Q).  Masking check: the selected Gaussians' opacities set to 0 in both renders -> blob pixels left.
3. For the selected Gaussians: independent float64 transform from the original float32 parameters:
   M_s = S A S^-1 with S = s [R_T | t_T] (own code), mu' = M_s mu; R_s = SVD projection of M_s[:3,:3];
   q' = q(R_s) (x) q/|q| (own matrix->quaternion via scipy), q = -q equivalent; SH: own D_l (least squares on 2000
   random unit directions, seed 7, gsplat's basis in float64) -> c' = D_l c.  Compared with the float32 values
   bundle b wrote: position relative difference |mu'_w - mu'| / |mu'|, rotation angle between q'_w and q' (rad), max
   |SH coefficient difference| per degree; scales / opacities / DC must be unchanged (bitwise).  Float32 reference:
   |x| * 1.19e-7.  Also the functional SH check max_d |SH(d; c'_w) - SH(R_s^T d; c)|.
4. O7 rule (frozen before this run, EXPERIMENT_PLAN s03 Revision V1 addendum): pass iff for every selected Gaussian
   position rel <= 1e-6, angle <= 1e-5 rad, SH max abs <= 1e-5."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from s03_common import CHECKS, WP2, inventory, model_dir, split_json, write_json

POS_REL_TOL, ANG_TOL, SH_TOL = 1e-6, 1e-5, 1e-5
EPS32 = float(np.finfo(np.float32).eps)  # 1.19e-7


def replay(meta, pixels, W):
    """gsplat 1.4 classic forward loop for the given (y, x) pixels; returns {pixel: (ids, weights, T_final)} (float32)."""
    f32 = np.float32
    m2 = meta["means2d"][0].detach().cpu().numpy().astype(f32)
    con = meta["conics"][0].detach().cpu().numpy().astype(f32)
    op = meta["opacities"][0].detach().cpu().numpy().astype(f32)
    offs = meta["isect_offsets"][0].detach().cpu().numpy().ravel()
    fl = meta["flatten_ids"].detach().cpu().numpy()
    ts, tw = int(meta["tile_size"]), int(meta["tile_width"])
    N = m2.shape[0]
    out = {}
    for (y, x) in pixels:
        t = (y // ts) * tw + (x // ts)
        s0 = int(offs[t])
        s1 = int(offs[t + 1]) if t + 1 < offs.size else int(fl.size)
        px, py = f32(x + 0.5), f32(y + 0.5)
        T = f32(1.0)
        ids, ws = [], []
        for k in range(s0, s1):
            g = int(fl[k]) % N
            dx, dy = f32(m2[g, 0] - px), f32(m2[g, 1] - py)
            a, b, c = con[g]
            sigma = f32(f32(0.5) * f32(a * dx * dx + c * dy * dy) + b * dx * dy)
            alpha = min(f32(0.999), f32(op[g] * np.exp(-sigma, dtype=f32)))
            if sigma < 0 or alpha < f32(1.0) / f32(255.0):
                continue
            nT = f32(T * f32(1.0 - alpha))
            if nT <= 1e-4:
                break
            ids.append(g)
            ws.append(float(alpha * T))
            T = nT
        out[(y, x)] = (ids, ws, float(T))
    return out


def quat_from_R(R):
    from scipy.spatial.transform import Rotation

    x, y, z, w = Rotation.from_matrix(R).as_quat()          # scipy: (x, y, z, w)
    q = np.array([w, x, y, z])
    return q if q[0] >= 0 else -q


def qmul(a, b):
    """Hamilton product (w, x, y, z), both (..., 4), broadcasting."""
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    aw, ax, ay, az = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bw, bx, by, bz = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw], -1)


def quat_angle(q1, q2):
    """rotation angle (rad) between quaternions (normalised here; q = -q), stable for small angles."""
    q1 = q1 / np.linalg.norm(q1, axis=-1, keepdims=True)
    q2 = q2 / np.linalg.norm(q2, axis=-1, keepdims=True)
    r = qmul(q2 * np.array([1.0, -1.0, -1.0, -1.0]), q1)
    return 2 * np.arctan2(np.linalg.norm(r[..., 1:], axis=-1), np.abs(r[..., 0]))


def main(rid="fr1_pose_trans_7p46cm_k1_H", vi=9) -> int:
    import torch
    from PIL import Image
    from scipy import ndimage

    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.v3 import exp1_score as SC
    from robust3dgs.v3 import map_transform as MT
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    t0 = time.time()
    r = {x["run_id"]: x for x in inventory()}[rid]
    P.register_method_env()
    a = SimpleNamespace(run_dir=Path(r["run_dir"]).resolve(), wp2_root=WP2.resolve(), out_root=model_dir(r).resolve(),
                        method="H", split="val", split_json=None)
    st = SC.prepare(a, time.time())
    os.chdir(str(a.wp2_root))
    _, pipeline, _ = load_pipeline(E.find_config(a.run_dir), a.run_dir / "slim.ckpt", "val")
    model, dm = pipeline.model, pipeline.datamanager
    dpo = dm.dataparser.get_dataparser_outputs(split="val")
    dnames = [P.name_key(x) for x in dpo.image_filenames]
    j = dnames.index(st["names"][vi])
    cams, dev, s, T34 = dpo.cameras, torch.device("cuda"), st["s"], st["T34"]
    A = st["A"]["R"]
    assert not st["rec"]["R_fallback_T"]

    def rend(q):
        cam = cams[j:j + 1].to(dev)
        cam.camera_to_worlds[0] = torch.from_numpy(q).to(cam.camera_to_worlds.dtype).to(dev)
        with torch.no_grad():
            out = model.get_outputs_for_camera(camera=cam)
        meta = {k: (v.detach().clone() if torch.is_tensor(v) else v) for k, v in model.info.items()}
        return {k: out[k].float().cpu().numpy().astype(np.float64) for k in ("rgb", "accumulation")}, meta

    names = ["means", "quats", "scales", "opacities", "features_dc", "features_rest"]
    p0 = {k: model.gauss_params[k].detach().clone() for k in names}
    rQ, mQ = rend(st["S_q"]["R"][vi])
    orig = MT.apply_to_model(model, A, T34, s)
    try:
        pw = {k: model.gauss_params[k].detach().clone() for k in names}     # values bundle b writes into the map
        rM, mM = rend(st["S_q"]["U"][vi])
    finally:
        MT.restore_model(model, orig)
    assert all(torch.equal(model.gauss_params[k], p0[k]) for k in names)
    pix = np.abs(rQ["rgb"] - rM["rgb"]).max(-1)
    lab, n = ndimage.label(pix > 1 / 255, structure=np.ones((3, 3)))
    sizes = np.bincount(lab.ravel())[1:]
    blob = lab == (int(np.argmax(sizes)) + 1)
    yx = [tuple(map(int, p)) for p in np.argwhere(blob)]
    H, W = blob.shape
    res = {"run_id": rid, "val_index": vi, "view": st["names"][vi], "rule_O7": {"pos_rel_max": POS_REL_TOL,
           "angle_max_rad": ANG_TOL, "sh_abs_max": SH_TOL}, "n_pix_gt_1_255": int((pix > 1 / 255).sum()),
           "blob_size": len(yx), "blob_bbox_yx": [int(min(p[0] for p in yx)), int(min(p[1] for p in yx)),
                                                   int(max(p[0] for p in yx)), int(max(p[1] for p in yx))]}

    # 2. attribution
    RQ, RM = replay(mQ, yx, W), replay(mM, yx, W)
    accQ = np.array([sum(RQ[p][1]) for p in yx])
    accM = np.array([sum(RM[p][1]) for p in yx])
    res["replay_check"] = {"max_abs_acc_minus_render_Q": float(np.max(np.abs(accQ - np.array([rQ["accumulation"][p][0] for p in yx])))),
                           "max_abs_acc_minus_render_M": float(np.max(np.abs(accM - np.array([rM["accumulation"][p][0] for p in yx]))))}
    dw, wq, inQ, inM = {}, {}, {}, {}
    for p in yx:
        a_ = dict(zip(*RQ[p][:2]))
        b_ = dict(zip(*RM[p][:2]))
        for g in set(a_) | set(b_):
            dw[g] = dw.get(g, 0.0) + abs(a_.get(g, 0.0) - b_.get(g, 0.0))
            wq[g] = wq.get(g, 0.0) + a_.get(g, 0.0)
            inQ[g] = inQ.get(g, 0) + (g in a_)
            inM[g] = inM.get(g, 0) + (g in b_)
    order = sorted(dw, key=lambda g: -dw[g])
    tot = sum(dw.values())
    sel, acc = [], 0.0
    for g in order[:20]:
        sel.append(g)
        acc += dw[g]
        if acc >= 0.95 * tot:
            break
    res["attribution"] = {"n_gaussians_touching_blob": len(dw), "total_abs_dw": tot, "selected": sel,
                          "selected_share_of_abs_dw": acc / tot if tot else None,
                          "top20_by_abs_dw": [{"id": g, "sum_abs_dw": dw[g], "sum_w_Q": wq[g], "n_pix_contrib_Q": inQ[g],
                                               "n_pix_contrib_M": inM[g]} for g in order[:20]],
                          "top20_by_w_Q": [{"id": g, "sum_w_Q": wq[g]} for g in sorted(wq, key=lambda g: -wq[g])[:20]]}
    # masking check: selected Gaussians off in both renders
    with torch.no_grad():
        model.gauss_params["opacities"].data[sel] = -1e4
    try:
        rQm, _ = rend(st["S_q"]["R"][vi])
        orig = MT.apply_to_model(model, A, T34, s)
        try:
            rMm, _ = rend(st["S_q"]["U"][vi])
        finally:
            MT.restore_model(model, orig)
    finally:
        with torch.no_grad():
            model.gauss_params["opacities"].data.copy_(p0["opacities"])
    pm = np.abs(rQm["rgb"] - rMm["rgb"]).max(-1)
    res["masking_check"] = {"blob_pixels_gt_1_255_after_masking": int((pm[blob] > 1 / 255).sum()),
                            "all_pixels_gt_1_255_after_masking": int((pm > 1 / 255).sum()),
                            "rgb_p999_x255_after_masking": float(np.quantile(pm, 0.999) * 255)}

    # 3. independent float64 transform of the selected Gaussians
    T = np.asarray(T34, np.float64)
    S = np.eye(4)
    S[:3, :] = float(s) * T
    Ms = S @ np.asarray(A, np.float64) @ np.linalg.inv(S)
    U_, _, Vt = np.linalg.svd(Ms[:3, :3])
    Rs = U_ @ np.diag([1, 1, np.sign(np.linalg.det(U_ @ Vt))]) @ Vt
    g = np.array(sel)
    f64 = lambda k, src: src[k][g].double().cpu().numpy()
    mu, q, fr = f64("means", p0), f64("quats", p0), f64("features_rest", p0)
    mu_e = mu @ Ms[:3, :3].T + Ms[:3, 3]
    q_e = qmul(quat_from_R(Rs), q / np.linalg.norm(q, axis=1, keepdims=True))
    rng = np.random.default_rng(7)
    d = rng.normal(size=(2000, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    Y, Yr = MT.sh_basis(d, 3), MT.sh_basis(d @ Rs, 3)
    D = {}
    for l in (1, 2, 3):
        sl = slice(l * l, (l + 1) * (l + 1))
        D[l] = np.linalg.lstsq(Y[:, sl], Yr[:, sl], rcond=None)[0]
    full0 = np.concatenate([f64("features_dc", p0)[:, None, :], fr], 1)
    full_e = full0.copy()
    for l in (1, 2, 3):
        sl = slice(l * l, (l + 1) * (l + 1))
        full_e[:, sl] = np.einsum("ij,njc->nic", D[l], full0[:, sl])
    mu_w, q_w = f64("means", pw), f64("quats", pw)
    full_w = np.concatenate([f64("features_dc", pw)[:, None, :], f64("features_rest", pw)], 1)
    per = []
    for i, gid in enumerate(sel):
        pos_rel = float(np.linalg.norm(mu_w[i] - mu_e[i]) / np.linalg.norm(mu_e[i]))
        ang = float(quat_angle(q_w[i:i + 1], q_e[i:i + 1])[0])
        shd = {"l%d" % l: float(np.abs(full_w[i, l * l:(l + 1) * (l + 1)] - full_e[i, l * l:(l + 1) * (l + 1)]).max())
               for l in (1, 2, 3)}
        f_w = np.einsum("nk,kc->nc", Y, full_w[i])
        f_0 = np.einsum("nk,kc->nc", Yr, full0[i])                            # SH(R_s^T d; c)
        row = {"id": int(gid), "pos_rel_diff": pos_rel, "pos_abs_diff_scene": float(np.linalg.norm(mu_w[i] - mu_e[i])),
               "pos_f32_ref": float(np.linalg.norm(mu_e[i]) * EPS32), "pos_f32_ref_rel": EPS32,
               "quat_angle_diff_rad": ang, "quat_f32_ref_rad": 2 * EPS32,
               "sh_max_abs_diff": shd, "sh_f32_ref": float(np.abs(full_e[i]).max() * EPS32),
               "sh_functional_max_abs": float(np.abs(f_w - f_0).max()),
               "unchanged_bitwise": {k: bool(torch.equal(pw[k][gid], p0[k][gid])) for k in ("scales", "opacities", "features_dc")},
               "opacity_sigmoid": float(torch.sigmoid(p0["opacities"][gid]).item()),
               "scale_exp_max": float(torch.exp(p0["scales"][gid]).max().item()),
               "mu_scene": mu_e[i].tolist()}
        row["pass_O7"] = bool(pos_rel <= POS_REL_TOL and ang <= ANG_TOL and max(shd.values()) <= SH_TOL and all(row["unchanged_bitwise"].values()))
        per.append(row)
    res["transform_check"] = per
    # whole-map reference (same comparison for every Gaussian; informative)
    mu_all, q_all = p0["means"].double().cpu().numpy(), p0["quats"].double().cpu().numpy()
    mu_all_e = mu_all @ Ms[:3, :3].T + Ms[:3, 3]
    rel_all = np.linalg.norm(pw["means"].double().cpu().numpy() - mu_all_e, axis=1) / np.linalg.norm(mu_all_e, axis=1)
    q_all_e = qmul(quat_from_R(Rs), q_all / np.linalg.norm(q_all, axis=1, keepdims=True))
    ang_all = quat_angle(pw["quats"].double().cpu().numpy(), q_all_e)
    fr_all0 = torch.cat([p0["features_dc"][:, None, :], p0["features_rest"]], 1).double().cpu().numpy()
    fr_all_e = fr_all0.copy()
    for l in (1, 2, 3):
        sl = slice(l * l, (l + 1) * (l + 1))
        fr_all_e[:, sl] = np.einsum("ij,njc->nic", D[l], fr_all0[:, sl])
    fr_all_w = torch.cat([pw["features_dc"][:, None, :], pw["features_rest"]], 1).double().cpu().numpy()
    res["whole_map_reference"] = {"n_gaussians": int(mu_all.shape[0]), "pos_rel_max": float(rel_all.max()),
                                  "pos_rel_p999": float(np.quantile(rel_all, 0.999)), "quat_angle_max_rad": float(ang_all.max()),
                                  "sh_max_abs": float(np.abs(fr_all_w - fr_all_e).max())}
    res["O7_pass"] = bool(per and all(x["pass_O7"] for x in per))
    res["wall_s"] = round(time.time() - t0, 1)
    out = CHECKS / "e4_blob"
    out.mkdir(parents=True, exist_ok=True)
    vis = (rM["rgb"] * 255).clip(0, 255).astype(np.uint8)
    ov = vis.copy()
    ov[blob] = [255, 0, 0]
    Image.fromarray(np.concatenate([vis, ov], 1)).save(out / ("%s_v%d.png" % (rid, vi)))
    write_json(out / ("%s_v%d.json" % (rid, vi)), res)
    print(json.dumps({k: v for k, v in res.items() if k != "attribution"}, indent=1))
    print("attribution:", json.dumps({k: v for k, v in res["attribution"].items() if k != "top20_by_w_Q"}, indent=1)[:4000])
    print("O7 rule: %s" % ("PASS" if res["O7_pass"] else "FAIL"))
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    sys.exit(main(*(args[:1] + [int(args[1])] if len(args) > 1 else args)))
