"""Training-time record of a WP4 v2 run (plan §3.2, §3.3, §6; DECISIONS E2-4, E2-7, E3-9, R10).

Written into the model config's ``v2_record_dir`` by callbacks of RobustSplatfactoModel:
  lr_log.tsv      lr each optimizer group uses at iteration N (read before the iteration): every ``v2_lr_log_every``
                  steps, at 0, 1, 999, 1000, 6000, 9000, 15000, 29999 (those < run length) and at the last step
  loss_log.tsv    every loss term and the total at the same steps
  epi_log.tsv     (epipolar runs) every 100 steps: steps with the term, frames without partner, skipped pairs, skipped
                  points, mean r (px), mean loss, over the last 100 steps
  cameras/step-NNNNNN.npz   after N completed iterations, N in round({0, .1, .3, .6, 1} x run length): refined training
                  c2w (scene GL; the scorer's own refined_scene_poses), input c2w, raw parameters [t], [r], file names
  snapshots/step-NNNNNN.ckpt  (curve runs) {step: N, pipeline: state} at N in round({0, .1, .3, .6} x run length)
  image_order.npy training camera index of every iteration
  final_state.json Adam step counters per group, epipolar totals, the 10-frame train-camera check (E1-7)
Metric OpenCV cameras are added to the exports after training by ``robust3dgs.v2.train`` (it knows norm.json).
"""
from __future__ import annotations

import json
import os
from typing import List

import numpy as np
import torch
from nerfstudio.engine.callbacks import TrainingCallback, TrainingCallbackLocation

from robust3dgs.v2.schedule import export_points, lr_log_steps, snapshot_points

LOSS_COLUMNS = ["main_loss", "scale_reg", "camera_opt_regularizer", "exposure_reg", "epipolar"]
EPI_COLUMNS = ["steps", "calls", "steps_with_term", "no_partner", "skipped_pairs", "skipped_points", "all_points_skipped",
               "mean_r_px", "mean_loss"]


def check_frames(n: int) -> List[int]:
    """E1-7: round(linspace(0, n - 1, 10))."""
    return [int(x) for x in np.round(np.linspace(0, n - 1, 10))]


def pose_parameters(opt):
    """Raw per-frame parameters ([N,3] translation, [N,3] rotation) as float64 numpy, zeros if no pose correction."""
    if opt is None or getattr(opt.config, "mode", "off") == "off":
        return None, None
    d = opt.pose_adjustment.detach().cpu().double().numpy()
    return d[:, :3], d[:, 3:]


