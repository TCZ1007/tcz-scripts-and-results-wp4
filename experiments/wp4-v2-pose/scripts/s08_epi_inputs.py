#!/usr/bin/env python
"""s08 (tool, CPU, read-only on outputs/ and data/): inputs and an independent check of the epipolar figure (E3-14).

Plan §3.3 / DECISIONS E3-14: fr1 Rotation L5 k0, HE run (T020); kept gap-3 pair (i, i+3) of its match cache with i
closest to n_train/2 (equal distance -> smaller i); 8 of its inliers by the grid rule with seed 0 (the bundle's
robust3dgs.v2.epipolar.stratified with the term's own generator term_rng(0)); epipolar lines under the input cameras,
the 30 % export (step 9000) and the final cameras (step 30000).

Writes (never into outputs/):
  docs/figures/inputs/epi_frame_<i>.png, epi_frame_<j>.png   byte copies of the two training RGB frames (sha256 = cache)
  logs/env/s08_epi_check.json                               pair, the 8 points, and per camera set: F (bundle torch
                                                            code, float64), lines in image j and in image i, residuals r
Usage on tool (env nerfstudio_wp2, PYTHONPATH = REPO, CUDA hidden):  python s08_epi_inputs.py
"""
import hashlib
import json
import os
import shutil
import sys

import numpy as np

W = "/home/ryan/ws/vamr/wp4v2"
OUT = W + "/outputs"
RUN = OUT + "/fr1/runs/fr1_pose_rot_7p34deg_k0_HE"
COND = "fr1_pose_rot_7p34deg_k0"
DST_IMG = W + "/docs/figures/inputs"
DST = W + "/logs/env/s08_epi_check.json"
STEPS = {"input": 0, "30 %": 9000, "final": 30000}
sys.path.insert(0, os.environ["REPO"])
import torch  # noqa: E402
from robust3dgs.v2 import epipolar as EP  # noqa: E402
from robust3dgs.v2 import geometry as G  # noqa: E402
from robust3dgs.v2 import matches as MA  # noqa: E402


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    idx = json.load(open(OUT + "/match_cache/index.json"))
    key = idx["conditions"][COND]["key"]
    npz = OUT + "/match_cache/%s/matches.npz" % key
    a = MA.load_cache(npz)
    names = [str(x) for x in a["names"]]
    n = len(names)
    pairs = np.asarray(a["pairs"])
    rows = np.flatnonzero(pairs[:, 2] == 3)
    dist = np.abs(pairs[rows, 0] - n / 2.0)
    best = dist.min()
    tied = rows[dist == best]
    r = int(tied[np.argmin(pairs[tied, 0])])
    i, j = int(pairs[r, 0]), int(pairs[r, 1])
    s, e = int(a["inl_offsets"][r]), int(a["inl_offsets"][r + 1])
    xi_all, xj_all = np.asarray(a["inl_a"][s:e], np.float64), np.asarray(a["inl_b"][s:e], np.float64)
    w, h = int(a["wh"][0]), int(a["wh"][1])
    pick = EP.stratified(xi_all, w, h, 8, EP.term_rng(0))
    xi, xj = xi_all[pick], xj_all[pick]
    # training images of the condition (the cache's own path list) -> byte copies for the figure
    meta = json.load(open(OUT + "/match_cache/%s/meta.json" % key))
    paths = {EP.name_key(p): p for p in MA.condition_inputs(meta["first_condition"])["paths"]}
    os.makedirs(DST_IMG, exist_ok=True)
    imgs = {}
    for f in (i, j):
        src = paths[names[f]]
        want = str(a["png_sha256"][f])
        got = sha(src)
        if got != want:
            raise SystemExit("sha256 of %s != cache (%s != %s)" % (src, got, want))
        dst = os.path.join(DST_IMG, "epi_frame_%03d.png" % f)
        shutil.copyfile(src, dst)
        imgs[str(f)] = {"name": names[f], "source": src, "copy": dst, "sha256": sha(dst)}
    # camera exports of the HE run, mapped to cache frame order by name
    K = torch.tensor(np.asarray(a["K"], np.float64))
    sets = {}
    for lab, st in STEPS.items():
        p = RUN + "/v2rec/cameras/step-%06d.npz" % st
        d = np.load(p)
        en = [EP.name_key(x) for x in d["names"]]
        ci, cj = en.index(names[i]), en.index(names[j])
        c2w = d["c2w_scene_gl"]
        if lab == "input":
            dev = float(np.abs(d["c2w_scene_gl"] - d["c2w_input_scene_gl"]).max())
        else:
            dev = None
        F, base = G.fundamental_ji(torch.tensor(c2w[ci]), torch.tensor(c2w[cj]), K)
        res, valid = G.symmetric_residuals(F, torch.tensor(xi), torch.tensor(xj))
        hi = np.c_[xi, np.ones(len(xi))]
        hj = np.c_[xj, np.ones(len(xj))]
        Fn = F.numpy()
        sets[lab] = {"step": st, "export": p, "export_sha256": sha(p), "cam_index": [ci, cj], "F": Fn.tolist(),
                     "baseline_scene": float(base), "lines_in_j": (hi @ Fn.T).tolist(), "lines_in_i": (hj @ Fn).tolist(),
                     "r_px": res.numpy().tolist(), "valid": valid.numpy().tolist(),
                     "max_abs_step0_vs_input": dev}
    doc = {"rule": "E3-14", "run": RUN, "condition": COND, "cache_key": key, "matches_npz_sha256": sha(npz),
           "n_train": n, "pair_row": r, "i": i, "j": j, "gap": 3, "tied_rows": [int(x) for x in tied],
           "n_inliers": e - s, "wh": [w, h], "K": np.asarray(a["K"]).tolist(), "pick": [int(x) for x in pick],
           "xi": xi.tolist(), "xj": xj.tolist(), "images": imgs, "sets": sets,
           "code": {"REPO": os.environ["REPO"], "epipolar.py": sha(EP.__file__), "geometry.py": sha(G.__file__),
                    "matches.py": sha(MA.__file__)}, "torch": torch.__version__}
    with open(DST, "w") as f:
        json.dump(doc, f, indent=1)
    print("pair row %d (%d, %d), tied rows %s, inliers %d, pick %s" % (r, i, j, doc["tied_rows"], e - s, doc["pick"]))
    for lab, v in sets.items():
        print("%-6s mean r %.3f px  max %.3f px" % (lab, float(np.mean(v["r_px"])), float(np.max(v["r_px"]))))
    print("wrote", DST)


if __name__ == "__main__":
    main()
