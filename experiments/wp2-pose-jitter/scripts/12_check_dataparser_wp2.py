#!/usr/bin/env python
"""E0 dataparser check (EXPERIMENT_PLAN §3.3, mode full) and per-run P06 (§10.2, mode p06); §13 item 4. CPU only.
Adapted in part from /home/ryan/ws/vamr/wp1/scripts/12_check_ns_dataparser.py
(sha256 f394f6875e400bc58e426eb36d2b4a5e3da077dee551c226a489ecb940507213; build_dataparser() and the stdout capture are copied,
the checks are new); that file is not touched.

Instantiates nerfstudio's nerfstudio-data dataparser twice in nerfstudio_wp2, exactly through the ns-train CLI (tyro):
  reference = WP1 B0: B0's ns-train argv (outputs/B0_A/_wrap/train_torch_mem.json) with --data = the WP1 derived dir (absolute)
  condition = the planned WP2 argv of the run (collect_run.train_cmd: option A, plan §3.1)
and compares get_dataparser_outputs("train") / ("test"):
  full : every row of the plan §3.3 table (scale ==, transform <= 1e-6, train+test camera_to_worlds <= 1e-6 with equal name
         lists, intrinsics/size/distortion ==, points3D_xyz <= 1e-6 + count, points3D_rgb ==, depth files + unit factor)
  p06  : scale ==, transform <= 1e-6, TEST camera_to_worlds <= 1e-6 (plan §10.2 P06)
Records the max absolute difference of every item and whether it is bitwise identical.
Usage (cwd = /home/ryan/ws/vamr/wp2, stdin </dev/null):
  python scripts/12_check_dataparser_wp2.py --run E0 --mode full --out logs/data/E0/check_dataparser.json </dev/null
Offline negative controls only: --cond-dir DIR (a modified copy), --dp-set=--OPT=VALUE (override one dataparser option).
Exit 0 iff all items pass. CUDA_VISIBLE_DEVICES is cleared: no GPU is touched.
"""
import argparse
import io
import json
import os
import sys
import time
import traceback
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect_run as cr  # noqa: E402
import tum_lib as tl      # noqa: E402

TOL = cr.DP_TOL
PROMPT_PATTERNS = ("Would you like", "Confirm", "[y/n]", "(y/n)")
FULL_ITEMS = ("scale_bitwise_equal", "transform_within_1e-6", "train_names_equal", "test_names_equal", "train_c2w_within_1e-6",
              "test_c2w_within_1e-6", "intrinsics_size_distortion_equal", "points_count_equal", "points_xyz_within_1e-6",
              "points_rgb_equal", "depth_files_equal", "depth_unit_scale_factor_equal_2e-4", "no_prompt_text", "cuda_not_initialized")
P06_ITEMS = ("scale_bitwise_equal", "transform_within_1e-6", "test_names_equal", "test_c2w_within_1e-6", "no_prompt_text",
             "cuda_not_initialized")


def build_dataparser(args):
    import tyro
    from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion
    config = tyro.cli(AnnotatedBaseConfigUnion, args=args)
    dm_cfg = config.pipeline.datamanager
    if dm_cfg.data is not None:                                  # = FullImageDatamanager.__init__
        dm_cfg.dataparser.data = Path(dm_cfg.data)
    return config, dm_cfg.dataparser, dm_cfg.dataparser.setup()


def set_opt(argv, opt, value):
    """replace the value of opt in the dataparser segment of argv, or append it"""
    out = list(argv)
    i = out.index("nerfstudio-data")
    for j in range(i + 1, len(out) - 1):
        if out[j] == opt:
            out[j + 1] = value
            return out
    return out + [opt, value]


def ref_args():
    argv = list(cr.b0_argv())[1:]                     # drop "ns-train"
    return set_opt(argv, "--data", cr.WP1_NS_DIR)


def cond_args(run, cond_dir=None, dp_set=()):
    argv = cr.train_cmd(run)[1:]
    if cond_dir:
        argv = set_opt(argv, "--data", os.path.abspath(cond_dir))
    for opt, val in dp_set:
        argv = set_opt(argv, opt, val)
    return argv


