"""Zero-GPU diagnostics on the k3 pilot (already scored) Frozen / plain runs.

Reads per-view metrics written by the pilot scorer (val only), the learned per-image log gains,
and the injected gains (pert.npz; evaluation-side truth, used only for diagnosis).
"""
import json
import numpy as np

D = "F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/outputs/expo_diag/"
LN2 = np.log(2.0)
RUNS = {
    "fr1": {"clean": "fr1_clean_k3", "exp": "fr1_exposure_1p27ev_k3"},
    "fr3": {"clean": "fr3_clean_k3", "exp": "fr3_exposure_1p19ev_k3"},
}


def load_run(name):
    m = json.load(open(D + name + "/val_metrics.json"))
    views = m["views"]
    U = m["branches"]["U"]
    out = {"views": views,
           "N": np.array([U[v]["psnr"] for v in views]),
           "N_ssim": np.array([U[v]["ssim"] for v in views]),
           "N_lpips": np.array([U[v]["lpips"] for v in views])}
    try:
        ex = json.load(open(D + name + "/val_metrics_extra_exposure.json"))
    except Exception:
        ex = None
    if ex is not None and "gain_info" in ex and "train_log_gain" in ex["gain_info"]:
        gi = ex["gain_info"]
        out["train_names"] = gi["train_names"]
        out["a"] = np.array(gi["train_log_gain"], float)          # natural log
        out["t"] = np.array(gi["train_timestamps"], float)
        out["tv"] = np.array(gi["view_timestamps"], float)
        out["S_choice"] = gi["S_choice"]
        out["S_loo"] = gi.get("S_loo_mse")
        out["dt"] = gi["median_interval_s"]
        rows = ex["rows"]
        assert list(ex["views"]) == list(views)
        for key in ("I", "S", "I-inj"):
            out["g_" + key] = np.array([rows[v][key]["log_gain"] for v in views], float)
            out["p_" + key] = np.array([rows[v][key]["psnr"] for v in views], float)
    return out


def mse(p):
    return 10.0 ** (-np.asarray(p) / 10.0)


def psnr(m):
    return -10.0 * np.log10(m)


def acf(x, lags):
    x = x - x.mean()
    v = (x * x).mean()
    return [float((x[:-L] * x[L:]).mean() / v) for L in lags]


def lowpass(y, t, h):
    """Gaussian Nadaraya-Watson smoother of y over time t with bandwidth h (s), including the point itself."""
    W = np.exp(-0.5 * ((t[:, None] - t[None, :]) / h) ** 2)
    return (W @ y) / W.sum(1)


# ------------------------------------------------------------------ GP with OU kernel + white noise
def gp_fit_predict(t, y, tq, ell_grid, sig_grid, sn_grid):
    """Type-II ML over a grid; constant mean = sample mean. Returns prediction at tq and chosen hyperparameters."""
    mu = y.mean()
    yc = y - mu
    dT = np.abs(t[:, None] - t[None, :])
    best = None
    for ell in ell_grid:
        Kc = np.exp(-dT / ell)
        for sig in sig_grid:
            for sn in sn_grid:
                K = sig ** 2 * Kc + sn ** 2 * np.eye(len(t))
                try:
                    L = np.linalg.cholesky(K)
                except np.linalg.LinAlgError:
                    continue
                alpha = np.linalg.solve(L.T, np.linalg.solve(L, yc))
                nll = 0.5 * yc @ alpha + np.log(np.diag(L)).sum()
                if best is None or nll < best[0]:
                    best = (nll, ell, sig, sn, alpha)
    nll, ell, sig, sn, alpha = best
    Kq = sig ** 2 * np.exp(-np.abs(tq[:, None] - t[None, :]) / ell)
    return mu + Kq @ alpha, {"ell_s": ell, "sigma_ev": sig, "sn_ev": sn, "nll": nll}


