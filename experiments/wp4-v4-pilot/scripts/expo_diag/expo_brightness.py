"""Per-frame brightness statistics of the clean TUM frames (train + val) and of the perturbed training frames.

Read-only; writes one JSON per scene into outputs/expo_diag. No model, no rendering.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

OUT = "/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/outputs/expo_diag/"
HOME = os.path.expanduser("~")
SCENES = {
    "fr1": ("fr1_desk", "fr1_exposure_1p27ev_k3", "fr1_clean_k3_frozen", "fr1_exposure_1p27ev_k3_frozen"),
    "fr3": ("fr3_long_office_household", "fr3_exposure_1p19ev_k3", "fr3_clean_k3_frozen", "fr3_exposure_1p19ev_k3_frozen"),
}


def decode(u8):
    x = u8.astype(np.float64) / 255.0
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def stats(path, W):
    a = np.asarray(Image.open(path).convert("RGB"))
    lin = decode(a)
    Ylin = lin @ np.array([0.2126, 0.7152, 0.0722])
    Ys = (a.astype(np.float64) / 255.0) @ np.array([0.299, 0.587, 0.114])
    return {
        "lin_mean": float(Ylin.mean()),
        "srgb_mean": float(Ys.mean()),
        "srgb_center": float((Ys * W).sum() / W.sum()),
        "srgb_median": float(np.median(Ys)),
        "clip_frac": float((a >= 254).any(-1).mean()),
    }


def main():
    for s, (scene_dir, cond, run_c, run_e) in SCENES.items():
        ex = json.load(open(OUT + run_c + "/val_metrics_extra_exposure.json"))
        train = ex["gain_info"]["train_names"]
        val = ex["views"]
        clean_root = os.path.join(HOME, "wp2_local/data", scene_dir, "frames")
        pert_root = os.path.join(HOME, "wp4v4p/data/pkg", s, "frames_train__" + cond)
        a0 = np.asarray(Image.open(os.path.join(clean_root, train[0])))
        h, w = a0.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        W = np.exp(-0.5 * (((xx - w / 2) / (0.25 * w)) ** 2 + ((yy - h / 2) / (0.25 * h)) ** 2))
        res = {"train": {}, "val": {}, "train_pert": {}}
        for n in train:
            res["train"][n] = stats(os.path.join(clean_root, n), W)
            p = os.path.join(pert_root, n)
            if os.path.exists(p):
                res["train_pert"][n] = stats(p, W)
        for n in val:
            res["val"][n] = stats(os.path.join(clean_root, n), W)
        json.dump(res, open(OUT + s + "_brightness.json", "w"))
        print(s, len(res["train"]), len(res["train_pert"]), len(res["val"]), flush=True)


if __name__ == "__main__":
    main()
