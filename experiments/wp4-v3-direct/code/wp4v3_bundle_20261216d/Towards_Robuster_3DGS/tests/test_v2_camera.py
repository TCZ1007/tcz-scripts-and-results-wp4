"""SplitPoseCameraOptimizer (plan §2.2, E2-4, E2-7): known transforms, equality with round 1's [N,6] group (forward,
apply_to_camera, regulariser, Adam updates under the same schedule), DOF layout.  unittest, CPU."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import torch  # noqa: E402

N = 5
EXP_CLAMP_TOL = 1e-4      # nerfstudio's exp map clamps |r|^2 at 1e-4 (angles < 0.01 rad): relative error ~ 1e-5


def cams(split, dof="both", mode="SO3xR3"):
    from robust3dgs.methods.camera import RobustCameraOptimizerConfig

    return RobustCameraOptimizerConfig(mode=mode, split_groups=split, dof=dof).setup(num_cameras=N, device="cpu")


def set_tr(opt, tr):
    tr = torch.as_tensor(tr, dtype=torch.float32)
    with torch.no_grad():
        if hasattr(opt, "pose_rot"):
            opt.pose_trans.copy_(tr[:, :3])
            opt.pose_rot.copy_(tr[:, 3:])
        else:
            opt.pose_adjustment.copy_(tr)


def rotvec(r):
    from scipy.spatial.transform import Rotation

    return Rotation.from_rotvec(np.asarray(r, dtype=np.float64)).as_matrix()


def camera(c2w, idx):
    from nerfstudio.cameras.cameras import Cameras

    return Cameras(camera_to_worlds=torch.as_tensor(c2w, dtype=torch.float32)[None], fx=500.0, fy=500.0, cx=320.0, cy=240.0,
                   width=640, height=480, metadata={"cam_idx": idx})


SCALES = {"fr1": 0.7716238155816608, "fr3": 0.37338231640317704}      # norm.json scale (scene units per metre)


def angle(R):
    from robust3dgs.v2.geometry import rot_angle

    return float(rot_angle(np.asarray(R, dtype=np.float64)))


class KnownTransforms(unittest.TestCase):
    """E1-8: tolerances as written in the plan."""

    def setUp(self):
        rng = np.random.default_rng(0)
        R = rotvec(rng.normal(size=3) * 0.7)
        self.c2w = np.concatenate([R, rng.normal(size=(3, 1))], 1)

    def apply(self, tr, idx=2):
        opt = cams(True)
        set_tr(opt, tr)
        return opt.apply_to_camera(camera(self.c2w, idx))[0].detach().double().numpy()

    def c2w32(self):
        return torch.as_tensor(self.c2w, dtype=torch.float32).double().numpy()

    def test_zero(self):
        out = self.apply(np.zeros((N, 6)))
        np.testing.assert_allclose(out, self.c2w32(), rtol=0, atol=1e-7)

    def test_pure_rotation(self):
        for deg in (1.0, 5.0, 30.0):
            for axis in range(3):
                r = np.zeros(3)
                r[axis] = np.radians(deg)
                tr = np.zeros((N, 6))
                tr[2, 3:] = r
                out = self.apply(tr)
                dR = out[:, :3] @ self.c2w32()[:, :3].T                         # applied correction R_adj
                self.assertLessEqual(abs(angle(dR) - np.radians(deg)), 1e-5, "%s deg axis %d" % (deg, axis))
                self.assertLessEqual(angle(dR @ rotvec(r).T), 1e-5)
                np.testing.assert_allclose(out[:, 3], self.c2w32()[:, 3], rtol=0, atol=1e-7)

    def test_rotation_below_clamp(self):
        r = np.array([np.radians(0.1), 0.0, 0.0])                               # 0.0017 rad < 0.01 rad clamp
        tr = np.zeros((N, 6))
        tr[2, 3:] = r
        opt = cams(True)
        set_tr(opt, tr)
        M = opt(torch.tensor([2]))[0].detach().double().numpy()[:, :3]
        self.assertLessEqual(np.linalg.norm(M.T @ M - np.eye(3)), 1e-6)
        self.assertLessEqual(abs(angle(M) - r[0]) / r[0], 1e-3)

    def test_pure_translation_metric(self):
        tr = np.zeros((N, 6))
        tr[2, :3] = [0.1, 0.0, 0.0]
        out = self.apply(tr)
        np.testing.assert_allclose(out[:, :3], self.c2w32()[:, :3], rtol=0, atol=1e-7)
        from robust3dgs.wp2 import protocol as P

        T34 = np.concatenate([rotvec([0.2, -0.1, 0.3]), [[0.5], [-0.2], [0.1]]], 1)
        for sc, s in SCALES.items():
            a = P.scene_to_metric(self.c2w32()[None], T34, s)[0]
            b = P.scene_to_metric(out[None], T34, s)[0]
            shift = np.linalg.norm(b[:3, 3] - a[:3, 3])
            self.assertLessEqual(abs(shift - 0.1 / s) / (0.1 / s), 1e-6, sc)
        self.assertTrue(np.array_equal(self.apply(tr, idx=1), self.c2w32()))     # other frames untouched

    def test_round_trips_float64(self):
        from robust3dgs.wp2 import protocol as P

        rng = np.random.default_rng(3)
        T34 = np.concatenate([rotvec(rng.normal(size=3)), rng.normal(size=(3, 1))], 1)
        G = np.stack([np.concatenate([np.concatenate([rotvec(rng.normal(size=3)), rng.normal(size=(3, 1))], 1),
                                      [[0, 0, 0, 1.0]]]) for _ in range(6)])
        for s in SCALES.values():
            back = P.scene_to_metric(P.metric_to_scene64(G, T34, s), T34, s)
            np.testing.assert_allclose(back, G, rtol=0, atol=1e-9)
        gl = G @ P.GL_FLIP4
        np.testing.assert_allclose(gl @ P.GL_FLIP4, G, rtol=0, atol=1e-12)                  # OpenGL <-> OpenCV


class EqualsRoundOneGroup(unittest.TestCase):
    """split [t | r] == round 1's single [N,6] pose_adjustment."""

    def test_forward_apply_regulariser_metrics(self):
        rng = np.random.default_rng(1)
        tr = rng.normal(size=(N, 6)) * [0.05, 0.05, 0.05, 0.1, 0.1, 0.1]
        a, b = cams(True), cams(False)
        set_tr(a, tr)
        set_tr(b, tr)
        idx = torch.arange(N)
        self.assertTrue(torch.equal(a(idx), b(idx)))
        self.assertTrue(torch.equal(a.pose_adjustment, b.pose_adjustment))
        la, lb = {}, {}
        a.get_loss_dict(la)
        b.get_loss_dict(lb)
        self.assertEqual(sorted(la), sorted(lb))
        for k in la:
            self.assertTrue(torch.equal(la[k], lb[k]), k)
        ma, mb = {}, {}
        a.get_metrics_dict(ma)
        b.get_metrics_dict(mb)
        self.assertEqual(sorted(ma), sorted(mb))
        c2w = np.concatenate([rotvec([0.1, 0.2, 0.3]), [[1.0], [2.0], [3.0]]], 1)
        self.assertTrue(torch.equal(a.apply_to_camera(camera(c2w, 3)), b.apply_to_camera(camera(c2w, 3))))
        ga, gb = {}, {}
        a.get_param_groups(ga)
        b.get_param_groups(gb)
        self.assertEqual(sorted(ga), ["camera_opt_rot", "camera_opt_trans"])
        self.assertEqual(sorted(gb), ["camera_opt"])
        self.assertEqual([tuple(p.shape) for p in ga["camera_opt_trans"] + ga["camera_opt_rot"]], [(N, 3), (N, 3)])

    def test_adam_updates_equal(self):
        """Same loss, same lr schedule (H: 1e-3, warm-up 1000 from 0, lr_final 5e-7): 300 Adam steps of the split
        groups equal the single group's (Adam is element-wise)."""
        from nerfstudio.engine.optimizers import AdamOptimizerConfig, Optimizers
        from nerfstudio.engine.schedulers import ExponentialDecaySchedulerConfig
        from robust3dgs.methods.schedulers import PoseExponentialDecaySchedulerConfig

        sk = dict(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0)
        a, b = cams(True), cams(False)
        ga, gb = {}, {}
        a.get_param_groups(ga)
        b.get_param_groups(gb)
        oa = Optimizers({g: {"optimizer": AdamOptimizerConfig(lr=1e-3, eps=1e-15), "scheduler": PoseExponentialDecaySchedulerConfig(**sk)}
                         for g in ga}, ga)
        ob = Optimizers({"camera_opt": {"optimizer": AdamOptimizerConfig(lr=1e-3, eps=1e-15),
                                        "scheduler": ExponentialDecaySchedulerConfig(**sk)}}, gb)
        rng = np.random.default_rng(2)
        targets = [torch.as_tensor(rng.normal(size=(3, 4)), dtype=torch.float32) for _ in range(N)]
        c2w = np.concatenate([rotvec([0.1, 0.2, 0.3]), [[1.0], [2.0], [3.0]]], 1)
        for step in range(300):
            i = int(rng.integers(N))
            for opt, opts in ((a, oa), (b, ob)):
                opts.zero_grad_all()
                loss = ((opt.apply_to_camera(camera(c2w, i))[0] - targets[i]) ** 2).sum()
                ld = {}
                opt.get_loss_dict(ld)
                (loss + sum(ld.values())).backward()
                opts.optimizer_step_all()
                opts.scheduler_step_all(step)
            self.assertTrue(torch.allclose(a.pose_adjustment, b.pose_adjustment, rtol=0, atol=1e-7), "step %d" % step)
        self.assertGreater(float(b.pose_adjustment.abs().max()), 1e-4)        # the poses did move
        sa = {g: [int(float(s["step"])) for s in o.state.values()] for g, o in oa.optimizers.items()}
        sb = [int(float(s["step"])) for s in ob.optimizers["camera_opt"].state.values()]
        self.assertEqual(sa, {"camera_opt_rot": sb, "camera_opt_trans": sb})