def gp_predict_fixed(t, y, tq, ell, sig, sn):
    mu = y.mean()
    K = sig ** 2 * np.exp(-np.abs(t[:, None] - t[None, :]) / ell) + sn ** 2 * np.eye(len(t))
    alpha = np.linalg.solve(K, y - mu)
    Kq = sig ** 2 * np.exp(-np.abs(tq[:, None] - t[None, :]) / ell)
    return mu + Kq @ alpha


# ------------------------------------------------------------------ per-view MSE-vs-gain model
GAMMA = 2.2


def fit_view(gs, ps, exclude=None):
    """MSE(g) = m0 + K * (exp((g - g*)/GAMMA) - 1)^2 ; g in natural-log gain units.
    Grid over g*, linear LS for (m0, K) with K >= 0, m0 >= 0."""
    gs = np.asarray(gs, float)
    ms = mse(ps)
    idx = [i for i in range(len(gs)) if i != exclude]
    g, m = gs[idx], ms[idx]
    best = None
    for gstar in np.linspace(-2.5, 2.5, 2001):
        f = (np.exp((g - gstar) / GAMMA) - 1.0) ** 2
        A = np.stack([np.ones_like(f), f], 1)
        sol, *_ = np.linalg.lstsq(A, m, rcond=None)
        m0, K = sol
        if K < 0 or m0 < 0:
            continue
        r = ((A @ sol - m) ** 2).sum()
        if best is None or r < best[0]:
            best = (r, m0, K, gstar)
    return best[1:]


def eval_view(par, g):
    m0, K, gstar = par
    return psnr(m0 + K * (np.exp((g - gstar) / GAMMA) - 1.0) ** 2)


