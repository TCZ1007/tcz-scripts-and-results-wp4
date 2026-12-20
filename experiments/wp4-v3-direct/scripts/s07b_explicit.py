"""s07b E4 explicit map-transform spot check (DECISIONS E4 with plan revision V1) on one s06 nf model, branch R
(T if R fell back): render the original map at the query A^-1 G and the map moved by A (centres, orientations, SH
rotation: bundle-d map_transform, with the cell's norm_cell T, s) at G, on 5 val views (indices round(linspace(0, n-1, 5))).
Pass per view (V1, exp1_explicit.compare): PSNR >= 60 dB, p99.9 |dRGB| <= 1/255, p99.9 depth rel <= 1e-4 on the joint
support; maxima reported only.  Same A files (verified, E5 order) as s07b_score.py.

    python s07b_explicit.py --run-dir <run> --est-dir <s07b est> --out <json> --pkg-root <data/pkg> --wp2-scene-dir <dir>

Exit 0 if 5/5 views pass, 5 otherwise (input checks failed or a view fails)."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_explicit as XE
from robust3dgs.v3 import exp1_score as XS
from robust3dgs.v3 import map_transform as MT
from robust3dgs.v3 import package as PK
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import score_v3 as SV


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--est-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--pkg-root", required=True, type=Path)
    ap.add_argument("--wp2-scene-dir", required=True, type=Path)
    a = ap.parse_args(argv)
    t0 = time.time()
    if a.out.exists():
        raise SystemExit("refused: %s exists" % a.out)
    rdir, est = a.run_dir.resolve(), a.est_dir.resolve()
    dv = SV.verify_delivery(rdir)
    meta, pkg = dv["meta"], dv["pkg"]
    doc, z = SV.score_pkg(a.pkg_root, meta["scene"], meta["n_cell"])
    T, s = PK.load_norm_cell(pkg / "norm_cell.json")
    split_doc = PR.read_json(a.wp2_scene_dir / "split.json")
    gq = SV.check_G_against_split(z, split_doc, "val")
    A, idx, shas, a_ok, idx_sha = XS.read_A(est, ["T", "R"])
    tim = PR.read_json(est / "timing.json")
    b = "T" if idx["R_fallback_T"] else "R"
    tf = MT.scene_transform(A[b], T, s)
    checks = {"delivery": dv["pass"], "G_equals_split_json": gq["pass"], "A_files_verified": a_ok,
              "estimator_before_scorer": tim["end_unix"] < t0,
              "ckpt_sha256_equal_estimator": PR.sha256_file(rdir / "slim.ckpt") == idx["inputs"]["slim_ckpt_sha256"],
              "scene_rot_block_SO3": tf["rot_block_dev_from_SO3"] <= XE.ROT_BLOCK_TOL}
    res = {"run_id": rdir.name, "branch": b, "A_index_sha256": idx_sha, "checks": checks, "rule": XE.RULE,
           "rot_block_dev_from_SO3": tf["rot_block_dev_from_SO3"]}
    if not all(checks.values()):
        res["pass"] = False
        PR.write_json(a.out, res)
        print("%s explicit: input checks FAIL %s" % (rdir.name, [k for k, v in checks.items() if not v]), file=sys.stderr)
        return 5
    G = np.asarray(z["G_val"], dtype=np.float64)
    names = [str(x) for x in z["names_val"]]
    ids = XE.view_indices(len(names))
    S_q = SV.scene_query(np.einsum("ij,njk->nik", np.linalg.inv(A[b]), G), T, s)
    S_u = SV.scene_query(G, T, s)
    import torch

    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    P.register_method_env()
    config, pipeline, step = load_pipeline(E.find_config(rdir), rdir / "slim.ckpt", "val")
    model = pipeline.model

    def rend(Sq, i):
        cam = SV.make_cameras(Sq[i:i + 1], doc["intrinsics"]).to(torch.device("cuda"))
        with torch.no_grad():
            o = model.get_outputs_for_camera(camera=cam)
        f = lambda k: o[k].float().detach().cpu().numpy().astype(np.float64)
        return f("rgb"), f("depth")[..., 0] / s, f("accumulation")[..., 0]

    q = {i: rend(S_q, i) for i in ids}
    orig = MT.apply_to_model(model, A[b], T, s)
    try:
        mv = {i: rend(S_u, i) for i in ids}
    finally:
        MT.restore_model(model, orig)
    again = rend(S_q, ids[0])                    # the model is restored: identical render as before
    views = []
    for i in ids:
        c = XE.compare(q[i][0], mv[i][0], q[i][1], mv[i][1], q[i][2], mv[i][2])
        c.update({"index": i, "view": names[i]})
        views.append(c)
    res.update({"views": views, "n_pass": sum(v["pass"] for v in views),
                "n_pass_frozen_max_rule": sum(v["pass_frozen_max_rule"] for v in views),
                "restore_exact": bool(np.array_equal(again[0], q[ids[0]][0])),
                "scene_transform": {"R": tf["R"].tolist(), "t": tf["t"].tolist()}, "wall_s": round(time.time() - t0, 2)})
    res["pass"] = bool(res["n_pass"] == XE.N_VIEWS and len(views) == XE.N_VIEWS and res["restore_exact"])
    PR.write_json(a.out, res)
    print("%s explicit %s: %d/%d views pass (V1), restore exact %s" % (rdir.name, b, res["n_pass"], len(views),
                                                                       res["restore_exact"]))
    return 0 if res["pass"] else 5


if __name__ == "__main__":
    sys.exit(main())
