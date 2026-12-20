#!/usr/bin/env python3
"""WP2 scan summary (plan §7.1 "汇总"; s05 brief item 4; reused by s06/s07/s08). Deterministic, stdlib only,
read-only on all inputs; writes only the two output files (default logs/train/scan_summary.{json,csv}).

Inputs per run (E0 + every rot_* / trn_* / init_* run that has logs/train/<run>/summary.json):
  logs/train/<run>/summary.json                 (collect_run.py post output; the row values come from here)
  outputs/<run>/unified/results.json            (official 3DGS metrics.py output)    -> cross-check PSNR/SSIM/LPIPS
  logs/train/<run>/depth_metrics.json           (40_depth_metrics.py output)          -> cross-check depth aggregate
  data/conditions/<run>/noise_stats.json        (10_make_condition.py output)         -> cross-check noise + d_px
  logs/train/queue_*.tsv                        (60_queue.sh)                         -> queue wall per run (latest OK entry)
Refuses (exit 1, no output written) if any included run has all_checks_pass != true, non-empty failed_checks /
collector_errors, a name that is not a plan §6 name, condition fields that do not match the name, or any
cross-check mismatch (exact equality; the summary copies these values verbatim). Missing E0 -> exit 1.
Delta convention (plan §7.1): dPSNR_dB = PSNR(E0) - PSNR(run) (positive = worse); dSSIM = SSIM(E0) - SSIM(run);
dLPIPS = LPIPS(run) - LPIPS(E0); dDepthL1_m = L1(run) - L1(E0) (positive = worse). Differences from unrounded values.
Group stats per (family, init, level): mean / min / max / n over draws.

Usage: python scripts/81_summarize_scan.py [--ws WS] [--out-prefix logs/train/scan_summary] [--runs a,b,...]
       [--summary-override RUN=path/to/summary.json]   (negative control: substitute a tampered summary copy)
Exit 0 = written; 1 = refused (inconsistency / failed run); 2 = usage error.
"""
import argparse, csv, glob, io, json, math, os, re, sys

DEFAULT_WS = "/home/ryan/ws/vamr/wp2"
NAME_RE = re.compile(r"(init_)?(rot|trn)_([0-9]+(?:p[0-9]+)?)(deg|cm)_d([0-9])")
UNIT = {"rot": "deg", "trn": "cm"}

COLS = ["run", "family", "init", "level", "unit", "draw", "measured_rms", "measured_rms_over_nominal",
        "d_px_mean", "d_px_median", "PSNR", "SSIM", "LPIPS_VGG", "dPSNR_dB", "dSSIM", "dLPIPS",
        "depth_L1_m", "dDepthL1_m", "depth_AbsRel", "depth_RMSE_m", "depth_delta125", "valid_depth_frac_mean",
        "valid_depth_frac_min", "train_wall_s", "train_total_time_tb_s", "queue_wall_s", "queue_run_exit", "vram_peak_train_MiB",
        "torch_max_allocated_train_MiB", "gaussians_final", "all_checks_pass"]


class Refuse(Exception):
    pass


def rj(p):
    with open(p) as f:
        return json.load(f)


def parse_name(name):
    if name == "E0":
        return {"family": "zero", "level": 0.0, "draw": 0, "init": False, "unit": "none"}
    m = NAME_RE.fullmatch(name)
    if not m:
        raise Refuse("%s: not a plan §6 run name" % name)
    init, fam, ls, unit, d = m.groups()
    if unit != UNIT[fam]:
        raise Refuse("%s: unit %s does not belong to family %s" % (name, unit, fam))
    return {"family": fam, "level": float(ls.replace("p", ".")), "draw": int(d), "init": bool(init), "unit": unit}


def eq(a, b):
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return a == b


def check(run, what, a, b, errs):
    if not eq(a, b):
        errs.append("%s: %s mismatch summary=%r source=%r" % (run, what, a, b))


def queue_walls(ws):
    """run -> (wall seconds, run_exit) of its latest queue entry with make_exit=0 (TSV files in name order). run_exit is
    kept so an entry whose run failed a post check later fixed by a collect-post re-run (DECISIONS S05-1) stays visible."""
    from datetime import datetime
    out = {}
    for p in sorted(glob.glob(os.path.join(ws, "logs/train/queue_*.tsv"))):
        with open(p) as f:
            for row in csv.DictReader(f, delimiter="\t"):
                if row.get("make_exit") == "0":
                    t0 = datetime.fromisoformat(row["start_iso"]); t1 = datetime.fromisoformat(row["end_iso"])
                    out[row["run"]] = ((t1 - t0).total_seconds(), int(row["run_exit"]))
    return out


