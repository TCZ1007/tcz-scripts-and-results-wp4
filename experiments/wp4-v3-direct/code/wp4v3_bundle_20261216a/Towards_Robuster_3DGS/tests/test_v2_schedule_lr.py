"""v2 lr schedules (plan §3.2; DECISIONS E2-2, E2-3, E2-4): closed forms, the scheduler classes, the ns-train options
of H/L/S/D/DOF, the nerfstudio Optimizers built from the parsed config.  unittest, CPU."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from robust3dgs.v2 import schedule as S  # noqa: E402

CHECK_STEPS = [0, 1, 2, 10, 500, 999, 1000, 1001, 3000, 6000, 6001, 9000, 12000, 15000, 15001, 20000, 29999]


class ClosedForm(unittest.TestCase):
    def test_lr_final_ratio(self):
        for lr0 in (1e-3, 1e-4, 3e-4):
            self.assertAlmostEqual(S.lr_final_of(lr0) / lr0, 5e-4, places=12)
        self.assertEqual(S.lr_final_of(1e-3), 5e-7)         # = round-1 H's camera_opt lr_final
        self.assertEqual(S.lr_final_of(1e-4), 5e-8)

    def test_pose_curve_shape(self):
        self.assertEqual(S.pose_lr(0, 1e-3), 0.0)          # warm-up from 0 (lr_pre_warmup = 0)
        self.assertAlmostEqual(S.pose_lr(1000, 1e-3), 1e-3, delta=1e-15)
        self.assertAlmostEqual(S.pose_lr(30000, 1e-3), 5e-7, delta=1e-18)
        self.assertTrue(all(S.pose_lr(a, 1e-3) <= S.pose_lr(b, 1e-3) for a, b in zip(range(0, 1000, 50), range(50, 1001, 50))))

    def test_damp_multiplier(self):
        self.assertEqual(S.damp_multiplier(0.0), 1.0)
        self.assertEqual(S.damp_multiplier(0.2), 1.0)
        self.assertAlmostEqual(S.damp_multiplier(0.35), 10 ** -0.5, places=12)
        self.assertAlmostEqual(S.damp_multiplier(0.5), 0.1, places=12)
        self.assertEqual(S.damp_multiplier(0.9), 0.1)

    def test_strategies(self):
        for st in ("H", "L", "S", "D"):
            for n in CHECK_STEPS:
                e = S.expected_lrs(n, st)
                r0, t0, d = S.STRATEGIES[st]
                self.assertAlmostEqual(e["camera_opt_rot"], S.pose_lr(n, r0, d), delta=1e-18)
                if n >= 1 and st == "S":
                    self.assertAlmostEqual(e["camera_opt_rot"] / e["camera_opt_trans"], 10.0, places=9)
                if n >= 1 and st == "L":
                    self.assertAlmostEqual(S.expected_lrs(n, "H")["camera_opt_rot"] / e["camera_opt_rot"], 10.0, places=9)
                if n >= 1 and st == "D":
                    self.assertAlmostEqual(e["camera_opt_rot"] / S.pose_lr(n, 1e-3), S.damp_multiplier(n / 30000.0), places=12)
        self.assertEqual(sorted(S.expected_lrs(5, "H", "rot")), ["camera_opt_rot", "exposure"])
        self.assertEqual(sorted(S.expected_lrs(5, "H", "trans")), ["camera_opt_trans", "exposure"])

    def test_epi_weight_and_points(self):
        for n, w in zip((0, 2999, 3000, 6000, 8999, 9000, 20000), (1.0, 1.0, 1.0, 0.5, 1.0 / 6000, 0.0, 0.0)):
            self.assertAlmostEqual(S.epi_weight(n), w, delta=1e-15)
        self.assertEqual(S.epi_weight(9000), 0.0)
        self.assertEqual(S.export_points(30000), [0, 3000, 9000, 18000, 30000])
        self.assertEqual(S.snapshot_points(30000), [0, 3000, 9000, 18000])
        self.assertEqual(S.export_points(200), [0, 20, 60, 120, 200])
        steps = S.lr_log_steps(30000, 100)
        for x in (0, 1, 999, 1000, 6000, 9000, 15000, 29999, 100, 29900):
            self.assertIn(x, steps)
        self.assertEqual(S.lr_log_steps(200, 1), list(range(200)))


class ExplicitValues(unittest.TestCase):
    """numbers written out from the frozen plan formulas (not from the module under test)"""

    def test_damp_multiplier(self):
        for p, want in ((0.0, 1.0), (0.1999, 1.0), (0.2, 1.0), (0.35, 10 ** -0.5), (0.5, 0.1), (0.7, 0.1), (1.0, 0.1)):
            self.assertAlmostEqual(S.damp_multiplier(p), want, places=12, msg=p)

    def test_pose_lr_h(self):
        lr0 = 1e-3                     # sine ramp from 0 over 1000 (nerfstudio cosine ramp), then log-linear to 5e-7 at 30000
        for step, want in ((0, 0.0), (500, 1e-3 * math.sqrt(0.5)), (1000, 1e-3), (15500, math.sqrt(1e-3 * 5e-7)), (30000, 5e-7)):
            self.assertAlmostEqual(S.pose_lr(step, lr0) / lr0, want / lr0, places=9, msg=step)
        # D on a 30000-step run: at 15000 (p = 0.5) the multiplier is 0.1
        t = (15000 - 1000) / 29000.0
        self.assertAlmostEqual(S.pose_lr(15000, lr0, damp=True) / lr0, 0.1 * (5e-4 ** t), places=9)


class SchedulerClass(unittest.TestCase):
    """PoseExponentialDecayScheduler: damp off = the stock lambda; damp on = stock x m_D(step / progress_steps)."""

    def lam(self, cfg, lr0):
        import torch

        opt = torch.optim.Adam([torch.zeros(3, requires_grad=True)], lr=lr0)
        return cfg.setup().get_scheduler(opt, lr0), opt

    def test_off_equals_stock(self):
        from nerfstudio.engine.schedulers import ExponentialDecaySchedulerConfig
        from robust3dgs.methods.schedulers import PoseExponentialDecaySchedulerConfig

        kw = dict(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0)
        a, _ = self.lam(PoseExponentialDecaySchedulerConfig(**kw), 1e-3)
        b, _ = self.lam(ExponentialDecaySchedulerConfig(**kw), 1e-3)
        for n in CHECK_STEPS:
            self.assertEqual(a.lr_lambdas[0](n), b.lr_lambdas[0](n))
            self.assertAlmostEqual(1e-3 * a.lr_lambdas[0](n), S.pose_lr(n, 1e-3), delta=1e-15)

    def test_damp_on(self):
        from robust3dgs.methods.schedulers import PoseExponentialDecaySchedulerConfig

        for prog in (30000, 200):
            cfg = PoseExponentialDecaySchedulerConfig(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0,
                                                      damp=True, progress_steps=prog)
            sch, opt = self.lam(cfg, 1e-3)
            for n in CHECK_STEPS:
                self.assertAlmostEqual(1e-3 * sch.lr_lambdas[0](n), S.pose_lr(n, 1e-3, True, prog), delta=1e-15)
            # the lr the optimizer holds after n scheduler steps = lr at iteration n
            for n in range(60):
                self.assertAlmostEqual(opt.param_groups[0]["lr"], S.pose_lr(n, 1e-3, True, prog), delta=1e-15)
                opt.step()
                sch.step()


def parsed_config(flags, progress_steps=30000):
    """tyro-parsed TrainerConfig of robust-splatfacto with the round-1 + v2 options of a flag set (as ns-train)."""
    from robust3dgs.wp2 import protocol as P

    P.register_method_env()
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion

    from robust3dgs.methods import cli

    f = cli.resolve_flags(flags)
    args = ["robust-splatfacto"] + cli.model_cli_args(f) + cli.v2_cli_args(f, progress_steps)
    return tyro.cli(AnnotatedBaseConfigUnion, args=args), f


def method_flags(name):
    from robust3dgs.wp2 import protocol as P

    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return dict(P.load_methods(os.path.join(here, "configs", "wp4v2", "methods.yaml"))[name]["flags"])


class OptimizersFromConfig(unittest.TestCase):
    """The whole path: methods.yaml -> ns-train options -> tyro config -> camera optimizer param groups -> nerfstudio
    Optimizers; the lr each group holds at every step = the closed form; DOF: closed group absent."""

    def build(self, name, progress=30000):
        import torch
        from nerfstudio.engine.optimizers import Optimizers

        cfg, f = parsed_config(method_flags(name), progress)
        cam = cfg.pipeline.model.camera_optimizer.setup(num_cameras=4, device="cpu")
        groups = {}
        cam.get_param_groups(groups)
        groups["exposure"] = [torch.nn.Parameter(torch.zeros(4, 1))]
        return Optimizers(cfg.optimizers, groups), groups, cam, f

    def run_steps(self, opts, groups, n):
        seen = []
        for step in range(n):
            seen.append({g: opts.optimizers[g].param_groups[0]["lr"] for g in groups})
            opts.zero_grad_all()
            for g in groups:
                for p in groups[g]:
                    p.grad = None if p.grad is None else p.grad.zero_()
            opts.scheduler_step_all(step)
        return seen

    def test_strategies_and_dof(self):
        for name, strat, dof in (("H", "H", "both"), ("L", "L", "both"), ("S", "S", "both"), ("D", "D", "both"),
                                 ("DOFrot", "H", "rot"), ("DOFtrans", "H", "trans")):
            with self.subTest(method=name):
                opts, groups, cam, _ = self.build(name)
                want_groups = sorted(S.expected_lrs(0, strat, dof))
                self.assertEqual(sorted(groups), want_groups)
                self.assertEqual(sorted(opts.optimizers), want_groups)
                closed = {"rot": "pose_trans", "trans": "pose_rot"}.get(dof)
                names = [n for n, _ in cam.named_parameters()]
                if closed:
                    self.assertNotIn(closed, names)
                    self.assertIn(closed, dict(cam.named_buffers()))
                    self.assertEqual(float(getattr(cam, closed).abs().sum()), 0.0)
                seen = self.run_steps(opts, groups, 1205)
                for n in list(range(0, 1205, 7)) + [999, 1000, 1001, 1204]:
                    for g, e in S.expected_lrs(n, strat, dof).items():
                        self.assertAlmostEqual(seen[n][g], e, delta=max(1e-15, 1e-9 * e), msg="%s step %d" % (g, n))
                for g in groups:                            # lr_final of the pose groups and the far steps by the lambda
                    if g.startswith("camera_opt"):
                        lam = opts.schedulers[g].lr_lambdas[0]
                        lr0 = opts.optimizers[g].defaults["lr"]
                        for n in CHECK_STEPS + [30000]:
                            self.assertAlmostEqual(lr0 * lam(n), S.expected_lrs(n, strat, dof)[g], delta=1e-15)
                        self.assertAlmostEqual(lr0 * lam(30000) / lr0 * (S.damp_multiplier(1.0) if strat == "D" else 1) ** -1,
                                               5e-4, places=10)

    def test_d_progress_of_smoke(self):
        opts, groups, _, _ = self.build("D", progress=200)
        seen = self.run_steps(opts, groups, 200)
        for n in range(200):
            self.assertAlmostEqual(seen[n]["camera_opt_rot"], S.pose_lr(n, 1e-3, True, 200), delta=1e-15)
        self.assertAlmostEqual(seen[100]["camera_opt_rot"] / S.pose_lr(100, 1e-3), 0.1, places=12)


if __name__ == "__main__":
    unittest.main()
