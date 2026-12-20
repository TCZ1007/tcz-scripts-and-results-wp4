"""DERIVATION check: scalar chain model.  N nodes, edges of gaps 1, 3, 10 (information 1/sigma_e^2 each), per-node prior
(1/sigma_p^2).  Linear least squares:  (L/se^2 + I/sp^2) y = A^T z/se^2 + x/sp^2.
In the eigenbasis of the Laplacian L (eigenvalue lam_k):
    y_k = h_k x_k + (1 - h_k) yedge_k,   h_k = 1 / (1 + rho lam_k),   rho = sp^2 / se^2.
"""
import json, math
import numpy as np

rng = np.random.default_rng(20261220)


def laplacian(N, gaps=(1, 3, 10), loops=()):
    L = np.zeros((N, N))
    for g in gaps:
        for i in range(N - g):
            L[i, i] += 1; L[i + g, i + g] += 1; L[i, i + g] -= 1; L[i + g, i] -= 1
    for i, j in loops:
        L[i, i] += 1; L[j, j] += 1; L[i, j] -= 1; L[j, i] -= 1
    return L


def gains(N, rho, loops=()):
    L = laplacian(N, loops=loops)
    lam, U = np.linalg.eigh(L)
    return lam, U, 1.0 / (1.0 + rho * lam), L


out = {}
N = 215
for name, rho0 in (("translation (20 cm / 5 cm)^2", 16.0), ("rotation (10 deg / 3 deg)^2", (10 / 3) ** 2)):
    rows = []
    for scale in (0.25, 1.0, 4.0, 16.0):
        rho = rho0 * scale ** 2
        lam, U, h, L = gains(N, rho)
        ramp = np.arange(N, dtype=float)                      # drift anchored at frame 0: error grows linearly with the index
        ramp0 = ramp - ramp.mean()
        H = np.linalg.inv(np.eye(N) + rho * L)                # y = H x + (I - H) yedge
        white_kept = math.sqrt((h ** 2).mean())               # RMS fraction of white jitter that passes
        ramp_kept = np.linalg.norm(H @ ramp) / np.linalg.norm(ramp)
        ramp0_kept = np.linalg.norm(H @ ramp0) / np.linalg.norm(ramp0)
        # edge-noise part: (L/se^2 + I/sp^2)^-1 A^T eps/se^2 -> variance per mode se^2 lam/(lam + 1/rho)^2 ; in units of se
        odo_rms = math.sqrt((lam / (lam + 1.0 / rho) ** 2).mean())
        k_half = int(np.argmin(np.abs(h - 0.5)))
        w_c = 1.0 / math.sqrt(rho * 110.0)
        rows.append({"prior_scale": scale, "rho": rho, "h_k0..8": h[:9].round(3).tolist(), "mode_with_gain_0.5": k_half,
                     "crossover_period_frames": 2 * math.pi / w_c, "white_jitter_rms_kept": white_kept,
                     "ramp_kept(unaligned)": ramp_kept, "zero_mean_ramp_kept": ramp0_kept, "odometry_noise_rms_in_units_of_sigma_e_true": odo_rms})
        print(name, "x%g" % scale, json.dumps(rows[-1]))
    out[name] = rows
# edge-only odometry drift without the prior (first node fixed): RMS over nodes in units of the per-edge sigma
L = laplacian(N)
Li = np.linalg.inv(L[1:, 1:])
print("edge-only, node 0 fixed: RMS error / sigma_edge_true = %.3f ; end node %.3f" % (math.sqrt(np.trace(Li) / N), math.sqrt(Li[-1, -1])))
out["edge_only_first_fixed_rms_over_sigma"] = math.sqrt(np.trace(Li) / N)
P = np.eye(N) - 1.0 / N
out["edge_only_mean_anchor_rms_over_sigma"] = math.sqrt(np.trace(P @ np.linalg.pinv(L) @ P) / N)
print("edge-only, mean anchor: RMS / sigma = %.3f" % out["edge_only_mean_anchor_rms_over_sigma"])

# ---- loop edges with the prior kept: m random loop edges between nodes > 50 apart (seed 20261220)
rows = []
for m in (0, 3, 10, 30, 100, 300):
    for scale in (1.0, 4.0, 16.0, 1e6):
        rho = 16.0 * scale ** 2
        vals = []
        for rep in range(20):
            loops = []
            while len(loops) < m:
                i, j = sorted(rng.integers(0, N, 2).tolist())
                if j - i > 50:
                    loops.append((i, j))
            L = laplacian(N, loops=loops)
            H = np.linalg.inv(np.eye(N) + rho * L)
            lam = np.linalg.eigvalsh(L)
            ramp = np.arange(N, dtype=float)
            ramp0 = ramp - ramp.mean()
            lam_, U = np.linalg.eigh(L)
            lam_ = np.clip(lam_, 0, None); mk = lam_ > 1e-9; odo = math.sqrt((lam_[mk] / (lam_[mk] + 1.0 / rho) ** 2).sum() / N)
            vals.append([np.linalg.norm(H @ ramp) / np.linalg.norm(ramp), np.linalg.norm(H @ ramp0) / np.linalg.norm(ramp0),
                         math.sqrt(np.trace(H @ H.T) / N), odo])
        v = np.median(np.array(vals), 0)
        rows.append({"m_loops": m, "prior_scale": scale, "ramp_kept": v[0], "zero_mean_ramp_kept": v[1], "white_kept": v[2], "edge_noise_rms_over_sigma": v[3]})
        print(json.dumps(rows[-1]))
out["loops_with_prior"] = rows
json.dump(out, open("out_derive.json", "w"), indent=1)