class Recorder:
    def __init__(self, model, attrs):
        c = model.config
        self.model, self.pipeline, self.optimizers = model, attrs.pipeline, attrs.optimizers
        self.dir = c.v2_record_dir
        self.max = int(c.v2_max_iters)
        self.lr_steps = set(lr_log_steps(self.max, c.v2_lr_log_every))
        self.exports = export_points(self.max)
        self.snaps = set(snapshot_points(self.max)) if c.v2_snapshots else set()
        self.order = []
        self.epi_prev = None
        for sub in ("cameras", "snapshots") if self.snaps else ("cameras",):
            os.makedirs(os.path.join(self.dir, sub), exist_ok=True)
        self.groups = sorted(self.optimizers.optimizers)
        self._write("lr_log.tsv", ["step"] + self.groups, mode="w")
        self._write("loss_log.tsv", ["step", "total"] + LOSS_COLUMNS + ["other"], mode="w")
        if model._epi is not None:
            self._write("epi_log.tsv", ["step"] + EPI_COLUMNS, mode="w")

    def _write(self, name, row, mode="a"):
        with open(os.path.join(self.dir, name), mode) as fh:
            fh.write("\t".join(str(x) for x in row) + "\n")

    # ------------------------------------------------------------------ callbacks
    def before(self, step: int) -> None:
        if step in self.lr_steps:
            self._write("lr_log.tsv", [step] + [repr(float(self.optimizers.optimizers[g].param_groups[0]["lr"])) for g in self.groups])
        if step in self.exports and step < self.max:
            self.export(step)
        if step in self.snaps:
            torch.save({"step": step, "pipeline": self.pipeline.state_dict()},
                       os.path.join(self.dir, "snapshots", "step-%06d.ckpt" % step))

    def after(self, step: int) -> None:
        self.order.append(-1 if self.model._cam_idx is None else int(self.model._cam_idx))
        rec = self.model._loss_rec.pop(step, None)
        if rec is not None:
            other = sum(v for k, v in rec.items() if k not in LOSS_COLUMNS)
            self._write("loss_log.tsv", [step, repr(sum(rec.values()))] + [repr(rec[k]) if k in rec else "" for k in LOSS_COLUMNS]
                        + [repr(other)])
        if self.model._epi is not None and ((step + 1) % 100 == 0 or step == self.max - 1):
            self.epi_row(step)
        if step == self.max - 1:
            self.export(self.max)
            self.final()

    def epi_row(self, step: int) -> None:
        s = dict(self.model._epi.stats)
        p = self.epi_prev or {k: 0 for k in s}
        d = {k: s[k] - p[k] for k in s}
        n0 = (self.epi_prev or {}).get("_step", -1)
        self._write("epi_log.tsv", [step, step - n0, d["calls"], d["steps_with_term"], d["no_partner"], d["skipped_pairs"],
                                    d["skipped_points"], d["all_points_skipped"],
                                    repr(d["sum_r"] / d["n_r"]) if d["n_r"] else "",
                                    repr(d["sum_loss"] / d["steps_with_term"]) if d["steps_with_term"] else ""])
        s["_step"] = step
        self.epi_prev = s

    # ------------------------------------------------------------------ exports
    def export(self, n: int) -> None:
        from robust3dgs.wp2.evaluate import refined_scene_poses

        ds = self.pipeline.datamanager.train_dataset
        cams = ds.cameras
        S_used, refined = refined_scene_poses(self.model, cams)
        t, r = pose_parameters(self.model.camera_optimizer)
        np.savez(os.path.join(self.dir, "cameras", "step-%06d.npz" % n), step=n, refined=refined,
                 c2w_scene_gl=S_used, c2w_input_scene_gl=cams.camera_to_worlds.detach().cpu().double().numpy(),
                 pose_trans=np.zeros((len(cams), 3)) if t is None else t, pose_rot=np.zeros((len(cams), 3)) if r is None else r,
                 names=np.array([str(x) for x in ds.image_filenames]))

    def final(self) -> None:
        opt = self.model.camera_optimizer
        adam = {}
        for g, o in self.optimizers.optimizers.items():
            steps = []
            for grp in o.param_groups:
                for p in grp["params"]:
                    st = o.state.get(p, {}).get("step")
                    steps.append(None if st is None else int(float(st)))
            adam[g] = steps
        ds = self.pipeline.datamanager.train_dataset
        cams = ds.cameras
        from robust3dgs.wp2.evaluate import refined_scene_poses

        exp_path = os.path.join(self.dir, "cameras", "step-%06d.npz" % self.max)
        if os.path.exists(exp_path):                         # compare with the exported array itself (E1-7)
            S_used = np.load(exp_path)["c2w_scene_gl"]
            ref = "export step-%06d.npz" % self.max
        else:
            S_used, _ = refined_scene_poses(self.model, cams)
            ref = "refined_scene_poses (no export file)"
        chk = []
        with torch.no_grad():
            for i in check_frames(len(cams)):
                cam = cams[i:i + 1].to(self.model.device)
                cam.metadata = {"cam_idx": i}
                c2w = opt.apply_to_camera(cam)[0].detach().cpu().double().numpy()     # the training code path
                chk.append({"frame": i, "rot_max_abs": float(np.abs(c2w[:, :3] - S_used[i][:, :3]).max()),
                            "centre_max_abs": float(np.abs(c2w[:, 3] - S_used[i][:, 3]).max())})
        doc = {"max_iters": self.max, "adam_steps": adam, "groups": self.groups,
               "train_camera_check": {"frames": chk, "tolerance": 1e-5, "reference": ref,
                                      "pass": len(chk) == 10 and all(x["rot_max_abs"] <= 1e-5 and x["centre_max_abs"] <= 1e-5 for x in chk)},
               "pose_split": bool(getattr(opt.config, "split_groups", False)), "dof": getattr(opt.config, "dof", None)}
        if self.model._epi is not None:
            doc["epipolar"] = dict(self.model._epi.stats)
        with open(os.path.join(self.dir, "final_state.json"), "w") as fh:
            json.dump(doc, fh, indent=1)
        np.save(os.path.join(self.dir, "image_order.npy"), np.array(self.order, dtype=np.int64))


def recorder_callbacks(model, attrs) -> List[TrainingCallback]:
    rec = Recorder(model, attrs)
    model._v2_recorder = rec
    return [TrainingCallback([TrainingCallbackLocation.BEFORE_TRAIN_ITERATION], rec.before),
            TrainingCallback([TrainingCallbackLocation.AFTER_TRAIN_ITERATION], rec.after)]
