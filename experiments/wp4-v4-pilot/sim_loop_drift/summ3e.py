import json, numpy as np
from pathlib import Path
H = Path(__file__).resolve().parent
d = json.load(open(H / "out_exp3e.json"))
ck = json.load(open(H / "out_check_solver.json"))
L = ["| scene | input | input error | loops | A (Kabsch edges + between + loops): Y0=X0 / mean / first-20 | B (between + loops only): Y0=X0 / mean / first-20 | B shape error |", "|---|---|---|---|---|---|---|"]
for sc in ("fr1", "fr3"):
    for nm in ("Clean", "ScaleL4", "YawL4", "ScaleL5", "YawL5", "TransL5"):
        for n in ("0", "10", "30", "100", "all"):
            ks = [k for k in d if k.startswith("%s|%s|%s|" % (sc, nm, n))]
            if not ks: continue
            m = lambda s, i=0: float(np.median([d[k][s][i] for k in ks]))
            L.append("| %s | %s | %.2f | %s | %.2f / %.2f / %.2f | %.2f / %.2f / %.2f | %.2f |" % (sc, nm, ck["input_%s_%s" % (sc, nm)][0], n, m("A Y0=X0"), m("A mean"), m("A first20"), m("B Y0=X0"), m("B mean"), m("B first20"), m("B mean", 2)))
open(H / "tables_exp3e.md", "w").write("\n".join(L) + "\n")
print("\n".join(L))
bad = sum(1 for k in d for s in d[k] if d[k][s][3] != "converged"); print("non-converged entries", bad, "of", sum(len(v) for v in d.values()))
