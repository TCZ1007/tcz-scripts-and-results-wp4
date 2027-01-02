"""Do the px at revisits predict the PSNR after every validation view has been fitted to the map?  The fitted scores come from the official table final_v23.json, so Method B is the one of the report (b6) in every condition."""
import numpy as np, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import agree_px as Q
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../outputs/final_v23/final_v23.json")))["tto"]; rk = lambda x: np.argsort(np.argsort(x)).astype(float); s = sys.argv[1]; K, M = Q.matches(s); V = []
if s == "fr1": print({k: v for k, v in d[0].items() if not isinstance(v, (dict, list))})
for r in d:
    c, k, m = r["cid"], r["k"], r["config"]
    if r["scene"] != s or c not in Q.L[s]: continue
    if m in ("e1s", "e1h") and c in ("yaw4", "dtr4", "yaw5", "dtr5"): continue       # older versions of Method B under drift
    E = Q.load(s, r["run"])
    if E is None and m in ("b6", "e1h", "e1s"): E = next((x for x in (Q.load(s, f"{s}_{Q.L[s][c]}_k{k}_{q}") for q in ("b6", "e1h", "e1s")) if x), None)
    if E is None: print("no poses", c, m, k, r["run"]); continue
    V.append((m, c, k, float(np.median(Q.err(K, M["revisits"], E[0])[1])), r["after"]["psnr"]))
def rho(v): x = np.array([a[3] for a in v]); y = np.array([a[4] for a in v]); return "%d runs, %.2f" % (len(v), np.corrcoef(rk(x), rk(-y))[0, 1])
three = [v for v in V if v[0] in ("frozen", "b6", "e1h", "e1s", "ext")]; once = [v for v in three if v[0] != "ext" or v[1] == "clean"]
print({"fr1": "desk", "fr3": "office"}[s], "| Exposure Only, B, ORB-SLAM3:", rho(three), "| ORB-SLAM3 map counted once:", rho(once), "| all methods with a fitted score:", rho(V), "| methods", sorted({v[0] for v in V}))
for m in sorted({v[0] for v in V}):
    for c in Q.L[s]:
        x = [v for v in V if v[0] == m and v[1] == c]
        if x: print("   %-12s %-7s n=%d  revisits %6.2f px   PSNR after the fit %.2f   (%s)" % (m, c, len(x), np.median([a[3] for a in x]), np.median([a[4] for a in x]), " ".join("%.2f" % a[4] for a in x)))