class DofLayout(unittest.TestCase):
    def test_dof(self):
        for dof, open_, closed in (("rot", "pose_rot", "pose_trans"), ("trans", "pose_trans", "pose_rot")):
            opt = cams(True, dof)
            params = dict(opt.named_parameters())
            self.assertIn(open_, params)
            self.assertNotIn(closed, params)
            self.assertIn(closed, opt.state_dict())                        # saved with the model
            groups = {}
            opt.get_param_groups(groups)
            self.assertEqual(list(groups), ["camera_opt_" + dof])
            loss = opt(torch.arange(N)).sum()
            loss.backward()
            self.assertIsNotNone(getattr(opt, open_).grad)
            self.assertFalse(getattr(opt, closed).requires_grad)

    def test_rejects(self):
        with self.assertRaises(ValueError):
            cams(True, "both", "SE3")
        with self.assertRaises(ValueError):
            cams(True, "xyz")

    def test_round1_checkpoint_layout_loads_unchanged(self):
        """With split off the module is round 1's: the state_dict key is pose_adjustment [N,6]."""
        b = cams(False)
        self.assertEqual(list(b.state_dict()), ["pose_adjustment"])
        self.assertEqual(tuple(b.state_dict()["pose_adjustment"].shape), (N, 6))
        self.assertEqual(sorted(cams(True).state_dict()), ["pose_rot", "pose_trans"])


if __name__ == "__main__":
    unittest.main()
