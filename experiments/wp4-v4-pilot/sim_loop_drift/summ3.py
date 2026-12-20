"""compact view of Experiment 3 (+3c, 3d): tables_exp3_compact.md"""
import json
import numpy as np
from pathlib import Path
H = Path(__file__).resolve().parent
INP = ["Clean", "TransL5", "ScaleL4", "YawL4", "ScaleL4+TransL5", "YawL4+TransL5", "ScaleL5", "YawL5"]
ck = json.load(open(H / "out_check_solver.json"))
c3 = json.load(open(H / "out_exp3c.json"))
L = []


def med(rows, key, s, idx=0):
    ks = [k for k in rows if k.startswith(key + "|") and s in rows[k]]
    return float(np.median([rows[k][s][idx] for k in ks])) if ks else None


for sc in ("fr1", "fr3"):
    for kind in ("kabsch", "reproj"):
        d = json.load(open(H / ("out_exp3_%s_%s_k3.json" % (sc, kind))))["rows"]
        ns = ["0", "10", "30", "100", "300", "1000", "all"]
        L += ["", "**%s, %s edges + simulated loops, no outliers** — unaligned centre RMSE (cm) as prior x1 / no prior + mean anchor / no prior + first-20 anchor; n = 300 and 1000 only for three inputs (exp3c)" % (sc, kind), "",
              "| input | input error | " + " | ".join("%s loops" % n for n in ns) + " |", "|---|---|" + "---|" * len(ns)]
        for nm in INP:
            cells = []
            for n in ns:
                if n in ("300", "1000"):
                    ks = [k for k in c3 if k.startswith("%s|%s|%s|%s|" % (sc, kind, nm, n))]
                    v = [float(np.median([c3[k][s][0] for k in ks])) for s in ("prior x1", "none mean", "none first20")] if ks else None
                else:
                    key = "%s|%s|0" % (nm, n)
                    v = [med(d, key, s) for s in ("prior x1", "none mean", "none first20")]
                    if v[0] is None:
                        v = None
                cells.append("-" if v is None else "%.2f / %.2f / %.2f" % tuple(v))
            L.append("| %s | %.2f | " % (nm, ck["input_%s_%s" % (sc, nm)][0]) + " | ".join(cells) + " |")
        # shape error
        L += ["", "SE(3)-aligned centre RMSE (cm), i.e. shape only, %s %s: prior x1 / prior x4 / no prior" % (sc, kind), "",
              "| input | input shape error | " + " | ".join("%s loops" % n for n in ("0", "10", "30", "100", "all")) + " |", "|---|---|" + "---|" * 5]
        e1 = json.load(open(H / "out_exp1b.json"))
        for nm in INP:
            cells = []
            for n in ("0", "10", "30", "100", "all"):
                key = "%s|%s|0" % (nm, n)
                cells.append("%.2f / %.2f / %.2f" % tuple(med(d, key, s, 2) for s in ("prior x1", "prior x4", "none mean")))
            sh = 0.0 if nm == "Clean" else e1["%s|%s|input_split" % (sc, nm)]["se3_aligned_cm"]
            L.append("| %s | %.2f | " % (nm, sh) + " | ".join(cells) + " |")
# sensitivity
d3 = json.load(open(H / "out_exp3d.json"))
L += ["", "**Sensitivity to the simulated loop noise (Kabsch odometry edges, no outliers)** — unaligned centre RMSE (cm): prior x1 / no prior + mean anchor / no prior + first-20 anchor [shape error of the no-prior solution]", "",
      "| scene | loop noise (RMS cm / deg) | input | 30 loops | 100 loops | all |", "|---|---|---|---|---|---|"]
for sc in ("fr1", "fr3"):
    main = json.load(open(H / ("out_exp3_%s_kabsch_k3.json" % sc)))
    for tag in ("gap3", "gap10", "gap10x2"):
        if tag == "gap10":
            info = (main["info"]["gap10_error_rms_trans_cm"], main["info"]["gap10_error_rms_rot_deg"])
        else:
            info = (d3["%s|%s|info" % (sc, tag)]["rms_trans_cm"], d3["%s|%s|info" % (sc, tag)]["rms_rot_deg"])
        for nm in ("Clean", "TransL5", "ScaleL5"):
            cells = []
            for n in ("30", "100", "all"):
                if tag == "gap10":
                    key = "%s|%s|0" % (nm, n)
                    v = [med(main["rows"], key, s) for s in ("prior x1", "none mean", "none first20")] + [med(main["rows"], key, "none mean", 2)]
                else:
                    ks = [k for k in d3 if k.startswith("%s|%s|%s|%s|" % (sc, tag, nm, n))]
                    v = [float(np.median([d3[k][s][0] for k in ks])) for s in ("prior x1", "none mean", "none first20")] + [float(np.median([d3[k]["none mean"][2] for k in ks]))]
                cells.append("%.2f / %.2f / %.2f [%.2f]" % tuple(v))
            L.append("| %s | %s: %.2f / %.2f | %s | " % (sc, {"gap3": "gap-3 errors", "gap10": "gap-10 errors (main runs)", "gap10x2": "gap-10 errors x 2"}[tag], info[0], info[1], nm) + " | ".join(cells) + " |")
open(H / "tables_exp3_compact.md", "w").write("\n".join(L) + "\n")
print("ok")
