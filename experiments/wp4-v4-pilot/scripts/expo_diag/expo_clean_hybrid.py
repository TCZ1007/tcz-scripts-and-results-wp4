import json, numpy as np, importlib.util
spec = importlib.util.spec_from_file_location("ea", "F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/scripts/expo_diag/expo_analysis.py")
ea = importlib.util.module_from_spec(spec); spec.loader.exec_module(ea)
D, LN2 = ea.D, ea.LN2
for s, rr in ea.RUNS.items():
    fc = ea.load_run(rr["clean"] + "_frozen")
    B = json.load(open(D + s + "_brightness.json"))
    tr, views = fc["train_names"], fc["views"]
    lc = np.log([B["train"][n]["lin_mean"] for n in tr]); lv = np.log([B["val"][n]["lin_mean"] for n in views])
    t, tv = fc["t"], fc["tv"]
    li = np.interp(tv, t, lc)
    e_h = (li - lv) / LN2                       # hybrid error vs true val gain on clean (optimistic approx.)
    e_ae = (lc.mean() - lv) / LN2               # AE-only error
    gI = fc["g_I"] / LN2
    print(s, "clean val: hybrid(AE+time) err rms %.3f EV | AE-only %.3f EV | neutral (|I gain|) %.3f EV" % (np.sqrt(np.mean(e_h**2)), np.sqrt(np.mean(e_ae**2)), np.sqrt(np.mean(gI**2))))
