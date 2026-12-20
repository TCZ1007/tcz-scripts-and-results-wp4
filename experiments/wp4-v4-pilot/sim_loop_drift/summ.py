"""markdown tables from the out_*.json files -> tables_*.md"""
import json, sys, os
import numpy as np
from pathlib import Path
H = Path(__file__).resolve().parent
INP = ["Clean", "TransL5", "ScaleL4", "YawL4", "ScaleL4+TransL5", "YawL4+TransL5", "ScaleL5", "YawL5"]


def exp1():
    L = []
    for k in (3, 4):
        p = H / ("out_exp1_k%d.json" % k)
        if not p.exists():
            continue
        d = json.load(open(p))
        S = d["settings"]
        for sc in ("fr1", "fr3"):
            for kind in ("kabsch", "reproj"):
                L += ["", "**%s, %s edges, seed k%d** (centre RMSE cm / rotation RMS deg, unaligned, vs G)" % (sc, kind, k), "",
                      "| input | input error | " + " | ".join(S) + " |", "|---|---|" + "---|" * len(S)]
                for nm in INP:
                    r = d["rows"]["%s|k%d|%s|%s" % (sc, k, kind, nm)]
                    L.append("| %s | %.2f / %.2f | " % (nm, *r["input"]) + " | ".join("%.2f / %.2f%s" % (r[s][0], r[s][1], "" if r[s][2] == "converged" else " (%s)" % r[s][2]) for s in S) + " |")
    open(H / "tables_exp1.md", "w").write("\n".join(L) + "\n")


def med(rows, key, s, idx):
    ks = [k for k in rows if k.startswith(key + "|") and s in rows[k]]
    if not ks:
        return None
    return float(np.median([rows[k][s][idx] for k in ks]))


def exp3():
    L = []
    S = ["prior x1", "prior x4", "prior x16", "none Y0=X0", "none mean", "none first20"]
    for sc in ("fr1", "fr3"):
        for kind in ("kabsch", "reproj"):
            p = H / ("out_exp3_%s_%s_k3.json" % (sc, kind))
            if not p.exists():
                continue
            d = json.load(open(p))
            rows, info = d["rows"], d["info"]
            L += ["", "### %s, %s edges (k3) + SIMULATED loop edges" % (sc, kind), "",
                  "candidates %d; loop noise = bootstrap of the %d real gap-10 edge errors (RMS %.2f cm / %.2f deg, median %.2f cm / %.2f deg)" % (
                      info["n_candidates"], info["n_gap10"], info["gap10_error_rms_trans_cm"], info["gap10_error_rms_rot_deg"],
                      info["gap10_error_median_trans_cm"], info["gap10_error_median_rot_deg"]), "",
                  "No outliers. Unaligned centre RMSE cm / rotation RMS deg [SE(3)-aligned centre RMSE cm]; median of 3 loop draws (1 for 'all').", "",
                  "| input | loops | " + " | ".join(S) + " |", "|---|---|" + "---|" * len(S)]
            for nm in INP:
                for n in ("0", "10", "30", "100", "all"):
                    key = "%s|%s|0" % (nm, n)
                    if med(rows, key, S[0], 0) is None:
                        continue
                    L.append("| %s | %s | " % (nm, n) + " | ".join("%.2f / %.2f [%.2f]" % (med(rows, key, s, 0), med(rows, key, s, 1), med(rows, key, s, 2)) for s in S) + " |")
            # outliers
            S2 = ["prior x1", "prior x1 +trim", "prior x16", "none mean", "none mean +trim", "none first20 +trim"]
            L += ["", "With gross outliers among the loop edges (%s, %s). Unaligned centre RMSE cm; '+trim' = solve, drop loop edges with normalised residual > 3, solve again (2 rounds); "
                  "last column: kept loop edges / of which outliers for the no-prior trim (median)." % (sc, kind), "",
                  "| input | loops | outliers | " + " | ".join(S2) + " | kept / outliers kept |", "|---|---|---|" + "---|" * (len(S2) + 1)]
            for nm in ("Clean", "TransL5", "ScaleL4", "YawL4", "ScaleL5", "YawL5"):
                for n in ("10", "30", "100", "all"):
                    for f in ("0.1", "0.3"):
                        key = "%s|%s|%s" % (nm, n, f)
                        if med(rows, key, "prior x1", 0) is None:
                            continue
                        L.append("| %s | %s | %s %% | " % (nm, n, int(float(f) * 100)) + " | ".join("%.2f" % med(rows, key, s, 0) for s in S2) +
                                 " | %d / %d |" % (med(rows, key, "none mean +trim", 4), med(rows, key, "none mean +trim", 5)))
    open(H / "tables_exp3.md", "w").write("\n".join(L) + "\n")


def exp4():
    L = []
    cols = ["prior x0.25", "prior x1", "none first20", "between 20cm/10deg mean", "between 5cm/3deg mean", "between 1cm/0.5deg mean",
            "between 1cm/0.5deg first20", "Xcorr as output", "Xcorr + prior x1"]
    THR = 4.0
    for k in (3, 4):
        p = H / ("out_exp4_k%d.json" % k)
        if not p.exists():
            continue
        d = json.load(open(p))
        for sc in ("fr1", "fr3"):
            for kind in ("kabsch", "reproj"):
                L += ["", "**%s, %s edges, seed k%d** (centre RMSE cm / rotation RMS deg, unaligned)" % (sc, kind, k), "",
                      "| input | input error | " + " | ".join(cols) + " | est. scale pct / yaw deg per m | gap-1 residual ratio X : edge-only (trans / rot) | lag-1 autocorr | auto (thr %g): choice -> error |" % THR,
                      "|---|---|" + "---|" * (len(cols) + 4)]
                for nm in INP + ["RotL5", "Mixed"]:
                    r = d["%s|k%d|%s|%s" % (sc, k, kind, nm)]
                    st = r["stats"]
                    jit = st["ratio_trans"] > THR or st["ratio_rot"] > THR
                    auto = ("prior x1", r["prior x1"][:2]) if jit else ("keep X", r["input"])
                    L.append("| %s | %.2f / %.2f | " % (nm, *r["input"]) + " | ".join("%.2f / %.2f%s" % (r[c][0], r[c][1], " (max_iter)" if len(r[c]) > 2 and r[c][2] == "max_iter" else "") for c in cols) +
                             " | %.2f / %.3f | %.1f / %.1f | %.2f | %s -> %.2f / %.2f |" % (r["drift_model"]["scale_pct"], r["drift_model"]["yaw_deg_per_m"], st["ratio_trans"], st["ratio_rot"],
                                                                                 st["lag1_autocorr"], auto[0], auto[1][0], auto[1][1]))
    open(H / "tables_exp4.md", "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    exp1(); exp3(); exp4()
    print("ok")
