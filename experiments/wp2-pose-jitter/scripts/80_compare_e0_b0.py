#!/usr/bin/env python3
"""E0 vs B0 comparison, WP2 plan §4 (frozen tolerances). Deterministic, stdlib only, read-only on inputs.

Gated (all must hold): |E0 - B0| <= tol for unified PSNR, SSIM, LPIPS-VGG, depth L1 (frame mean),
valid-depth-pixel ratio (mean). Record-only: AbsRel, RMSE, delta<1.25, Gaussian count, training time,
VRAM, per-view PSNR difference range (E0 - B0 per test view, matched by file name).
Also required: both summaries all_checks_pass, same test names, same view keys.

Exit 0 = all tolerances pass; 1 = some tolerance fails or a precondition fails; 2 = usage / input error.
Negative control: `--tol-scale 0` (every nonzero difference must fail) or a tampered --e0 summary copy.
"""
import argparse, hashlib, json, math, os, sys

WS = "/home/ryan/ws/vamr/wp2"
WP1 = "/home/ryan/ws/vamr/wp1"

# plan §4 (frozen). key path in summary.json -> tolerance on |E0 - B0|
GATED = [
    ("PSNR_dB", ("unified_PSNR",), 0.15),
    ("SSIM", ("unified_SSIM",), 0.003),
    ("LPIPS_VGG", ("unified_LPIPS_VGG",), 0.003),
    ("depth_L1_m", ("depth", "frame_mean_L1"), 0.010),
    ("valid_depth_ratio_mean", ("depth", "valid_frac_mean"), 0.005),
]
RECORD = [
    ("depth_AbsRel", ("depth", "frame_mean_AbsRel")),
    ("depth_RMSE_m", ("depth", "frame_mean_RMSE")),
    ("depth_delta125", ("depth", "frame_mean_delta125")),
    ("gaussians_final_ckpt", ("final_gaussians_checkpoint",)),
    ("train_wall_s", ("stage_wall_s", "train")),
    ("train_total_time_tb_s", ("train_total_time_tb_s",)),
    ("vram_peak_nvidia_smi_train_MiB", ("vram_peak_nvidia_smi_MiB", "train")),
    ("torch_max_allocated_train_MiB", ("torch_max_allocated_MiB", "train")),
]


