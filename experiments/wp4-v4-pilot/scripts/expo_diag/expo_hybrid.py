"""Hybrid GT-free predictor: AE-law mean (render brightness) + GP-smoothed residual in time. Zero GPU.

Render brightness is approximated: training x_j = log M(clean capture_j) - a_j(clean run);
val x_v = log M(GT_v) - g*_v (g*_v = PSNR-optimal gain of the view, fitted from the scorer's per-view PSNR).
Feasibility estimate only; a real method would meter its own neutral renders.
"""
import json
import numpy as np
import importlib.util

spec = importlib.util.spec_from_file_location("ea", "F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/scripts/expo_diag/expo_analysis.py")
ea = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ea)
D, LN2 = ea.D, ea.LN2
ELL = np.array([0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0, 13.0, 20.0])
SIG = np.array([0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5])
SN = np.array([0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4])


def gp_post(t, y, tq, ell, sig, sn):
    K = sig ** 2 * np.exp(-np.abs(t[:, None] - t[None, :]) / ell) + sn ** 2 * np.eye(len(t))
    alpha = np.linalg.solve(K, y)
    return sig ** 2 * np.exp(-np.abs(tq[:, None] - t[None, :]) / ell) @ alpha


def calib(p_hi_err, p_hi, p_lo_err, p_lo):
    """two-point MSE = m0 + k err^2 calibration; returns function err(EV) -> PSNR"""
    m_hi, m_lo = ea.mse(p_hi), ea.mse(p_lo)
    k = (m_hi - m_lo) / (p_hi_err ** 2 - p_lo_err ** 2)
    m0 = m_lo - k * p_lo_err ** 2
    return lambda e: ea.psnr(m0 + k * e ** 2)


def main():
    for s, rr in ea.RUNS.items():
        print("=" * 30, s)
        fc = ea.load_run(rr["clean"] + "_frozen")
        fe = ea.load_run(rr["exp"] + "_frozen")
        pc = ea.load_run(rr["clean"] + "_plain")
        B = json.load(open(D + s + "_brightness.json"))
        z = np.load(D + "%s_exposure_k3_pert.npz" % s, allow_pickle=False)
        name2g = dict(zip(z["train_rgb"], z["exposure__g"]))
        tr, views = fc["train_names"], fc["views"]
        inj = np.array([name2g[n] for n in tr]) * LN2           # natural log
        t, tv = fc["t"], fc["tv"]
        lc = np.log([B["train"][n]["lin_mean"] for n in tr])
        lv = np.log([B["val"][n]["lin_mean"] for n in views])
        ac, ae = fc["a"], fe["a"]
        gsets = np.stack([np.zeros(len(views)), fe["g_I"], fe["g_S"], fe["g_I-inj"]], 1)
        psets = np.stack([fe["N"], fe["p_I"], fe["p_S"], fe["p_I-inj"]], 1)
        pars = [ea.fit_view(gsets[v], psets[v]) for v in range(len(views))]
        gstar = np.array([p[2] for p in pars])
        xj = lc - ac                      # render-brightness proxy, training (gauge of clean run ~ exposure run)
        xv = lv - gstar                   # render-brightness proxy, val (uses GT; feasibility only)

        def predictors(a, label):
            C = np.mean(xj + a)
            mean_tr = C - xj
            r = a - mean_tr
            best = None
            for ell in ELL:
                for sig in SIG:
                    for sn in SN:
                        K = sig ** 2 * np.exp(-np.abs(t[:, None] - t[None, :]) / ell) + sn ** 2 * np.eye(len(t))
                        try:
                            L = np.linalg.cholesky(K)
                        except np.linalg.LinAlgError:
                            continue
                        al = np.linalg.solve(L.T, np.linalg.solve(L, r - r.mean()))
                        nll = 0.5 * (r - r.mean()) @ al + np.log(np.diag(L)).sum()
                        if best is None or nll < best[0]:
                            best = (nll, ell, sig, sn)
            _, ell, sig, sn = best
            rv = r.mean() + gp_post(t, r - r.mean(), tv, ell, sig, sn)
            rj = r.mean() + gp_post(t, r - r.mean(), t, ell, sig, sn)
            out = {"AE": C - xv, "AE+GP": C - xv + rv}
            train_hat = mean_tr + rj      # smooth native estimate at training frames
            print("  [%s] residual GP hyper: ell %.2f s, sigma %.2f, sn %.2f (EV: %.2f/%.2f)" % (label, ell, sig, sn, sig / LN2, sn / LN2))
            return out, train_hat

        # ---------------- exposure condition (GT-free predictors)
        Pe, train_hat_e = predictors(ae, "exposure")
        Pe["N"] = np.zeros(len(views))
        Pe["I"] = fe["g_I"]
        Pe["S"] = fe["g_S"]
        T = fe["g_I-inj"]
        for k in ("N", "I", "S", "AE", "AE+GP"):
            pr = Pe[k]
            est = np.mean([ea.eval_view(pars[i], pr[i]) for i in range(len(views))])
            print("  EXPOSURE %-6s rms vs g* %.3f EV | vs I-inj %.3f EV | est. PSNR %.2f" % (
                k, np.sqrt(np.mean(((pr - gstar) / LN2) ** 2)), np.sqrt(np.mean(((pr - T) / LN2) ** 2)), est))
        native_tr = ae - inj               # truth at training frames (uses injected GT; diagnosis only)
        native_tr = native_tr - native_tr.mean()
        th = train_hat_e - train_hat_e.mean()
        print("  smooth native estimate at TRAINING frames (for a re-exposure / N-compatible variant): rms err %.3f EV (neutral would be %.3f)"
              % (np.sqrt(np.mean(((th - native_tr) / LN2) ** 2)), np.std(native_tr / LN2)))
        # ---------------- clean condition
        Pc, _ = predictors(ac, "clean")
        gIc = fc["g_I"]
        # val brightness proxy for clean run uses the clean I gain instead of g* (no 4-point curve on clean)
        xv_c = lv - gIc
        Cc = np.mean(xj + ac)
        aeonly = Cc - xv_c
        print("  CLEAN rms vs I(clean): N %.3f | AE %.3f | AE+GP %.3f EV" % (
            np.sqrt(np.mean((gIc / LN2) ** 2)), np.sqrt(np.mean(((aeonly - gIc) / LN2) ** 2)),
            np.sqrt(np.mean(((Pc["AE+GP"] - (lv - gIc) + xv - gIc) / LN2) ** 2)) if False else float('nan')))
        # PSNR translation on clean: two-point calibration through N (err = rms(gIc)) and I (err ~ train-LOO time-interp error)
        print("  plain clean %.2f, frozen clean N %.2f, I %.2f" % (pc["N"].mean(), fc["N"].mean(), fc["p_I"].mean()))


if __name__ == "__main__":
    main()
