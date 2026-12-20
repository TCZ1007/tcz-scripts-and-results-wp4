"""Pass condition 3 of s02: with every new switch off, the v2 bundle gives round 1's configuration item by item; v2 H
differs from round-1 so3hi_exp_linear only in the planned pose-group items.  Each bundle runs in its own subprocess
(R1_REPO = the round-1 bundle copy's Towards_Robuster_3DGS; required).  unittest, CPU."""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
R1 = os.environ.get("R1_REPO", "")
NEW_MODEL_FIELDS = {"split_groups": "False", "dof": "'both'"}
NEW_V2_MODEL_FIELDS = {"epipolar": "False", "epipolar_weight": "0.0", "epipolar_cache": "''", "epipolar_seed": "0",
                       "epipolar_w_start": "3000", "epipolar_w_end": "9000", "v2_record_dir": "''", "v2_max_iters": "30000",
                       "v2_snapshots": "False", "v2_lr_log_every": "100"}


def dump(repo, methods_file, method):
    env = dict(os.environ, PYTHONPATH=repo, PYTHONDONTWRITEBYTECODE="1", CUDA_VISIBLE_DEVICES="")
    p = subprocess.run([sys.executable, os.path.join(HERE, "v2_dump_config.py"), methods_file, method], env=env, cwd=HERE,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    line = [x for x in p.stdout.splitlines() if x.startswith("JSON:")]
    if p.returncode != 0 or not line:
        raise AssertionError("dump failed (%s, %s):\n%s" % (repo, method, p.stdout[-3000:]))
    return json.loads(line[0][5:])


def is_new(key):
    if "camera_opt_rot" in key or "camera_opt_trans" in key:
        return True
    leaf = key.rsplit(".", 1)[-1]
    if ".camera_optimizer." in key and leaf in NEW_MODEL_FIELDS:
        return True
    if key.startswith("cfg.pipeline.model.") and key.count(".") == 3 and leaf in NEW_V2_MODEL_FIELDS:
        return True
    return key.startswith("cfg.pipeline.datamanager.") and leaf == "epipolar"


class ConfigEquivalence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not R1 or not os.path.isdir(os.path.join(R1, "robust3dgs")):
            raise AssertionError("set R1_REPO to the round-1 bundle's Towards_Robuster_3DGS")
        wp2_methods = "configs/wp2/methods.yaml"
        cls.r1 = dump(R1, os.path.join(R1, wp2_methods), "so3hi_exp_linear")
        cls.v2_r1method = dump(V2, os.path.join(V2, wp2_methods), "so3hi_exp_linear")
        cls.v2_H = dump(V2, os.path.join(V2, "configs/wp4v2/methods.yaml"), "H")
        cls.r1_fixed = dump(R1, os.path.join(R1, wp2_methods), "fixed")
        cls.v2_fixed = dump(V2, os.path.join(V2, "configs/wp4v2/methods.yaml"), "fixed")

    def compare(self, a, b, allowed_extra):
        ka, kb = set(a["config"]), set(b["config"])
        self.assertEqual(ka - kb, set(), "round-1 items missing in v2")
        extra = kb - ka
        self.assertEqual({k for k in extra if not allowed_extra(k)}, set(), "unplanned new items")
        diff = {k: (a["config"][k], b["config"][k]) for k in ka if a["config"][k] != b["config"][k]}
        return extra, diff

    def test_switches_off_equal_round1(self):
        """round-1 so3hi_exp_linear (and fixed) under the v2 bundle = under the round-1 bundle, item by item."""
        for a, b in ((self.r1, self.v2_r1method), (self.r1_fixed, self.v2_fixed)):
            self.assertEqual(a["args"], b["args"])                    # identical ns-train options
            extra, diff = self.compare(a, b, is_new)
            self.assertEqual(diff, {}, "items that differ")
            for k in extra:                                           # every new item is off
                leaf = k.rsplit(".", 1)[-1]
                if leaf in NEW_MODEL_FIELDS and "camera_opt_" not in k:
                    self.assertEqual(b["config"][k], NEW_MODEL_FIELDS[leaf], k)
                if leaf in NEW_V2_MODEL_FIELDS and "camera_opt_" not in k and k.startswith("cfg.pipeline.model."):
                    self.assertEqual(b["config"][k], NEW_V2_MODEL_FIELDS[leaf], k)
                if k.startswith("cfg.pipeline.datamanager."):
                    self.assertEqual(b["config"][k], "False", k)
            self.assertEqual(a["groups"], b["groups"])                # param groups: same names, same shapes

    def test_v2_H_vs_round1_H(self):
        """v2 H = round-1 H except: split_groups True, and camera_opt -> camera_opt_rot + camera_opt_trans with round 1's
        camera_opt optimizer and schedule (lr 1e-3, lr_final 5e-7, warm-up 1000 from 0, max_steps 30000)."""
        extra, diff = self.compare(self.r1, self.v2_H, is_new)
        # the only round-1 item that differs: the lr of the stock camera_opt entry, which v2 H leaves at its default
        # because no parameter group uses it any more (pose_lr is refused with pose_split)
        self.assertEqual(diff, {"cfg.optimizers[camera_opt][optimizer].lr": ("0.001", "0.0001")})
        c = self.v2_H["config"]
        self.assertEqual(c["cfg.pipeline.model.camera_optimizer.split_groups"], "True")
        r1 = self.r1["config"]
        for part in ("rot", "trans"):
            for leaf in ("optimizer.lr", "optimizer.eps", "optimizer.max_norm", "optimizer.weight_decay", "scheduler.lr_final",
                         "scheduler.lr_pre_warmup", "scheduler.warmup_steps", "scheduler.max_steps", "scheduler.ramp"):
                self.assertEqual(c["cfg.optimizers[camera_opt_%s][%s]" % (part, leaf.split(".")[0]) + "." + leaf.split(".")[1]],
                                 r1["cfg.optimizers[camera_opt][%s]" % leaf.split(".")[0] + "." + leaf.split(".")[1]],
                                 "%s %s" % (part, leaf))
            self.assertEqual(c["cfg.optimizers[camera_opt_%s][scheduler].damp" % part], "False")
        g1, g2 = dict(self.r1["groups"]), dict(self.v2_H["groups"])
        self.assertEqual(g1.pop("camera_opt"), [[4, 6]])
        self.assertEqual(g2.pop("camera_opt_rot"), [[4, 3]])
        self.assertEqual(g2.pop("camera_opt_trans"), [[4, 3]])
        self.assertEqual(g1, g2)


if __name__ == "__main__":
    unittest.main()