def get(d, path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            raise KeyError(".".join(path))
        d = d[k]
    return d


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(p):
    with open(p) as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--e0", default=f"{WS}/logs/train/E0/summary.json")
    ap.add_argument("--b0", default=f"{WP1}/logs/train/B0_A/summary.json")
    ap.add_argument("--e0-per-view", default=f"{WS}/outputs/E0/unified/per_view.json")
    ap.add_argument("--b0-per-view", default=f"{WP1}/outputs/B0_A/unified/per_view.json")
    ap.add_argument("--e0-names", default=f"{WS}/logs/train/E0/names.txt")
    ap.add_argument("--b0-names", default=f"{WP1}/logs/train/B0_A/names.txt")
    ap.add_argument("--out", default=f"{WS}/logs/train/E0/e0_vs_b0.json")
    ap.add_argument("--tol-scale", type=float, default=1.0,
                    help="multiply every frozen tolerance (only for negative controls; 1.0 = plan §4)")
    a = ap.parse_args()
    for p in (a.e0, a.b0, a.e0_per_view, a.b0_per_view):
        if not os.path.isfile(p):
            print(f"missing input {p}", file=sys.stderr)
            return 2
    if os.path.realpath(a.out).startswith(os.path.realpath(WP1) + os.sep):
        print("refusing to write under WP1 (read-only)", file=sys.stderr)
        return 2
    e0, b0 = load(a.e0), load(a.b0)
    pre = {
        "e0_all_checks_pass": e0.get("all_checks_pass") is True and not e0.get("failed_checks"),
        "b0_all_checks_pass": b0.get("all_checks_pass") is True and not b0.get("failed_checks"),
        "e0_run_name_is_E0": e0.get("run") == "E0",
        "b0_run_name_is_B0_A": b0.get("run") == "B0_A",
        "same_n_test_views": e0.get("n_test_views") == b0.get("n_test_views") == 32,
        "same_iterations": e0.get("iterations") == b0.get("iterations"),
        "same_dataparser_scale": e0.get("dataparser_scale") == b0.get("dataparser_scale"),
    }
    if os.path.isfile(a.e0_names) and os.path.isfile(a.b0_names):
        pre["same_test_names_file"] = open(a.e0_names).read().split() == open(a.b0_names).read().split()
    else:
        pre["same_test_names_file"] = False

    gated = {}
    for name, path, tol in GATED:
        ve, vb = float(get(e0, path)), float(get(b0, path))
        d = ve - vb
        t = tol * a.tol_scale
        ok = math.isfinite(d) and abs(d) <= t
        gated[name] = {"key": ".".join(path), "E0": ve, "B0": vb, "diff_E0_minus_B0": d,
                       "tol_abs": t, "pass": ok}
    record = {}
    for name, path in RECORD:
        try:
            ve, vb = get(e0, path), get(b0, path)
            record[name] = {"key": ".".join(path), "E0": ve, "B0": vb,
                            "diff_E0_minus_B0": (ve - vb) if isinstance(ve, (int, float)) and isinstance(vb, (int, float)) else None}
        except KeyError as ex:
            record[name] = {"key": ".".join(path), "error": f"missing {ex}"}

    pe, pb = load(a.e0_per_view), load(a.b0_per_view)
    (ke,), (kb,) = pe.keys(), pb.keys()
    ve, vb = pe[ke]["PSNR"], pb[kb]["PSNR"]
    pre["same_per_view_keys"] = sorted(ve) == sorted(vb) and len(ve) == 32
    if pre["same_per_view_keys"]:
        diffs = {k: ve[k] - vb[k] for k in sorted(ve)}
        vals = list(diffs.values())
        mean_pv = sum(vals) / len(vals)
        record["per_view_PSNR_diff_dB"] = {
            "min": min(vals), "max": max(vals), "mean": mean_pv,
            "argmin": min(diffs, key=diffs.get), "argmax": max(diffs, key=diffs.get),
            "mean_abs": sum(abs(v) for v in vals) / len(vals), "n": len(vals),
            "per_view": diffs,
        }
        # consistency: mean of per-view PSNR equals the unified PSNR (both runs)
        pre["per_view_mean_matches_unified_E0"] = abs(sum(ve.values()) / len(ve) - float(e0["unified_PSNR"])) < 1e-4
        pre["per_view_mean_matches_unified_B0"] = abs(sum(vb.values()) / len(vb) - float(b0["unified_PSNR"])) < 1e-4

    all_pass = all(pre.values()) and all(g["pass"] for g in gated.values())
    out = {
        "script": os.path.abspath(__file__), "plan": "wp2 EXPERIMENT_PLAN.md §4 (frozen)",
        "tol_scale": a.tol_scale,
        "inputs": {p: {"path": os.path.abspath(p), "sha256": sha(p)} for p in
                   (a.e0, a.b0, a.e0_per_view, a.b0_per_view)},
        "preconditions": pre, "gated": gated, "record_only": record,
        "failed": [k for k, v in pre.items() if not v] + [k for k, g in gated.items() if not g["pass"]],
        "all_pass": all_pass,
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1, sort_keys=False)
    for k, g in gated.items():
        print(f"{k:24s} E0={g['E0']:.6f} B0={g['B0']:.6f} diff={g['diff_E0_minus_B0']:+.6f} tol={g['tol_abs']:.4f} {'PASS' if g['pass'] else 'FAIL'}")
    if "per_view_PSNR_diff_dB" in record:
        r = record["per_view_PSNR_diff_dB"]
        print(f"per-view PSNR diff range [{r['min']:+.4f}, {r['max']:+.4f}] dB")
    print("preconditions:", "OK" if all(pre.values()) else f"FAIL {[k for k, v in pre.items() if not v]}")
    print(f"E0_VS_B0 {'PASS' if all_pass else 'FAIL'} -> {a.out}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