def load_run(ws, run, override, qw):
    errs = []
    nm = parse_name(run)
    sp = override.get(run, os.path.join(ws, "logs/train", run, "summary.json"))
    s = rj(sp)
    if s.get("run") != run:
        errs.append("%s: summary.run=%r" % (run, s.get("run")))
    if s.get("all_checks_pass") is not True:
        errs.append("%s: all_checks_pass=%r (refused)" % (run, s.get("all_checks_pass")))
    if s.get("failed_checks"):
        errs.append("%s: failed_checks=%r" % (run, s.get("failed_checks")))
    if s.get("collector_errors"):
        errs.append("%s: collector_errors=%r" % (run, s.get("collector_errors")))
    c = s.get("condition", {})
    check(run, "condition.family", c.get("family"), nm["family"], errs)
    check(run, "condition.draw", c.get("draw"), nm["draw"], errs)
    check(run, "condition.init_from_perturbed", bool(c.get("init_from_perturbed")), nm["init"], errs)
    if not (isinstance(c.get("level"), (int, float)) and abs(c["level"] - nm["level"]) <= 1e-9 * max(1.0, nm["level"])):
        errs.append("%s: condition.level=%r vs name %r" % (run, c.get("level"), nm["level"]))
    # official metrics
    res = rj(os.path.join(ws, "outputs", run, "unified", "results.json"))
    if len(res) != 1:
        errs.append("%s: results.json has %d method keys" % (run, len(res)))
    r = list(res.values())[0]
    for k_s, k_r in (("unified_PSNR", "PSNR"), ("unified_SSIM", "SSIM"), ("unified_LPIPS_VGG", "LPIPS")):
        check(run, k_s, s.get(k_s), r.get(k_r), errs)
    # depth metrics
    dm = rj(os.path.join(ws, "logs/train", run, "depth_metrics.json"))["aggregate"]
    sd = s.get("depth", {})
    for k in ("frame_mean_L1", "frame_mean_AbsRel", "frame_mean_RMSE", "frame_mean_delta125",
              "valid_frac_mean", "valid_frac_min"):
        check(run, "depth." + k, sd.get(k), dm.get(k), errs)
    # noise stats
    nmeas = s.get("noise_measured", {})
    nsp = os.path.join(ws, "data/conditions", run, "noise_stats.json")
    ns = rj(nsp) if os.path.exists(nsp) else None
    if ns is None:
        errs.append("%s: no noise_stats.json" % run)
    else:
        for k in ("measured_deg", "measured_cm", "measured_rms_over_nominal"):
            check(run, "noise_measured." + k, nmeas.get(k), ns.get(k), errs)
        check(run, "d_px_mean", nmeas.get("d_px", {}).get("d_px_mean"), ns.get("d_px", {}).get("d_px_mean"), errs)
        if nm["family"] != "zero":
            check(run, "noise_stats.family", ns.get("family"), nm["family"], errs)
            check(run, "noise_stats.draw", ns.get("draw"), nm["draw"], errs)
            check(run, "noise_stats.level_nominal", float(ns.get("level_nominal")), nm["level"], errs)
    if errs:
        raise Refuse("\n".join(errs))
    meas = nmeas.get("measured_deg") or nmeas.get("measured_cm") or {}
    return {
        "run": run, "family": nm["family"], "init": nm["init"], "level": nm["level"], "unit": nm["unit"],
        "draw": nm["draw"], "measured_rms": meas.get("rms"),
        "measured_rms_over_nominal": nmeas.get("measured_rms_over_nominal"),
        "d_px_mean": nmeas["d_px"]["d_px_mean"], "d_px_median": nmeas["d_px"]["d_px_median"],
        "PSNR": s["unified_PSNR"], "SSIM": s["unified_SSIM"], "LPIPS_VGG": s["unified_LPIPS_VGG"],
        "depth_L1_m": sd["frame_mean_L1"], "depth_AbsRel": sd["frame_mean_AbsRel"],
        "depth_RMSE_m": sd["frame_mean_RMSE"], "depth_delta125": sd["frame_mean_delta125"],
        "valid_depth_frac_mean": sd["valid_frac_mean"], "valid_depth_frac_min": sd["valid_frac_min"],
        "train_wall_s": s["stage_wall_s"]["train"], "train_total_time_tb_s": s.get("train_total_time_tb_s"),
        "queue_wall_s": (qw.get(run) or (None, None))[0], "queue_run_exit": (qw.get(run) or (None, None))[1], "vram_peak_train_MiB": s["vram_peak_nvidia_smi_MiB"]["train"],
        "torch_max_allocated_train_MiB": s["torch_max_allocated_MiB"]["train"],
        "gaussians_final": s["final_gaussians_checkpoint"], "all_checks_pass": True,
        "_summary_path": os.path.relpath(sp, ws),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", default=DEFAULT_WS)
    ap.add_argument("--out-prefix", default="logs/train/scan_summary")
    ap.add_argument("--runs", default="", help="comma list; default = E0 + all rot_/trn_/init_ runs with a summary.json")
    ap.add_argument("--summary-override", action="append", default=[], metavar="RUN=PATH")
    a = ap.parse_args()
    ws = a.ws
    override = {}
    for o in a.summary_override:
        if "=" not in o:
            print("bad --summary-override %r" % o, file=sys.stderr); return 2
        k, v = o.split("=", 1); override[k] = os.path.abspath(v)
    if a.runs:
        runs = [r for r in a.runs.split(",") if r]
    else:
        runs = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ws, "logs/train/*/summary.json")))
        runs = [r for r in runs if r == "E0" or NAME_RE.fullmatch(r)]
    if "E0" not in runs:
        runs = ["E0"] + runs
    qw = queue_walls(ws)
    try:
        rows = {r: load_run(ws, r, override, qw) for r in runs}
    except Refuse as e:
        print("REFUSED:\n" + str(e), file=sys.stderr); return 1
    except (OSError, KeyError, ValueError) as e:
        print("REFUSED (missing/invalid input): %r" % (e,), file=sys.stderr); return 1
    e0 = rows["E0"]
    for r in rows.values():
        r["dPSNR_dB"] = e0["PSNR"] - r["PSNR"]
        r["dSSIM"] = e0["SSIM"] - r["SSIM"]
        r["dLPIPS"] = r["LPIPS_VGG"] - e0["LPIPS_VGG"]
        r["dDepthL1_m"] = r["depth_L1_m"] - e0["depth_L1_m"]
    order = sorted(rows.values(), key=lambda r: ({"zero": 0, "rot": 1, "trn": 2}[r["family"]], r["init"], r["level"], r["draw"]))
    groups = {}
    for r in order:
        if r["family"] == "zero":
            continue
        groups.setdefault((r["family"], r["init"], r["level"]), []).append(r)
    gstats = []
    for (fam, init, lev), rs in groups.items():
        g = {"family": fam, "init": init, "level": lev, "unit": UNIT[fam], "n": len(rs),
             "draws": [r["draw"] for r in rs], "runs": [r["run"] for r in rs]}
        for k in ("dPSNR_dB", "PSNR", "SSIM", "dSSIM", "LPIPS_VGG", "depth_L1_m", "dDepthL1_m",
                  "valid_depth_frac_mean", "d_px_mean", "gaussians_final", "train_wall_s"):
            v = [r[k] for r in rs]
            g[k] = {"mean": sum(v) / len(v), "min": min(v), "max": max(v)}
        gstats.append(g)
    out = {
        "generator": "scripts/81_summarize_scan.py",
        "definitions": {
            "dPSNR_dB": "PSNR(E0) - PSNR(run), positive = worse", "dSSIM": "SSIM(E0) - SSIM(run)",
            "dLPIPS": "LPIPS(run) - LPIPS(E0)", "dDepthL1_m": "depth_L1(run) - depth_L1(E0), positive = worse",
            "PSNR/SSIM/LPIPS_VGG": "unified evaluation (official 3DGS metrics.py), 32 test views",
            "depth_*": "frame means vs Xtion sensor depth (consistency, not ground-truth geometry)",
            "measured_rms": "measured RMS of the per-frame perturbation magnitude (deg or cm)",
            "queue_wall_s": "wall time (make + run) of the run's latest 60_queue.sh entry with make_exit 0; queue_run_exit = that entry's run_exit (1 = the run was stopped by a check later fixed by a collect-post re-run, see DECISIONS S05-1; all_checks_pass is from the current summary.json)",
            "groups": "per (family, init, level): mean / min / max over draws, n = number of draws"},
        "n_runs": len(order),
        "runs": [{k: r[k] for k in COLS + ["_summary_path"]} for r in order],
        "groups": gstats,
    }
    prefix = os.path.join(ws, a.out_prefix)
    js = json.dumps(out, indent=1, sort_keys=False) + "\n"
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLS)
    for r in order:
        w.writerow([repr(r[k]) if isinstance(r[k], float) else r[k] for k in COLS])
    with open(prefix + ".json", "w") as f:
        f.write(js)
    with open(prefix + ".csv", "w") as f:
        f.write(buf.getvalue())
    print("wrote %s.{json,csv}: %d runs, %d groups" % (prefix, len(order), len(gstats)))
    for r in order:
        print("%-18s dPSNR %+7.3f dB  PSNR %.3f  depthL1 %.4f m  d_px %.2f" % (r["run"], r["dPSNR_dB"], r["PSNR"], r["depth_L1_m"], r["d_px_mean"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
