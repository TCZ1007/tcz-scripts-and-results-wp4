"""Content-based (auto-exposure-law) prediction of held-out gains, zero GPU.

Predictor family: a_hat(v) = c0 + c1 * x(v), x = log M(neutral render), M = metering function.
For training frames x_j = log M(captured_j) - a_j exactly for linear metering without clipping.
For val views the render is not stored, so x_v is approximated by log M(GT_v) - g*_v, where g*_v is the
PSNR-optimal gain of that view (fitted from the pilot scorer's per-view PSNR at four gains; uses GT pixels).
This is a feasibility estimate only.
"""
import json
import numpy as np
import importlib.util

spec = importlib.util.spec_from_file_location("ea", "F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/scripts/expo_diag/expo_analysis.py")
ea = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ea)

D = ea.D
LN2 = ea.LN2


def main():
    for s, rr in ea.RUNS.items():
        print("=" * 30, s)
        fc = ea.load_run(rr["clean"] + "_frozen")
        fe = ea.load_run(rr["exp"] + "_frozen")
        B = json.load(open(D + s + "_brightness.json"))
        z = np.load(D + "%s_exposure_k3_pert.npz" % s, allow_pickle=False)
        name2g = dict(zip(z["train_rgb"], z["exposure__g"]))
        tr = fc["train_names"]
        inj = np.array([name2g[n] for n in tr])
        views = fc["views"]
        # per-view model on the exposure run
        gsets = np.stack([np.zeros(len(views)), fe["g_I"], fe["g_S"], fe["g_I-inj"]], 1)
        psets = np.stack([fe["N"], fe["p_I"], fe["p_S"], fe["p_I-inj"]], 1)
        pars = [ea.fit_view(gsets[v], psets[v]) for v in range(len(views))]
        gstar = np.array([p[2] for p in pars])                       # nat log, exposure-run gauge
        T = fe["g_I-inj"]
        for key in ("lin_mean", "srgb_mean", "srgb_center", "srgb_median"):
            lc = np.log(np.array([B["train"][n][key] for n in tr]))       # clean captures (log)
            lp = np.log(np.array([B["train_pert"][n][key] for n in tr]))  # perturbed captures (log)
            lv = np.log(np.array([B["val"][n][key] for n in views]))      # clean val GT (log)
            # brightness variation of the captures themselves, in EV
            print("[%s] clean capture log2-brightness sd: train %.3f, val %.3f EV; perturbed train %.3f EV"
                  % (key, (lc / LN2).std(), (lv / LN2).std(), (lp / LN2).std()))
            if key != "lin_mean":
                continue
            # --- Clean condition: x_j from clean captures and clean gains; LOO on training frames
            ac = fc["a"]
            xc = lc - ac
            n = len(ac)
            err_full, err_free = [], []
            for j in range(n):
                m = np.ones(n, bool); m[j] = False
                C = lc[m].mean()
                err_full.append((C - xc[j]) - ac[j])                         # full AE (c1 = -1)
                A = np.stack([np.ones(m.sum()), xc[m]], 1)
                (c0, c1), *_ = np.linalg.lstsq(A, ac[m], rcond=None)
                err_free.append((c0 + c1 * xc[j]) - ac[j])
            err_full, err_free = np.array(err_full) / LN2, np.array(err_free) / LN2
            A = np.stack([np.ones(n), xc], 1)
            (c0c, c1c), *_ = np.linalg.lstsq(A, ac, rcond=None)
            # time interpolation LOO on clean training frames for comparison (2-neighbour linear)
            t = fc["t"]
            err_ti = []
            for j in range(1, n - 1):
                w = (t[j] - t[j - 1]) / (t[j + 1] - t[j - 1])
                err_ti.append(((1 - w) * ac[j - 1] + w * ac[j + 1]) - ac[j])
            err_ti = np.array(err_ti) / LN2
            print("  CLEAN train LOO rms error (EV): neutral %.3f | AE full (c1=-1) %.3f | AE fitted %.3f (c1=%.2f) | time interp %.3f"
                  % ((ac / LN2).std(), np.sqrt((err_full ** 2).mean()), np.sqrt((err_free ** 2).mean()), c1c, np.sqrt((err_ti ** 2).mean())))
            # --- Exposure condition: x_j from perturbed captures and exposure-run gains (GT-free)
            ae = fe["a"]
            xe = lp - ae
            unclipped = np.array([B["train_pert"][n_]["clip_frac"] for n_ in tr]) < 0.05
            for label, msk in (("all frames", np.ones(n, bool)), ("clip<5%", unclipped)):
                Ce = lp[msk].mean()
                A = np.stack([np.ones(msk.sum()), xe[msk]], 1)
                (c0e, c1e), *_ = np.linalg.lstsq(A, ae[msk], rcond=None)
                # val: x_v approximated through the GT (feasibility only)
                xv = lv - gstar
                pred_full = Ce - xv
                pred_fit = c0e + c1e * xv
                for pname, pr in (("AE full", pred_full), ("AE fitted c1=%.2f" % c1e, pred_fit)):
                    e_star = (pr - gstar) / LN2
                    e_T = (pr - T) / LN2
                    est = np.array([ea.eval_view(pars[i], pr[i]) for i in range(len(views))])
                    print("  EXPOSURE [%s] %-20s rms vs g* %.3f EV, vs I-inj %.3f EV, bias %+.3f; est. PSNR %.2f (N %.2f, I-inj %.2f, oracle %.2f)"
                          % (label, pname, np.sqrt((e_star ** 2).mean()), np.sqrt((e_T ** 2).mean()), e_star.mean(), est.mean(),
                             fe["N"].mean(), fe["p_I-inj"].mean(), np.mean([ea.eval_view(p, p[2]) for p in pars])))
            print("  neutral rms vs g* %.3f EV, vs I-inj %.3f EV" % (np.sqrt(((gstar / LN2) ** 2).mean()), np.sqrt(((T / LN2) ** 2).mean())))
            print("  perturbed train clip fraction: mean %.3f, frames with >5%% clipped: %d/%d" % (np.mean([B["train_pert"][n_]["clip_frac"] for n_ in tr]), (~unclipped).sum(), n))


if __name__ == "__main__":
    main()
