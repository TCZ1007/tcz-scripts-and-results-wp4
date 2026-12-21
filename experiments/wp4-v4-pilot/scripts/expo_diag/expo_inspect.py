import json, sys
import numpy as np
D = "F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/outputs/expo_diag/"
m = json.load(open(D + "fr1_clean_k3_frozen/val_metrics.json"))
print(type(m), list(m.keys())[:20] if isinstance(m, dict) else len(m))
for k, v in (m.items() if isinstance(m, dict) else []):
    if isinstance(v, dict):
        print(k, "dict", list(v.keys())[:10])
        kk = list(v.keys())[0]
        print("   first:", kk, str(v[kk])[:300])
    elif isinstance(v, list):
        print(k, "list", len(v), str(v[0])[:300])
    else:
        print(k, str(v)[:200])
for s in ("fr1", "fr3"):
    z = np.load(D + s + "_exposure_heldout.npz", allow_pickle=False)
    print(s, z.files)
    for k in z.files:
        a = z[k]
        if a.dtype.kind in "fi":
            print("  ", k, a.shape, a.dtype, "mean %.4g sd %.4g min %.4g max %.4g" % (a.mean(), a.std(), a.min(), a.max()))
        else:
            print("  ", k, a.shape, a.dtype, str(a.ravel()[:3]))
p = json.load(open(D + "fr1_exposure_score_pkg.json"))
print(list(p.keys()))
for k, v in p.items():
    print(k, str(v)[:400])
