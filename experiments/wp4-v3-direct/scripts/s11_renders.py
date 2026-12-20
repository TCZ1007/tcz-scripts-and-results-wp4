#!/usr/bin/env python3
"""s11 (tool, GPU, optional fig_renders): one val view per core condition, rendered at the given test pose by the
delivered maps Frozen / NF / Robust (branch U) and NF∘R (NF with the GT-free A_R of s07b, query transform as in
s07b_score.py), plus the ground-truth image.  Visualisation only: no score is written into outputs/, nothing is chosen.

    tmux new -d -s s11r "bash /home/ryan/ws/vamr/wp4v3/scripts/s11_renders.sh"

Reuses only existing functions: robust3dgs.v3.score_v3 (verify_delivery, score_pkg, scene_query, make_cameras),
robust3dgs.v3.package.load_norm_cell, robust3dgs.v3.exp1_score.read_A, robust3dgs.v2.score.load_pipeline and the model's
own get_outputs_for_camera / get_image_metrics_and_images (the same calls as score_v3.render_views).  Choice fixed before
any render: scene fr1, seed k3, val view index len(views) // 2 (the middle val view), split val only.
Each rendered PSNR is compared with the stored per-view val PSNR of the same model and branch (eval_v3/val_metrics.json
for U, outputs/s07b/<scene>/<run>/eval/val_metrics.json for R); the record fails if they differ by more than 0.01 dB.
Writes /home/ryan/ws/vamr/wp4v3/docs/figures/renders/{<cond>_{gt,frozen,nf,nf_R,robust}.png, renders.json}.
"""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import exp1_score as XS
from robust3dgs.v3 import package as PK
from robust3dgs.v3 import score_v3 as SV

OUT = Path("/data/vamr/wp4v3/outputs")
PKG = Path("/data/vamr/wp4v3/data/pkg")
DST = Path("/home/ryan/ws/vamr/wp4v3/docs/figures/renders")
BASE = {"clean": "fr1_clean", "rot": "fr1_pose_rot_7p34deg", "trans": "fr1_pose_trans_7p46cm",
        "mixed": "fr1_pose_rot_2deg__pose_trans_3cm"}
MAPS = [("frozen", "frozen", "U"), ("nf", "nf", "U"), ("nf_R", "nf", "R"), ("robust", "robust", "U")]
TOL_DB = 0.01


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    import torch
    from PIL import Image

    from robust3dgs.v2.score import load_pipeline
    from robust3dgs.wp2 import evaluate as E
    from robust3dgs.wp2 import protocol as P

    t0 = time.time()
    DST.mkdir(parents=True, exist_ok=True)
    if any(DST.iterdir()):
        raise SystemExit("refused: %s is not empty" % DST)
    P.register_method_env()
    rec = {"code": "s11_renders.py", "split": "val", "scene": "fr1", "k": 3, "rule": "view index len(views)//2",
           "conditions": {}, "start_unix": t0}
    ok = True
    for cond, base in BASE.items():
        crec = {}
        view = None
        for tag, meth, br in MAPS:
            rdir = OUT / "fr1" / "runs" / ("%s_k3_%s" % (base, meth))
            dv = SV.verify_delivery(rdir)
            assert dv["pass"], (rdir, dv["checks"])
            meta, pkg = dv["meta"], dv["pkg"]
            doc, z = SV.score_pkg(PKG, meta["scene"], meta["n_cell"])
            T, s = PK.load_norm_cell(pkg / "norm_cell.json")
            G = np.asarray(z["G_val"], dtype=np.float64)
            names = [str(x) for x in z["names_val"]]
            vi = len(names) // 2
            if view is None:
                view = names[vi]
            assert names[vi] == view
            if br == "U":
                A = np.eye(4)
                stored = json.loads((rdir / "eval_v3" / "val_metrics.json").read_text())
                sm = stored["branches"]["U"][view]["psnr"]
                src = str(rdir / "eval_v3" / "val_metrics.json")
            else:
                est = OUT / "s07b" / "fr1" / rdir.name / "est"
                Ad, idx, shas, a_ok, _ = XS.read_A(est, ["U", "T", "R"])
                assert a_ok
                A = Ad["R"]
                stored = json.loads((OUT / "s07b" / "fr1" / rdir.name / "eval" / "val_metrics.json").read_text())
                sm = stored["branches"]["R"][view]["psnr"]
                src = str(OUT / "s07b" / "fr1" / rdir.name / "eval" / "val_metrics.json")
            assert stored["views"] == names
            Q = G.copy() if br == "U" else np.einsum("ij,njk->nik", np.linalg.inv(A), G)
            S_q = SV.scene_query(Q, T, s)
            cfg = E.find_config(rdir)
            config, pipeline, step = load_pipeline(cfg, rdir / "slim.ckpt", "val")
            assert float(pipeline.datamanager.train_dataset._dataparser_outputs.dataparser_scale) == float(s)
            cams = SV.make_cameras(S_q, doc["intrinsics"])
            gt = np.array(Image.open(Path(doc["frames_dir"]) / view))[..., :3]
            cam = cams[vi:vi + 1].to(torch.device("cuda"))
            with torch.no_grad():
                out = pipeline.model.get_outputs_for_camera(camera=cam)
                m, _ = pipeline.model.get_image_metrics_and_images(out, {"image": torch.from_numpy(gt)})
            rgb = (out["rgb"].clamp(0, 1).detach().cpu().numpy() * 255.0 + 0.5).astype(np.uint8)
            Image.fromarray(rgb).save(DST / ("%s_%s.png" % (cond, tag)))
            if tag == "frozen":
                Image.fromarray(gt).save(DST / ("%s_gt.png" % cond))
            psnr = float(m["psnr"])
            d = abs(psnr - sm)
            ok = ok and d <= TOL_DB
            crec[tag] = {"run_dir": str(rdir), "branch": br, "slim_ckpt_sha256": sha(rdir / "slim.ckpt"),
                         "psnr_render": psnr, "psnr_stored": sm, "stored_source": src, "abs_diff_db": d,
                         "pass": d <= TOL_DB, "png_sha256": sha(DST / ("%s_%s.png" % (cond, tag))), "step": step}
            print("%s %-7s %s psnr %.4f stored %.4f diff %.2e" % (cond, tag, view, psnr, sm, d), flush=True)
            del pipeline
            torch.cuda.empty_cache()
        crec["view"] = view
        crec["gt_png_sha256"] = sha(DST / ("%s_gt.png" % cond))
        rec["conditions"][cond] = crec
    rec["wall_s"] = round(time.time() - t0, 1)
    rec["all_pass"] = bool(ok)
    (DST / "renders.json").write_text(json.dumps(rec, indent=1) + "\n")
    print("RENDERS_%s wall %.1f s" % ("PASS" if ok else "FAIL", rec["wall_s"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
