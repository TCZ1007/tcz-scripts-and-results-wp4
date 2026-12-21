import json, numpy as np, importlib.util
spec = importlib.util.spec_from_file_location("ea", "F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/scripts/expo_diag/expo_analysis.py")
ea = importlib.util.module_from_spec(spec); spec.loader.exec_module(ea)
D, LN2 = ea.D, ea.LN2
for s, rr in ea.RUNS.items():
    fc = ea.load_run(rr["clean"] + "_frozen"); fe = ea.load_run(rr["exp"] + "_frozen")
    B = json.load(open(D + s + "_brightness.json"))
    tr, views = fc["train_names"], fc["views"]
    lc = np.log([B["train"][n]["lin_mean"] for n in tr]); lv = np.log([B["val"][n]["lin_mean"] for n in views])
    gsets = np.stack([np.zeros(len(views)), fe["g_I"], fe["g_S"], fe["g_I-inj"]], 1)
    psets = np.stack([fe["N"], fe["p_I"], fe["p_S"], fe["p_I-inj"]], 1)
    pars = [ea.fit_view(gsets[v], psets[v]) for v in range(len(views))]
    gstar = np.array([p[2] for p in pars]); T = fe["g_I-inj"]
    xj = lc - fc["a"]; C = np.mean(xj + fe["a"])
    opt = C - (lv - gstar)          # brightness-matching gain == PSNR-optimal gain (optimistic)
    cons = C - (lv - T)             # map's per-view brightness bias not corrected (conservative)
    for nm, pr in (("optimistic", opt), ("conservative", cons)):
        est = np.mean([ea.eval_view(pars[i], pr[i]) for i in range(len(views))])
        print(s, nm, "rms vs g* %.3f EV" % np.sqrt(np.mean(((pr - gstar) / LN2) ** 2)), "est PSNR %.2f" % est, "(N %.2f, I-inj %.2f)" % (fe["N"].mean(), fe["p_I-inj"].mean()))
    # combined uncertainty: add independent 0.1 / 0.2 EV metering error to the optimistic case
    rng = np.random.default_rng(0)
    for sd in (0.1, 0.2):
        ests = []
        for rep in range(200):
            pr = opt + rng.normal(0, sd * LN2, len(views))
            ests.append(np.mean([ea.eval_view(pars[i], pr[i]) for i in range(len(views))]))
        print(s, "optimistic + %.1f EV metering noise: est PSNR %.2f" % (sd, np.mean(ests)))
