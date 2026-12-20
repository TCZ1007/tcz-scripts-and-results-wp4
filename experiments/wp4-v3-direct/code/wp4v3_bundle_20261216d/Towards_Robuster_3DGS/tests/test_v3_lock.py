"""s04 test N12: first-frame lock on a toy problem (CPU): after 50 Adam steps camera 0 keeps its input pose exactly,
its raw parameters stay 0, every other camera moves; the unlocked control moves camera 0; state-dict keys equal cf's."""
from __future__ import annotations

import unittest

import numpy as np
import torch

from robust3dgs.methods import camera as C
from robust3dgs.v3 import lock as L

N = 10


def cameras():
    from nerfstudio.cameras.cameras import Cameras

    g = torch.Generator().manual_seed(0)
    c2w = torch.eye(4)[:3].repeat(N, 1, 1)
    c2w[:, :, 3] = torch.rand((N, 3), generator=g)
    return Cameras(camera_to_worlds=c2w, fx=500.0, fy=500.0, cx=320.0, cy=240.0, width=640, height=480)


def train(opt_cls, steps=50):
    cfg = C.RobustCameraOptimizerConfig(mode="SO3xR3", split_groups=True)
    opt = opt_cls(cfg, num_cameras=N, device="cpu")
    cams = cameras()
    groups = {}
    opt.get_param_groups(groups)
    adam = torch.optim.Adam([p for ps in groups.values() for p in ps], lr=1e-3)
    target = torch.tensor([0.05, -0.03, 0.02])
    for _ in range(steps):
        adam.zero_grad()
        loss = 0.0
        for i in range(N):
            cam = cams[i:i + 1]
            cam.metadata = {"cam_idx": i}
            c2w = opt.apply_to_camera(cam)
            loss = loss + ((c2w[0, :, 3] - cams.camera_to_worlds[i, :, 3] - target) ** 2).sum() + c2w[0, 0, 1] ** 2
        ld = {}
        opt.get_loss_dict(ld)
        loss = loss + ld["camera_opt_regularizer"]
        loss.backward()
        adam.step()
    out = []
    with torch.no_grad():
        for i in range(N):
            cam = cams[i:i + 1]
            cam.metadata = {"cam_idx": i}
            out.append(opt.apply_to_camera(cam)[0].numpy().copy())
    return opt, cams, np.array(out), adam


class TestLock(unittest.TestCase):
    def test_locked(self):
        opt, cams, out, adam = train(L.LockedSplitPoseCameraOptimizer)
        inp = cams.camera_to_worlds.numpy()
        self.assertTrue(np.array_equal(out[0], inp[0]))                       # P_0 = X_0 exactly
        self.assertEqual(float(opt.pose_trans.detach()[0].abs().max()), 0.0)
        self.assertEqual(float(opt.pose_rot.detach()[0].abs().max()), 0.0)
        moved = np.abs(out[1:] - inp[1:]).reshape(N - 1, -1).max(1)
        self.assertTrue((moved > 1e-3).all(), moved)
        for p in (opt.pose_trans, opt.pose_rot):
            st = adam.state[p]
            self.assertEqual(int(st["step"]), 50)
            self.assertEqual(float(st["exp_avg"][0].abs().max()), 0.0)
        # regulariser: mean over all N cameras (camera 0 contributes 0)
        ld = {}
        opt.get_loss_dict(ld)
        pa = opt.pose_adjustment.detach()
        self.assertTrue(np.array_equal(pa[0].numpy(), np.zeros(6, np.float32)))
        man = pa[:, :3].norm(dim=-1).mean() * opt.config.trans_l2_penalty + pa[:, 3:].norm(dim=-1).mean() * opt.config.rot_l2_penalty
        self.assertAlmostEqual(float(ld["camera_opt_regularizer"]), float(man), places=7)

    def test_unlocked_control(self):
        opt, cams, out, _ = train(C.SplitPoseCameraOptimizer)
        self.assertGreater(float(np.abs(out[0] - cams.camera_to_worlds.numpy()[0]).max()), 1e-3)

    def test_state_dict_keys_equal_cf(self):
        cfg = C.RobustCameraOptimizerConfig(mode="SO3xR3", split_groups=True)
        a = L.LockedSplitPoseCameraOptimizer(cfg, num_cameras=N, device="cpu").state_dict()
        b = C.SplitPoseCameraOptimizer(cfg, num_cameras=N, device="cpu").state_dict()
        self.assertEqual(sorted(a), sorted(b))

    def test_install(self):
        orig = C.SplitPoseCameraOptimizer
        try:
            L.install()
            cfg = C.RobustCameraOptimizerConfig(mode="SO3xR3", split_groups=True)
            self.assertIsInstance(cfg.setup(num_cameras=N, device="cpu"), L.LockedSplitPoseCameraOptimizer)
        finally:
            C.SplitPoseCameraOptimizer = orig


if __name__ == "__main__":
    unittest.main()
