#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2 only: scene choices room0/office0, EXPERIMENT_PLAN §9). Original docstring:
s03 (plan §2.4, RB code check 5): fixed scene normalization from the CLEAN TRAINING cameras only.
  python scripts/s03_20_norm.py fr3|fr1            write data/<scene_dir>/norm.json (refuses if it exists)
  python scripts/s03_20_norm.py fr3 --check [--variant all_frames]
      N2: shift the centres of the first val and the first test frame by (+0.01, 0, 0) m, recompute and compare with
      norm.json bitwise. Correct implementation -> unchanged -> exit 0. --variant all_frames (NEGATIVE CONTROL: norm from all
      frames incl. held-out) -> T or s changes -> exit 1. Writes logs/data/<scene>_norm_check[_variant].json.
T = nerfstudio auto_orient_and_center_poses(method='up', center_method='poses') on float32 GL poses (time order),
s = 1/max|t'| (nerfstudio_dataparser.py:244-246). CPU only, no gsplat.
"""
import argparse
import os
import sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_cond as VC  # noqa: E402

N2_SHIFT_M = (0.01, 0.0, 0.0)                # plan §2.4 N2 / §4.7 #5 fixed vector


def norm_for(S, use="train", shift_heldout=False):
    c2w = S["c2w_all"].copy()
    if shift_heldout:
        for split in ("val", "test"):
            i = S["by_split"][split][0]["i"]
            c2w[i, :3, 3] += np.array(N2_SHIFT_M)
    idx = S["train_idx"] if use == "train" else list(range(len(c2w)))
    return VC.compute_norm(c2w[idx])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=list(V.SCENES))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--variant", choices=["correct", "all_frames"], default="correct")
    a = ap.parse_args()
    S = V.load_scene(a.scene)
    if not a.check:
        out = V.P(a.scene, "norm.json")
        if os.path.exists(out):
            sys.exit("REFUSED: %s exists" % out)
        T, s, oriented = norm_for(S)
        import torch
        from nerfstudio.cameras import camera_utils
        names = [f["rgb"] for f in S["by_split"]["train"]]
        rec = {"scene": a.scene, "T": [[float(x) for x in r] for r in T], "T_float32_hex": T.astype(np.float32).tobytes().hex(),
               "scale": s, "scale_repr": repr(s),
               "method": "nerfstudio camera_utils.auto_orient_and_center_poses(poses_gl_float32, method='up', "
                         "center_method='poses'); s = 1.0 / float(torch.max(torch.abs(oriented[:, :3, 3])))",
               "inputs": "clean training cameras only (time order), c2w_gl = c2w_cv @ diag(1,-1,-1,1)",
               "n_train": len(names), "train_rgb": names, "train_list_sha256": V.sha256_bytes(V.canon_json(names).encode()),
               "max_abs_oriented_t": float(np.abs(oriented[:, :3, 3]).max()),
               "split_lock_sha256": S["split_lock_sha256"],
               "nerfstudio_camera_utils_sha256": V.sha256_file(camera_utils.__file__), "torch": torch.__version__,
               "dataparser_options": VC.dataparser_option_list(s),
               "apply": "transform_matrix = T . c2w_gl (float32 torch, all frames); PLY points x T; dataparser "
                        "--orientation-method none --center-method none --auto-scale-poses False --scale-factor s",
               "generator_sha256": V.script_hashes(["s03_20_norm.py", "v2_cond.py", "v2_common.py"]),
               "host": V.host(), "created": V.now_iso()}
        V.write_json(out, rec, readonly=True)
        print("norm %s: s = %r, T =\n%s" % (a.scene, s, T))
        return
    N = V.load_norm(a.scene, S)
    use = "train" if a.variant == "correct" else "all"
    T0, s0, _ = norm_for(S, use=use, shift_heldout=False)       # same variant, unshifted
    T2, s2, _ = norm_for(S, use=use, shift_heldout=True)        # same variant, held-out centres shifted
    inv_T = T2.astype(np.float32).tobytes() == T0.astype(np.float32).tobytes()
    inv_s = s2 == s0
    eq_json = T0.astype(np.float32).tobytes() == N["T_f32"].tobytes() and s0 == N["scale"]
    rec = {"scene": a.scene, "variant": a.variant, "shift_m": N2_SHIFT_M,
           "shifted_frames": [S["by_split"]["val"][0]["rgb"], S["by_split"]["test"][0]["rgb"]],
           "invariant_T_bitwise": inv_T, "invariant_scale_bitwise": inv_s,
           "max_abs_T_change": float(np.abs(T2.astype(np.float64) - T0.astype(np.float64)).max()),
           "scale_unshifted": s0, "scale_shifted": s2,
           "unshifted_equals_norm_json": eq_json,
           "rule": "pass iff the variant's normalization is bitwise invariant to the held-out shift AND (correct variant) "
                   "equals norm.json; the all-frames variant must fail (negative control)",
           "created": V.now_iso()}
    rec["unchanged"] = bool(inv_T and inv_s and (eq_json or a.variant != "correct"))
    if a.variant == "correct" and not eq_json:
        rec["unchanged"] = False
    tag = "" if a.variant == "correct" else "_" + a.variant
    V.write_json(os.path.join(V.LOGS_DATA, "%s_norm_check%s.json" % (a.scene, tag)), rec)
    print("N2 %s variant=%s: invariant=%s (T %s, s %s, max|dT| %.3g, unshifted = norm.json: %s)" % (
        a.scene, a.variant, rec["unchanged"], inv_T, inv_s, rec["max_abs_T_change"], eq_json))
    sys.exit(0 if rec["unchanged"] else 1)


if __name__ == "__main__":
    main()