def main():
    res = {}
    for s, rr in RUNS.items():
        print("=" * 30, s)
        fc = load_run(rr["clean"] + "_frozen")
        fe = load_run(rr["exp"] + "_frozen")
        pc = load_run(rr["clean"] + "_plain")
        pe = load_run(rr["exp"] + "_plain")
        z = np.load(D + "%s_exposure_k3_pert.npz" % s, allow_pickle=False)
        name2g = dict(zip(z["train_rgb"], z["exposure__g"]))
        inj = np.array([name2g[n] for n in fe["train_names"]])          # log2 (EV)
        order = np.argsort(fc["t"])
        assert np.all(np.diff(fc["t"]) > 0) and np.all(fc["t"] == fe["t"])
        dt = fc["dt"]
        print("train frames %d, val %d, median train interval %.4f s, span %.1f s" % (len(fc["t"]), len(fc["tv"]), dt, fc["t"][-1] - fc["t"][0]))

        # ---------------- A. native AE from the clean Frozen gains
        ac = fc["a"] / LN2
        r1 = acf(ac, [1, 2, 3, 5, 10, 20])
        ell_steps = -1.0 / np.log(r1[0]) if 0 < r1[0] < 1 else float("nan")
        print("A clean learned gain: sd %.3f EV, mean %+.4f; acf lags 1,2,3,5,10,20 = %s; ell %.1f steps = %.2f s"
              % (ac.std(), ac.mean(), ["%.2f" % x for x in r1], ell_steps, ell_steps * dt))
        d1 = np.diff(ac)
        print("  first-difference sd %.3f EV; max |diff| %.3f EV" % (d1.std(), np.abs(d1).max()))
        gIc = fc["g_I"] / LN2
        print("  val-view interpolated native gain (I on clean): sd %.3f EV, mean %+.3f, max|.| %.3f" % (gIc.std(), gIc.mean(), np.abs(gIc).max()))

        # ---------------- B. exposure run: learned vs injected
        ae = fe["a"] / LN2
        A = np.stack([inj, np.ones_like(inj)], 1)
        (slope, icpt), *_ = np.linalg.lstsq(A, ae, rcond=None)
        resid = ae - inj                       # native + gauge + estimation error (EV)
        c = np.corrcoef(ae, inj)[0, 1]
        cn = np.corrcoef(resid, ac)[0, 1]
        est = resid - ac - (resid - ac).mean()
        print("B exposure learned gain: sd %.3f EV; injected sd %.3f, mean %+.3f, min %.2f max %.2f" % (ae.std(), inj.std(), inj.mean(), inj.min(), inj.max()))
        print("  corr(learned, injected) %.4f, OLS slope %.3f; learned - injected: sd %.3f EV, corr with clean native %.3f; residual after removing clean native: sd %.3f EV"
              % (c, slope, resid.std(), cn, est.std()))
        # robust: excluding the strongest |inj| (clipping)
        big = np.abs(inj) > 2.0
        print("  frames with |inj|>2 EV: %d; est-err sd on them %.3f vs others %.3f" % (big.sum(), est[big].std() if big.sum() > 1 else float('nan'), est[~big].std()))

        # ---------------- C. GT-free predictors at val times (EV), vs truth proxy I-inj
        T = fe["g_I-inj"] / LN2
        P = {"N (0)": np.zeros_like(T), "I": fe["g_I"] / LN2, "S": fe["g_S"] / LN2}
        ell_grid = np.array([0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0, 13.0, 20.0])
        sig_grid = np.array([0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.8])
        sn_grid = np.array([0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.1, 1.2, 1.3, 1.4, 1.6])
        gp_e, hp_e = gp_fit_predict(fe["t"], ae, fe["tv"], ell_grid, sig_grid, sn_grid)
        P["GP (ML, GT-free)"] = gp_e
        # oracle hyperparameters: native from clean fit, noise = true injected sd
        gp_c_pred, hp_c = gp_fit_predict(fc["t"], ac, fc["tv"], ell_grid, sig_grid, sn_grid)
        P["GP (hyper from clean + true noise sd)"] = gp_predict_fixed(fe["t"], ae, fe["tv"], hp_c["ell_s"], hp_c["sigma_ev"], inj.std())
        print("C GP on clean gains: %s ; GP on exposure gains: %s" % ({k: round(v, 3) for k, v in hp_c.items() if k != 'nll'}, {k: round(v, 3) for k, v in hp_e.items() if k != 'nll'}))
        print("  truth proxy T = I-inj gain: sd %.3f EV, mean %+.3f; corr(T, clean-run I gain) %.3f; rms(T - gIc - meanoffset) %.3f"
              % (T.std(), T.mean(), np.corrcoef(T, gIc)[0, 1], np.std(T - gIc)))
        for k, v in P.items():
            e = v - T
            print("  predictor %-40s rms err %.3f EV (bias %+.3f)" % (k, np.sqrt((e ** 2).mean()), e.mean()))
        # same on clean: GP vs I on clean
        e = gp_c_pred - gIc
        print("  clean: GP(clean) vs I(clean) rms diff %.3f EV; N(0) vs I(clean) rms %.3f EV" % (np.sqrt((e ** 2).mean()), np.sqrt((gIc ** 2).mean())))

        # ---------------- D. per-view MSE model on the exposure Frozen run (4 gains per view)
        gsets = np.stack([np.zeros_like(T), fe["g_I"], fe["g_S"], fe["g_I-inj"]], 1)      # natural log
        psets = np.stack([fe["N"], fe["p_I"], fe["p_S"], fe["p_I-inj"]], 1)
        pars = [fit_view(gsets[v], psets[v]) for v in range(len(T))]
        fitted = np.array([[eval_view(pars[v], gsets[v, j]) for j in range(4)] for v in range(len(T))])
        print("D per-view fit: mean |fit - actual| per point (N, I, S, I-inj) = %s" % np.round(np.abs(fitted - psets).mean(0), 3))
        # leave-one-out check where the left-out point is distinct
        for j, nm in enumerate(["N", "I", "S", "I-inj"]):
            pred = []
            for v in range(len(T)):
                others = [i for i in range(4) if i != j]
                if len(set(np.round(gsets[v, others], 6))) < 3:
                    pred.append(np.nan)
                    continue
                par = fit_view(gsets[v], psets[v], exclude=j)
                pred.append(eval_view(par, gsets[v, j]))
            pred = np.array(pred)
            ok = np.isfinite(pred)
            if ok.sum():
                print("  LOO predict %-5s: n=%d mean pred %.2f vs actual %.2f (mean abs err %.2f dB)" % (nm, ok.sum(), pred[ok].mean(), psets[ok, j].mean(), np.abs(pred[ok] - psets[ok, j]).mean()))
        gstar = np.array([p[2] for p in pars]) / LN2
        print("  fitted per-view optimum g* (EV): sd %.3f, mean %+.3f; corr with T %.3f; rms(g*-T) %.3f" % (gstar.std(), gstar.mean(), np.corrcoef(gstar, T)[0, 1], np.sqrt(((gstar - T) ** 2).mean())))
        for k, v in P.items():
            est_p = np.array([eval_view(pars[i], v[i] * LN2) for i in range(len(T))])
            print("  est. mean PSNR with predictor %-40s %.2f dB" % (k, est_p.mean()))
        best_p = np.array([eval_view(pars[i], pars[i][2]) for i in range(len(T))])
        print("  est. mean PSNR at per-view optimum (oracle, uses GT pixels): %.2f" % best_p.mean())
        print("  actual: N %.2f, I %.2f, S %.2f, I-inj %.2f; plain-exposure N %.2f; plain-clean N %.2f; frozen-clean N %.2f I %.2f"
              % (fe["N"].mean(), fe["p_I"].mean(), fe["p_S"].mean(), fe["p_I-inj"].mean(), pe["N"].mean(), pc["N"].mean(), fc["N"].mean(), fc["p_I"].mean()))

        # ---------------- E. mechanism: does plain track val brightness?
        benefit = fc["p_I"] - fc["N"]                 # how much a correct gain helps the Frozen map on this view
        adv = pc["N"] - fc["N"]                        # plain's advantage over Frozen N on this view
        print("E clean per view: corr(plain N - frozen N, frozen I - frozen N) = %.3f; corr(adv, |gI|) = %.3f; mean adv %.2f, mean benefit %.2f; plain N - frozen I: mean %+.2f sd %.2f"
              % (np.corrcoef(adv, benefit)[0, 1], np.corrcoef(adv, np.abs(gIc))[0, 1], adv.mean(), benefit.mean(), (pc["N"] - fc["p_I"]).mean(), (pc["N"] - fc["p_I"]).std()))
        print("  metrics (mean over views) clean plain/frozenN: SSIM %.4f/%.4f LPIPS %.4f/%.4f ; exposure plain/frozenN: SSIM %.4f/%.4f LPIPS %.4f/%.4f"
              % (pc["N_ssim"].mean(), fc["N_ssim"].mean(), pc["N_lpips"].mean(), fc["N_lpips"].mean(), pe["N_ssim"].mean(), fe["N_ssim"].mean(), pe["N_lpips"].mean(), fe["N_lpips"].mean()))
        wins_e = (fe["N"] > pe["N"]).sum()
        wins_c = (fc["N"] > pc["N"]).sum()
        print("  per-view wins frozenN over plain: exposure %d/%d, clean %d/%d" % (wins_e, len(T), wins_c, len(T)))

        # ---------------- F. high-pass gain idea: leak of injected low-pass vs native high-pass
        t = fc["t"]
        for hmult in (2, 4, 8, 16, 32):
            h = hmult * dt
            lp_inj = lowpass(inj, t, h)
            lp_nat = lowpass(ac, t, h)
            hp_nat = ac - lp_nat
            print("F h=%2dx (%.2f s): lowpass(injected) sd %.3f EV | native: lowpass sd %.3f, highpass sd %.3f | combined error proxy sqrt(hp_nat^2+lp_inj^2) %.3f"
                  % (hmult, h, lp_inj.std(), lp_nat.std(), hp_nat.std(), np.sqrt(hp_nat.var() + lp_inj.var())))
        res[s] = {"hp_c": hp_c, "hp_e": hp_e}
    return res


if __name__ == "__main__":
    main()