def rel(p):
    q = Path(p)
    return q.parent.name + "/" + q.name


def maxdiff(a, b):
    import torch
    if a.shape != b.shape:
        return None, False
    d = (a.double() - b.double()).abs()
    return (float(d.max()) if d.numel() else 0.0), bool(torch.equal(a, b))


def outputs(args, captured):
    with redirect_stdout(captured), redirect_stderr(captured):
        config, dpc, dp = build_dataparser(args)
        out = {s: dp.get_dataparser_outputs(split=s) for s in ("train", "test")}
    return dpc, out


def compare(ref, con, mode):
    import torch
    items, mx = {}, {}
    r_tr, r_te, c_tr, c_te = ref["train"], ref["test"], con["train"], con["test"]
    s_r, s_c = r_tr.dataparser_scale, c_tr.dataparser_scale
    mx["scale"] = {"ref": float(s_r), "cond": float(s_c), "abs_diff": abs(float(s_r) - float(s_c))}
    items["scale_bitwise_equal"] = float(s_c) == float(s_r) == cr.SCALE_B0 and float(c_te.dataparser_scale) == float(s_c)
    d, bw = maxdiff(c_tr.dataparser_transform, r_tr.dataparser_transform)
    mx["transform"] = {"max_abs_diff": d, "bitwise": bw}
    items["transform_within_1e-6"] = d is not None and d <= TOL
    nm = lambda o: [rel(f) for f in o.image_filenames]
    items["test_names_equal"] = nm(c_te) == nm(r_te) and len(nm(r_te)) == 32
    d, bw = maxdiff(c_te.cameras.camera_to_worlds, r_te.cameras.camera_to_worlds)
    mx["test_c2w"] = {"max_abs_diff": d, "bitwise": bw}
    items["test_c2w_within_1e-6"] = d is not None and d <= TOL and items["test_names_equal"]
    if mode == "full":
        items["train_names_equal"] = nm(c_tr) == nm(r_tr) and len(nm(r_tr)) == 217
        d, bw = maxdiff(c_tr.cameras.camera_to_worlds, r_tr.cameras.camera_to_worlds)
        mx["train_c2w"] = {"max_abs_diff": d, "bitwise": bw}
        items["train_c2w_within_1e-6"] = d is not None and d <= TOL and items["train_names_equal"]
        eq, mx["intrinsics"] = [], {}
        for s in ("train", "test"):
            a, b = con[s].cameras, ref[s].cameras
            for k in ("fx", "fy", "cx", "cy", "width", "height", "camera_type", "distortion_params"):
                ta, tb = getattr(a, k), getattr(b, k)
                if ta is None or tb is None:
                    e, dd = ta is None and tb is None, None
                else:
                    dd, e = maxdiff(ta, tb)
                mx["intrinsics"]["%s.%s" % (s, k)] = {"max_abs_diff": dd, "bitwise": bool(e)}
                eq.append(bool(e))
        items["intrinsics_size_distortion_equal"] = all(eq)
        mr, mc = r_tr.metadata, c_tr.metadata
        pr, pc = mr.get("points3D_xyz"), mc.get("points3D_xyz")
        items["points_count_equal"] = pr is not None and pc is not None and pr.shape == pc.shape and pr.shape[0] > 0
        d, bw = maxdiff(pc, pr) if items["points_count_equal"] else (None, False)
        mx["points_xyz"] = {"n_ref": None if pr is None else int(pr.shape[0]), "n_cond": None if pc is None else int(pc.shape[0]),
                            "max_abs_diff": d, "bitwise": bw}
        items["points_xyz_within_1e-6"] = d is not None and d <= TOL
        cr_, cc_ = mr.get("points3D_rgb"), mc.get("points3D_rgb")
        items["points_rgb_equal"] = cr_ is not None and cc_ is not None and torch.equal(cr_, cc_)
        mx["points_rgb"] = {"bitwise": items["points_rgb_equal"]}
        dok = True
        for s in ("train", "test"):
            fa, fb = con[s].metadata.get("depth_filenames") or [], ref[s].metadata.get("depth_filenames") or []
            dok &= len(fa) == len(fb) == len(con[s].image_filenames) and all(
                rel(x) == rel(y) and os.path.realpath(x) == os.path.realpath(y) for x, y in zip(fa, fb))
        items["depth_files_equal"] = bool(dok)
        mx["depth_files"] = {s: {"n_cond": len(con[s].metadata.get("depth_filenames") or []), "n_ref": len(ref[s].metadata.get("depth_filenames") or [])}
                             for s in ("train", "test")}
        mx["depth_files"]["all_equal_name_and_realpath"] = bool(dok)
        items["depth_unit_scale_factor_equal_2e-4"] = mc["depth_unit_scale_factor"] == mr["depth_unit_scale_factor"] == tl.DEPTH_UNIT_SCALE_FACTOR
        mx["depth_unit_scale_factor"] = {"ref": mr["depth_unit_scale_factor"], "cond": mc["depth_unit_scale_factor"],
                                         "abs_diff": abs(mr["depth_unit_scale_factor"] - mc["depth_unit_scale_factor"])}
    return items, mx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--mode", choices=["full", "p06"], required=True)
    ap.add_argument("--cond-dir")
    ap.add_argument("--dp-set", action="append", default=[], metavar="--OPT=VALUE",
                    help="negative controls only; pass attached: --dp-set=--scale-factor=1.0")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    a.dp_set = [tuple(x.split("=", 1)) for x in a.dp_set]
    if any(len(x) != 2 or not x[0].startswith("--") for x in a.dp_set):
        ap.error("--dp-set needs --OPT=VALUE")
    cr.require_root_and_devnull()
    rep = {"run": a.run, "mode": a.mode, "cond_dir": a.cond_dir or cr.cond_dir(a.run), "dp_set": a.dp_set,
           "start_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "checks": {}, "errors": []}
    captured = io.StringIO()
    try:
        import torch
        rep["ref_args"], rep["cond_args"] = ref_args(), cond_args(a.run, a.cond_dir, a.dp_set)
        t0 = time.time()
        _, ref = outputs(rep["ref_args"], captured)
        dpc, con = outputs(rep["cond_args"], captured)
        rep["dataparser_wall_s"] = round(time.time() - t0, 2)
        rep["cond_dataparser_config"] = {k: str(getattr(dpc, k)) for k in ("data", "orientation_method", "center_method",
                                                                        "auto_scale_poses", "scale_factor", "depth_unit_scale_factor")}
        items, mx = compare(ref, con, a.mode)
        out = captured.getvalue()
        rep["dataparser_output_tail"] = out[-3000:]
        items["no_prompt_text"] = not any(p in out for p in PROMPT_PATTERNS)
        items["cuda_not_initialized"] = not torch.cuda.is_initialized()
        rep["checks"], rep["max_abs_diff"] = items, mx
    except SystemExit as e:
        rep["errors"].append("SystemExit(%r) — dataparser exited (prompt?)" % (e.code,))
        rep["dataparser_output_tail"] = captured.getvalue()[-3000:]
    except Exception:
        rep["errors"].append(traceback.format_exc()[-4000:])
        rep["dataparser_output_tail"] = captured.getvalue()[-3000:]
    want = set(FULL_ITEMS if a.mode == "full" else P06_ITEMS)
    rep["missing_items"] = sorted(want - set(rep["checks"]))
    rep["ok"] = set(rep["checks"]) == want and all(v is True for v in rep["checks"].values()) and not rep["errors"]
    rep["end_iso"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    cr.write_json(a.out, rep)
    print(json.dumps({"run": a.run, "mode": a.mode, "ok": rep["ok"], "checks": rep["checks"], "max_abs_diff": rep.get("max_abs_diff"),
                      "errors": rep["errors"]}, indent=1, default=str))
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
