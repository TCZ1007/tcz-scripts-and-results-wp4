#!/usr/bin/env python3
"""Rule 23.38 (report only, no verdict): scores in which all test images of a recording share ONE alignment to the poses the map was trained with.

A map built from image measurements lies in its own coordinate frame.  The strict score places the test cameras at their motion-capture poses and therefore also counts a turn of the
whole map, and a fixed tilt between the motion-capture frame of the camera and its images.  Test-time pose optimisation (tto_v23.py) removes both, but moves every view on its own.
Here the training poses P_i of the run and the reference poses G_i of the same images give constant rigid transformations, by least squares over all training images (position error
in units of 5 cm, rotation error in units of 3 deg, Huber limit one unit, start: no change):
  world          A P_i   = G_i      six numbers, the usual alignment of trajectories
  world, camera  A P_i B = G_i      twelve numbers, B is the tilt of the camera
The test cameras are placed at A^-1 G (B^-1); nothing is fitted to a test image.  Everything else, also the predicted exposure P of the test image, is the strict score; "strict" is computed again as a check.
Inside WSL with the bundle environment:
    python scripts/align_score.py --pkg-root <pkg root> --ref-root <pkg root of the main experiment> --wp2-data <WP2 data> --expoP <dir of P files> --out <dir> <run dir>..."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tto_v23 as TTO  # noqa: E402

POS, ROT = 0.05, np.radians(3.0)


def rigid(x):
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = Rotation.from_rotvec(x[3:]).as_matrix(), x[:3]
    return T


def fit(P, G, camera):
    c = np.eye(4)
    c[:3, 3] = P[:, :3, 3].mean(0)                                # turn about the middle of the trajectory

    def parts(x):
        return c @ rigid(x[:6]) @ np.linalg.inv(c), rigid(x[6:]) if camera else np.eye(4)

    def res(x):
        A, B = parts(x)
        Q = A @ P @ B
        r = Rotation.from_matrix(np.einsum("nji,njk->nik", G[:, :3, :3], Q[:, :3, :3])).as_rotvec()
        return np.concatenate([((Q[:, :3, 3] - G[:, :3, 3]) / POS).ravel(), (r / ROT).ravel()])
    return parts(least_squares(res, np.zeros(12 if camera else 6), loss="huber", f_scale=1.0, x_scale="jac").x)


def errors(P, G):
    """median over the images, cm and deg"""
    r = Rotation.from_matrix(np.einsum("nji,njk->nik", G[:, :3, :3], P[:, :3, :3])).magnitude()
    return [100 * float(np.median(np.linalg.norm(P[:, :3, 3] - G[:, :3, 3], axis=1))), float(np.degrees(np.median(r)))]


def trained_poses(pkg):
    """the poses the map was trained with (corrected poses if the package has them), checked against the manifest"""
    want = json.loads((pkg / "PKG_MANIFEST.json").read_text())
    want = want.get("poses_sha256") or want["extra"]["poses_sha256"]
    for f, k in (("Y.npz", "Y"), ("X.npz", "X")):
        if (pkg / f).exists():
            z = np.load(pkg / f, allow_pickle=False)
            a = np.asarray(z[k], np.float64)
            from robust3dgs.v3 import proto as PR
            if PR.arr_sha(a) == want or hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest() == want:
                return a, [str(q) for q in z["names"]]
    raise RuntimeError("%s: no stored poses match the manifest" % pkg)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for q in ("--pkg-root", "--ref-root", "--wp2-data", "--expoP", "--out"):
        ap.add_argument(q, type=Path, required=True)
    ap.add_argument("runs", nargs="+", type=Path)
    a = ap.parse_args()
    (a.out / "P").mkdir(parents=True, exist_ok=True)
    from robust3dgs.v3 import score_v3 as SC
    TTO.STEPS, score_pkg = 0, SC.score_pkg                        # tto_v23.tto_run without a step is the strict score
    for rd in a.runs:
        rd, dst = rd.resolve(), a.out / ("%s.json" % rd.name)
        meta = json.loads((rd / "run_meta.json").read_text())
        s = meta["scene"]
        P, names = trained_poses(Path(meta["argv"][meta["argv"].index("--data") + 1]))
        z = np.load(a.ref_root / s / ("%s_clean" % s) / "train/X.npz", allow_pickle=False)
        assert [str(q) for q in z["names"]] == names
        G, out = np.asarray(z["X"], np.float64), {"run": rd.name, "scene": s}
        ways = {"strict": (np.eye(4), np.eye(4)), "world": fit(P, G, False), "world, camera": fit(P, G, True)}

        def moved(*q):
            """every test image three times (./ in front of the name keeps the names apart), so that the map is loaded once"""
            doc, h = score_pkg(*q)
            h = {k: h[k] for k in h.files}
            V = np.asarray(h["G_val"], np.float64)
            h["names_val"] = np.array(["./" * i + str(n) for i in range(len(ways)) for n in h["names_val"]])
            h["G_val"] = np.concatenate([np.linalg.inv(A) @ V @ np.linalg.inv(B) for A, B in ways.values()])
            return doc, h
        pv = json.loads((a.expoP / dst.name).read_text())
        if "per_view" in pv:
            pv["per_view"] = {"./" * i + n: v for i in range(len(ways)) for n, v in pv["per_view"].items()}
        (a.out / "P" / dst.name).write_text(json.dumps(pv))
        SC.score_pkg = moved
        views = list(TTO.tto_run(rd, a.pkg_root, a.wp2_data, a.out / "P")["per_view"].values())
        SC.score_pkg = score_pkg
        for i, (what, (A, B)) in enumerate(ways.items()):
            v = views[i * len(views) // len(ways):(i + 1) * len(views) // len(ways)]
            out[what] = {**{k: float(np.mean([q["before"][k] for q in v])) for k in ("psnr", "ssim", "lpips")}, "views": len(v), "poses_cm_deg": errors(A @ P @ B, G),
                         "tilt_deg": float(np.degrees(Rotation.from_matrix(B[:3, :3]).magnitude())), "tilt": np.degrees(Rotation.from_matrix(B[:3, :3]).as_rotvec()).tolist(),
                         "camera_shift_cm": 100 * float(np.linalg.norm(B[:3, 3])), "turn_deg": float(np.degrees(Rotation.from_matrix(A[:3, :3]).magnitude()))}
        assert abs(out["strict"]["psnr"] - pv["val"]["P"]["psnr"]) < 0.01, (out["strict"]["psnr"], pv["val"]["P"]["psnr"])
        dst.write_text(json.dumps(out, indent=1))
        print("%-80s %s" % (rd.name, " | ".join("%s %.2f dB, poses %.1f cm %.2f deg%s" % (w, out[w]["psnr"], *out[w]["poses_cm_deg"], ", tilt %.2f deg" % out[w]["tilt_deg"] if w == "world, camera" else "") for w in ("strict", "world", "world, camera"))), flush=True)


if __name__ == "__main__":
    main()
