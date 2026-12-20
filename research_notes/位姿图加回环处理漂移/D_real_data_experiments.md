# D — Real-data experiments: does the per-camera prior toward the input hinder drift correction, and what would loop-closure edges buy (VAMR Robust pose graph, TUM fr1/desk and fr3/long_office_household)

Conventions used throughout (2026-12-20):

- **[DERIVATION]** = algebra on a linear chain model, checked numerically; **[REAL]** = solved on this project's real edges (SIFT + depth, gaps 1/3/10) and real inputs; **[SIMULATED]** = loop-closure edges that were generated from the reference poses plus bootstrapped noise because the RGB images are not available locally. Nothing labelled [SIMULATED] is a measurement of a real loop-closure front end.
- Reference G (TUM motion capture) is used only to **score** and, in Experiment 2/3, as an **analysis tool** (co-visibility, simulated loop edges). No method variant reads G.
- Metrics: unaligned camera-centre RMSE (cm) and rotation RMS (deg) of the 215 (fr1) / 186 (fr3) training cameras against G, the same definition as `exp1_math.unaligned_metrics`; where given in square brackets, the centre RMSE after one rigid SE(3) alignment to G (shape error only).
- Everything (scripts, logs, JSON outputs, table files) is in `F:\Temp\claude\s\174793706671\scratchpad\loopdrift_D\`. That folder is a session scratchpad and can be cleaned on reboot; the essential code and all result tables are therefore quoted in this file.
- Seeds: edge RANSAC = the project's own streams (seed k3, check with k4); Translation L5 input = pulled cells `fr1_pose_trans_7p46cm_k3` / `fr3_pose_trans_12p6cm_k3` (k4 for the check); drift inputs are deterministic; simulated loops: `np.random.default_rng([20261220, scene_id (1|3), draw (0|1|2), n_loops (0 for "all"), outlier percent])`.
- Input names: Clean (X = G); TransL5 (zero-mean per-frame translation noise, 7.50 cm fr1 k3 / 12.54 cm fr3 k3); ScaleL4 (fr1 1.62 %, fr3 1.15 %), YawL4 (fr1 0.165 deg/m, fr3 0.0981 deg/m); ScaleL5 (7.21 % / 5.1 %), YawL5 (0.683 / 0.406 deg/m) added by me to see the regime where drift is larger than the odometry error; ScaleL4+TransL5 and YawL4+TransL5 = drift plus the pulled Translation-L5 offsets (world frame); RotL5 and Mixed (pulled cells) only in Experiment 4.
- Edge sets: "kabsch" = the edges Robust uses today (recomputed, identical to the stored `edges_solve.npz`); "reproj" = each Kabsch edge refined by the symmetric reprojection error (function `refine_reproj` of `s00_diag.py`).

## 1. Derivation: which part of the output follows the edges and which follows the prior (chain with gaps 1, 3, 10, per-node prior, N ≈ 200, Huber)

### Takeaway
The current graph is a complementary filter: the output equals the input at low frequency along the trajectory and the edge solution at high frequency, with the crossover at a period of about 264 frames (longer than the 186–215-frame sequences), so only the constant and the first two or three slowest shape modes follow the prior. Zero-mean per-frame jitter is spread evenly over all ~200 modes and is cut to about 9–10 % of its RMS; smooth drift lives in exactly the modes the prior keeps (72–100 % retained), and its mean offset is in the gauge mode that no relative edge — odometry or loop — can ever see.

### Cited Findings

**Model [DERIVATION].** Linearise around the truth and treat each of the 6 degrees of freedom separately (assumption A1: small errors, lever-arm coupling between rotation and translation ignored). Let δy_i be the output error of camera i, δx_i the input error, edge k = (i→j) measure δy_j − δy_i with noise ε_k, all edges with the same assumed σ_e (5 cm / 3°), prior with σ_p (20 cm / 10°). With A the edge incidence matrix and L = AᵀA the graph Laplacian the cost is

    J = (1/σ_e²) |A δy − ε|² + (1/σ_p²) |δy − δx|²
    ⇒ (L + I/ρ) δy = Aᵀε + δx/ρ,      ρ = σ_p² / σ_e²  (= 16 for translation, 11.1 for rotation)

In the eigenbasis of L (L u_k = λ_k u_k, λ_0 = 0 is the constant = gauge mode):

    δy_k = h_k · δx_k + (1 − h_k) · δy_k^edge ,     h_k = 1 / (1 + ρ λ_k),     Var(δy_k^edge) = σ_true² / λ_k

δy^edge is the error of the edge-only (odometry) solution, a random walk whose variance grows as 1/λ_k toward low frequency. For a chain with gaps g ∈ {1, 3, 10}: λ(ω) = Σ_g 2(1 − cos gω) ≈ (1 + 9 + 100) ω² = 110 ω² for small ω, with ω_k = πk/N. The prior and the edges share a mode equally (h = ½) at ω_c = 1/√(110 ρ) = 0.0238 rad/frame, a period of 264 frames (ρ = 16). — source: algebra above; numbers from [derive.py → out_derive.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_derive.json) and [huber_check.py → out_huber_check.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_huber_check.json)

- [DERIVATION] Prior gain h_k of the slowest modes, N = 215, ρ = 16: k = 0…5 → 1.000, 0.727, 0.401, 0.231, 0.146, 0.101 (N = 186: 1.000, 0.666, 0.335, 0.185, 0.115, 0.079; rotation ρ = 11.1, N = 215: 1.000, 0.793, 0.491, 0.302, 0.198, 0.139). — [out_huber_check.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_huber_check.json)
- [DERIVATION] Effect of the prior scale (σ_p × s, ρ = 16 s², N = 215):

| prior σ × | ρ | crossover period (frames) | h_1, h_2, h_3 | white jitter kept (RMS) | ramp anchored at frame 0 kept (RMS, unaligned) | zero-mean part of the ramp kept | edge-noise part, RMS / σ_true |
|---|---|---|---|---|---|---|---|
| 0.25 | 1 | 66 | 0.977, 0.915, 0.828 | 0.225 | 0.994 | 0.975 | 0.36 |
| 1 (current) | 16 | 264 | 0.727, 0.401, 0.231 | 0.092 | 0.938 | 0.722 | 0.50 |
| 4 | 256 | 1054 | 0.143, 0.040, 0.018 | 0.069 | 0.868 | 0.142 | 0.66 |
| 16 | 4096 | 4218 | 0.010, 0.003, 0.001 | 0.068 | 0.865 | 0.010 | 0.70 |
| no prior, mean anchor | ∞ | – | 0 | 0.068 (= 1/√N) | 0.865 | 0 | 0.70 |
| no prior, node 0 fixed | ∞ | – | 0 | 1 (node 0's own error moves everything) | 0 if node 0 is exact | 0 | 1.21 |

  — [out_derive.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_derive.json) (script `derive.py`, quoted in §1 "Code")
- [DERIVATION] Why jitter goes and drift stays: white jitter has the same variance in every one of the N modes, so the fraction of its RMS that survives is √(mean_k h_k²) = 0.092 (N = 215) / 0.094 (N = 186); a ramp (error growing with the frame index, the 1-D picture of scale or yaw drift anchored at frame 0) has 86.6 % of its RMS in the constant mode (h_0 = 1, untouched by every relative measurement) and the rest almost entirely in k = 1, 2 (h = 0.73, 0.40). — [out_derive.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_derive.json)
- [REAL] The real graph behaves as the chain model predicts. Gain measured as |Y(X) − Y(G)| / |X − G| over camera centres, Kabsch edges k3 (script `exp1b.py`):

| prior σ × | chain model: white / ramp | fr1 TransL5 | fr1 ScaleL4 | fr1 YawL4 | fr3 TransL5 | fr3 ScaleL4 | fr3 YawL4 |
|---|---|---|---|---|---|---|---|
| 0.25 | 0.225 / 0.994 | 0.257 | 0.967 | 1.001 | 0.208 | 0.980 | 1.000 |
| 1 | 0.092 / 0.938 | 0.098 | 0.854 | 1.002 | 0.108 | 0.895 | 1.000 |
| 4 | 0.069 / 0.868 | 0.063 | 0.783 | 0.948 | 0.074 | 0.790 | 0.983 |
| 16 | 0.068 / 0.865 | 0.057 | 0.779 | 0.889 | 0.064 | 0.754 | 0.889 |

  (ScaleL5 / YawL5 give the same gains as L4 to three digits: the map is linear.) — [out_exp1b.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp1b.json)
- [REAL] Check of the jitter prediction: 7.50 cm × 0.098 = 0.73 cm, √(2.41² + 0.73²) = 2.52 cm vs measured 2.47 cm (fr1 k3); 12.54 cm × 0.108 = 1.35 cm, √(1.81² + 1.35²) = 2.26 cm vs measured 2.20 cm (fr3 k3). — [out_exp1b.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp1b.json), [out_exp1_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp1_k3.json)
- [REAL] Huber is almost never active at the current solution, so the linear analysis applies: with prior × 1, 0.7–1.1 % of all edges and 2.8–6.6 % of the gap-10 edges have a normalised residual above 1; no prior term does, except 3.8 % of them for fr3 TransL5. Median normalised residual: edges 0.19–0.25, priors 0.10–0.56. The assumed edge σ (5 cm / 3°) is therefore about five times the actual residual level, and only the ratio ρ matters. — [out_huber_check.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_huber_check.json)
- [REAL] How much of each drift input's error is a rigid offset (gauge) and how much is shape — centre RMSE unaligned → after one SE(3) alignment to G: fr1 ScaleL4 2.25 → 1.41 cm, YawL4 1.39 → 0.73, ScaleL5 10.00 → 6.28, YawL5 5.72 → 3.03; fr3 ScaleL4 3.58 → 2.38, YawL4 4.82 → 2.44, ScaleL5 15.88 → 10.54, YawL5 20.19 → 10.15; TransL5 7.50 → 7.47 (fr1), 12.54 → 12.51 (fr3). So 56–75 % of the drift inputs' squared error (fr1 ScaleL4: 1 − 1.41²/2.25² = 61 %; fr3 ScaleL4: 56 %; fr3 YawL4: 74 %) is a rigid offset relative to the mean, against under 1 % for jitter. — [out_exp1b.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp1b.json)
- [DERIVATION] Prediction for loop closures with the prior kept. A loop edge adds (e_i − e_j)(e_i − e_j)ᵀ to L: it raises λ of the slow modes (never of the constant mode). Chain model, N = 215, m loop edges between random nodes more than 50 apart (median of 20 draws, rng 20261220):

| loops m | zero-mean ramp kept, prior × 1 | × 4 | × 16 | edge-noise part RMS / σ_true, prior × 1 | no prior, mean anchor |
|---|---|---|---|---|---|
| 0 | 0.722 | 0.142 | 0.010 | 0.50 | 0.70 |
| 3 | 0.538 | 0.071 | 0.005 | 0.50 | 0.61 |
| 10 | 0.338 | 0.031 | 0.002 | 0.49 | 0.54 |
| 30 | 0.167 | 0.012 | 0.001 | 0.47 | 0.49 |
| 100 | 0.055 | 0.004 | 0.000 | 0.43 | 0.44 |
| 300 | 0.018 | 0.001 | 0.000 | 0.37 | 0.37 |

  In every row the constant part of the ramp (86.6 % of its RMS) is kept in full. Prediction: with prior × 1 a few loop edges are out-voted (54 % of the drift shape still kept with 3 loops, 34 % with 10); about 30–100 spread-out loop edges, or a prior weakened by × 4, are needed before the shape follows the loops; and the rigid-offset part of the drift is decided by the anchor alone. — [out_derive.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_derive.json)
- Cross-check with the literature: the pose-graph error "is invariant under a rigid transformation of all the poses", which leaves the linear system "under determined", and the common remedy is "to constrain one of the increments Δx_k to be zero … we fix the first node" — i.e. the standard gauge anchor is one fixed pose, not a prior on every pose. — [Grisetti, Kümmerle, Stachniss, Burgard 2010, "A Tutorial on Graph-Based SLAM", §IV-B/Algorithm 1](https://www.ipb.uni-bonn.de/wp-content/papercite-data/pdf/grisetti10titsmag.pdf)
- The same tutorial credits Lu and Milios with being "the first to refine a map by globally optimizing the system of equations to reduce the error introduced by constraints" (network of relative pose constraints, no absolute prior per pose). — [Grisetti et al. 2010, related work](https://www.ipb.uni-bonn.de/wp-content/papercite-data/pdf/grisetti10titsmag.pdf); original: [Lu & Milios 1997, Autonomous Robots 4:333–349](https://doi.org/10.1023/A:1008854305733) (original not fetched; described via the tutorial)

#### Code (essential parts; `derive.py`)

```python
def laplacian(N, gaps=(1, 3, 10), loops=()):
    L = np.zeros((N, N))
    for g in gaps:
        for i in range(N - g):
            L[i, i] += 1; L[i + g, i + g] += 1; L[i, i + g] -= 1; L[i + g, i] -= 1
    for i, j in loops:
        L[i, i] += 1; L[j, j] += 1; L[i, j] -= 1; L[j, i] -= 1
    return L
# y = H x + (I - H) y_edge,  H = (I + rho L)^-1 ;  rho = (sigma_prior / sigma_edge)^2 * scale^2
H = np.linalg.inv(np.eye(N) + rho * L)
white_kept = math.sqrt(np.trace(H @ H) / N)                      # RMS fraction of white jitter
ramp = np.arange(N, dtype=float); ramp0 = ramp - ramp.mean()
ramp_kept = np.linalg.norm(H @ ramp) / np.linalg.norm(ramp)      # drift anchored at frame 0, unaligned
ramp0_kept = np.linalg.norm(H @ ramp0) / np.linalg.norm(ramp0)   # its zero-mean (shape) part
odo = math.sqrt((lam[lam > 1e-9] / (lam[lam > 1e-9] + 1 / rho) ** 2).sum() / N)   # edge-noise part / sigma_true
```

### Inferences
- "Zero-mean" is the exact condition under which the per-camera prior is harmless: its low-pass keeps whatever the input error contains below ~1 cycle per sequence. Jitter has 1/N of its energy there; drift has almost all of it there. The prior does not "hinder" a correction that the edges could otherwise make at L4 — see §2: the edge-only solution is worse — but it does guarantee that drift is passed through.
- The ratio ρ = 16 is close to the Wiener-optimal value for Translation L5 specifically (per-axis jitter 7.5/√3 = 4.3 cm against a per-axis gap-1 edge error of about 1.1 cm gives ρ* ≈ 16), which is why × 1 is the best of the four prior scales for TransL5 on Kabsch edges in §2. For a clean input the optimum is ρ → 0, for drift no ρ is good: at low frequency both sources (input: drift; odometry: random walk ∝ 1/λ_k) are poor, and only loop closures add information there.
- Yaw drift is retained more fully (gain 1.00) than scale drift (0.85–0.90) at prior × 1: a yaw rate of 0.1–0.17°/m changes the relative rotation across a gap-10 edge by well under 0.1°, far inside the 3° edge σ, while a scale error is seen by every edge in proportion to its baseline.

### Gaps
- Assumption A1 (independent degrees of freedom) ignores that a rotation error moves the centres of later cameras; the real-graph gains in the table above include this coupling, the chain numbers do not.
- The chain model assumes all gap-1/3/10 edges exist and are equally weighted; in the real graphs 561 of 631 (fr1) and 422 of 544 (fr3) candidate edges are accepted, and only 61 of 176 gap-10 edges in fr3.
- The loop-closure prediction places loops between random far nodes; real loops exist only where the camera revisits (§3).

## 2. Experiment 1 [REAL]: current edges, no loops — prior sweep and gauge anchors for every input type

### Takeaway
The current setting is reproduced exactly (stored `Y.npz` to 10⁻¹¹ m; round-3 drift numbers to within 0.03 cm), and with the current Kabsch edges no prior strength and no anchor brings an L4 drift input below its own input error (with reproj edges one cell does, fr3 ScaleL4 3.30 against 3.58 cm): the edge-only trajectory is itself 3.2 cm off with Kabsch edges and 4.5 cm (fr1) / 8.6 cm (fr3) off with reproj edges, which is more than the L4 drift (1.4–4.8 cm). Removing the prior pays only when the drift is several times larger (L5), and then only with an anchor on the early frames; a single-frame anchor Y_0 = X_0 is the worst choice in every case.

### Cited Findings
- Reproduction of the current method: my vectorised solver (`fastpg.py`, same cost, same LM schedule, same central-difference Jacobians; 0.6–0.9 s per solve instead of 6–7 s) differs from the stored `Y.npz` by at most 6.8·10⁻¹² m / 7.5·10⁻¹² rad (fr1 Clean k3), 2.3·10⁻¹¹ m (fr3 Clean k3), 6.6·10⁻¹² m (fr1 Translation L5 k3), 2.4·10⁻¹¹ m (fr3 Translation L5 k3); the bundle's own `pose_graph.solve` run locally differs by 8.5·10⁻¹² m / 1.3·10⁻¹¹ m; both converge in the same number of iterations (14 fr1, 16 fr3). — [out_check_solver.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_check_solver.json)
- Generated drift inputs against the round-3 input errors (centre RMSE, cm): fr1 ScaleL4 2.248 (round 3: 2.25), fr1 YawL4 1.386 (1.39), fr3 ScaleL4 3.581 (3.58), fr3 YawL4 4.823 (4.82). Built with the generator copy itself, `v2_pert.perturb_poses("drift_scale" | "drift_yaw", level, G_train)`; first frame identical to G in all drift inputs. — [out_check_solver.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_check_solver.json); definitions: `experiments/wp2-v2-degradations/docs/data.md` §6–7, `wp2gen/v2_pert.py`
- Current setting (prior × 1, Kabsch) on my drift inputs against round 3 (medians over k3–k5): fr1 ScaleL4 3.09 (k3) / 3.07 (k4) vs 3.08; fr1 YawL4 2.67 / 2.67 vs 2.67; fr3 ScaleL4 3.66 / 3.69 vs 3.69; fr3 YawL4 5.24 / 5.25 vs 5.24; Clean 2.41 / 2.39 vs 2.41 (fr1) and 1.81 / 1.85 vs 1.83 (fr3); Translation L5 2.47 / 2.43 vs 2.47 (fr1) and 2.20 / 2.59 vs 2.59 (fr3). — [tables_exp1.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp1.md); round 3: `experiments/wp4-v3-direct/docs/results.md` (table `check:m_traj`)
- Full tables (script `exp1.py`; "no prior" solves keep frame 0 fixed during the solve, up to 100 LM iterations, all converged; "mean anchor" = one rigid transform of the edge-only solution minimising the prior cost Σ ρ_H(|Log(X_i⁻¹ A Y_i)| / (20 cm, 10°)) over all frames — the exact limit of an infinitely weak prior; "first-20 anchor" = the same over frames 0…19 only):

**fr1, kabsch edges, seed k3** (centre RMSE cm / rotation RMS deg, unaligned, vs G)

| input | input error | prior x0.25 | prior x1 | prior x4 | prior x16 | no prior, Y0=X0 | no prior, mean anchor | no prior, first-20 anchor |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.53 / 0.67 | 2.41 / 1.30 | 2.93 / 1.97 | 3.12 / 2.30 | 4.69 / 2.44 | 3.15 / 2.34 | 3.26 / 2.61 |
| TransL5 | 7.50 / 0.00 | 2.59 / 0.72 | 2.47 / 1.29 | 2.92 / 1.99 | 3.13 / 2.31 | 9.62 / 2.44 | 3.16 / 2.34 | 4.46 / 2.63 |
| ScaleL4 | 2.25 / 0.00 | 2.64 / 0.66 | 3.09 / 1.31 | 3.42 / 1.98 | 3.58 / 2.30 | 4.69 / 2.44 | 3.60 / 2.34 | 3.40 / 2.61 |
| YawL4 | 1.39 / 0.95 | 2.04 / 1.17 | 2.67 / 1.63 | 3.00 / 2.16 | 3.16 / 2.48 | 4.69 / 2.44 | 3.20 / 2.53 | 3.27 / 2.63 |
| ScaleL4+TransL5 | 7.75 / 0.00 | 3.23 / 0.72 | 3.11 / 1.30 | 3.43 / 2.00 | 3.60 / 2.31 | 9.62 / 2.44 | 3.62 / 2.35 | 4.75 / 2.63 |
| YawL4+TransL5 | 7.64 / 0.95 | 2.92 / 1.21 | 2.73 / 1.64 | 2.98 / 2.19 | 3.16 / 2.50 | 9.62 / 2.44 | 3.20 / 2.54 | 4.49 / 2.65 |
| ScaleL5 | 10.00 / 0.00 | 9.78 / 0.66 | 8.90 / 1.33 | 8.37 / 2.02 | 8.39 / 2.31 | 4.69 / 2.44 | 8.40 / 2.34 | 4.26 / 2.61 |
| YawL5 | 5.72 / 3.94 | 5.89 / 4.00 | 6.02 / 4.10 | 5.73 / 4.00 | 5.51 / 4.14 | 4.69 / 2.44 | 5.54 / 4.18 | 3.35 / 2.70 |

**fr1, reproj edges, seed k3** (centre RMSE cm / rotation RMS deg, unaligned, vs G)

| input | input error | prior x0.25 | prior x1 | prior x4 | prior x16 | no prior, Y0=X0 | no prior, mean anchor | no prior, first-20 anchor |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.06 / 0.57 | 1.90 / 1.21 | 3.05 / 1.95 | 4.26 / 2.30 | 7.14 / 3.42 | 4.46 / 2.36 | 8.47 / 4.54 |
| TransL5 | 7.50 / 0.00 | 2.34 / 0.61 | 2.11 / 1.19 | 3.10 / 1.96 | 4.28 / 2.31 | 8.70 / 3.42 | 4.47 / 2.36 | 7.84 / 4.60 |
| ScaleL4 | 2.25 / 0.00 | 2.36 / 0.57 | 2.52 / 1.22 | 3.51 / 1.96 | 4.61 / 2.30 | 7.14 / 3.42 | 4.79 / 2.36 | 8.32 / 4.54 |
| YawL4 | 1.39 / 0.95 | 1.71 / 1.13 | 2.29 / 1.58 | 3.48 / 2.17 | 4.51 / 2.43 | 7.14 / 3.42 | 4.66 / 2.47 | 8.52 / 4.58 |
| ScaleL4+TransL5 | 7.75 / 0.00 | 3.00 / 0.61 | 2.65 / 1.20 | 3.57 / 1.96 | 4.63 / 2.31 | 8.70 / 3.42 | 4.81 / 2.36 | 7.79 / 4.60 |
| YawL4+TransL5 | 7.64 / 0.95 | 2.70 / 1.16 | 2.47 / 1.58 | 3.51 / 2.18 | 4.52 / 2.44 | 8.70 / 3.42 | 4.67 / 2.48 | 7.90 / 4.64 |
| ScaleL5 | 10.00 / 0.00 | 9.67 / 0.57 | 8.51 / 1.26 | 8.39 / 1.98 | 8.88 / 2.30 | 7.14 / 3.42 | 8.98 / 2.36 | 7.98 / 4.54 |
| YawL5 | 5.72 / 3.94 | 5.78 / 3.99 | 5.94 / 4.10 | 6.55 / 4.05 | 6.83 / 4.01 | 7.14 / 3.42 | 6.85 / 4.01 | 8.67 / 4.72 |

**fr3, kabsch edges, seed k3** (centre RMSE cm / rotation RMS deg, unaligned, vs G)

| input | input error | prior x0.25 | prior x1 | prior x4 | prior x16 | no prior, Y0=X0 | no prior, mean anchor | no prior, first-20 anchor |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.17 / 0.43 | 1.81 / 0.76 | 2.42 / 1.10 | 2.84 / 1.28 | 7.28 / 2.07 | 3.19 / 1.34 | 7.06 / 2.09 |
| TransL5 | 12.54 / 0.00 | 2.93 / 0.56 | 2.20 / 0.77 | 2.57 / 1.10 | 2.91 / 1.28 | 12.15 / 2.07 | 3.29 / 1.35 | 8.32 / 2.44 |
| ScaleL4 | 3.58 / 0.00 | 3.70 / 0.43 | 3.66 / 0.76 | 3.72 / 1.09 | 3.84 / 1.26 | 7.28 / 2.07 | 4.16 / 1.34 | 6.79 / 2.09 |
| YawL4 | 4.82 / 1.27 | 5.01 / 1.29 | 5.24 / 1.38 | 5.35 / 1.52 | 5.00 / 1.61 | 7.28 / 2.07 | 5.27 / 1.70 | 6.63 / 1.99 |
| ScaleL4+TransL5 | 13.18 / 0.00 | 5.12 / 0.56 | 4.29 / 0.78 | 4.02 / 1.10 | 4.04 / 1.27 | 12.15 / 2.07 | 4.35 / 1.35 | 8.12 / 2.45 |
| YawL4+TransL5 | 13.30 / 1.27 | 5.57 / 1.30 | 5.15 / 1.31 | 5.14 / 1.44 | 4.69 / 1.52 | 12.15 / 2.07 | 5.07 / 1.63 | 7.87 / 2.34 |
| ScaleL5 | 15.88 / 0.00 | 15.59 / 0.43 | 14.30 / 0.80 | 12.77 / 1.17 | 12.20 / 1.24 | 7.28 / 2.07 | 12.29 / 1.34 | 7.34 / 2.09 |
| YawL5 | 20.19 / 5.25 | 20.27 / 5.21 | 20.37 / 5.10 | 20.04 / 4.86 | 17.99 / 4.59 | 7.28 / 2.07 | 18.48 / 4.80 | 5.69 / 1.73 |

**fr3, reproj edges, seed k3** (centre RMSE cm / rotation RMS deg, unaligned, vs G)

| input | input error | prior x0.25 | prior x1 | prior x4 | prior x16 | no prior, Y0=X0 | no prior, mean anchor | no prior, first-20 anchor |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 0.73 / 0.34 | 1.50 / 0.65 | 3.25 / 1.11 | 6.09 / 1.74 | 12.31 / 2.68 | 8.62 / 2.15 | 12.12 / 2.73 |
| TransL5 | 12.54 / 0.00 | 2.67 / 0.48 | 1.77 / 0.65 | 3.31 / 1.12 | 6.22 / 1.75 | 12.31 / 2.68 | 8.66 / 2.15 | 11.75 / 2.63 |
| ScaleL4 | 3.58 / 0.00 | 3.56 / 0.34 | 3.30 / 0.65 | 4.26 / 1.12 | 6.88 / 1.77 | 12.31 / 2.68 | 9.02 / 2.15 | 11.47 / 2.73 |
| YawL4 | 4.82 / 1.27 | 4.89 / 1.30 | 5.11 / 1.37 | 5.96 / 1.67 | 7.99 / 2.17 | 12.31 / 2.68 | 9.55 / 2.44 | 12.00 / 2.78 |
| ScaleL4+TransL5 | 13.18 / 0.00 | 4.96 / 0.48 | 3.90 / 0.67 | 4.49 / 1.14 | 7.07 / 1.79 | 12.31 / 2.68 | 9.11 / 2.15 | 11.11 / 2.63 |
| YawL4+TransL5 | 13.30 / 1.27 | 5.41 / 1.29 | 4.95 / 1.28 | 5.73 / 1.60 | 7.85 / 2.10 | 12.31 / 2.68 | 9.41 / 2.37 | 11.57 / 2.66 |
| ScaleL5 | 15.88 / 0.00 | 15.55 / 0.34 | 14.05 / 0.72 | 12.89 / 1.26 | 13.90 / 1.89 | 12.31 / 2.68 | 14.67 / 2.16 | 9.97 / 2.73 |
| YawL5 | 20.19 / 5.25 | 20.22 / 5.23 | 20.31 / 5.14 | 20.34 / 5.06 | 19.84 / 5.05 | 12.31 / 2.68 | 19.43 / 5.02 | 11.91 / 2.97 |

**fr1, kabsch edges, seed k4** (centre RMSE cm / rotation RMS deg, unaligned, vs G)

| input | input error | prior x0.25 | prior x1 | prior x4 | prior x16 | no prior, Y0=X0 | no prior, mean anchor | no prior, first-20 anchor |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.54 / 0.67 | 2.39 / 1.29 | 2.87 / 1.89 | 3.12 / 2.16 | 5.04 / 2.26 | 3.16 / 2.20 | 3.52 / 2.32 |
| TransL5 | 7.18 / 0.00 | 2.26 / 0.71 | 2.43 / 1.30 | 2.82 / 1.89 | 3.09 / 2.18 | 8.03 / 2.26 | 3.14 / 2.21 | 4.81 / 2.32 |
| ScaleL4 | 2.25 / 0.00 | 2.65 / 0.67 | 3.07 / 1.30 | 3.36 / 1.90 | 3.58 / 2.17 | 5.04 / 2.26 | 3.61 / 2.20 | 3.70 / 2.32 |
| YawL4 | 1.39 / 0.95 | 2.05 / 1.17 | 2.67 / 1.62 | 2.94 / 2.07 | 3.16 / 2.36 | 5.04 / 2.26 | 3.22 / 2.40 | 3.53 / 2.34 |
| ScaleL4+TransL5 | 7.47 / 0.00 | 3.01 / 0.71 | 3.05 / 1.31 | 3.24 / 1.90 | 3.48 / 2.18 | 8.03 / 2.26 | 3.52 / 2.21 | 5.11 / 2.32 |
| YawL4+TransL5 | 7.34 / 0.95 | 2.70 / 1.20 | 2.80 / 1.62 | 2.94 / 2.08 | 3.15 / 2.37 | 8.03 / 2.26 | 3.21 / 2.41 | 4.83 / 2.33 |
| ScaleL5 | 10.00 / 0.00 | 9.78 / 0.67 | 8.88 / 1.33 | 8.33 / 1.93 | 8.39 / 2.17 | 5.04 / 2.26 | 8.40 / 2.20 | 4.63 / 2.32 |
| YawL5 | 5.72 / 3.94 | 5.90 / 4.00 | 6.04 / 4.08 | 5.69 / 3.93 | 5.52 / 4.05 | 5.04 / 2.26 | 5.57 / 4.09 | 3.58 / 2.40 |

**fr1, reproj edges, seed k4** (centre RMSE cm / rotation RMS deg, unaligned, vs G)

| input | input error | prior x0.25 | prior x1 | prior x4 | prior x16 | no prior, Y0=X0 | no prior, mean anchor | no prior, first-20 anchor |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.06 / 0.57 | 1.88 / 1.20 | 2.96 / 1.92 | 4.07 / 2.25 | 6.71 / 3.25 | 4.26 / 2.29 | 7.98 / 4.34 |
| TransL5 | 7.18 / 0.00 | 2.01 / 0.61 | 1.99 / 1.21 | 3.02 / 1.93 | 4.09 / 2.25 | 13.33 / 3.25 | 4.26 / 2.29 | 7.21 / 4.31 |
| ScaleL4 | 2.25 / 0.00 | 2.36 / 0.57 | 2.51 / 1.21 | 3.43 / 1.92 | 4.43 / 2.25 | 6.71 / 3.25 | 4.60 / 2.29 | 7.83 / 4.34 |
| YawL4 | 1.39 / 0.95 | 1.71 / 1.12 | 2.29 / 1.56 | 3.40 / 2.13 | 4.33 / 2.37 | 6.71 / 3.25 | 4.47 / 2.41 | 8.03 / 4.38 |
| ScaleL4+TransL5 | 7.47 / 0.00 | 2.77 / 0.61 | 2.53 / 1.22 | 3.41 / 1.93 | 4.39 / 2.25 | 13.33 / 3.25 | 4.55 / 2.29 | 7.17 / 4.31 |
| YawL4+TransL5 | 7.34 / 0.95 | 2.51 / 1.14 | 2.48 / 1.56 | 3.48 / 2.14 | 4.35 / 2.38 | 13.33 / 3.25 | 4.48 / 2.41 | 7.27 / 4.35 |
| ScaleL5 | 10.00 / 0.00 | 9.67 / 0.57 | 8.51 / 1.24 | 8.35 / 1.95 | 8.79 / 2.25 | 6.71 / 3.25 | 8.88 / 2.29 | 7.51 / 4.34 |
| YawL5 | 5.72 / 3.94 | 5.79 / 3.99 | 5.95 / 4.09 | 6.51 / 4.01 | 6.71 / 3.97 | 6.71 / 3.25 | 6.73 / 3.97 | 8.19 / 4.52 |

**fr3, kabsch edges, seed k4** (centre RMSE cm / rotation RMS deg, unaligned, vs G)

| input | input error | prior x0.25 | prior x1 | prior x4 | prior x16 | no prior, Y0=X0 | no prior, mean anchor | no prior, first-20 anchor |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.21 / 0.44 | 1.85 / 0.77 | 2.55 / 1.15 | 3.04 / 1.41 | 8.34 / 2.35 | 3.43 / 1.51 | 8.10 / 2.35 |
| TransL5 | 11.69 / 0.00 | 3.33 / 0.55 | 2.59 / 0.83 | 2.93 / 1.22 | 3.35 / 1.44 | 15.87 / 2.35 | 3.63 / 1.51 | 7.75 / 2.26 |
| ScaleL4 | 3.58 / 0.00 | 3.71 / 0.44 | 3.69 / 0.77 | 3.82 / 1.14 | 3.98 / 1.40 | 8.34 / 2.35 | 4.35 / 1.51 | 7.80 / 2.35 |
| YawL4 | 4.82 / 1.27 | 5.02 / 1.29 | 5.25 / 1.38 | 5.41 / 1.55 | 5.08 / 1.73 | 8.34 / 2.35 | 5.41 / 1.85 | 7.65 / 2.25 |
| ScaleL4+TransL5 | 12.15 / 0.00 | 4.51 / 0.55 | 3.74 / 0.82 | 3.54 / 1.20 | 3.76 / 1.42 | 15.87 / 2.35 | 4.12 / 1.51 | 7.31 / 2.27 |
| YawL4+TransL5 | 12.43 / 1.27 | 5.54 / 1.33 | 5.13 / 1.35 | 5.22 / 1.54 | 5.06 / 1.72 | 15.87 / 2.35 | 5.42 / 1.84 | 7.29 / 2.18 |
| ScaleL5 | 15.88 / 0.00 | 15.60 / 0.43 | 14.32 / 0.81 | 12.82 / 1.21 | 12.23 / 1.36 | 8.34 / 2.35 | 12.36 / 1.51 | 8.08 / 2.35 |
| YawL5 | 20.19 / 5.25 | 20.28 / 5.20 | 20.38 / 5.10 | 20.06 / 4.86 | 17.98 / 4.64 | 8.34 / 2.35 | 18.59 / 4.89 | 6.59 / 1.98 |

**fr3, reproj edges, seed k4** (centre RMSE cm / rotation RMS deg, unaligned, vs G)

| input | input error | prior x0.25 | prior x1 | prior x4 | prior x16 | no prior, Y0=X0 | no prior, mean anchor | no prior, first-20 anchor |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 0.75 / 0.33 | 1.53 / 0.65 | 3.25 / 1.12 | 5.98 / 1.74 | 11.91 / 2.65 | 8.38 / 2.14 | 11.73 / 2.71 |
| TransL5 | 11.69 / 0.00 | 3.08 / 0.46 | 2.20 / 0.72 | 3.40 / 1.13 | 5.96 / 1.72 | 16.72 / 2.65 | 8.49 / 2.14 | 12.71 / 2.86 |
| ScaleL4 | 3.58 / 0.00 | 3.56 / 0.33 | 3.32 / 0.66 | 4.26 / 1.14 | 6.77 / 1.77 | 11.91 / 2.65 | 8.80 / 2.14 | 11.09 / 2.71 |
| YawL4 | 4.82 / 1.27 | 4.89 / 1.30 | 5.11 / 1.38 | 5.94 / 1.68 | 7.87 / 2.17 | 11.91 / 2.65 | 9.34 / 2.43 | 11.60 / 2.75 |
| ScaleL4+TransL5 | 12.15 / 0.00 | 4.33 / 0.46 | 3.25 / 0.72 | 3.87 / 1.13 | 6.47 / 1.75 | 16.72 / 2.65 | 8.67 / 2.14 | 12.01 / 2.86 |
| YawL4+TransL5 | 12.43 / 1.27 | 5.33 / 1.32 | 4.90 / 1.35 | 5.68 / 1.63 | 7.71 / 2.13 | 16.72 / 2.65 | 9.35 / 2.42 | 12.59 / 2.91 |
| ScaleL5 | 15.88 / 0.00 | 15.55 / 0.33 | 14.06 / 0.72 | 12.89 / 1.27 | 13.83 / 1.89 | 11.91 / 2.65 | 14.53 / 2.14 | 9.64 / 2.71 |
| YawL5 | 20.19 / 5.25 | 20.22 / 5.23 | 20.31 / 5.15 | 20.32 / 5.07 | 19.75 / 5.05 | 11.91 / 2.65 | 19.32 / 5.02 | 11.48 / 2.92 |

- Reading for drift at L4 (Kabsch, k3; input → best of all eight settings): fr1 ScaleL4 2.25 → 2.64 (prior × 0.25), fr1 YawL4 1.39 → 2.04 (× 0.25), fr3 ScaleL4 3.58 → 3.66 (× 1), fr3 YawL4 4.82 → 5.00 (× 16). In no Kabsch cell is the drift reduced; the setting that adds least is the one that follows the input most. With reproj edges the best values are 2.36, 1.71, 3.30, 4.89 — the only L4 cells below the input are fr3 ScaleL4 with reproj edges (3.30 at × 1 and 3.56 at × 0.25 against 3.58; k4: 3.32 and 3.56). — [tables_exp1.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp1.md)
- Reading for drift at L5 (Kabsch, k3): fr1 ScaleL5 10.00 → 8.90 (× 1) → 8.39 (× 16) → 8.40 (no prior, mean anchor) → 4.26 (no prior, first-20 anchor); fr1 YawL5 5.72 → 6.02 → 5.51 → 5.54 → 3.35; fr3 ScaleL5 15.88 → 14.30 → 12.20 → 12.29 → 7.34; fr3 YawL5 20.19 → 20.37 → 17.99 → 18.48 → 5.69. The shape part is removed once the prior is weak (SE(3)-aligned error of the × 16 solution: 2.90 / 2.84 cm in fr1 and 2.78 / 4.08 cm in fr3, the level of the Clean edge-only solution, 2.89 / 2.83), and what remains with a mean-type anchor is the rigid offset of the drifted input. — [tables_exp1.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp1.md), [out_exp1b.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp1b.json)
- Reading for Clean and jitter: on Clean the error rises monotonically as the prior is weakened (Kabsch fr1 1.53 → 2.41 → 2.93 → 3.12 → 3.15 with mean anchor; fr3 1.17 → 1.81 → 2.42 → 2.84 → 3.19); on TransL5 the minimum is at × 1 (fr1 2.59, 2.47, 2.92, 3.13; fr3 2.93, 2.20, 2.57, 2.91). With reproj edges the rise is steeper (fr1 Clean 1.06 → 1.90 → 3.05 → 4.26 → 4.46; fr3 0.73 → 1.50 → 3.25 → 6.09 → 8.62). — [tables_exp1.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp1.md)
- The edge-only solution (frame 0 fixed, Clean start), centre error after SE(3) / Sim(3) alignment to G and fitted scale: fr1 Kabsch 2.92 / 2.90 cm, scale 0.9964; fr1 reproj 4.28 / 4.19 cm, 1.0103; fr3 Kabsch 3.18 / 3.10 cm, 1.0033; fr3 reproj 8.60 / 8.49 cm, 0.9934. Its own drift is thus not a scale error. — [out_edge_bias.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_edge_bias.json) (script `edge_bias.py`)
- Why reproj is worse without a prior although each reproj edge is more accurate (RMS edge error against G, gap 1 / 3 / 10: fr1 Kabsch 1.88 / 2.74 / 3.71 cm and 0.87 / 1.24 / 1.92°, reproj 1.25 / 1.78 / 3.38 cm and 0.76 / 1.05 / 2.08°; fr3 Kabsch 1.60 / 2.22 / 4.76 cm and 0.60 / 0.86 / 1.64°, reproj 0.95 / 1.54 / 3.23 cm and 0.45 / 0.82 / 1.08°): the reproj errors have a larger common component. Mean error of the 185 gap-1 edges in fr3, camera frame: reproj +0.19 cm in x and −0.065° about y (standard errors 0.04 cm, 0.018°), Kabsch +0.07 cm and −0.022°. A bias of this size per frame accumulates along the chain; the reference cannot explain an error that grows to 8.6 cm in the solved trajectory. — [out_edge_bias.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_edge_bias.json)
- Single-frame anchor: with no prior and Y_0 = X_0 the unaligned error is 4.69 cm (fr1 Kabsch Clean; the same solution scores 3.15 with the mean anchor and 2.92 after alignment), 7.28 cm in fr3 (3.19 / 3.18), 7.14 and 12.31 cm with reproj edges; on TransL5 it becomes 9.62 / 12.15 cm because frame 0's own input error (6.2 cm in fr1, 13.0 cm in fr3 for seed k3) moves the whole trajectory. — [tables_exp1.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp1.md), [out_check_solver.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_check_solver.json)
- Seed check: k4 edges with the k4 Translation-L5 cells give the same picture. Over the Clean and drift rows the largest k3-to-k4 change is 0.20 cm for the four prior settings and 0.24 cm for the mean anchor, but 1.06 cm for Y_0 = X_0 (fr3 Kabsch 7.28 → 8.34) and 1.04 cm for the first-20 anchor (7.06 → 8.10): the anchors that rest on few frames are also the ones that depend on the RANSAC seed. — [tables_exp1.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp1.md)

#### Code (essential parts; `fastpg.py`, `common.py`, `exp1.py`)

```python
EDGE_SIGMA  = np.array([0.05] * 3 + [math.radians(3.0)] * 3)
PRIOR_SIGMA = np.array([0.20] * 3 + [math.radians(10.0)] * 3)
# Problem: edges (i, j, Z[, sigma6]); priors (i, X_i, sigma6); fixed frames; Huber(1) on |e| per term
def e_edge(self, Yi, Yj, sel=slice(None)):  return se3_log(self.Zinv[sel] @ inv(Yj) @ Yi) / self.esig[sel]
def e_prior(self, Yi, sel=slice(None)):     return se3_log(self.Xinv[sel] @ Yi) / self.psig[sel]
# solve(): Y <- Y Exp(d); (J^T W J + lam I) d = -J^T W e, Cholesky; lam0 = 1e-4 max diag; accept iff cost decreases
#          (lam /= 10) else lam *= 10, <= 10 retries; <= 30 iterations (100 for the no-prior solves); frames without edge fixed

def make_inputs(sc, G, k=3):
    import v2_pert as VP                                   # the bundle's generator copy
    out = {"Clean": G.copy()}
    Xt = load_cell_X(sc, "%s_k%d" % (TRANS_CELL[sc], k)); out["TransL5"] = Xt
    jit = Xt[:, :3, 3] - G[:, :3, 3]
    for lv in ("L4", "L5"):
        out["Scale" + lv] = VP.perturb_poses("drift_scale", SCALE[sc][lv], G)[0]   # fr1 1.62 / 7.21 %, fr3 1.15 / 5.1 %
        out["Yaw" + lv]   = VP.perturb_poses("drift_yaw",   YAW[sc][lv],   G)[0]   # fr1 0.165 / 0.683, fr3 0.0981 / 0.406 deg/m
    for nm in ("ScaleL4", "YawL4"):
        Xc = out[nm].copy(); Xc[:, :3, 3] += jit; out[nm + "+TransL5"] = Xc
    return out

def run_setting(X, E, G, setting, cache):
    if setting[0] == "prior":                               # sigma x {0.25, 1, 4, 16}
        return F.solve(X, E, priors=[(i, X[i], F.PRIOR_SIGMA * setting[1]) for i in range(len(X))])
    Y, rec = F.solve(X, E, priors=(), fixed=(0,), max_iters=100)        # no prior, gauge (a): Y_0 = X_0
    if setting[0] == "mean":   return F.align_se3(Y, X)[0], rec                        # gauge (b)
    if setting[0] == "firstK": return F.align_se3(Y, X, frames=np.arange(20))[0], rec  # gauge (c)
    return Y, rec

def align_se3(Y, X, sigma=PRIOR_SIGMA, frames=None, huber_on=True, iters=20):
    """one rigid A (world frame) minimising sum_i rho_H(|Log(X_i^-1 A Y_i) / sigma|) over `frames` (Gauss-Newton)"""
```

### Inferences
- Today the prior does not hinder a drift correction that would otherwise happen: at L4 the only alternative source of low-frequency information, the odometry chain, is less accurate than the drifted input. The prior decides which of two poor low-frequency sources is followed.
- The answer changes with the size of the drift: the break-even is where the input's shape error exceeds the edge-only shape error (about 2.9–3.2 cm with Kabsch edges, 4.3–8.6 cm with reproj edges). L4 is below it in both scenes (0.7–2.4 cm), L5 at or above it (3.0–10.5 cm).
- The reproj refinement makes the method more dependent on the prior, not less: it improves the Clean result with the prior (2.41 → 1.90, 1.81 → 1.50) and worsens every no-prior result. If the prior is ever weakened or removed, the reproj bias has to be understood first, or loop edges have to take over (§4).

### Gaps
- Only two seeds (k3, k4) were run and the drift inputs are deterministic, so there is no spread estimate for the drift rows beyond the RANSAC seed.
- The source of the reproj bias (0.19 cm, 0.065° per frame in fr3) was not investigated; candidates are the coupling between lateral translation and rotation in a reprojection-only cost and the depth-noise model, but neither was tested.

## 3. Experiment 2 [REAL geometry, analysis with G and depth]: where could loop edges come from

### Takeaway
Both sequences revisit: in fr1/desk 5,909 of 20,910 frame pairs more than 10 frames apart overlap by at least 30 % (1,206 by at least 50 %), spread over all frame gaps, and 187 of 215 frames have such a partner more than 50 frames away; in fr3/long_office 1,992 of 15,400 pairs do (529 at 50 %), concentrated in short gaps and in one large loop where the end of the sequence sees the start again (543 of the 630 pairs more than 150 frames apart), with almost nothing in between (gaps 51–100: 80 pairs at 30 %, none at 50 %). A method can find almost the same candidates without the reference from its own first-pass output Y (recall 0.96–0.98, precision 0.89–0.97) or from a drifted input (recall 0.69–0.99), but not directly from a jittered input (recall 0.34–0.55).

### Cited Findings
- Definition: cov[i, j] = fraction of frame i's valid-depth pixels (0.1–5 m, every 8th pixel) that, moved with the poses, land inside image j in front of the camera with |z − depth_j| ≤ 5 cm + 5 % of z; pair overlap = min(cov[i, j], cov[j, i]). Script `exp2.py`. — [out_exp2.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp2.json)

**fr1** (215 frames, 20910 pairs more than 10 frames apart; valid-depth fraction 0.78): overlap >= 30 %: 5909 pairs, >= 50 %: 1206 pairs. Candidates (>= 30 %): relative rotation median 29.7 deg (p90 65.1), centre distance median 0.57 m (p90 1.18).

| frame gap | pairs | overlap >= 30 % | overlap >= 50 % | >= 30 % and rel. rotation <= 30 deg | median time gap (s) |
|---|---|---|---|---|---|
| 11-20 | 1995 | 1168 | 488 | 660 | 1.4 |
| 21-50 | 5385 | 1210 | 206 | 230 | 3.2 |
| 51-100 | 6975 | 1211 | 199 | 604 | 6.8 |
| 101-150 | 4475 | 1294 | 220 | 709 | 11.3 |
| 151-end | 2080 | 1026 | 93 | 796 | 15.8 |

Frames with a partner more than 50 / 100 frames away at >= 30 % overlap: 187 / 145 of 215; at >= 50 %: 105 / 73. Largest frame gap with >= 30 % overlap: 200. Overlap first frame vs last frame: 0.01; best overlap between the first 10 and the last 10 frames: 0.11.

**fr3** (186 frames, 15400 pairs more than 10 frames apart; valid-depth fraction 0.79): overlap >= 30 %: 1992 pairs, >= 50 %: 529 pairs. Candidates (>= 30 %): relative rotation median 35.3 deg (p90 79.4), centre distance median 1.24 m (p90 3.15).

| frame gap | pairs | overlap >= 30 % | overlap >= 50 % | >= 30 % and rel. rotation <= 30 deg | median time gap (s) |
|---|---|---|---|---|---|
| 11-20 | 1705 | 439 | 72 | 143 | 7.1 |
| 21-50 | 4515 | 490 | 63 | 129 | 16.3 |
| 51-100 | 5525 | 80 | 0 | 0 | 34.0 |
| 101-150 | 3025 | 440 | 60 | 139 | 56.4 |
| 151-end | 630 | 543 | 334 | 437 | 75.3 |

Frames with a partner more than 50 / 100 frames away at >= 30 % overlap: 83 / 80 of 186; at >= 50 %: 60 / 60. Largest frame gap with >= 30 % overlap: 185. Overlap first frame vs last frame: 0.42; best overlap between the first 10 and the last 10 frames: 0.59.

Candidate selection (gap > 10, pair overlap >= 30 %) from poses a method has, compared with the G-based set. 'depth' = projected with depth-consistency test, 'frustum' = inside the image and in front only.

| scene | poses used | depth: selected | recall of G set | precision vs G set | selected with true overlap >= 20 % | recall of far (gap > 50) G pairs | frustum: selected | recall | precision | true overlap >= 20 % | far recall |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fr1 | TransL5 | 3460 | 0.55 | 0.93 | 1.00 | 0.54 | 12041 | 0.98 | 0.48 | 0.75 | 0.98 |
| fr1 | ScaleL4 | 5680 | 0.96 | 1.00 | 1.00 | 0.97 | 12201 | 1.00 | 0.48 | 0.77 | 1.00 |
| fr1 | YawL4 | 5952 | 0.99 | 0.98 | 1.00 | 0.99 | 12524 | 1.00 | 0.47 | 0.76 | 1.00 |
| fr1 | ScaleL5 | 4853 | 0.82 | 0.99 | 1.00 | 0.83 | 11171 | 1.00 | 0.53 | 0.80 | 1.00 |
| fr1 | YawL5 | 5574 | 0.91 | 0.97 | 1.00 | 0.88 | 12644 | 1.00 | 0.47 | 0.75 | 1.00 |
| fr1 | ScaleL4+TransL5 | 3380 | 0.54 | 0.94 | 1.00 | 0.54 | 11769 | 0.98 | 0.49 | 0.76 | 0.98 |
| fr1 | YawL4+TransL5 | 3443 | 0.54 | 0.93 | 1.00 | 0.54 | 12067 | 0.98 | 0.48 | 0.75 | 0.99 |
| fr1 | RobustY(Clean,k3) | 6511 | 0.98 | 0.89 | 0.99 | 0.99 | 12482 | 1.00 | 0.47 | 0.77 | 1.00 |
| fr1 | RobustY(TransL5,k3) | 6511 | 0.98 | 0.89 | 0.99 | 0.99 | 12468 | 1.00 | 0.47 | 0.77 | 1.00 |
| fr3 | TransL5 | 723 | 0.35 | 0.98 | 1.00 | 0.40 | 10052 | 1.00 | 0.20 | 0.32 | 1.00 |
| fr3 | ScaleL4 | 1814 | 0.91 | 1.00 | 1.00 | 0.94 | 9996 | 1.00 | 0.20 | 0.33 | 1.00 |
| fr3 | YawL4 | 1907 | 0.96 | 1.00 | 1.00 | 0.95 | 10077 | 1.00 | 0.20 | 0.32 | 1.00 |
| fr3 | ScaleL5 | 1377 | 0.69 | 1.00 | 1.00 | 0.77 | 9681 | 1.00 | 0.21 | 0.33 | 1.00 |
| fr3 | YawL5 | 1585 | 0.79 | 1.00 | 1.00 | 0.73 | 10018 | 1.00 | 0.20 | 0.33 | 1.00 |
| fr3 | ScaleL4+TransL5 | 685 | 0.34 | 0.98 | 1.00 | 0.39 | 9965 | 1.00 | 0.20 | 0.32 | 1.00 |
| fr3 | YawL4+TransL5 | 707 | 0.35 | 0.97 | 1.00 | 0.39 | 10039 | 1.00 | 0.20 | 0.32 | 1.00 |
| fr3 | RobustY(Clean,k3) | 2012 | 0.98 | 0.97 | 1.00 | 0.98 | 10074 | 1.00 | 0.20 | 0.32 | 1.00 |
| fr3 | RobustY(TransL5,k3) | 1968 | 0.96 | 0.97 | 1.00 | 0.97 | 10067 | 1.00 | 0.20 | 0.32 | 1.00 |

- Does each sequence revisit places? fr1: yes, everywhere — candidates at ≥ 30 % are about equally many in every gap bin (1,026–1,294 per bin), consistent with the dataset description "several sweeps over four desks"; the start and the end do not see each other (first vs last frame 0.01, best 0.11 among the first/last 10). fr3: one loop closure — first vs last frame 0.42, best 0.59; 80 frames have a partner more than 100 frames away at ≥ 30 %, and 103 of the 186 frames have no partner more than 50 frames away. — [out_exp2.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp2.json); dataset description: [TUM RGB-D benchmark download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)
- TUM's own figures for the sequences: fr1/desk 23.40 s, 9.263 m trajectory, 0.413 m/s, 23.3 deg/s; fr3/long_office_household 87.09 s, 21.455 m (my path lengths over the training frames: 9.26 m and 21.82 m). — [TUM RGB-D benchmark download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download); [probe.py output in this notes' scratch folder](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/probe.py)
- Viewpoint change of the candidates (≥ 30 %): relative rotation median 29.7° (p90 65.1°) in fr1 and 35.3° (p90 79.4°) in fr3; centre distance median 0.57 m / 1.24 m. Requiring a relative rotation of at most 30° leaves 2,999 candidates in fr1 (660 / 230 / 604 / 709 / 796 by gap bin) and 848 in fr3 (143 / 129 / 0 / 139 / 437); these are the candidate sets used in §4. — [out_exp2.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp2.json)
- Candidate selection without the reference: with a depth-consistency test, drifted inputs find 91–99 % (L4) and 69–91 % (L5) of the G-based set at precision ≥ 0.97; jittered inputs find 54–55 % (fr1) and 34–35 % (fr3) at precision 0.93–0.98; Robust's stored output Y finds 98 % (fr1; precision 0.89, 99 % of the selected pairs truly overlap by ≥ 20 %) and 96–98 % (fr3; precision 0.97), equally for the Clean and the Translation-L5 run. Without the depth test (frustum only) recall is 0.98–1.00 for every pose set but precision falls to 0.47–0.53 (fr1) and 0.20–0.21 (fr3), i.e. two to five times as many pairs would have to be matched. — [out_exp2.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp2.json)
- A real-data proxy for how many candidates would yield an edge, from the existing gap-1/3/10 pairs (stored `edges_solve.npz`, k3) binned by the same overlap measure (script `exp2b.py`):

| scene | pair overlap | rel. rotation (deg) | existing candidate pairs | accepted | median error of accepted (cm / deg) |
|---|---|---|---|---|---|
| fr1 | 0.0-0.3 | 0-10 | 3 | 0 % | - |
| fr1 | 0.0-0.3 | 10-20 | 21 | 29 % | 6.41 / 2.46 |
| fr1 | 0.0-0.3 | 20-30 | 9 | 33 % | 6.11 / 2.59 |
| fr1 | 0.0-0.3 | 30-180 | 14 | 36 % | 3.61 / 1.13 |
| fr1 | 0.3-0.5 | 0-10 | 13 | 69 % | 2.44 / 0.78 |
| fr1 | 0.3-0.5 | 10-20 | 49 | 84 % | 2.65 / 1.52 |
| fr1 | 0.3-0.5 | 20-30 | 28 | 75 % | 2.61 / 1.65 |
| fr1 | 0.3-0.5 | 30-180 | 19 | 47 % | 4.78 / 1.96 |
| fr1 | 0.5-0.7 | 0-10 | 66 | 100 % | 2.42 / 1.12 |
| fr1 | 0.5-0.7 | 10-20 | 43 | 98 % | 2.32 / 1.07 |
| fr1 | 0.5-0.7 | 20-30 | 20 | 80 % | 2.19 / 1.34 |
| fr1 | 0.5-0.7 | 30-180 | 9 | 67 % | 2.88 / 1.19 |
| fr1 | 0.7-1.0 | 0-10 | 308 | 100 % | 1.14 / 0.63 |
| fr1 | 0.7-1.0 | 10-20 | 23 | 100 % | 1.87 / 1.05 |
| fr1 | 0.7-1.0 | 20-30 | 4 | 100 % | 1.70 / 1.37 |
| fr1 | 0.7-1.0 | 30-180 | 2 | 100 % | 1.49 / 0.56 |
| fr3 | 0.0-0.3 | 0-10 | 6 | 0 % | - |
| fr3 | 0.0-0.3 | 10-20 | 10 | 30 % | 2.48 / 0.92 |
| fr3 | 0.0-0.3 | 20-30 | 22 | 18 % | 3.18 / 1.59 |
| fr3 | 0.0-0.3 | 30-180 | 47 | 11 % | 2.73 / 1.41 |
| fr3 | 0.3-0.5 | 0-10 | 11 | 100 % | 1.88 / 0.89 |
| fr3 | 0.3-0.5 | 10-20 | 18 | 94 % | 2.32 / 0.87 |
| fr3 | 0.3-0.5 | 20-30 | 23 | 83 % | 1.65 / 0.92 |
| fr3 | 0.3-0.5 | 30-180 | 56 | 36 % | 3.54 / 1.41 |
| fr3 | 0.5-0.7 | 0-10 | 39 | 100 % | 1.90 / 0.54 |
| fr3 | 0.5-0.7 | 10-20 | 49 | 100 % | 1.96 / 0.70 |
| fr3 | 0.5-0.7 | 20-30 | 21 | 95 % | 1.82 / 0.61 |
| fr3 | 0.5-0.7 | 30-180 | 11 | 36 % | 2.18 / 0.91 |
| fr3 | 0.7-1.0 | 0-10 | 187 | 100 % | 1.17 / 0.44 |
| fr3 | 0.7-1.0 | 10-20 | 43 | 100 % | 1.32 / 0.50 |
| fr3 | 0.7-1.0 | 20-30 | 1 | 100 % | 1.59 / 0.57 |

| scene | gap | candidate pairs | accepted | median overlap | median rel. rotation (deg) |
|---|---|---|---|---|---|
| fr1 | 1 | 214 | 212 | 0.87 | 2.4 |
| fr1 | 3 | 212 | 208 | 0.71 | 6.7 |
| fr1 | 10 | 205 | 141 | 0.44 | 19.7 |
| fr3 | 1 | 185 | 185 | 0.83 | 4.2 |
| fr3 | 3 | 183 | 176 | 0.64 | 12.1 |
| fr3 | 10 | 176 | 61 | 0.33 | 34.6 |

Far candidates (gap > 10, overlap >= 30 %, rel. rotation <= 30 deg): fr1 2999, fr3 848. If they were accepted at the rate of existing pairs of the same overlap / rotation bin: about 2408 (fr1) and 802 (fr3) accepted loop edges, of which 1685 and 546 more than 50 frames apart.

- Reading of the proxy: at ≥ 30 % overlap and ≤ 30° relative rotation the existing SIFT + depth + RANSAC front end accepts 69–100 % of the pairs, with a median error of 1.7–2.6 cm and 0.8–1.6° in the 30–50 % bin; beyond 30° the rate drops to 36–67 % (apart from two pairs above 70 % overlap) and below 30 % overlap to 0–36 %. In fr3 only 61 of 176 gap-10 pairs are accepted today because their median overlap is 0.33 and their median relative rotation 34.6°. — [out_exp2b.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp2b.json)
- Robust's output Y gives more depth-consistent pairs at ≥ 30 % than the reference itself in fr1 (6,511 against 5,909). — [out_exp2.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp2.json)
- Reference accuracy as stated by the dataset authors: expected orientation error of the motion-capture pose "around 0.34deg and 0.49deg" (fr1 / fr2 set-ups), "the relative error on a frame-to-frame basis in the ground truth data is lower than 1mm and 0.5deg … the absolute error over the whole motion capture area is lower than 10mm and 0.5deg". — [Sturm et al., IROS 2012, "A Benchmark for the Evaluation of RGB-D SLAM Systems", §VI](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)

#### Code (essential part; `exp2.py`)

```python
STRIDE = 8; TOL_ABS, TOL_REL = 0.05, 0.05
def covis(P, depths, K, check_depth=True):
    n, h, w = depths.shape
    vv, uu = np.mgrid[STRIDE // 2:h:STRIDE, STRIDE // 2:w:STRIDE]; uu, vv = uu.ravel(), vv.ravel()
    Pinv = F.inv(P); cov = np.zeros((n, n))
    for i in range(n):
        d = depths[i][vv, uu].astype(np.float64); m = (d >= 0.1) & (d <= 5.0)
        p = np.stack([(uu[m] - K[0, 2]) / K[0, 0] * d[m], (vv[m] - K[1, 2]) / K[1, 1] * d[m], d[m]], 1)
        pw = p @ P[i][:3, :3].T + P[i][:3, 3]
        q = np.einsum("jab,pb->jpa", Pinv[:, :3, :3], pw) + Pinv[:, None, :3, 3]
        z = q[..., 2]; zz = np.maximum(z, 1e-6)
        c = np.floor(K[0, 0] * q[..., 0] / zz + K[0, 2] + 0.5).astype(np.int64)
        r = np.floor(K[1, 1] * q[..., 1] / zz + K[1, 2] + 0.5).astype(np.int64)
        ins = (z > 0.05) & (c >= 0) & (c < w) & (r >= 0) & (r < h)
        if check_depth:
            jj = np.broadcast_to(np.arange(n)[:, None], c.shape); dj = np.zeros(c.shape)
            dj[ins] = depths[jj[ins], r[ins], c[ins]]
            ins = ins & (dj >= 0.1) & (dj <= 5.0) & (np.abs(z - dj) <= TOL_ABS + TOL_REL * z)
        cov[i] = ins.mean(1)
    return cov
# pair overlap = np.minimum(cov, cov.T); pairs with j - i > 10
```

### Inferences
- Candidate search should run on the first-pass output Y (or on any pose set after the jitter has been removed), with the depth-consistency test; this needs no ground truth and no image retrieval for sequences of this size (20,910 / 15,400 pairs, about 30 s of numpy on CPU at stride 8).
- In fr3 loop edges can only tie the end of the trajectory to its start (and neighbours 11–50 frames apart); the middle section stays an open chain, so loops correct a bend or stretch of the whole loop but not errors inside the middle section.
- That Y is more self-consistent with the depth maps than G fits the earlier diagnostic finding that Robust's error against G is largely a rotation about a point in front of the camera: part of what is scored as error may be reference orientation error (0.34–0.5° by the authors' own estimate). This also bounds what any loop experiment scored against G can show.

### Gaps
- Co-visibility is geometric. Whether SIFT with the ratio test actually matches pairs that are 7–75 s apart in time with 20–30° of viewpoint change could not be tested: the RGB images are not available locally and the match cache holds only gap-1/3/10 pairs. The acceptance proxy above uses pairs at most 10 frames apart.
- No appearance-based retrieval (bag of words, global descriptors) was evaluated; for these short sequences the pose-based candidate search makes it unnecessary, but that is an inference, not a test.
- I found no statement of the motion-capture accuracy for the fr3 set-up specifically in the benchmark paper; the quoted figures are for the fr1 and fr2 set-ups.

## 4. Experiment 3 [SIMULATED loop edges on REAL odometry edges]: what loop closures would buy, with the prior kept, weakened or removed

> Every loop edge in this section is simulated: true relative pose from G plus an error drawn from the measured errors of the real gap-10 edges. The numbers show what the pose graph does with loop edges of that quality; they do not show that such edges can be obtained from the images. The reference itself is only accurate to about 0.34–0.5° and under 1 cm ([Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)), and because the simulated loops are built from it, these runs cannot show errors below that level and treat the reference as exact.

### Takeaway
Loop edges of gap-10 quality improve the trajectory by averaging, not by one decisive closure: with Kabsch edges and a clean or jittered input, 100 loop edges move fr1 from 2.41–2.47 to 2.04–2.07 cm and fr3 from 1.81–2.20 to 1.68–1.97 cm, and only all candidates (2,999 in fr1, 848 in fr3) reach 0.81–0.90 cm and 1.47–1.78 cm. For drift the picture splits in two: the shape of a yaw drift is corrected by as few as 10–30 loop edges and the shape of a scale drift is not seen by loop edges at all (a uniformly scaled loop still closes) — it is corrected by the metric odometry edges, and only if the prior is weakened to × 4 or removed (fr3 ScaleL5 shape error with all loops: 6.65 cm with prior × 1, 2.36 with × 4, 2.10 without); the rigid-offset part of any drift (1.2–4.2 cm at L4, 4.9–17.5 cm at L5) is untouched by any number of loops and is decided by the anchor alone. The one configuration in which a handful of loop edges is decisive is the textbook one — the input itself as odometry (between-factors), loops, first frame fixed: fr3 yaw drift 4.82 / 20.19 cm → 2.72 / 2.24 cm with 10 loop edges and 1.07 / 0.94 cm with 100; it fails on jittered inputs and makes a clean input 0.7–1.4 cm worse.

### Cited Findings
- Set-up (script `exp3.py`): candidates = pairs more than 10 frames apart with co-visibility ≥ 30 % (min of both directions, from G + depth) and relative rotation ≤ 30° (2,999 in fr1, 848 in fr3). Loop measurement Z = T_true · E⁻¹ with E drawn with replacement from the error transforms E = Z⁻¹ T_true of the real gap-10 edges of the same estimator: fr1 Kabsch 141 edges, RMS 3.71 cm / 1.92°, median 2.34 cm / 1.31°; fr1 reproj RMS 3.38 cm / 2.08°, median 1.93 cm / 1.16°; fr3 Kabsch 61 edges, RMS 4.76 cm / 1.64°, median 3.06 cm / 1.08°; fr3 reproj RMS 3.23 cm / 1.08°, median 1.59 cm / 0.72° (the medians equal the values in the diagnostic's `diag_*_k3.md`). Gross outlier: Z = T_true · Exp(ξ), rotation U(10°, 60°) about a random axis, translation U(0.3, 1.5) m in a random direction. Loop edges enter like every edge (σ 5 cm / 3°, Huber 1). 10, 30, 100 loop edges are drawn uniformly from the candidates, three draws each, medians reported; "all" is one draw. — [out_exp3_fr1_kabsch_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3_fr1_kabsch_k3.json), [out_exp3_fr1_reproj_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3_fr1_reproj_k3.json), [out_exp3_fr3_kabsch_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3_fr3_kabsch_k3.json), [out_exp3_fr3_reproj_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3_fr3_reproj_k3.json); diagnostic: `experiments/wp4-v4-pilot/outputs/diag_fr1_clean_k3.md`, `diag_fr3_clean_k3.md`
- Compact view [SIMULATED] (300 and 1,000 loops from the additional script `exp3c.py`, sensitivity from `exp3d.py`):

**fr1, kabsch edges + simulated loops, no outliers** ¡ª unaligned centre RMSE (cm) as prior x1 / no prior + mean anchor / no prior + first-20 anchor; n = 300 and 1000 only for three inputs (exp3c)

| input | input error | 0 loops | 10 loops | 30 loops | 100 loops | 300 loops | 1000 loops | all loops |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 | 2.41 / 3.15 / 3.26 | 2.50 / 3.41 / 4.28 | 2.32 / 2.71 / 3.85 | 2.04 / 2.23 / 3.01 | 1.84 / 1.94 / 2.23 | 1.27 / 1.33 / 1.55 | 0.81 / 0.84 / 1.18 |
| TransL5 | 7.50 | 2.47 / 3.16 / 4.46 | 2.56 / 3.42 / 5.04 | 2.35 / 2.73 / 4.88 | 2.07 / 2.25 / 3.94 | 1.90 / 1.98 / 3.26 | 1.33 / 1.39 / 2.84 | 0.90 / 0.93 / 2.72 |
| ScaleL4 | 2.25 | 3.09 / 3.60 / 3.40 | 3.20 / 3.83 / 4.46 | 2.99 / 3.23 / 3.91 | 2.77 / 2.83 / 3.02 | - | - | 1.94 / 1.94 / 1.30 |
| YawL4 | 1.39 | 2.67 / 3.20 / 3.27 | 2.62 / 3.43 / 4.33 | 2.51 / 2.82 / 3.85 | 2.22 / 2.37 / 3.01 | - | - | 1.55 / 1.57 / 1.15 |
| ScaleL4+TransL5 | 7.75 | 3.11 / 3.62 / 4.75 | 3.18 / 3.85 / 5.16 | 2.98 / 3.25 / 5.10 | 2.77 / 2.87 / 4.16 | - | - | 2.00 / 2.01 / 3.06 |
| YawL4+TransL5 | 7.64 | 2.73 / 3.20 / 4.49 | 2.64 / 3.43 / 5.08 | 2.54 / 2.82 / 4.90 | 2.24 / 2.39 / 3.96 | - | - | 1.58 / 1.62 / 2.73 |
| ScaleL5 | 10.00 | 8.90 / 8.40 / 4.26 | 8.87 / 8.50 / 4.75 | 8.70 / 8.25 / 4.50 | 8.52 / 8.10 / 3.56 | 8.24 / 8.03 / 3.10 | 8.00 / 7.90 / 2.58 | 7.86 / 7.83 / 2.42 |
| YawL5 | 5.72 | 6.02 / 5.54 / 3.35 | 5.44 / 5.67 / 4.52 | 5.22 / 5.45 / 3.91 | 5.10 / 5.25 / 3.04 | - | - | 5.21 / 5.24 / 1.15 |

SE(3)-aligned centre RMSE (cm), i.e. shape only, fr1 kabsch: prior x1 / prior x4 / no prior

| input | input shape error | 0 loops | 10 loops | 30 loops | 100 loops | all loops |
|---|---|---|---|---|---|---|
| Clean | 0.00 | 2.32 / 2.71 / 2.92 | 2.43 / 3.10 / 3.23 | 2.23 / 2.53 / 2.58 | 1.95 / 2.10 / 2.12 | 0.80 / 0.82 / 0.82 |
| TransL5 | 7.47 | 2.38 / 2.70 / 2.92 | 2.47 / 3.09 / 3.23 | 2.25 / 2.52 / 2.58 | 1.96 / 2.09 / 2.12 | 0.78 / 0.81 / 0.82 |
| ScaleL4 | 1.41 | 2.47 / 2.73 / 2.92 | 2.59 / 3.15 / 3.23 | 2.35 / 2.54 / 2.58 | 2.10 / 2.12 / 2.12 | 0.82 / 0.82 / 0.82 |
| YawL4 | 0.73 | 2.46 / 2.72 / 2.92 | 2.39 / 3.08 / 3.23 | 2.28 / 2.53 / 2.58 | 1.98 / 2.09 / 2.12 | 0.80 / 0.82 / 0.82 |
| ScaleL4+TransL5 | 7.51 | 2.46 / 2.72 / 2.92 | 2.54 / 3.15 / 3.23 | 2.31 / 2.54 / 2.58 | 2.04 / 2.11 / 2.12 | 0.80 / 0.82 / 0.82 |
| YawL4+TransL5 | 7.52 | 2.52 / 2.71 / 2.92 | 2.44 / 3.08 / 3.23 | 2.30 / 2.52 / 2.58 | 1.99 / 2.09 / 2.12 | 0.79 / 0.81 / 0.82 |
| ScaleL5 | 6.28 | 4.25 / 2.88 / 2.92 | 4.19 / 3.26 / 3.23 | 3.84 / 2.62 / 2.58 | 3.42 / 2.21 / 2.12 | 1.00 / 0.82 / 0.82 |
| YawL5 | 3.03 | 3.84 / 3.20 / 2.92 | 2.86 / 3.02 / 3.23 | 2.39 / 2.53 / 2.58 | 2.10 / 2.10 / 2.12 | 0.83 / 0.82 / 0.82 |

**fr1, reproj edges + simulated loops, no outliers** ¡ª unaligned centre RMSE (cm) as prior x1 / no prior + mean anchor / no prior + first-20 anchor; n = 300 and 1000 only for three inputs (exp3c)

| input | input error | 0 loops | 10 loops | 30 loops | 100 loops | 300 loops | 1000 loops | all loops |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 | 1.90 / 4.46 / 8.47 | 1.83 / 2.29 / 4.74 | 1.74 / 2.08 / 3.96 | 1.56 / 1.73 / 2.73 | 1.33 / 1.40 / 2.00 | 0.96 / 0.99 / 1.12 | 0.63 / 0.64 / 0.71 |
| TransL5 | 7.50 | 2.11 / 4.47 / 7.84 | 1.99 / 2.33 / 4.25 | 1.90 / 2.12 / 3.82 | 1.69 / 1.78 / 2.41 | 1.45 / 1.46 / 2.05 | 1.05 / 1.07 / 2.23 | 0.76 / 0.77 / 2.32 |
| ScaleL4 | 2.25 | 2.52 / 4.79 / 8.32 | 2.48 / 2.88 / 4.68 | 2.41 / 2.72 / 3.94 | 2.33 / 2.46 / 2.60 | - | - | 1.86 / 1.86 / 0.87 |
| YawL4 | 1.39 | 2.29 / 4.67 / 8.52 | 2.12 / 2.51 / 4.82 | 2.02 / 2.35 / 4.04 | 1.82 / 1.90 / 2.78 | - | - | 1.38 / 1.39 / 0.72 |
| ScaleL4+TransL5 | 7.75 | 2.65 / 4.81 / 7.79 | 2.57 / 2.93 / 4.40 | 2.50 / 2.77 / 3.94 | 2.40 / 2.52 / 2.60 | - | - | 1.93 / 1.94 / 2.70 |
| YawL4+TransL5 | 7.64 | 2.47 / 4.67 / 7.90 | 2.26 / 2.54 / 4.35 | 2.16 / 2.37 / 3.92 | 1.92 / 1.93 / 2.50 | - | - | 1.42 / 1.44 / 2.35 |
| ScaleL5 | 10.00 | 8.51 / 8.97 / 7.98 | 8.42 / 8.12 / 4.79 | 8.35 / 8.06 / 4.23 | 8.21 / 7.98 / 2.73 | 8.09 / 7.92 / 2.43 | 7.91 / 7.85 / 2.20 | 7.83 / 7.82 / 2.20 |
| YawL5 | 5.72 | 5.94 / 6.85 / 8.67 | 5.29 / 5.33 / 5.08 | 5.04 / 5.24 / 4.32 | 4.97 / 5.00 / 2.97 | - | - | 5.08 / 5.11 / 0.87 |

SE(3)-aligned centre RMSE (cm), i.e. shape only, fr1 reproj: prior x1 / prior x4 / no prior

| input | input shape error | 0 loops | 10 loops | 30 loops | 100 loops | all loops |
|---|---|---|---|---|---|---|
| Clean | 0.00 | 1.88 / 2.97 / 4.28 | 1.82 / 2.23 / 2.28 | 1.71 / 2.00 / 2.04 | 1.52 / 1.66 / 1.67 | 0.63 / 0.64 / 0.64 |
| TransL5 | 7.47 | 2.05 / 2.99 / 4.28 | 1.93 / 2.23 / 2.28 | 1.84 / 2.02 / 2.04 | 1.60 / 1.66 / 1.67 | 0.62 / 0.64 / 0.64 |
| ScaleL4 | 1.41 | 1.80 / 2.96 / 4.28 | 1.75 / 2.20 / 2.28 | 1.63 / 1.97 / 2.04 | 1.49 / 1.65 / 1.67 | 0.64 / 0.64 / 0.64 |
| YawL4 | 0.73 | 2.05 / 3.17 / 4.28 | 1.87 / 2.23 / 2.28 | 1.74 / 2.00 / 2.04 | 1.56 / 1.66 / 1.67 | 0.63 / 0.64 / 0.64 |
| ScaleL4+TransL5 | 7.51 | 1.90 / 2.99 / 4.28 | 1.79 / 2.20 / 2.28 | 1.69 / 1.98 / 2.04 | 1.51 / 1.65 / 1.67 | 0.62 / 0.64 / 0.64 |
| YawL4+TransL5 | 7.52 | 2.22 / 3.19 / 4.28 | 1.99 / 2.23 / 2.28 | 1.87 / 2.02 / 2.04 | 1.64 / 1.67 / 1.67 | 0.62 / 0.64 / 0.64 |
| ScaleL5 | 6.28 | 3.42 / 3.03 / 4.28 | 3.18 / 2.10 / 2.28 | 3.00 / 1.89 / 2.04 | 2.58 / 1.62 / 1.67 | 0.80 / 0.64 / 0.64 |
| YawL5 | 3.03 | 3.61 / 4.08 / 4.28 | 2.50 / 2.23 / 2.28 | 1.97 / 2.01 / 2.04 | 1.73 / 1.67 / 1.67 | 0.64 / 0.64 / 0.64 |

**fr3, kabsch edges + simulated loops, no outliers** ¡ª unaligned centre RMSE (cm) as prior x1 / no prior + mean anchor / no prior + first-20 anchor; n = 300 and 1000 only for three inputs (exp3c)

| input | input error | 0 loops | 10 loops | 30 loops | 100 loops | 300 loops | 1000 loops | all loops |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 | 1.81 / 3.19 / 7.06 | 1.80 / 2.79 / 4.95 | 1.80 / 2.61 / 4.31 | 1.68 / 2.48 / 4.03 | 1.52 / 2.23 / 3.84 | - | 1.47 / 2.11 / 3.14 |
| TransL5 | 12.54 | 2.20 / 3.29 / 8.32 | 2.11 / 2.91 / 6.03 | 2.10 / 2.75 / 5.41 | 1.97 / 2.58 / 4.64 | 1.90 / 2.36 / 4.52 | - | 1.78 / 2.23 / 3.74 |
| ScaleL4 | 3.58 | 3.66 / 4.16 / 6.79 | 3.56 / 3.87 / 4.74 | 3.53 / 3.74 / 4.08 | 3.45 / 3.65 / 4.02 | - | - | 3.38 / 3.41 / 3.23 |
| YawL4 | 4.82 | 5.24 / 5.27 / 6.63 | 4.69 / 5.06 / 4.55 | 4.69 / 4.99 / 3.95 | 4.65 / 4.95 / 3.73 | - | - | 4.58 / 4.76 / 3.02 |
| ScaleL4+TransL5 | 13.18 | 4.29 / 4.35 / 8.12 | 4.14 / 4.08 / 5.83 | 4.09 / 3.97 / 5.25 | 3.99 / 3.85 / 4.68 | - | - | 3.90 / 3.62 / 3.82 |
| YawL4+TransL5 | 13.30 | 5.15 / 5.07 / 7.87 | 4.50 / 4.80 / 5.57 | 4.50 / 4.73 / 4.97 | 4.44 / 4.66 / 4.36 | - | - | 4.36 / 4.46 / 3.42 |
| ScaleL5 | 15.88 | 14.30 / 12.29 / 7.34 | 14.06 / 12.20 / 6.10 | 13.88 / 12.16 / 5.91 | 13.76 / 12.13 / 5.97 | 13.70 / 12.08 / 5.54 | - | 13.61 / 12.06 / 5.79 |
| YawL5 | 20.19 | 20.38 / 18.48 / 5.68 | 18.36 / 18.19 / 3.94 | 18.27 / 18.16 / 3.68 | 18.24 / 18.09 / 3.93 | - | - | 18.17 / 17.96 / 3.69 |

SE(3)-aligned centre RMSE (cm), i.e. shape only, fr3 kabsch: prior x1 / prior x4 / no prior

| input | input shape error | 0 loops | 10 loops | 30 loops | 100 loops | all loops |
|---|---|---|---|---|---|---|
| Clean | 0.00 | 1.81 / 2.41 / 3.18 | 1.80 / 2.53 / 2.79 | 1.79 / 2.40 / 2.60 | 1.67 / 2.29 / 2.48 | 1.47 / 1.96 / 2.10 |
| TransL5 | 12.51 | 2.03 / 2.43 / 3.18 | 1.94 / 2.53 / 2.79 | 1.92 / 2.38 / 2.60 | 1.81 / 2.26 / 2.48 | 1.62 / 1.96 / 2.10 |
| ScaleL4 | 2.38 | 2.49 / 2.57 / 3.18 | 2.35 / 2.54 / 2.79 | 2.30 / 2.36 / 2.60 | 2.18 / 2.23 / 2.48 | 2.06 / 1.98 / 2.10 |
| YawL4 | 2.44 | 3.06 / 3.22 / 3.18 | 1.91 / 2.46 / 2.79 | 1.82 / 2.34 / 2.60 | 1.67 / 2.23 / 2.48 | 1.50 / 1.94 / 2.10 |
| ScaleL4+TransL5 | 12.83 | 3.05 / 2.69 / 3.18 | 2.86 / 2.57 / 2.79 | 2.78 / 2.37 / 2.60 | 2.65 / 2.26 / 2.48 | 2.53 / 2.00 / 2.10 |
| YawL4+TransL5 | 12.79 | 3.42 / 3.38 / 3.18 | 2.24 / 2.48 / 2.79 | 2.14 / 2.33 / 2.60 | 2.00 / 2.21 / 2.48 | 1.84 / 1.95 / 2.10 |
| ScaleL5 | 10.54 | 7.97 / 4.70 / 3.18 | 7.52 / 3.03 / 2.79 | 7.19 / 2.67 / 2.60 | 6.95 / 2.49 / 2.48 | 6.65 / 2.36 / 2.10 |
| YawL5 | 10.15 | 10.31 / 9.52 / 3.18 | 4.75 / 2.35 / 2.79 | 3.65 / 2.24 / 2.60 | 3.30 / 2.18 / 2.48 | 2.93 / 1.92 / 2.10 |

**fr3, reproj edges + simulated loops, no outliers** ¡ª unaligned centre RMSE (cm) as prior x1 / no prior + mean anchor / no prior + first-20 anchor; n = 300 and 1000 only for three inputs (exp3c)

| input | input error | 0 loops | 10 loops | 30 loops | 100 loops | 300 loops | 1000 loops | all loops |
|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 | 1.50 / 8.62 / 12.12 | 1.49 / 3.73 / 5.36 | 1.47 / 3.54 / 5.60 | 1.39 / 3.29 / 4.93 | 1.25 / 2.92 / 4.17 | - | 1.29 / 2.92 / 4.27 |
| TransL5 | 12.54 | 1.77 / 8.66 / 11.75 | 1.69 / 3.82 / 6.15 | 1.66 / 3.63 / 6.56 | 1.59 / 3.38 / 5.61 | 1.48 / 3.00 / 4.87 | - | 1.49 / 3.00 / 4.80 |
| ScaleL4 | 3.58 | 3.31 / 9.02 / 11.46 | 3.20 / 4.59 / 5.44 | 3.10 / 4.44 / 5.60 | 3.07 / 4.24 / 5.13 | - | - | 3.00 / 3.96 / 4.48 |
| YawL4 | 4.82 | 5.11 / 9.55 / 12.00 | 4.55 / 5.65 / 5.34 | 4.50 / 5.57 / 5.47 | 4.48 / 5.42 / 5.02 | - | - | 4.46 / 5.22 / 4.39 |
| ScaleL4+TransL5 | 13.18 | 3.90 / 9.11 / 11.11 | 3.76 / 4.77 / 6.24 | 3.63 / 4.62 / 6.60 | 3.60 / 4.43 / 5.80 | - | - | 3.50 / 4.14 / 4.99 |
| YawL4+TransL5 | 13.30 | 4.95 / 9.41 / 11.57 | 4.28 / 5.42 / 6.02 | 4.25 / 5.34 / 6.35 | 4.21 / 5.17 / 5.56 | - | - | 4.19 / 4.95 / 4.75 |
| ScaleL5 | 15.88 | 14.05 / 14.67 / 9.97 | 13.79 / 12.45 / 7.20 | 13.55 / 12.39 / 7.39 | 13.46 / 12.32 / 7.35 | 13.43 / 12.23 / 6.57 | - | 13.27 / 12.23 / 6.87 |
| YawL5 | 20.19 | 20.31 / 19.43 / 11.91 | 18.27 / 18.35 / 5.63 | 18.20 / 18.43 / 5.95 | 18.19 / 18.38 / 5.72 | - | - | 18.11 / 18.23 / 5.41 |

SE(3)-aligned centre RMSE (cm), i.e. shape only, fr3 reproj: prior x1 / prior x4 / no prior

| input | input shape error | 0 loops | 10 loops | 30 loops | 100 loops | all loops |
|---|---|---|---|---|---|---|
| Clean | 0.00 | 1.50 / 3.23 / 8.60 | 1.48 / 3.16 / 3.71 | 1.46 / 3.02 / 3.51 | 1.38 / 2.84 / 3.27 | 1.28 / 2.56 / 2.90 |
| TransL5 | 12.51 | 1.53 / 3.19 / 8.60 | 1.45 / 3.05 / 3.71 | 1.42 / 2.92 / 3.51 | 1.35 / 2.73 / 3.27 | 1.27 / 2.47 / 2.90 |
| ScaleL4 | 2.38 | 1.93 / 3.30 / 8.60 | 1.74 / 2.93 / 3.71 | 1.55 / 2.79 / 3.51 | 1.49 / 2.63 / 3.27 | 1.33 / 2.36 / 2.90 |
| YawL4 | 2.44 | 2.88 / 4.21 / 8.60 | 1.57 / 3.04 / 3.71 | 1.37 / 2.91 / 3.51 | 1.26 / 2.73 / 3.27 | 1.05 / 2.46 / 2.90 |
| ScaleL4+TransL5 | 12.83 | 2.48 / 3.34 / 8.60 | 2.26 / 2.84 / 3.71 | 2.05 / 2.71 / 3.51 | 2.00 / 2.54 / 3.27 | 1.86 / 2.28 / 2.90 |
| YawL4+TransL5 | 12.79 | 3.15 / 4.29 / 8.60 | 1.79 / 2.94 / 3.71 | 1.59 / 2.81 / 3.51 | 1.49 / 2.64 / 3.27 | 1.33 / 2.37 / 2.90 |
| ScaleL5 | 10.54 | 7.50 / 4.99 / 8.60 | 7.00 / 2.47 / 3.71 | 6.52 / 2.41 / 3.51 | 6.34 / 2.18 / 3.27 | 5.92 / 1.94 / 2.90 |
| YawL5 | 10.15 | 10.25 / 10.31 / 8.60 | 4.54 / 2.74 / 3.71 | 3.21 / 2.61 / 3.51 | 2.84 / 2.47 / 3.27 | 2.35 / 2.19 / 2.90 |

**Sensitivity to the simulated loop noise (Kabsch odometry edges, no outliers)** ¡ª unaligned centre RMSE (cm): prior x1 / no prior + mean anchor / no prior + first-20 anchor [shape error of the no-prior solution]

| scene | loop noise (RMS cm / deg) | input | 30 loops | 100 loops | all |
|---|---|---|---|---|---|
| fr1 | gap-3 errors: 2.74 / 1.24 | Clean | 2.31 / 2.68 / 3.65 [2.51] | 2.00 / 2.19 / 3.06 [2.12] | 0.69 / 0.71 / 0.98 [0.70] |
| fr1 | gap-3 errors: 2.74 / 1.24 | TransL5 | 2.34 / 2.69 / 4.60 [2.51] | 2.04 / 2.22 / 3.80 [2.12] | 0.80 / 0.82 / 2.42 [0.70] |
| fr1 | gap-3 errors: 2.74 / 1.24 | ScaleL5 | 8.69 / 8.24 / 4.35 [2.51] | 8.47 / 8.09 / 3.52 [2.12] | 7.84 / 7.82 / 2.16 [0.70] |
| fr1 | gap-10 errors (main runs): 3.71 / 1.92 | Clean | 2.32 / 2.71 / 3.85 [2.58] | 2.04 / 2.23 / 3.01 [2.12] | 0.81 / 0.84 / 1.18 [0.82] |
| fr1 | gap-10 errors (main runs): 3.71 / 1.92 | TransL5 | 2.35 / 2.73 / 4.88 [2.58] | 2.07 / 2.25 / 3.94 [2.12] | 0.90 / 0.93 / 2.72 [0.82] |
| fr1 | gap-10 errors (main runs): 3.71 / 1.92 | ScaleL5 | 8.70 / 8.25 / 4.50 [2.58] | 8.52 / 8.10 / 3.56 [2.12] | 7.86 / 7.83 / 2.42 [0.82] |
| fr1 | gap-10 errors x 2: 7.43 / 3.84 | Clean | 2.38 / 2.79 / 4.07 [2.66] | 2.15 / 2.34 / 3.04 [2.23] | 1.24 / 1.27 / 1.64 [1.24] |
| fr1 | gap-10 errors x 2: 7.43 / 3.84 | TransL5 | 2.42 / 2.80 / 5.07 [2.66] | 2.18 / 2.36 / 4.01 [2.23] | 1.29 / 1.34 / 3.12 [1.24] |
| fr1 | gap-10 errors x 2: 7.43 / 3.84 | ScaleL5 | 8.73 / 8.27 / 4.70 [2.66] | 8.57 / 8.13 / 3.77 [2.23] | 7.92 / 7.89 / 2.81 [1.24] |
| fr3 | gap-3 errors: 2.22 / 0.86 | Clean | 1.72 / 2.49 / 4.11 [2.49] | 1.57 / 2.25 / 3.42 [2.25] | 1.31 / 1.90 / 3.12 [1.90] |
| fr3 | gap-3 errors: 2.22 / 0.86 | TransL5 | 1.98 / 2.63 / 5.01 [2.49] | 1.86 / 2.38 / 3.87 [2.25] | 1.62 / 2.05 / 3.60 [1.90] |
| fr3 | gap-3 errors: 2.22 / 0.86 | ScaleL5 | 13.81 / 12.13 / 5.81 [2.49] | 13.71 / 12.09 / 5.90 [2.25] | 13.53 / 12.03 / 5.80 [1.90] |
| fr3 | gap-10 errors (main runs): 4.76 / 1.64 | Clean | 1.80 / 2.61 / 4.31 [2.60] | 1.68 / 2.48 / 4.03 [2.48] | 1.47 / 2.11 / 3.14 [2.10] |
| fr3 | gap-10 errors (main runs): 4.76 / 1.64 | TransL5 | 2.10 / 2.75 / 5.41 [2.60] | 1.97 / 2.58 / 4.64 [2.48] | 1.78 / 2.23 / 3.74 [2.10] |
| fr3 | gap-10 errors (main runs): 4.76 / 1.64 | ScaleL5 | 13.88 / 12.16 / 5.91 [2.60] | 13.76 / 12.13 / 5.97 [2.48] | 13.61 / 12.06 / 5.79 [2.10] |
| fr3 | gap-10 errors x 2: 9.51 / 3.28 | Clean | 1.97 / 2.91 / 5.37 [2.88] | 1.90 / 2.90 / 4.66 [2.90] | 1.88 / 2.56 / 3.55 [2.56] |
| fr3 | gap-10 errors x 2: 9.51 / 3.28 | TransL5 | 2.25 / 3.02 / 6.60 [2.88] | 2.20 / 3.00 / 5.51 [2.90] | 2.15 / 2.65 / 4.55 [2.56] |
| fr3 | gap-10 errors x 2: 9.51 / 3.28 | ScaleL5 | 13.93 / 12.22 / 6.14 [2.88] | 13.81 / 12.22 / 6.45 [2.90] | 13.72 / 12.15 / 5.75 [2.56] |

- Clean and jittered inputs [SIMULATED]: the prior at × 1 stays the best setting at every loop count (fr1 Kabsch, 100 loops: Clean 2.04 with prior × 1, 2.23 without prior and mean anchor, 3.01 with first-20 anchor; fr3: 1.68 / 2.48 / 4.03), because a clean input is exact and Translation L5 is the case the prior ratio happens to fit. — [tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md)
- How many loop edges [SIMULATED], Clean input, Kabsch edges, prior × 1 / no prior + mean anchor: fr1 0 → 2.41 / 3.15; 10 → 2.50 / 3.41; 30 → 2.32 / 2.71; 100 → 2.04 / 2.23; 300 → 1.84 / 1.94; 1,000 → 1.27 / 1.33; 2,999 → 0.81 / 0.84. fr3 0 → 1.81 / 3.19; 10 → 1.80 / 2.79; 30 → 1.80 / 2.61; 100 → 1.68 / 2.48; 300 → 1.52 / 2.23; 848 → 1.47 / 2.11. In fr1 ten loop edges of 3.7 cm noise do not help (the trajectory is already at 2.4–3.2 cm) and halving the error takes about a thousand; in fr3 the gain flattens after 30–100 because every far loop ties the same two ends of the trajectory (§3). — [tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md), [out_exp3c.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3c.json)
- With reproj odometry edges loops matter more, because they remove the accumulated bias of §2 [SIMULATED]: no prior + mean anchor, Clean, 0 → 10 → 100 → all loops: fr1 4.46 → 2.29 → 1.73 → 0.64; fr3 8.62 → 3.73 → 3.29 → 2.92; with prior × 1: fr1 1.90 → 1.83 → 1.56 → 0.63, fr3 1.50 → 1.49 → 1.39 → 1.29. — [tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md)
- Does the prior hinder once loops exist? Shape error (SE(3)-aligned, cm) [SIMULATED], Kabsch, prior × 1 / × 4 / none:
  - ScaleL5 — fr1 (input shape 6.28): 0 loops 4.25 / 2.88 / 2.92; 30 loops 3.84 / 2.62 / 2.58; 100 loops 3.42 / 2.21 / 2.12; all 1.00 / 0.82 / 0.82. fr3 (input 10.54): 0 loops 7.97 / 4.70 / 3.18; 30 loops 7.19 / 2.67 / 2.60; 100 loops 6.95 / 2.49 / 2.48; all 6.65 / 2.36 / 2.10.
  - YawL5 — fr1 (input 3.03): 0 loops 3.84 / 3.20 / 2.92; 10 loops 2.86 / 3.02 / 3.23; 100 loops 2.10 / 2.10 / 2.12. fr3 (input 10.15): 0 loops 10.31 / 9.52 / 3.18; 10 loops 4.75 / 2.35 / 2.79; 30 loops 3.65 / 2.24 / 2.60; 100 loops 3.30 / 2.18 / 2.48; all 2.93 / 1.92 / 2.10.
  - L4 — fr1 ScaleL4 (input 1.41), 100 loops: 2.10 / 2.12 / 2.12; fr1 YawL4 (0.73): 1.98 / 2.09 / 2.12; fr3 ScaleL4 (2.38): 2.18 / 2.23 / 2.48; fr3 YawL4 (2.44): 10 loops 1.91 / 2.46 / 2.79, 100 loops 1.67 / 2.23 / 2.48, all 1.50 / 1.94 / 2.10.
  So: with the prior at × 1 a large scale drift keeps 54–66 % of its shape error even with 100 loop edges and, in fr3, 63 % with all 848; a large yaw drift is overruled by 10–100 loop edges; at L4 the prior at × 1 does no harm, and in fr3 YawL4 the combination prior × 1 + loops is the best of all (1.50–1.91 cm against an input shape error of 2.44). — [tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md)
- The anchor decides the unaligned error of drift inputs [SIMULATED]. Kabsch, all loops, prior × 1 / no prior + mean anchor / no prior + first-20 anchor: fr1 ScaleL4 (input 2.25) 1.94 / 1.94 / 1.30; fr1 YawL4 (1.39) 1.55 / 1.57 / 1.15; fr1 ScaleL5 (10.00) 7.86 / 7.83 / 2.42; fr1 YawL5 (5.72) 5.21 / 5.24 / 1.15; fr3 ScaleL4 (3.58) 3.38 / 3.41 / 3.23; fr3 YawL4 (4.82) 4.58 / 4.76 / 3.02; fr3 ScaleL5 (15.88) 13.61 / 12.06 / 5.79; fr3 YawL5 (20.19) 18.17 / 17.96 / 3.69. The mean-type values equal the rigid offset of the drifted input relative to G (√(unaligned² − aligned²) of the input: fr1 1.75 / 1.18 / 7.79 / 4.85 cm, fr3 2.68 / 4.16 / 11.87 / 17.45 cm) plus the remaining shape error. For jittered inputs the ranking is reversed: TransL5, all loops, fr1 0.90 / 0.93 / 2.72 and fr3 1.78 / 2.23 / 3.74. — [tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md), [out_exp1b.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp1b.json)
- At L4 the loop-corrected trajectory beats the drifted input only with very many loops [SIMULATED]: best anchor (first-20, no prior), Kabsch, fr1 ScaleL4 input 2.25 → 3.02 (100 loops) → 1.30 (2,999); fr1 YawL4 1.39 → 3.01 → 1.15; fr3 ScaleL4 3.58 → 4.02 → 3.23; fr3 YawL4 4.82 → 3.73 → 3.02. With 10–30 loops every fr1 cell is above the input error. — [tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md)
- The single-frame anchor Y_0 = X_0 stays poor with loops [SIMULATED]: fr1 Kabsch Clean, all loops, 3.67 cm (mean anchor 0.84, first-20 1.18, shape error 0.82); TransL5 8.79. — [tables_exp3.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3.md)
- Sensitivity to the assumed loop noise [SIMULATED]: fr1 Clean, no prior + mean anchor, all loops: 0.71 cm with gap-3-level noise (2.74 cm / 1.24° RMS), 0.84 with gap-10 (3.71 / 1.92), 1.27 with twice gap-10 (7.43 / 3.84); with 100 loops 2.19 / 2.23 / 2.34. fr3, all loops: 1.90 / 2.11 / 2.56; 100 loops 2.25 / 2.48 / 2.90. With few loops the result hardly depends on the loop noise; with thousands it scales with it. — [out_exp3d.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3d.json)
- Gross outliers [SIMULATED]: with Huber alone, going from 0 % to 30 % outliers raises the median error by at most 0.74 cm (fr3 reproj, Clean, 100 loops, no prior), typically 0.0–0.3 cm. A two-round trim (solve; drop loop edges with normalised residual > 3, i.e. beyond 15 cm / 9°; solve again) removed every gross outlier in all 640 outlier runs and lost a median of 0 % (90th percentile 2.2 %, maximum 11.1 %) of the true loop edges. One failure mode: with the prior at × 1, fr3 YawL5 and only 10 loops the trim also drops true loop edges (4 of 7 kept in two of three draws at 30 %), because the prior holds the drifted shape and the correct loops then look like outliers; the result falls back to 20.4 cm. — [tables_exp3_outliers.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_outliers.md), [out_exp3_fr3_kabsch_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3_fr3_kabsch_k3.json)

| scene, edges | input | loops | prior x1: 0 % / 10 % / 30 % outliers | prior x1 + trim: 10 % / 30 % | no prior, mean anchor: 0 % / 10 % / 30 % | no prior, mean anchor + trim: 10 % / 30 % | kept loops / outliers kept after trim: 10 %, 30 % |
|---|---|---|---|---|---|---|---|
| fr1 kabsch | Clean | 10 | 2.50 / 2.44 / 2.48 | 2.40 / 2.39 | 3.41 / 3.04 / 3.10 | 2.89 / 3.02 | 9 / 0, 7 / 0 |
| fr1 kabsch | Clean | 30 | 2.32 / 2.38 / 2.44 | 2.35 / 2.38 | 2.71 / 2.80 / 2.93 | 2.76 / 2.79 | 27 / 0, 21 / 0 |
| fr1 kabsch | Clean | 100 | 2.04 / 2.15 / 2.28 | 2.10 / 2.19 | 2.23 / 2.46 / 2.55 | 2.37 / 2.44 | 90 / 0, 70 / 0 |
| fr1 kabsch | Clean | all | 0.81 / 0.86 / 1.11 | 0.81 / 0.97 | 0.84 / 0.87 / 1.14 | 0.82 / 1.00 | 2684 / 0, 2073 / 0 |
| fr1 kabsch | TransL5 | 10 | 2.56 / 2.47 / 2.54 | 2.46 / 2.45 | 3.42 / 3.05 / 3.10 | 2.90 / 3.03 | 9 / 0, 7 / 0 |
| fr1 kabsch | TransL5 | 30 | 2.35 / 2.44 / 2.45 | 2.38 / 2.38 | 2.73 / 2.81 / 2.94 | 2.78 / 2.81 | 27 / 0, 21 / 0 |
| fr1 kabsch | TransL5 | 100 | 2.07 / 2.17 / 2.33 | 2.13 / 2.24 | 2.25 / 2.48 / 2.57 | 2.39 / 2.47 | 90 / 0, 70 / 0 |
| fr1 kabsch | TransL5 | all | 0.90 / 0.95 / 1.21 | 0.91 / 1.05 | 0.93 / 0.96 / 1.22 | 0.92 / 1.07 | 2684 / 0, 2073 / 0 |
| fr1 kabsch | ScaleL5 | 10 | 8.87 / 8.80 / 8.87 | 8.80 / 8.87 | 8.50 / 8.36 / 8.38 | 8.31 / 8.35 | 9 / 0, 7 / 0 |
| fr1 kabsch | ScaleL5 | 30 | 8.70 / 8.68 / 8.74 | 8.69 / 8.71 | 8.25 / 8.27 / 8.32 | 8.26 / 8.27 | 27 / 0, 21 / 0 |
| fr1 kabsch | ScaleL5 | 100 | 8.52 / 8.53 / 8.56 | 8.51 / 8.53 | 8.10 / 8.17 / 8.20 | 8.14 / 8.16 | 90 / 0, 70 / 0 |
| fr1 kabsch | ScaleL5 | all | 7.86 / 7.86 / 7.88 | 7.86 / 7.86 | 7.83 / 7.84 / 7.87 | 7.83 / 7.85 | 2684 / 0, 2073 / 0 |
| fr1 kabsch | YawL5 | 10 | 5.44 / 5.27 / 5.41 | 5.33 / 5.36 | 5.67 / 5.51 / 5.54 | 5.48 / 5.43 | 9 / 0, 7 / 0 |
| fr1 kabsch | YawL5 | 30 | 5.22 / 5.12 / 5.30 | 5.16 / 5.25 | 5.45 / 5.30 / 5.53 | 5.48 / 5.42 | 27 / 0, 21 / 0 |
| fr1 kabsch | YawL5 | 100 | 5.10 / 5.13 / 5.13 | 5.12 / 5.22 | 5.25 / 5.33 / 5.42 | 5.21 / 5.49 | 90 / 0, 70 / 0 |
| fr1 kabsch | YawL5 | all | 5.21 / 5.03 / 5.17 | 5.04 / 5.17 | 5.24 / 5.04 / 5.21 | 5.05 / 5.21 | 2684 / 0, 2073 / 0 |
| fr1 reproj | Clean | 10 | 1.83 / 1.91 / 1.98 | 1.84 / 1.90 | 2.29 / 3.00 / 2.94 | 2.66 / 2.51 | 9 / 0, 7 / 0 |
| fr1 reproj | Clean | 30 | 1.74 / 1.85 / 1.81 | 1.78 / 1.77 | 2.08 / 2.35 / 2.27 | 2.20 / 2.14 | 27 / 0, 20 / 0 |
| fr1 reproj | Clean | 100 | 1.56 / 1.59 / 1.80 | 1.57 / 1.66 | 1.73 / 1.75 / 2.01 | 1.75 / 1.86 | 89 / 0, 70 / 0 |
| fr1 reproj | Clean | all | 0.63 / 0.72 / 0.93 | 0.60 / 0.68 | 0.64 / 0.74 / 0.95 | 0.61 / 0.69 | 2668 / 0, 2057 / 0 |
| fr1 reproj | TransL5 | 10 | 1.99 / 2.08 / 2.13 | 2.00 / 2.06 | 2.33 / 3.03 / 2.97 | 2.69 / 2.54 | 9 / 0, 7 / 0 |
| fr1 reproj | TransL5 | 30 | 1.90 / 2.01 / 1.99 | 1.93 / 1.89 | 2.12 / 2.39 / 2.31 | 2.25 / 2.17 | 27 / 0, 20 / 0 |
| fr1 reproj | TransL5 | 100 | 1.69 / 1.72 / 1.93 | 1.70 / 1.80 | 1.78 / 1.80 / 2.05 | 1.80 / 1.90 | 89 / 0, 70 / 0 |
| fr1 reproj | TransL5 | all | 0.76 / 0.84 / 1.06 | 0.74 / 0.81 | 0.77 / 0.85 / 1.06 | 0.75 / 0.82 | 2668 / 0, 2057 / 0 |
| fr1 reproj | ScaleL5 | 10 | 8.42 / 8.38 / 8.45 | 8.37 / 8.44 | 8.12 / 8.35 / 8.32 | 8.23 / 8.19 | 9 / 0, 7 / 0 |
| fr1 reproj | ScaleL5 | 30 | 8.35 / 8.28 / 8.35 | 8.30 / 8.34 | 8.06 / 8.13 / 8.12 | 8.10 / 8.08 | 27 / 0, 20 / 0 |
| fr1 reproj | ScaleL5 | 100 | 8.21 / 8.23 / 8.29 | 8.21 / 8.23 | 7.98 / 7.98 / 8.04 | 7.98 / 8.01 | 89 / 0, 70 / 0 |
| fr1 reproj | ScaleL5 | all | 7.83 / 7.84 / 7.87 | 7.83 / 7.84 | 7.82 / 7.82 / 7.85 | 7.81 / 7.82 | 2668 / 0, 2057 / 0 |
| fr1 reproj | YawL5 | 10 | 5.29 / 5.25 / 5.32 | 5.25 / 5.30 | 5.33 / 5.75 / 5.97 | 5.68 / 5.44 | 9 / 0, 7 / 0 |
| fr1 reproj | YawL5 | 30 | 5.04 / 5.05 / 5.25 | 5.07 / 5.06 | 5.24 / 5.24 / 5.57 | 5.27 / 5.12 | 27 / 0, 20 / 0 |
| fr1 reproj | YawL5 | 100 | 4.97 / 4.96 / 5.09 | 4.95 / 5.08 | 5.00 / 4.99 / 5.20 | 5.00 / 5.23 | 89 / 0, 70 / 0 |
| fr1 reproj | YawL5 | all | 5.08 / 5.00 / 5.08 | 5.00 / 5.06 | 5.11 / 5.01 / 5.10 | 5.02 / 5.08 | 2668 / 0, 2057 / 0 |
| fr3 kabsch | Clean | 10 | 1.80 / 1.88 / 1.92 | 1.82 / 1.84 | 2.79 / 2.86 / 3.08 | 2.83 / 2.81 | 9 / 0, 7 / 0 |
| fr3 kabsch | Clean | 30 | 1.80 / 1.78 / 1.97 | 1.78 / 1.93 | 2.61 / 2.60 / 3.00 | 2.57 / 2.87 | 27 / 0, 21 / 0 |
| fr3 kabsch | Clean | 100 | 1.68 / 1.70 / 1.75 | 1.67 / 1.65 | 2.48 / 2.53 / 2.90 | 2.56 / 2.53 | 88 / 0, 69 / 0 |
| fr3 kabsch | Clean | all | 1.47 / 1.53 / 1.54 | 1.50 / 1.46 | 2.11 / 2.22 / 2.25 | 2.20 / 1.99 | 755 / 0, 583 / 0 |
| fr3 kabsch | TransL5 | 10 | 2.11 / 2.19 / 2.29 | 2.16 / 2.22 | 2.91 / 2.97 / 3.17 | 2.95 / 2.93 | 9 / 0, 7 / 0 |
| fr3 kabsch | TransL5 | 30 | 2.10 / 2.08 / 2.28 | 2.07 / 2.23 | 2.75 / 2.72 / 3.14 | 2.70 / 2.99 | 27 / 0, 21 / 0 |
| fr3 kabsch | TransL5 | 100 | 1.97 / 1.98 / 2.04 | 1.95 / 1.99 | 2.58 / 2.65 / 3.01 | 2.67 / 2.65 | 88 / 0, 69 / 0 |
| fr3 kabsch | TransL5 | all | 1.78 / 1.84 / 1.87 | 1.81 / 1.77 | 2.23 / 2.35 / 2.36 | 2.32 / 2.13 | 755 / 0, 583 / 0 |
| fr3 kabsch | ScaleL5 | 10 | 14.06 / 13.97 / 14.13 | 13.99 / 14.10 | 12.20 / 12.21 / 12.27 | 12.21 / 12.20 | 9 / 0, 7 / 0 |
| fr3 kabsch | ScaleL5 | 30 | 13.88 / 13.84 / 14.02 | 13.83 / 14.00 | 12.16 / 12.15 / 12.25 | 12.15 / 12.22 | 27 / 0, 21 / 0 |
| fr3 kabsch | ScaleL5 | 100 | 13.76 / 13.77 / 13.76 | 13.76 / 13.76 | 12.13 / 12.14 / 12.22 | 12.15 / 12.14 | 88 / 0, 69 / 0 |
| fr3 kabsch | ScaleL5 | all | 13.61 / 13.59 / 13.68 | 13.58 / 13.63 | 12.06 / 12.08 / 12.09 | 12.07 / 12.04 | 755 / 0, 583 / 0 |
| fr3 kabsch | YawL5 | 10 | 18.36 / 18.40 / 18.64 | 18.67 / 20.38 | 18.19 / 18.21 / 18.30 | 18.20 / 18.28 | 9 / 0, 7 / 0 |
| fr3 kabsch | YawL5 | 30 | 18.27 / 18.28 / 18.25 | 18.29 / 18.30 | 18.16 / 18.18 / 18.22 | 18.18 / 18.20 | 27 / 0, 21 / 0 |
| fr3 kabsch | YawL5 | 100 | 18.24 / 18.31 / 18.23 | 18.29 / 18.20 | 18.09 / 18.08 / 18.16 | 18.09 / 18.07 | 88 / 0, 69 / 0 |
| fr3 kabsch | YawL5 | all | 18.17 / 18.13 / 18.20 | 18.12 / 18.16 | 17.96 / 17.93 / 17.95 | 17.93 / 17.93 | 755 / 0, 583 / 0 |
| fr3 reproj | Clean | 10 | 1.49 / 1.47 / 1.76 | 1.48 / 1.51 | 3.73 / 3.43 / 4.44 | 3.33 / 3.94 | 9 / 0, 7 / 0 |
| fr3 reproj | Clean | 30 | 1.47 / 1.45 / 1.59 | 1.45 / 1.51 | 3.54 / 3.44 / 4.07 | 3.44 / 3.85 | 27 / 0, 21 / 0 |
| fr3 reproj | Clean | 100 | 1.39 / 1.46 / 1.55 | 1.42 / 1.43 | 3.29 / 3.42 / 4.03 | 3.45 / 3.44 | 90 / 0, 70 / 0 |
| fr3 reproj | Clean | all | 1.29 / 1.23 / 1.29 | 1.24 / 1.27 | 2.92 / 2.77 / 2.63 | 2.88 / 2.92 | 763 / 0, 594 / 0 |
| fr3 reproj | TransL5 | 10 | 1.69 / 1.67 / 2.05 | 1.69 / 1.77 | 3.82 / 3.52 / 4.52 | 3.43 / 4.04 | 9 / 0, 7 / 0 |
| fr3 reproj | TransL5 | 30 | 1.66 / 1.67 / 1.81 | 1.67 / 1.74 | 3.63 / 3.53 / 4.18 | 3.53 / 3.95 | 27 / 0, 21 / 0 |
| fr3 reproj | TransL5 | 100 | 1.59 / 1.67 / 1.64 | 1.61 / 1.62 | 3.38 / 3.50 / 4.10 | 3.54 / 3.54 | 90 / 0, 70 / 0 |
| fr3 reproj | TransL5 | all | 1.49 / 1.45 / 1.51 | 1.46 / 1.47 | 3.00 / 2.86 / 2.73 | 2.97 / 3.02 | 763 / 0, 594 / 0 |
| fr3 reproj | ScaleL5 | 10 | 13.79 / 13.73 / 13.83 | 13.73 / 13.81 | 12.45 / 12.36 / 12.68 | 12.33 / 12.51 | 9 / 0, 7 / 0 |
| fr3 reproj | ScaleL5 | 30 | 13.55 / 13.62 / 13.65 | 13.62 / 13.65 | 12.39 / 12.36 / 12.55 | 12.36 / 12.48 | 27 / 0, 21 / 0 |
| fr3 reproj | ScaleL5 | 100 | 13.46 / 13.53 / 13.52 | 13.51 / 13.49 | 12.32 / 12.36 / 12.54 | 12.37 / 12.36 | 90 / 0, 70 / 0 |
| fr3 reproj | ScaleL5 | all | 13.27 / 13.30 / 13.34 | 13.30 / 13.30 | 12.23 / 12.19 / 12.16 | 12.22 / 12.23 | 763 / 0, 594 / 0 |
| fr3 reproj | YawL5 | 10 | 18.27 / 18.34 / 18.53 | 18.43 / 20.32 | 18.35 / 18.42 / 18.53 | 18.46 / 18.51 | 9 / 0, 7 / 0 |
| fr3 reproj | YawL5 | 30 | 18.20 / 18.22 / 18.19 | 18.22 / 18.18 | 18.43 / 18.39 / 18.40 | 18.39 / 18.44 | 27 / 0, 21 / 0 |
| fr3 reproj | YawL5 | 100 | 18.19 / 18.22 / 18.23 | 18.21 / 18.17 | 18.38 / 18.38 / 18.50 | 18.38 / 18.35 | 90 / 0, 70 / 0 |
| fr3 reproj | YawL5 | all | 18.11 / 18.11 / 18.11 | 18.10 / 18.07 | 18.23 / 18.21 / 18.11 | 18.23 / 18.16 | 763 / 0, 594 / 0 |

- Convergence: 85 of the 8,512 scored solutions ended at the iteration limit (30 with prior, 100 without) instead of the step / cost criterion — 80 of them one loop draw of fr1 Kabsch (100 loops, 10 % outliers, draw 0, all settings) and 5 in fr3 YawL5 with 10 loops; their values are in line with the neighbouring cells. — [out_exp3_fr1_kabsch_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3_fr1_kabsch_k3.json)
- The textbook formulation for a locally consistent input [SIMULATED] (script `exp3e.py`): the input used as odometry — between-factors X_{i+1}⁻¹ X_i with σ 1 cm / 0.5° — plus loop edges, no absolute prior; variant A also keeps the real Kabsch edges, variant B does not. Unaligned centre RMSE (cm), medians of three loop draws:

| scene | input | input error | loops | A (Kabsch edges + between + loops): Y0=X0 / mean / first-20 | B (between + loops only): Y0=X0 / mean / first-20 | B shape error |
|---|---|---|---|---|---|---|
| fr1 | Clean | 0.00 | 0 | 3.76 / 2.75 / 3.72 | 0.00 / 0.00 / 0.00 | 0.00 |
| fr1 | Clean | 0.00 | 10 | 2.57 / 2.05 / 2.82 | 1.84 / 1.16 / 1.84 | 1.15 |
| fr1 | Clean | 0.00 | 30 | 2.87 / 1.50 / 2.22 | 1.18 / 0.69 / 1.20 | 0.66 |
| fr1 | Clean | 0.00 | 100 | 2.22 / 1.10 / 1.55 | 1.41 / 0.68 / 1.24 | 0.67 |
| fr1 | Clean | 0.00 | all | 1.78 / 0.52 / 0.77 | 0.81 / 0.46 / 0.60 | 0.43 |
| fr1 | ScaleL4 | 2.25 | 0 | 4.14 / 3.30 / 4.28 | 2.25 / 2.25 / 2.25 | 1.41 |
| fr1 | ScaleL4 | 2.25 | 10 | 2.79 / 2.81 / 2.95 | 2.60 / 2.52 / 2.61 | 1.80 |
| fr1 | ScaleL4 | 2.25 | 30 | 3.02 / 2.35 / 2.46 | 2.50 / 2.19 / 2.49 | 1.30 |
| fr1 | ScaleL4 | 2.25 | 100 | 2.29 / 2.15 / 1.91 | 2.21 / 2.05 / 2.10 | 1.06 |
| fr1 | ScaleL4 | 2.25 | all | 1.75 / 1.83 / 1.06 | 1.06 / 1.81 / 1.05 | 0.44 |
| fr1 | YawL4 | 1.39 | 0 | 3.52 / 2.61 / 3.49 | 1.39 / 1.39 / 1.39 | 0.73 |
| fr1 | YawL4 | 1.39 | 10 | 2.60 / 2.18 / 2.90 | 1.99 / 1.63 / 1.99 | 1.14 |
| fr1 | YawL4 | 1.39 | 30 | 2.83 / 1.77 / 2.25 | 1.31 / 1.53 / 1.33 | 0.66 |
| fr1 | YawL4 | 1.39 | 100 | 2.17 / 1.50 / 1.60 | 1.35 / 1.47 / 1.30 | 0.67 |
| fr1 | YawL4 | 1.39 | all | 1.71 / 1.43 / 0.76 | 0.76 / 1.45 / 0.63 | 0.43 |
| fr1 | ScaleL5 | 10.00 | 0 | 6.19 / 8.64 / 7.05 | 10.00 / 10.00 / 10.00 | 6.28 |
| fr1 | ScaleL5 | 10.00 | 10 | 4.28 / 8.42 / 4.75 | 9.22 / 9.80 / 9.24 | 5.95 |
| fr1 | ScaleL5 | 10.00 | 30 | 4.29 / 8.18 / 4.52 | 8.65 / 9.34 / 8.65 | 5.15 |
| fr1 | ScaleL5 | 10.00 | 100 | 3.64 / 8.09 / 4.14 | 6.27 / 8.67 / 6.40 | 3.79 |
| fr1 | ScaleL5 | 10.00 | all | 1.98 / 7.81 / 2.69 | 2.61 / 7.82 / 3.00 | 0.63 |
| fr1 | YawL5 | 5.72 | 0 | 3.29 / 4.94 / 3.33 | 5.72 / 5.72 / 5.72 | 3.03 |
| fr1 | YawL5 | 5.72 | 10 | 2.78 / 5.08 / 3.27 | 2.69 / 5.11 / 2.69 | 1.13 |
| fr1 | YawL5 | 5.72 | 30 | 2.77 / 5.04 / 2.52 | 1.82 / 5.18 / 1.82 | 0.68 |
| fr1 | YawL5 | 5.72 | 100 | 2.09 / 5.00 / 1.88 | 1.46 / 5.20 / 1.52 | 0.67 |
| fr1 | YawL5 | 5.72 | all | 1.52 / 5.20 / 0.91 | 0.75 / 5.24 / 0.92 | 0.43 |
| fr1 | TransL5 | 7.50 | 0 | 9.62 / 7.52 / 9.04 | 7.50 / 7.50 / 7.50 | 7.47 |
| fr1 | TransL5 | 7.50 | 10 | 8.49 / 7.40 / 8.53 | 9.16 / 8.08 / 9.14 | 8.00 |
| fr1 | TransL5 | 7.50 | 30 | 7.95 / 6.82 / 7.37 | 7.94 / 7.62 / 7.94 | 7.60 |
| fr1 | TransL5 | 7.50 | 100 | 7.67 / 6.59 / 6.93 | 7.85 / 7.49 / 7.66 | 7.42 |
| fr1 | TransL5 | 7.50 | all | 7.60 / 2.50 / 4.41 | 8.49 / 3.27 / 5.21 | 3.21 |
| fr3 | Clean | 0.00 | 0 | 5.21 / 1.59 / 4.70 | 0.00 / 0.00 / 0.00 | 0.00 |
| fr3 | Clean | 0.00 | 10 | 3.17 / 1.22 / 2.64 | 2.54 / 0.84 / 2.04 | 0.84 |
| fr3 | Clean | 0.00 | 30 | 2.67 / 1.17 / 2.18 | 1.96 / 0.69 / 1.49 | 0.68 |
| fr3 | Clean | 0.00 | 100 | 2.16 / 1.04 / 1.89 | 1.28 / 0.68 / 0.88 | 0.68 |
| fr3 | Clean | 0.00 | all | 1.60 / 0.92 / 1.36 | 1.42 / 0.80 / 1.00 | 0.79 |
| fr3 | ScaleL4 | 3.58 | 0 | 5.40 / 3.27 / 4.48 | 3.58 / 3.58 / 3.58 | 2.38 |
| fr3 | ScaleL4 | 3.58 | 10 | 3.27 / 3.14 / 2.85 | 3.64 / 3.45 / 3.52 | 2.17 |
| fr3 | ScaleL4 | 3.58 | 30 | 2.87 / 3.12 / 2.39 | 3.41 / 3.51 / 3.32 | 2.26 |
| fr3 | ScaleL4 | 3.58 | 100 | 2.47 / 3.03 / 2.30 | 2.92 / 3.40 / 3.00 | 2.09 |
| fr3 | ScaleL4 | 3.58 | all | 1.88 / 3.01 / 1.98 | 2.85 / 3.43 / 2.95 | 2.15 |
| fr3 | YawL4 | 4.82 | 0 | 3.83 / 4.43 / 2.79 | 4.82 / 4.82 / 4.82 | 2.44 |
| fr3 | YawL4 | 4.82 | 10 | 2.82 / 4.38 / 2.05 | 2.72 / 4.27 / 1.94 | 0.83 |
| fr3 | YawL4 | 4.82 | 30 | 2.49 / 4.36 / 1.75 | 1.82 / 4.27 / 1.46 | 0.68 |
| fr3 | YawL4 | 4.82 | 100 | 2.05 / 4.35 / 1.63 | 1.07 / 4.30 / 1.06 | 0.68 |
| fr3 | YawL4 | 4.82 | all | 1.57 / 4.31 / 1.22 | 1.40 / 4.29 / 0.96 | 0.80 |
| fr3 | ScaleL5 | 15.88 | 0 | 8.56 / 13.21 / 7.98 | 15.88 / 15.88 / 15.88 | 10.54 |
| fr3 | ScaleL5 | 15.88 | 10 | 7.33 / 13.11 / 8.53 | 13.78 / 15.66 / 14.41 | 10.22 |
| fr3 | ScaleL5 | 15.88 | 30 | 6.61 / 12.94 / 8.34 | 12.17 / 15.02 / 13.50 | 9.20 |
| fr3 | ScaleL5 | 15.88 | 100 | 6.25 / 12.85 / 8.22 | 11.06 / 14.59 / 12.61 | 8.48 |
| fr3 | ScaleL5 | 15.88 | all | 5.62 / 12.74 / 7.70 | 10.21 / 14.30 / 11.55 | 7.97 |
| fr3 | YawL5 | 20.19 | 0 | 8.98 / 18.43 / 8.98 | 20.19 / 20.19 / 20.19 | 10.15 |
| fr3 | YawL5 | 20.19 | 10 | 2.00 / 17.90 / 2.20 | 2.24 / 17.79 / 3.29 | 0.81 |
| fr3 | YawL5 | 20.19 | 30 | 1.99 / 17.85 / 2.43 | 1.95 / 17.75 / 3.35 | 0.73 |
| fr3 | YawL5 | 20.19 | 100 | 1.64 / 17.83 / 2.71 | 0.94 / 17.77 / 3.05 | 0.71 |
| fr3 | YawL5 | 20.19 | all | 1.50 / 17.78 / 2.72 | 1.36 / 17.76 / 2.77 | 0.82 |
| fr3 | TransL5 | 12.54 | 0 | 13.39 / 12.08 / 13.85 | 12.54 / 12.54 / 12.54 | 12.51 |
| fr3 | TransL5 | 12.54 | 10 | 13.13 / 12.03 / 12.49 | 13.47 / 12.89 / 13.63 | 12.82 |
| fr3 | TransL5 | 12.54 | 30 | 13.42 / 11.92 / 12.70 | 13.73 / 12.67 / 13.14 | 12.65 |
| fr3 | TransL5 | 12.54 | 100 | 15.40 / 11.47 / 11.90 | 13.59 / 12.44 / 12.57 | 12.41 |
| fr3 | TransL5 | 12.54 | all | 17.00 / 9.90 / 10.26 | 18.20 / 10.76 / 11.44 | 10.73 |

- Reading of that table [SIMULATED]: for yaw drift this is the configuration in which loop closure works as in the textbooks — fr3 YawL4 4.82 → 2.72 cm with 10 loops and 1.07 with 100 (B, Y_0 = X_0), fr3 YawL5 20.19 → 2.24 → 0.94, fr1 YawL5 5.72 → 2.69 → 1.46, against 3.7–3.9 cm (fr3) and 3.0 cm (fr1) for the image-based edges alone with the first-20 anchor. For scale drift the loops add little (B: fr3 ScaleL5 15.88 → 11.06 with 100 loops) and the metric Kabsch edges are needed (A, Y_0 = X_0: 6.25; fr3 ScaleL4 3.58 → 2.47; fr1 ScaleL5 10.00 → 3.64). A clean input is made worse by the loop noise (B: 0 → 0.68–1.41 cm with 100 loops; A: 1.04–2.22 cm), a jittered input is not handled at all (7–18 cm; 48 of the 792 entries, all TransL5, ended at the iteration limit), and the mean anchor again returns the input's rigid offset (fr3 YawL5: 17.8 cm at every loop count). — [out_exp3e.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3e.json)
- With loop edges, drift of a locally consistent input becomes detectable without the reference [SIMULATED] (script `exp3f.py`): median residual of the loop edges evaluated at the input X, translation cm / rotation deg, median and range over 10 loop draws (one for "all"):

| scene | loops | Clean (noise floor) | ScaleL4 | YawL4 | ScaleL5 | YawL5 |
|---|---|---|---|---|---|---|
| fr1 | 10 | 2.5 (1.8–3.2) / 1.37 (0.80–1.73) | 2.6 (2.1–3.6) / 1.37 (0.80–1.73) | 2.9 (1.8–4.2) / 1.66 (1.30–1.82) | 4.2 (3.4–5.2) / 1.37 (0.80–1.73) | 4.9 (2.2–7.7) / 3.74 (1.62–4.87) |
| fr1 | 30 | 2.3 (2.0–2.5) / 1.14 (0.95–1.33) | 2.4 (1.8–2.7) / 1.14 (0.95–1.33) | 2.5 (2.0–3.0) / 1.43 (1.14–1.78) | 3.7 (3.0–4.2) / 1.14 (0.95–1.33) | 5.0 (3.1–6.3) / 3.90 (2.28–4.36) |
| fr1 | 100 | 2.4 (2.1–2.7) / 1.38 (1.03–1.57) | 2.5 (2.0–2.8) / 1.38 (1.03–1.57) | 2.7 (2.0–3.1) / 1.53 (1.24–1.66) | 3.9 (3.1–4.3) / 1.38 (1.03–1.57) | 5.8 (3.6–6.2) / 3.98 (3.11–4.38) |
| fr1 | all | 2.3 (2.3–2.3) / 1.31 (1.31–1.31) | 2.5 (2.5–2.5) / 1.31 (1.31–1.31) | 2.7 (2.7–2.7) / 1.53 (1.53–1.53) | 3.8 (3.8–3.8) / 1.31 (1.31–1.31) | 5.3 (5.3–5.3) / 3.83 (3.83–3.83) |
| fr3 | 10 | 2.7 (2.2–3.6) / 1.07 (0.76–1.24) | 3.2 (2.5–4.1) / 1.07 (0.76–1.24) | 7.8 (4.5–9.7) / 2.30 (1.42–2.49) | 5.9 (3.8–6.7) / 1.07 (0.76–1.24) | 28.0 (10.4–37.0) / 7.55 (4.62–8.30) |
| fr3 | 30 | 3.0 (2.6–3.7) / 1.11 (0.72–1.24) | 3.3 (2.7–4.0) / 1.11 (0.72–1.24) | 7.8 (5.4–8.6) / 2.23 (1.83–2.42) | 5.5 (4.0–7.1) / 1.11 (0.72–1.24) | 28.0 (7.0–30.3) / 7.49 (3.17–7.86) |
| fr3 | 100 | 3.0 (2.8–3.5) / 0.92 (0.83–1.11) | 3.2 (3.0–3.6) / 0.92 (0.83–1.11) | 7.6 (7.0–8.1) / 2.12 (1.90–2.27) | 5.2 (4.9–5.3) / 0.92 (0.83–1.11) | 27.7 (25.9–28.8) / 7.52 (7.06–7.73) |
| fr3 | all | 3.1 (3.1–3.1) / 1.08 (1.08–1.08) | 3.4 (3.4–3.4) / 1.08 (1.08–1.08) | 7.5 (7.5–7.5) / 2.14 (2.14–2.14) | 5.3 (5.3–5.3) / 1.08 (1.08–1.08) | 28.1 (28.1–28.1) / 7.47 (7.47–7.47) |

  With 100 loops the Clean level is 2.4 cm / 1.4° (fr1) and 3.0 cm / 0.9° (fr3); YawL5 (5.8 cm / 4.0°; 27.7 cm / 7.5°), ScaleL5 (3.9 cm; 5.2 cm) and fr3 YawL4 (7.6 cm / 2.1°) stand clear of it, while fr1 YawL4 (2.7 cm / 1.5°) and both ScaleL4 inputs (2.5 cm; 3.2 cm) are inside its range. — [out_exp3f.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3f.json)
- Full tables without outliers [SIMULATED] (unaligned centre RMSE cm / rotation RMS deg [SE(3)-aligned centre RMSE cm]); the per-input outlier tables for all eight inputs are in `tables_exp3.md` in the scratch folder:

**fr1, kabsch edges (k3) + SIMULATED loop edges**

candidates 2999; loop noise = bootstrap of the 141 real gap-10 edge errors (RMS 3.71 cm / 1.92 deg, median 2.34 cm / 1.31 deg)

No outliers. Unaligned centre RMSE cm / rotation RMS deg [SE(3)-aligned centre RMSE cm]; median of 3 loop draws (1 for 'all').

| input | loops | prior x1 | prior x4 | prior x16 | none Y0=X0 | none mean | none first20 |
|---|---|---|---|---|---|---|---|
| Clean | 0 | 2.41 / 1.30 [2.32] | 2.93 / 1.97 [2.71] | 3.12 / 2.30 [2.89] | 4.69 / 2.44 [2.92] | 3.15 / 2.34 [2.92] | 3.26 / 2.61 [2.92] |
| Clean | 10 | 2.50 / 1.31 [2.43] | 3.26 / 1.83 [3.10] | 3.40 / 1.92 [3.22] | 4.62 / 2.27 [3.23] | 3.41 / 1.93 [3.23] | 4.28 / 2.88 [3.23] |
| Clean | 30 | 2.32 / 1.23 [2.23] | 2.66 / 1.63 [2.53] | 2.71 / 1.69 [2.57] | 5.40 / 2.08 [2.58] | 2.71 / 1.70 [2.58] | 3.85 / 2.36 [2.58] |
| Clean | 100 | 2.04 / 1.11 [1.95] | 2.21 / 1.38 [2.10] | 2.23 / 1.42 [2.12] | 5.02 / 1.64 [2.12] | 2.23 / 1.42 [2.12] | 3.01 / 1.94 [2.12] |
| Clean | all | 0.81 / 0.47 [0.80] | 0.84 / 0.49 [0.82] | 0.84 / 0.50 [0.82] | 3.67 / 1.31 [0.82] | 0.84 / 0.50 [0.82] | 1.18 / 0.56 [0.82] |
| TransL5 | 0 | 2.47 / 1.29 [2.38] | 2.92 / 1.99 [2.70] | 3.13 / 2.31 [2.89] | 9.62 / 2.44 [2.92] | 3.16 / 2.34 [2.92] | 4.46 / 2.63 [2.92] |
| TransL5 | 10 | 2.56 / 1.31 [2.47] | 3.26 / 1.84 [3.09] | 3.41 / 1.93 [3.22] | 8.97 / 2.27 [3.23] | 3.42 / 1.94 [3.23] | 5.04 / 2.91 [3.23] |
| TransL5 | 30 | 2.35 / 1.23 [2.25] | 2.67 / 1.64 [2.52] | 2.72 / 1.70 [2.57] | 10.15 / 2.08 [2.58] | 2.73 / 1.71 [2.58] | 4.88 / 2.40 [2.58] |
| TransL5 | 100 | 2.07 / 1.12 [1.96] | 2.23 / 1.39 [2.09] | 2.25 / 1.43 [2.12] | 9.73 / 1.64 [2.12] | 2.25 / 1.43 [2.12] | 3.94 / 1.98 [2.12] |
| TransL5 | all | 0.90 / 0.48 [0.78] | 0.93 / 0.50 [0.81] | 0.93 / 0.51 [0.82] | 8.79 / 1.31 [0.82] | 0.93 / 0.51 [0.82] | 2.72 / 0.56 [0.82] |
| ScaleL4 | 0 | 3.09 / 1.31 [2.47] | 3.42 / 1.98 [2.73] | 3.58 / 2.30 [2.89] | 4.69 / 2.44 [2.92] | 3.60 / 2.34 [2.92] | 3.40 / 2.61 [2.92] |
| ScaleL4 | 10 | 3.20 / 1.32 [2.59] | 3.74 / 1.83 [3.15] | 3.82 / 1.93 [3.23] | 4.62 / 2.27 [3.23] | 3.83 / 1.93 [3.23] | 4.46 / 2.88 [3.23] |
| ScaleL4 | 30 | 2.99 / 1.24 [2.35] | 3.20 / 1.63 [2.54] | 3.23 / 1.69 [2.57] | 5.40 / 2.08 [2.58] | 3.23 / 1.70 [2.58] | 3.91 / 2.36 [2.58] |
| ScaleL4 | 100 | 2.77 / 1.12 [2.10] | 2.83 / 1.38 [2.12] | 2.83 / 1.42 [2.12] | 5.02 / 1.64 [2.12] | 2.83 / 1.42 [2.12] | 3.02 / 1.94 [2.12] |
| ScaleL4 | all | 1.94 / 0.47 [0.82] | 1.94 / 0.49 [0.82] | 1.94 / 0.50 [0.82] | 3.67 / 1.31 [0.82] | 1.94 / 0.50 [0.82] | 1.30 / 0.56 [0.82] |
| YawL4 | 0 | 2.67 / 1.63 [2.46] | 3.00 / 2.17 [2.72] | 3.16 / 2.48 [2.88] | 4.69 / 2.44 [2.92] | 3.20 / 2.53 [2.92] | 3.27 / 2.63 [2.92] |
| YawL4 | 10 | 2.62 / 1.65 [2.39] | 3.27 / 2.08 [3.08] | 3.42 / 2.16 [3.22] | 4.62 / 2.27 [3.23] | 3.43 / 2.17 [3.23] | 4.33 / 2.92 [3.23] |
| YawL4 | 30 | 2.51 / 1.53 [2.28] | 2.77 / 1.86 [2.53] | 2.81 / 1.92 [2.57] | 5.40 / 2.08 [2.58] | 2.82 / 1.92 [2.58] | 3.85 / 2.39 [2.58] |
| YawL4 | 100 | 2.22 / 1.44 [1.98] | 2.34 / 1.67 [2.09] | 2.37 / 1.70 [2.12] | 5.02 / 1.64 [2.12] | 2.37 / 1.70 [2.12] | 3.01 / 1.97 [2.12] |
| YawL4 | all | 1.55 / 0.89 [0.80] | 1.57 / 0.90 [0.82] | 1.57 / 0.90 [0.82] | 3.67 / 1.31 [0.82] | 1.57 / 0.90 [0.82] | 1.15 / 0.55 [0.82] |
| ScaleL4+TransL5 | 0 | 3.11 / 1.30 [2.46] | 3.43 / 2.00 [2.72] | 3.60 / 2.31 [2.89] | 9.62 / 2.44 [2.92] | 3.62 / 2.35 [2.92] | 4.75 / 2.63 [2.92] |
| ScaleL4+TransL5 | 10 | 3.18 / 1.31 [2.54] | 3.76 / 1.84 [3.15] | 3.85 / 1.93 [3.23] | 8.97 / 2.27 [3.23] | 3.85 / 1.94 [3.23] | 5.16 / 2.91 [3.23] |
| ScaleL4+TransL5 | 30 | 2.98 / 1.24 [2.31] | 3.22 / 1.64 [2.54] | 3.25 / 1.70 [2.57] | 10.15 / 2.08 [2.58] | 3.25 / 1.71 [2.58] | 5.10 / 2.40 [2.58] |
| ScaleL4+TransL5 | 100 | 2.77 / 1.12 [2.04] | 2.86 / 1.39 [2.11] | 2.87 / 1.43 [2.12] | 9.73 / 1.64 [2.12] | 2.87 / 1.43 [2.12] | 4.16 / 1.98 [2.12] |
| ScaleL4+TransL5 | all | 2.00 / 0.48 [0.80] | 2.01 / 0.50 [0.82] | 2.01 / 0.51 [0.82] | 8.79 / 1.31 [0.82] | 2.01 / 0.51 [0.82] | 3.06 / 0.56 [0.82] |
| YawL4+TransL5 | 0 | 2.73 / 1.64 [2.52] | 2.98 / 2.19 [2.71] | 3.16 / 2.50 [2.87] | 9.62 / 2.44 [2.92] | 3.20 / 2.54 [2.92] | 4.49 / 2.65 [2.92] |
| YawL4+TransL5 | 10 | 2.64 / 1.66 [2.44] | 3.27 / 2.10 [3.08] | 3.42 / 2.18 [3.22] | 8.97 / 2.27 [3.23] | 3.43 / 2.18 [3.23] | 5.08 / 2.94 [3.23] |
| YawL4+TransL5 | 30 | 2.54 / 1.54 [2.30] | 2.77 / 1.87 [2.52] | 2.82 / 1.93 [2.57] | 10.15 / 2.08 [2.58] | 2.82 / 1.94 [2.58] | 4.90 / 2.43 [2.58] |
| YawL4+TransL5 | 100 | 2.24 / 1.46 [1.99] | 2.35 / 1.68 [2.09] | 2.39 / 1.71 [2.12] | 9.73 / 1.64 [2.12] | 2.39 / 1.71 [2.12] | 3.96 / 2.01 [2.12] |
| YawL4+TransL5 | all | 1.58 / 0.91 [0.79] | 1.61 / 0.92 [0.81] | 1.62 / 0.92 [0.82] | 8.79 / 1.31 [0.82] | 1.62 / 0.92 [0.82] | 2.73 / 0.56 [0.82] |
| ScaleL5 | 0 | 8.90 / 1.33 [4.25] | 8.37 / 2.02 [2.88] | 8.39 / 2.31 [2.90] | 4.69 / 2.44 [2.92] | 8.40 / 2.34 [2.92] | 4.26 / 2.61 [2.92] |
| ScaleL5 | 10 | 8.87 / 1.33 [4.19] | 8.50 / 1.84 [3.26] | 8.50 / 1.93 [3.24] | 4.62 / 2.27 [3.23] | 8.50 / 1.94 [3.23] | 4.75 / 2.88 [3.23] |
| ScaleL5 | 30 | 8.70 / 1.27 [3.84] | 8.26 / 1.65 [2.62] | 8.25 / 1.70 [2.58] | 5.40 / 2.08 [2.58] | 8.25 / 1.70 [2.58] | 4.50 / 2.36 [2.58] |
| ScaleL5 | 100 | 8.52 / 1.15 [3.42] | 8.12 / 1.39 [2.21] | 8.10 / 1.42 [2.13] | 5.02 / 1.64 [2.12] | 8.10 / 1.42 [2.12] | 3.56 / 1.95 [2.12] |
| ScaleL5 | all | 7.86 / 0.48 [1.00] | 7.83 / 0.49 [0.82] | 7.83 / 0.50 [0.82] | 3.67 / 1.31 [0.82] | 7.83 / 0.50 [0.82] | 2.42 / 0.56 [0.82] |
| YawL5 | 0 | 6.02 / 4.10 [3.84] | 5.72 / 4.00 [3.20] | 5.51 / 4.14 [2.84] | 4.69 / 2.44 [2.92] | 5.54 / 4.18 [2.92] | 3.35 / 2.70 [2.92] |
| YawL5 | 10 | 5.44 / 3.89 [2.86] | 5.55 / 3.97 [3.02] | 5.66 / 4.00 [3.22] | 4.62 / 2.27 [3.23] | 5.67 / 4.00 [3.23] | 4.52 / 3.02 [3.23] |
| YawL5 | 30 | 5.22 / 3.73 [2.39] | 5.38 / 3.77 [2.53] | 5.44 / 3.79 [2.57] | 5.40 / 2.08 [2.58] | 5.45 / 3.79 [2.58] | 3.91 / 2.50 [2.58] |
| YawL5 | 100 | 5.10 / 3.62 [2.10] | 5.22 / 3.70 [2.10] | 5.25 / 3.71 [2.12] | 5.02 / 1.64 [2.12] | 5.25 / 3.71 [2.12] | 3.04 / 2.07 [2.12] |
| YawL5 | all | 5.21 / 3.29 [0.83] | 5.24 / 3.28 [0.82] | 5.24 / 3.28 [0.82] | 3.67 / 1.31 [0.82] | 5.24 / 3.28 [0.82] | 1.15 / 0.54 [0.82] |

**fr1, reproj edges (k3) + SIMULATED loop edges**

candidates 2999; loop noise = bootstrap of the 141 real gap-10 edge errors (RMS 3.38 cm / 2.08 deg, median 1.93 cm / 1.16 deg)

No outliers. Unaligned centre RMSE cm / rotation RMS deg [SE(3)-aligned centre RMSE cm]; median of 3 loop draws (1 for 'all').

| input | loops | prior x1 | prior x4 | prior x16 | none Y0=X0 | none mean | none first20 |
|---|---|---|---|---|---|---|---|
| Clean | 0 | 1.90 / 1.21 [1.88] | 3.06 / 1.95 [2.97] | 4.26 / 2.30 [4.10] | 7.14 / 3.42 [4.28] | 4.46 / 2.36 [4.28] | 8.47 / 4.54 [4.28] |
| Clean | 10 | 1.83 / 1.17 [1.82] | 2.24 / 1.73 [2.23] | 2.29 / 1.83 [2.28] | 2.49 / 1.99 [2.28] | 2.29 / 1.84 [2.28] | 4.74 / 2.74 [2.28] |
| Clean | 30 | 1.74 / 1.14 [1.71] | 2.05 / 1.67 [2.00] | 2.08 / 1.76 [2.03] | 2.73 / 1.85 [2.04] | 2.08 / 1.76 [2.04] | 3.96 / 2.56 [2.04] |
| Clean | 100 | 1.56 / 1.02 [1.52] | 1.72 / 1.30 [1.66] | 1.73 / 1.34 [1.67] | 2.90 / 1.48 [1.67] | 1.73 / 1.34 [1.67] | 2.73 / 1.94 [1.67] |
| Clean | all | 0.63 / 0.41 [0.63] | 0.64 / 0.43 [0.64] | 0.64 / 0.43 [0.64] | 4.41 / 1.56 [0.64] | 0.64 / 0.43 [0.64] | 0.71 / 0.46 [0.64] |
| TransL5 | 0 | 2.11 / 1.19 [2.05] | 3.10 / 1.96 [2.99] | 4.28 / 2.31 [4.10] | 8.70 / 3.42 [4.28] | 4.47 / 2.36 [4.28] | 7.84 / 4.60 [4.28] |
| TransL5 | 10 | 1.99 / 1.15 [1.93] | 2.28 / 1.72 [2.23] | 2.33 / 1.84 [2.28] | 6.45 / 1.99 [2.28] | 2.33 / 1.85 [2.28] | 4.25 / 2.81 [2.28] |
| TransL5 | 30 | 1.90 / 1.12 [1.84] | 2.09 / 1.67 [2.02] | 2.12 / 1.76 [2.03] | 7.42 / 1.85 [2.04] | 2.12 / 1.77 [2.04] | 3.82 / 2.63 [2.04] |
| TransL5 | 100 | 1.69 / 1.01 [1.60] | 1.77 / 1.30 [1.66] | 1.78 / 1.34 [1.67] | 8.17 / 1.48 [1.67] | 1.78 / 1.35 [1.67] | 2.41 / 2.02 [1.67] |
| TransL5 | all | 0.76 / 0.42 [0.62] | 0.77 / 0.43 [0.64] | 0.77 / 0.44 [0.64] | 10.01 / 1.56 [0.64] | 0.77 / 0.44 [0.64] | 2.32 / 0.51 [0.64] |
| ScaleL4 | 0 | 2.52 / 1.22 [1.80] | 3.51 / 1.96 [2.96] | 4.61 / 2.30 [4.09] | 7.14 / 3.42 [4.28] | 4.79 / 2.36 [4.28] | 8.32 / 4.54 [4.28] |
| ScaleL4 | 10 | 2.48 / 1.18 [1.75] | 2.82 / 1.74 [2.20] | 2.88 / 1.84 [2.27] | 2.49 / 1.99 [2.28] | 2.88 / 1.84 [2.28] | 4.68 / 2.74 [2.28] |
| ScaleL4 | 30 | 2.41 / 1.15 [1.63] | 2.67 / 1.68 [1.97] | 2.72 / 1.76 [2.03] | 2.73 / 1.85 [2.04] | 2.72 / 1.76 [2.04] | 3.94 / 2.56 [2.04] |
| ScaleL4 | 100 | 2.33 / 1.03 [1.49] | 2.44 / 1.30 [1.65] | 2.46 / 1.34 [1.67] | 2.90 / 1.48 [1.67] | 2.46 / 1.34 [1.67] | 2.60 / 1.94 [1.67] |
| ScaleL4 | all | 1.86 / 0.42 [0.64] | 1.86 / 0.43 [0.64] | 1.86 / 0.43 [0.64] | 4.41 / 1.56 [0.64] | 1.86 / 0.43 [0.64] | 0.87 / 0.46 [0.64] |
| YawL4 | 0 | 2.29 / 1.57 [2.05] | 3.48 / 2.17 [3.17] | 4.51 / 2.43 [4.13] | 7.14 / 3.42 [4.28] | 4.67 / 2.47 [4.28] | 8.52 / 4.58 [4.28] |
| YawL4 | 10 | 2.12 / 1.49 [1.87] | 2.46 / 1.91 [2.23] | 2.51 / 2.01 [2.28] | 2.49 / 1.99 [2.28] | 2.51 / 2.02 [2.28] | 4.82 / 2.78 [2.28] |
| YawL4 | 30 | 2.02 / 1.43 [1.74] | 2.30 / 1.87 [2.00] | 2.35 / 1.96 [2.03] | 2.73 / 1.85 [2.04] | 2.35 / 1.97 [2.04] | 4.04 / 2.60 [2.04] |
| YawL4 | 100 | 1.82 / 1.35 [1.56] | 1.89 / 1.58 [1.66] | 1.90 / 1.62 [1.67] | 2.90 / 1.48 [1.67] | 1.90 / 1.62 [1.67] | 2.78 / 1.98 [1.67] |
| YawL4 | all | 1.38 / 0.89 [0.63] | 1.39 / 0.90 [0.64] | 1.39 / 0.90 [0.64] | 4.41 / 1.56 [0.64] | 1.39 / 0.90 [0.64] | 0.72 / 0.47 [0.64] |
| ScaleL4+TransL5 | 0 | 2.65 / 1.20 [1.90] | 3.57 / 1.96 [2.99] | 4.63 / 2.31 [4.10] | 8.70 / 3.42 [4.28] | 4.81 / 2.36 [4.28] | 7.79 / 4.60 [4.28] |
| ScaleL4+TransL5 | 10 | 2.57 / 1.16 [1.79] | 2.87 / 1.73 [2.20] | 2.93 / 1.84 [2.27] | 6.45 / 1.99 [2.28] | 2.93 / 1.85 [2.28] | 4.40 / 2.81 [2.28] |
| ScaleL4+TransL5 | 30 | 2.50 / 1.13 [1.69] | 2.72 / 1.68 [1.98] | 2.76 / 1.76 [2.03] | 7.42 / 1.85 [2.04] | 2.77 / 1.77 [2.04] | 3.94 / 2.63 [2.04] |
| ScaleL4+TransL5 | 100 | 2.40 / 1.02 [1.51] | 2.50 / 1.30 [1.65] | 2.52 / 1.34 [1.67] | 8.17 / 1.48 [1.67] | 2.52 / 1.35 [1.67] | 2.60 / 2.02 [1.67] |
| ScaleL4+TransL5 | all | 1.93 / 0.42 [0.62] | 1.94 / 0.43 [0.64] | 1.94 / 0.44 [0.64] | 10.01 / 1.56 [0.64] | 1.94 / 0.44 [0.64] | 2.70 / 0.51 [0.64] |
| YawL4+TransL5 | 0 | 2.47 / 1.58 [2.22] | 3.51 / 2.18 [3.19] | 4.52 / 2.44 [4.14] | 8.70 / 3.42 [4.28] | 4.67 / 2.48 [4.28] | 7.90 / 4.64 [4.28] |
| YawL4+TransL5 | 10 | 2.26 / 1.49 [1.99] | 2.50 / 1.92 [2.23] | 2.54 / 2.02 [2.28] | 6.45 / 1.99 [2.28] | 2.54 / 2.03 [2.28] | 4.35 / 2.85 [2.28] |
| YawL4+TransL5 | 30 | 2.16 / 1.43 [1.87] | 2.34 / 1.88 [2.02] | 2.37 / 1.97 [2.04] | 7.42 / 1.85 [2.04] | 2.37 / 1.98 [2.04] | 3.92 / 2.67 [2.04] |
| YawL4+TransL5 | 100 | 1.92 / 1.35 [1.64] | 1.93 / 1.59 [1.67] | 1.93 / 1.63 [1.67] | 8.17 / 1.48 [1.67] | 1.93 / 1.63 [1.67] | 2.50 / 2.06 [1.67] |
| YawL4+TransL5 | all | 1.42 / 0.91 [0.62] | 1.44 / 0.92 [0.64] | 1.44 / 0.92 [0.64] | 10.01 / 1.56 [0.64] | 1.44 / 0.92 [0.64] | 2.35 / 0.52 [0.64] |
| ScaleL5 | 0 | 8.51 / 1.26 [3.42] | 8.39 / 1.98 [3.03] | 8.88 / 2.31 [4.10] | 7.14 / 3.42 [4.28] | 8.97 / 2.36 [4.28] | 7.98 / 4.54 [4.28] |
| ScaleL5 | 10 | 8.42 / 1.21 [3.18] | 8.08 / 1.76 [2.10] | 8.12 / 1.84 [2.27] | 2.49 / 1.99 [2.28] | 8.12 / 1.84 [2.28] | 4.79 / 2.74 [2.28] |
| ScaleL5 | 30 | 8.35 / 1.20 [3.00] | 8.03 / 1.70 [1.89] | 8.06 / 1.76 [2.02] | 2.73 / 1.85 [2.04] | 8.06 / 1.76 [2.04] | 4.23 / 2.57 [2.04] |
| ScaleL5 | 100 | 8.21 / 1.07 [2.58] | 7.97 / 1.32 [1.62] | 7.98 / 1.34 [1.67] | 2.90 / 1.48 [1.67] | 7.98 / 1.34 [1.67] | 2.73 / 1.94 [1.67] |
| ScaleL5 | all | 7.83 / 0.43 [0.80] | 7.82 / 0.43 [0.64] | 7.82 / 0.43 [0.64] | 4.41 / 1.56 [0.64] | 7.82 / 0.43 [0.64] | 2.20 / 0.46 [0.64] |
| YawL5 | 0 | 5.94 / 4.10 [3.61] | 6.55 / 4.05 [4.08] | 6.83 / 4.01 [4.26] | 7.14 / 3.42 [4.28] | 6.85 / 4.01 [4.28] | 8.67 / 4.72 [4.28] |
| YawL5 | 10 | 5.29 / 3.76 [2.50] | 5.28 / 3.77 [2.23] | 5.32 / 3.79 [2.28] | 2.49 / 1.99 [2.28] | 5.33 / 3.80 [2.28] | 5.08 / 2.92 [2.28] |
| YawL5 | 30 | 5.04 / 3.67 [1.97] | 5.19 / 3.74 [2.01] | 5.23 / 3.78 [2.03] | 2.73 / 1.85 [2.04] | 5.24 / 3.78 [2.04] | 4.32 / 2.73 [2.04] |
| YawL5 | 100 | 4.97 / 3.58 [1.73] | 4.99 / 3.64 [1.67] | 5.00 / 3.65 [1.67] | 2.90 / 1.48 [1.67] | 5.00 / 3.66 [1.67] | 2.97 / 2.09 [1.67] |
| YawL5 | all | 5.08 / 3.31 [0.64] | 5.11 / 3.31 [0.64] | 5.11 / 3.31 [0.64] | 4.41 / 1.56 [0.64] | 5.11 / 3.31 [0.64] | 0.87 / 0.52 [0.64] |

**fr3, kabsch edges (k3) + SIMULATED loop edges**

candidates 848; loop noise = bootstrap of the 61 real gap-10 edge errors (RMS 4.76 cm / 1.64 deg, median 3.06 cm / 1.08 deg)

No outliers. Unaligned centre RMSE cm / rotation RMS deg [SE(3)-aligned centre RMSE cm]; median of 3 loop draws (1 for 'all').

| input | loops | prior x1 | prior x4 | prior x16 | none Y0=X0 | none mean | none first20 |
|---|---|---|---|---|---|---|---|
| Clean | 0 | 1.81 / 0.76 [1.81] | 2.42 / 1.10 [2.41] | 2.84 / 1.27 [2.83] | 7.29 / 2.07 [3.18] | 3.19 / 1.34 [3.18] | 7.06 / 2.09 [3.18] |
| Clean | 10 | 1.80 / 0.77 [1.80] | 2.54 / 1.09 [2.53] | 2.77 / 1.21 [2.77] | 5.18 / 1.62 [2.79] | 2.79 / 1.22 [2.79] | 4.95 / 1.66 [2.79] |
| Clean | 30 | 1.80 / 0.78 [1.79] | 2.41 / 1.10 [2.40] | 2.60 / 1.18 [2.58] | 4.48 / 1.47 [2.60] | 2.61 / 1.19 [2.60] | 4.31 / 1.52 [2.60] |
| Clean | 100 | 1.68 / 0.75 [1.67] | 2.29 / 1.10 [2.29] | 2.47 / 1.21 [2.46] | 4.08 / 1.47 [2.48] | 2.48 / 1.23 [2.48] | 4.03 / 1.56 [2.48] |
| Clean | all | 1.47 / 0.71 [1.47] | 1.97 / 1.06 [1.96] | 2.10 / 1.15 [2.09] | 3.00 / 1.29 [2.10] | 2.11 / 1.16 [2.10] | 3.14 / 1.41 [2.10] |
| TransL5 | 0 | 2.20 / 0.77 [2.03] | 2.57 / 1.10 [2.43] | 2.91 / 1.28 [2.80] | 12.15 / 2.07 [3.18] | 3.29 / 1.35 [3.18] | 8.32 / 2.44 [3.18] |
| TransL5 | 10 | 2.11 / 0.79 [1.94] | 2.66 / 1.10 [2.53] | 2.88 / 1.22 [2.77] | 12.53 / 1.62 [2.79] | 2.91 / 1.23 [2.79] | 6.03 / 1.92 [2.79] |
| TransL5 | 30 | 2.10 / 0.81 [1.92] | 2.52 / 1.11 [2.38] | 2.72 / 1.20 [2.58] | 12.13 / 1.47 [2.60] | 2.75 / 1.21 [2.60] | 5.41 / 1.84 [2.60] |
| TransL5 | 100 | 1.97 / 0.77 [1.81] | 2.37 / 1.11 [2.26] | 2.56 / 1.23 [2.46] | 12.61 / 1.47 [2.48] | 2.58 / 1.24 [2.48] | 4.64 / 1.76 [2.48] |
| TransL5 | all | 1.78 / 0.75 [1.62] | 2.08 / 1.08 [1.96] | 2.21 / 1.18 [2.09] | 12.20 / 1.29 [2.10] | 2.23 / 1.19 [2.10] | 3.74 / 1.56 [2.10] |
| ScaleL4 | 0 | 3.66 / 0.76 [2.49] | 3.72 / 1.09 [2.57] | 3.84 / 1.26 [2.74] | 7.29 / 2.07 [3.18] | 4.16 / 1.34 [3.18] | 6.79 / 2.09 [3.18] |
| ScaleL4 | 10 | 3.56 / 0.77 [2.35] | 3.69 / 1.09 [2.54] | 3.85 / 1.21 [2.77] | 5.18 / 1.62 [2.79] | 3.87 / 1.22 [2.79] | 4.74 / 1.65 [2.79] |
| ScaleL4 | 30 | 3.53 / 0.78 [2.30] | 3.58 / 1.09 [2.36] | 3.73 / 1.18 [2.58] | 4.48 / 1.47 [2.60] | 3.74 / 1.19 [2.60] | 4.08 / 1.52 [2.60] |
| ScaleL4 | 100 | 3.45 / 0.74 [2.18] | 3.49 / 1.10 [2.23] | 3.63 / 1.21 [2.46] | 4.08 / 1.47 [2.48] | 3.65 / 1.23 [2.48] | 4.02 / 1.56 [2.48] |
| ScaleL4 | all | 3.38 / 0.71 [2.06] | 3.33 / 1.05 [1.98] | 3.40 / 1.15 [2.09] | 3.00 / 1.29 [2.10] | 3.41 / 1.16 [2.10] | 3.23 / 1.41 [2.10] |
| YawL4 | 0 | 5.24 / 1.38 [3.06] | 5.35 / 1.52 [3.22] | 5.00 / 1.61 [2.67] | 7.29 / 2.07 [3.18] | 5.27 / 1.70 [3.18] | 6.63 / 1.99 [3.18] |
| YawL4 | 10 | 4.69 / 1.25 [1.91] | 4.90 / 1.47 [2.46] | 5.04 / 1.58 [2.77] | 5.18 / 1.62 [2.79] | 5.06 / 1.59 [2.79] | 4.55 / 1.59 [2.79] |
| YawL4 | 30 | 4.69 / 1.23 [1.82] | 4.87 / 1.46 [2.34] | 4.98 / 1.55 [2.58] | 4.48 / 1.47 [2.60] | 4.99 / 1.55 [2.60] | 3.95 / 1.44 [2.60] |
| YawL4 | 100 | 4.65 / 1.20 [1.67] | 4.84 / 1.48 [2.23] | 4.94 / 1.58 [2.46] | 4.08 / 1.47 [2.48] | 4.95 / 1.58 [2.48] | 3.73 / 1.50 [2.48] |
| YawL4 | all | 4.58 / 1.18 [1.50] | 4.70 / 1.43 [1.94] | 4.76 / 1.52 [2.09] | 3.00 / 1.29 [2.10] | 4.76 / 1.52 [2.10] | 3.02 / 1.37 [2.10] |
| ScaleL4+TransL5 | 0 | 4.29 / 0.78 [3.05] | 4.02 / 1.10 [2.69] | 4.04 / 1.27 [2.72] | 12.15 / 2.07 [3.18] | 4.35 / 1.35 [3.18] | 8.12 / 2.45 [3.18] |
| ScaleL4+TransL5 | 10 | 4.14 / 0.80 [2.86] | 3.94 / 1.10 [2.57] | 4.07 / 1.22 [2.77] | 12.53 / 1.62 [2.79] | 4.08 / 1.23 [2.79] | 5.83 / 1.92 [2.79] |
| ScaleL4+TransL5 | 30 | 4.09 / 0.82 [2.78] | 3.82 / 1.11 [2.37] | 3.95 / 1.20 [2.57] | 12.13 / 1.47 [2.60] | 3.97 / 1.21 [2.60] | 5.25 / 1.85 [2.60] |
| ScaleL4+TransL5 | 100 | 3.99 / 0.78 [2.65] | 3.73 / 1.10 [2.26] | 3.84 / 1.23 [2.45] | 12.61 / 1.47 [2.48] | 3.85 / 1.24 [2.48] | 4.68 / 1.76 [2.48] |
| ScaleL4+TransL5 | all | 3.90 / 0.76 [2.53] | 3.57 / 1.07 [2.00] | 3.62 / 1.18 [2.09] | 12.20 / 1.29 [2.10] | 3.62 / 1.19 [2.10] | 3.82 / 1.56 [2.10] |
| YawL4+TransL5 | 0 | 5.15 / 1.31 [3.42] | 5.14 / 1.44 [3.38] | 4.68 / 1.52 [2.67] | 12.15 / 2.07 [3.18] | 5.07 / 1.63 [3.18] | 7.87 / 2.34 [3.18] |
| YawL4+TransL5 | 10 | 4.50 / 1.15 [2.24] | 4.58 / 1.37 [2.48] | 4.73 / 1.48 [2.76] | 12.53 / 1.62 [2.79] | 4.80 / 1.50 [2.79] | 5.57 / 1.83 [2.79] |
| YawL4+TransL5 | 30 | 4.50 / 1.13 [2.14] | 4.54 / 1.37 [2.33] | 4.66 / 1.45 [2.58] | 12.13 / 1.47 [2.60] | 4.73 / 1.47 [2.60] | 4.97 / 1.76 [2.60] |
| YawL4+TransL5 | 100 | 4.44 / 1.11 [2.00] | 4.49 / 1.38 [2.21] | 4.61 / 1.48 [2.45] | 12.61 / 1.47 [2.48] | 4.66 / 1.50 [2.48] | 4.36 / 1.68 [2.48] |
| YawL4+TransL5 | all | 4.36 / 1.09 [1.84] | 4.35 / 1.34 [1.95] | 4.41 / 1.43 [2.09] | 12.20 / 1.29 [2.10] | 4.46 / 1.45 [2.10] | 3.42 / 1.49 [2.10] |
| ScaleL5 | 0 | 14.30 / 0.81 [7.97] | 12.77 / 1.17 [4.70] | 12.20 / 1.24 [2.78] | 7.29 / 2.07 [3.18] | 12.29 / 1.34 [3.18] | 7.34 / 2.09 [3.18] |
| ScaleL5 | 10 | 14.06 / 0.81 [7.52] | 12.25 / 1.12 [3.03] | 12.19 / 1.21 [2.77] | 5.18 / 1.62 [2.79] | 12.20 / 1.22 [2.79] | 6.10 / 1.65 [2.79] |
| ScaleL5 | 30 | 13.88 / 0.82 [7.19] | 12.17 / 1.08 [2.67] | 12.15 / 1.18 [2.56] | 4.48 / 1.47 [2.60] | 12.16 / 1.19 [2.60] | 5.91 / 1.52 [2.60] |
| ScaleL5 | 100 | 13.76 / 0.79 [6.95] | 12.13 / 1.08 [2.49] | 12.12 / 1.21 [2.43] | 4.08 / 1.47 [2.48] | 12.13 / 1.23 [2.48] | 5.97 / 1.56 [2.48] |
| ScaleL5 | all | 13.61 / 0.75 [6.65] | 12.11 / 1.04 [2.36] | 12.06 / 1.15 [2.09] | 3.00 / 1.29 [2.10] | 12.06 / 1.16 [2.10] | 5.79 / 1.40 [2.10] |
| YawL5 | 0 | 20.38 / 5.10 [10.31] | 20.04 / 4.86 [9.52] | 17.99 / 4.59 [4.08] | 7.29 / 2.07 [3.18] | 18.48 / 4.80 [3.18] | 5.68 / 1.73 [3.18] |
| YawL5 | 10 | 18.36 / 4.48 [4.75] | 17.66 / 4.49 [2.35] | 17.66 / 4.55 [2.75] | 5.18 / 1.62 [2.79] | 18.19 / 4.70 [2.79] | 3.94 / 1.42 [2.79] |
| YawL5 | 30 | 18.27 / 4.39 [3.65] | 17.68 / 4.47 [2.24] | 17.66 / 4.54 [2.56] | 4.48 / 1.47 [2.60] | 18.16 / 4.66 [2.60] | 3.68 / 1.31 [2.60] |
| YawL5 | 100 | 18.24 / 4.37 [3.30] | 17.68 / 4.47 [2.18] | 17.66 / 4.54 [2.44] | 4.08 / 1.47 [2.48] | 18.09 / 4.64 [2.48] | 3.93 / 1.39 [2.48] |
| YawL5 | all | 18.17 / 4.33 [2.93] | 17.66 / 4.46 [1.92] | 17.63 / 4.52 [2.08] | 3.00 / 1.29 [2.10] | 17.96 / 4.60 [2.10] | 3.69 / 1.35 [2.10] |

**fr3, reproj edges (k3) + SIMULATED loop edges**

candidates 848; loop noise = bootstrap of the 61 real gap-10 edge errors (RMS 3.23 cm / 1.08 deg, median 1.59 cm / 0.72 deg)

No outliers. Unaligned centre RMSE cm / rotation RMS deg [SE(3)-aligned centre RMSE cm]; median of 3 loop draws (1 for 'all').

| input | loops | prior x1 | prior x4 | prior x16 | none Y0=X0 | none mean | none first20 |
|---|---|---|---|---|---|---|---|
| Clean | 0 | 1.50 / 0.65 [1.50] | 3.25 / 1.11 [3.23] | 6.09 / 1.74 [6.07] | 12.31 / 2.68 [8.60] | 8.62 / 2.15 [8.60] | 12.12 / 2.73 [8.60] |
| Clean | 10 | 1.49 / 0.64 [1.48] | 3.18 / 1.01 [3.16] | 3.69 / 1.15 [3.67] | 5.94 / 1.74 [3.71] | 3.73 / 1.16 [3.71] | 5.36 / 1.51 [3.71] |
| Clean | 30 | 1.47 / 0.63 [1.46] | 3.05 / 1.01 [3.02] | 3.50 / 1.12 [3.48] | 5.70 / 1.63 [3.51] | 3.54 / 1.14 [3.51] | 5.60 / 1.46 [3.51] |
| Clean | 100 | 1.39 / 0.59 [1.38] | 2.85 / 0.92 [2.84] | 3.26 / 1.01 [3.24] | 5.03 / 1.30 [3.27] | 3.29 / 1.02 [3.27] | 4.93 / 1.29 [3.27] |
| Clean | all | 1.29 / 0.52 [1.28] | 2.57 / 0.82 [2.56] | 2.89 / 0.90 [2.88] | 4.35 / 1.22 [2.90] | 2.92 / 0.91 [2.90] | 4.27 / 1.12 [2.90] |
| TransL5 | 0 | 1.77 / 0.65 [1.53] | 3.31 / 1.12 [3.19] | 6.22 / 1.75 [6.15] | 12.31 / 2.68 [8.60] | 8.66 / 2.15 [8.60] | 11.75 / 2.63 [8.60] |
| TransL5 | 10 | 1.69 / 0.65 [1.45] | 3.17 / 1.02 [3.05] | 3.76 / 1.16 [3.66] | 12.20 / 1.74 [3.71] | 3.82 / 1.18 [3.71] | 6.15 / 1.77 [3.71] |
| TransL5 | 30 | 1.66 / 0.64 [1.42] | 3.04 / 1.01 [2.92] | 3.57 / 1.14 [3.47] | 11.85 / 1.63 [3.51] | 3.63 / 1.15 [3.51] | 6.56 / 1.80 [3.51] |
| TransL5 | 100 | 1.59 / 0.61 [1.35] | 2.85 / 0.94 [2.73] | 3.32 / 1.04 [3.23] | 12.16 / 1.30 [3.27] | 3.38 / 1.05 [3.27] | 5.61 / 1.59 [3.27] |
| TransL5 | all | 1.49 / 0.57 [1.27] | 2.57 / 0.85 [2.47] | 2.96 / 0.94 [2.87] | 12.18 / 1.22 [2.90] | 3.00 / 0.95 [2.90] | 4.80 / 1.38 [2.90] |
| ScaleL4 | 0 | 3.31 / 0.65 [1.93] | 4.26 / 1.12 [3.30] | 6.88 / 1.77 [6.32] | 12.31 / 2.68 [8.60] | 9.02 / 2.15 [8.60] | 11.46 / 2.73 [8.60] |
| ScaleL4 | 10 | 3.20 / 0.64 [1.74] | 3.99 / 1.00 [2.93] | 4.54 / 1.15 [3.65] | 5.94 / 1.74 [3.71] | 4.59 / 1.16 [3.71] | 5.44 / 1.51 [3.71] |
| ScaleL4 | 30 | 3.10 / 0.63 [1.55] | 3.89 / 1.00 [2.79] | 4.39 / 1.12 [3.46] | 5.70 / 1.63 [3.51] | 4.44 / 1.14 [3.51] | 5.60 / 1.46 [3.51] |
| ScaleL4 | 100 | 3.07 / 0.59 [1.49] | 3.76 / 0.91 [2.63] | 4.20 / 1.01 [3.22] | 5.03 / 1.30 [3.27] | 4.24 / 1.02 [3.27] | 5.13 / 1.29 [3.27] |
| ScaleL4 | all | 3.00 / 0.52 [1.33] | 3.58 / 0.81 [2.36] | 3.93 / 0.90 [2.86] | 4.35 / 1.22 [2.90] | 3.96 / 0.91 [2.90] | 4.48 / 1.12 [2.90] |
| YawL4 | 0 | 5.11 / 1.37 [2.88] | 5.96 / 1.67 [4.21] | 7.99 / 2.17 [6.81] | 12.31 / 2.68 [8.60] | 9.55 / 2.44 [8.60] | 12.00 / 2.78 [8.60] |
| YawL4 | 10 | 4.55 / 1.20 [1.57] | 5.23 / 1.44 [3.04] | 5.61 / 1.55 [3.66] | 5.94 / 1.74 [3.71] | 5.65 / 1.56 [3.71] | 5.34 / 1.43 [3.71] |
| YawL4 | 30 | 4.50 / 1.16 [1.37] | 5.21 / 1.40 [2.91] | 5.54 / 1.50 [3.46] | 5.70 / 1.63 [3.51] | 5.57 / 1.51 [3.51] | 5.47 / 1.40 [3.51] |
| YawL4 | 100 | 4.48 / 1.12 [1.26] | 5.10 / 1.31 [2.73] | 5.39 / 1.39 [3.23] | 5.03 / 1.30 [3.27] | 5.42 / 1.39 [3.27] | 5.02 / 1.24 [3.27] |
| YawL4 | all | 4.46 / 1.05 [1.05] | 4.99 / 1.21 [2.46] | 5.20 / 1.27 [2.87] | 4.35 / 1.22 [2.90] | 5.22 / 1.27 [2.90] | 4.39 / 1.07 [2.90] |
| ScaleL4+TransL5 | 0 | 3.90 / 0.67 [2.48] | 4.49 / 1.14 [3.34] | 7.08 / 1.79 [6.39] | 12.31 / 2.68 [8.60] | 9.11 / 2.15 [8.60] | 11.11 / 2.63 [8.60] |
| ScaleL4+TransL5 | 10 | 3.76 / 0.66 [2.26] | 4.13 / 1.01 [2.84] | 4.71 / 1.16 [3.64] | 12.20 / 1.74 [3.71] | 4.77 / 1.17 [3.71] | 6.24 / 1.77 [3.71] |
| ScaleL4+TransL5 | 30 | 3.63 / 0.65 [2.05] | 4.05 / 1.00 [2.71] | 4.57 / 1.14 [3.45] | 11.85 / 1.63 [3.51] | 4.62 / 1.15 [3.51] | 6.60 / 1.81 [3.51] |
| ScaleL4+TransL5 | 100 | 3.60 / 0.63 [2.00] | 3.91 / 0.93 [2.54] | 4.38 / 1.04 [3.21] | 12.16 / 1.30 [3.27] | 4.43 / 1.05 [3.27] | 5.80 / 1.59 [3.27] |
| ScaleL4+TransL5 | all | 3.50 / 0.59 [1.86] | 3.74 / 0.84 [2.28] | 4.11 / 0.94 [2.85] | 12.18 / 1.22 [2.90] | 4.14 / 0.94 [2.90] | 4.99 / 1.38 [2.90] |
| YawL4+TransL5 | 0 | 4.95 / 1.28 [3.15] | 5.73 / 1.60 [4.29] | 7.85 / 2.10 [6.89] | 12.31 / 2.68 [8.60] | 9.41 / 2.37 [8.60] | 11.57 / 2.66 [8.60] |
| YawL4+TransL5 | 10 | 4.28 / 1.09 [1.79] | 4.86 / 1.33 [2.94] | 5.32 / 1.45 [3.65] | 12.20 / 1.74 [3.71] | 5.42 / 1.47 [3.71] | 6.02 / 1.69 [3.71] |
| YawL4+TransL5 | 30 | 4.25 / 1.05 [1.59] | 4.84 / 1.29 [2.81] | 5.25 / 1.40 [3.46] | 11.85 / 1.63 [3.51] | 5.34 / 1.42 [3.51] | 6.35 / 1.72 [3.51] |
| YawL4+TransL5 | 100 | 4.21 / 1.01 [1.49] | 4.73 / 1.20 [2.64] | 5.08 / 1.28 [3.22] | 12.16 / 1.30 [3.27] | 5.17 / 1.29 [3.27] | 5.56 / 1.50 [3.27] |
| YawL4+TransL5 | all | 4.19 / 0.94 [1.33] | 4.60 / 1.10 [2.37] | 4.88 / 1.17 [2.86] | 12.18 / 1.22 [2.90] | 4.95 / 1.19 [2.90] | 4.75 / 1.29 [2.90] |
| ScaleL5 | 0 | 14.05 / 0.72 [7.50] | 12.88 / 1.26 [4.99] | 13.90 / 1.89 [7.21] | 12.31 / 2.68 [8.60] | 14.67 / 2.15 [8.60] | 9.97 / 2.73 [8.60] |
| ScaleL5 | 10 | 13.79 / 0.70 [7.00] | 12.13 / 0.99 [2.47] | 12.41 / 1.15 [3.58] | 5.94 / 1.74 [3.71] | 12.45 / 1.17 [3.71] | 7.20 / 1.51 [3.71] |
| ScaleL5 | 30 | 13.55 / 0.68 [6.52] | 12.12 / 0.98 [2.41] | 12.36 / 1.12 [3.39] | 5.70 / 1.63 [3.51] | 12.39 / 1.14 [3.51] | 7.39 / 1.47 [3.51] |
| ScaleL5 | 100 | 13.46 / 0.65 [6.34] | 12.08 / 0.88 [2.18] | 12.29 / 1.01 [3.16] | 5.03 / 1.30 [3.27] | 12.32 / 1.02 [3.27] | 7.35 / 1.30 [3.27] |
| ScaleL5 | all | 13.27 / 0.59 [5.92] | 12.04 / 0.78 [1.94] | 12.20 / 0.89 [2.81] | 4.35 / 1.22 [2.90] | 12.23 / 0.91 [2.90] | 6.87 / 1.12 [2.90] |
| YawL5 | 0 | 20.31 / 5.14 [10.25] | 20.34 / 5.06 [10.31] | 19.84 / 5.04 [9.42] | 12.31 / 2.68 [8.60] | 19.43 / 5.02 [8.60] | 11.91 / 2.97 [8.60] |
| YawL5 | 10 | 18.27 / 4.48 [4.54] | 17.69 / 4.50 [2.74] | 17.77 / 4.56 [3.63] | 5.94 / 1.74 [3.71] | 18.35 / 4.70 [3.71] | 5.63 / 1.25 [3.71] |
| YawL5 | 30 | 18.20 / 4.39 [3.21] | 17.68 / 4.45 [2.61] | 17.79 / 4.51 [3.44] | 5.70 / 1.63 [3.51] | 18.43 / 4.67 [3.51] | 5.95 / 1.25 [3.51] |
| YawL5 | 100 | 18.19 / 4.37 [2.84] | 17.70 / 4.39 [2.47] | 17.77 / 4.43 [3.21] | 5.03 / 1.30 [3.27] | 18.38 / 4.57 [3.27] | 5.72 / 1.14 [3.27] |
| YawL5 | all | 18.11 / 4.29 [2.35] | 17.69 / 4.34 [2.19] | 17.74 / 4.38 [2.85] | 4.35 / 1.22 [2.90] | 18.23 / 4.49 [2.90] | 5.41 / 1.01 [2.90] |

#### Code (essential parts; `exp3.py`)

```python
def candidates(sc, G):                                  # from the G-based co-visibility of Experiment 2
    cov = np.load(HERE / f"covis_G_{sc}.npy"); ov = np.minimum(cov, cov.T)
    iu, ju = np.triu_indices(len(G), 11)
    ang = F.rot_angle_deg((F.inv(G[ju]) @ G[iu])[:, :3, :3])
    m = (ov[iu, ju] >= 0.3) & (ang <= 30.0)
    return iu[m], ju[m]

def gap10_errors(E, G):                                 # measured error transforms of the REAL gap-10 edges
    Es = [(i, j, Z) for i, j, Z in E if j - i == 10]
    ii = np.array([e[0] for e in Es]); jj = np.array([e[1] for e in Es]); Z = np.array([e[2] for e in Es])
    return F.inv(Z) @ (F.inv(G[jj]) @ G[ii])            # E = Z^-1 T

def make_loops(G, ci, cj, Eerr, n, f_out, rng):
    idx = np.arange(len(ci)) if n == "all" else rng.choice(len(ci), size=min(n, len(ci)), replace=False)
    ii, jj = ci[idx], cj[idx]
    T = F.inv(G[jj]) @ G[ii]
    Z = T @ F.inv(Eerr[rng.integers(0, len(Eerr), len(idx))])
    n_out = int(round(f_out * len(idx)))
    if n_out:
        o = rng.choice(len(idx), size=n_out, replace=False)
        xi = np.concatenate([rand_unit(rng, n_out) * rng.uniform(0.3, 1.5, (n_out, 1)),
                             rand_unit(rng, n_out) * np.radians(rng.uniform(10.0, 60.0, (n_out, 1)))], 1)
        Z[o] = T[o] @ F.se3_exp(xi)
    return [(int(i), int(j), z) for i, j, z in zip(ii, jj, Z)], is_out
# rng = np.random.default_rng([20261220, scene_id, draw, n (0 for "all"), round(100 f_out)])
# settings: priors x1 / x4 / x16 on all cameras (30 LM iterations); no prior with frame 0 fixed (100 iterations), then
#           Y0 = X0 as is, align_se3 over all frames (mean anchor), align_se3 over frames 0..19 (first-20 anchor)
# trim:     keep = loop_resid(Y, loops) <= 3.0 ; solve again ; repeat once
```

### Inferences
- The two halves of the question "does the prior hinder drift correction once loop closures exist" have different answers. Prior strength: yes for scale-type drift (the only thing that corrects it is the metric odometry, which is weak against the prior at × 1), no for yaw-type drift once there are a few tens of loops, and no at L4. Prior as gauge: yes always — a prior on every camera is a mean-type anchor and passes the rigid offset of a drifted input through in full, which is most of the unaligned error of the project's drift conditions.
- With the image-based edges as odometry, loop closure in rooms of this size is not the lever it is in large-scale SLAM: the odometry drift over the whole sequence (2.9–3.2 cm with Kabsch edges) is no larger than the error of one loop measurement (3.7–4.8 cm RMS), so loops only help in numbers. The lever is larger where the odometry has a systematic bias (reproj edges: 8.6 → 3.7 cm with 10 loops in fr3).
- With the image-based edges as the only odometry, an L4 drift input in fr1 (shape error 0.7–1.4 cm) is more accurate than anything those edges plus up to 100 loop edges reconstruct (2.0–2.1 cm); in fr3 (2.4 cm) prior × 1 plus 10–100 loops gets below it (1.7–2.3 cm). Reducing L4 drift needs a more accurate odometry than the present edges — which, for a locally consistent input, is the input itself (between-factors, table above) — or thousands of loop edges; it does not need a different prior strength.
- The anchor that suits the input-as-odometry formulation is the textbook one, Y_0 = X_0: it is exact for the project's drift inputs and, because the chain near frame 0 is the input's own, it does not carry the penalty it has with image-based odometry (4.7–7.3 cm unaligned against a shape error of 2.9–3.2 cm in §2).

### Gaps
- All loop edges are simulated with independent errors. Real loop edges between neighbouring frame pairs share features and depth errors, so their errors are correlated and "all candidates" (0.8 cm in fr1) is an optimistic bound; real wrong matches are structured (repeated texture), not the random gross errors used here; and whether the candidates can be matched at all is open (§3).
- The bootstrap pool is small (141 / 61 gap-10 edges) and includes the reference's own error, which makes the simulated loop noise somewhat pessimistic; on the other hand the true loop poses come from the same reference, which makes the result optimistic below about 1 cm / 0.5°.
- Only uniform random selection of loop edges was tested; a selection spread over the trajectory, or weighted by overlap, was not.
- Loop edges were given the same assumed σ as the odometry edges (5 cm / 3°); no reweighting by overlap or inlier count was tried.

## 5. Experiment 4 [REAL]: alternatives without new edges — relative use of the input, a low-dimensional drift model, and a jitter-vs-drift test

### Takeaway
No fixed setting without loop edges is acceptable on all input types: between-factors on consecutive inputs either add nothing (wide σ) or pass jitter through unchanged (tight σ: 7.5 / 12.1 cm on Translation L5), and a scale + yaw-rate model fitted against the edge-only solution cannot separate L4 input drift from the odometry's own drift (it "corrects" a clean fr3 input by 4.6–6.5 cm). What does work is a test rather than a setting: the median gap-1 edge residual of the input, relative to that of the edge-only solution, is 1.6–2.9 for every clean or drifted input and 7.3–50 for every jittered one (both scenes, both edge sets, two seeds); running Robust only when the test says "jitter" and returning the input otherwise is never worse than the input and never worse than today — but it does not reduce drift.

### Cited Findings
- Compact comparison (script `exp4.py`; all values unaligned centre RMSE in cm; RotL5 and Mixed are the pulled cells `…_pose_rot_7p34deg` / `…_pose_rot_4p44deg` and `…_pose_rot_2deg__pose_trans_3cm`):

**fr1, kabsch edges, k3** ¡ª unaligned centre RMSE (cm)

| setting | Clean | TransL5 | RotL5 | Mixed | ScaleL4 | YawL4 | ScaleL4+TransL5 | YawL4+TransL5 | ScaleL5 | YawL5 | worst | mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| input X (do nothing) | 0.00 | 7.50 | 0.00 | 3.02 | 2.25 | 1.39 | 7.75 | 7.64 | 10.00 | 5.72 | 10.00 | 4.53 |
| prior x1 (current) | 2.41 | 2.47 | 2.47 | 2.41 | 3.09 | 2.67 | 3.11 | 2.73 | 8.90 | 6.02 | 8.90 | 3.63 |
| prior x0.25 | 1.53 | 2.59 | 1.83 | 1.79 | 2.64 | 2.04 | 3.23 | 2.92 | 9.78 | 5.89 | 9.78 | 3.42 |
| no prior, first-20 anchor | 3.26 | 4.46 | 3.97 | 3.80 | 3.40 | 3.27 | 4.75 | 4.49 | 4.26 | 3.35 | 4.75 | 3.90 |
| (i) between 20cm/10deg, mean anchor | 3.15 | 3.16 | 3.25 | 3.16 | 3.60 | 3.20 | 3.63 | 3.21 | 8.40 | 5.53 | 8.40 | 4.03 |
| (i) between 5cm/3deg, mean anchor | 3.17 | 3.59 | 3.57 | 3.41 | 3.62 | 3.20 | 4.01 | 3.60 | 8.41 | 5.49 | 8.41 | 4.21 |
| (i) between 1cm/0.5deg, mean anchor | 2.75 | 7.52 | 4.59 | 4.10 | 3.30 | 2.61 | 7.73 | 7.40 | 8.64 | 4.94 | 8.64 | 5.36 |
| (i) between 1cm/0.5deg, first-20 anchor | 3.72 | 9.04 | 8.70 | 5.41 | 4.28 | 3.49 | 9.39 | 8.86 | 7.05 | 3.33 | 9.39 | 6.33 |
| (ii) drift-model-corrected X as output | 0.57 | 7.62 | 3.08 | 3.14 | 0.57 | 0.57 | 7.51 | 7.63 | 0.57 | 0.57 | 7.63 | 3.18 |
| (ii) corrected X + prior x1 | 2.49 | 2.70 | 4.16 | 2.58 | 2.49 | 2.49 | 2.73 | 2.71 | 2.49 | 2.48 | 4.16 | 2.73 |
| (iii) auto, threshold 4 | 0.00 | 2.47 | 2.47 | 2.41 | 2.25 | 1.39 | 3.11 | 2.73 | 10.00 | 5.72 | 10.00 | 3.26 |

**fr1, reproj edges, k3** ¡ª unaligned centre RMSE (cm)

| setting | Clean | TransL5 | RotL5 | Mixed | ScaleL4 | YawL4 | ScaleL4+TransL5 | YawL4+TransL5 | ScaleL5 | YawL5 | worst | mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| input X (do nothing) | 0.00 | 7.50 | 0.00 | 3.02 | 2.25 | 1.39 | 7.75 | 7.64 | 10.00 | 5.72 | 10.00 | 4.53 |
| prior x1 (current) | 1.90 | 2.11 | 2.00 | 1.96 | 2.52 | 2.29 | 2.65 | 2.47 | 8.51 | 5.94 | 8.51 | 3.24 |
| prior x0.25 | 1.06 | 2.34 | 1.32 | 1.39 | 2.36 | 1.71 | 3.00 | 2.70 | 9.67 | 5.78 | 9.67 | 3.13 |
| no prior, first-20 anchor | 8.47 | 7.84 | 8.81 | 8.25 | 8.32 | 8.52 | 7.79 | 7.90 | 7.98 | 8.67 | 8.81 | 8.26 |
| (i) between 20cm/10deg, mean anchor | 4.41 | 4.43 | 4.43 | 4.42 | 4.74 | 4.61 | 4.78 | 4.63 | 8.95 | 6.82 | 8.95 | 5.22 |
| (i) between 5cm/3deg, mean anchor | 4.04 | 4.41 | 4.16 | 4.20 | 4.40 | 4.26 | 4.75 | 4.59 | 8.77 | 6.57 | 8.77 | 5.01 |
| (i) between 1cm/0.5deg, mean anchor | 2.04 | 6.98 | 2.97 | 3.11 | 2.69 | 2.48 | 7.21 | 7.06 | 8.31 | 5.68 | 8.31 | 4.85 |
| (i) between 1cm/0.5deg, first-20 anchor | 4.05 | 7.91 | 7.75 | 4.38 | 3.79 | 4.46 | 7.86 | 8.05 | 4.52 | 5.90 | 8.05 | 5.87 |
| (ii) drift-model-corrected X as output | 3.90 | 8.33 | 1.59 | 4.70 | 3.90 | 3.90 | 8.22 | 8.35 | 3.90 | 3.90 | 8.35 | 5.07 |
| (ii) corrected X + prior x1 | 4.28 | 4.12 | 2.52 | 4.02 | 4.28 | 4.28 | 4.11 | 4.14 | 4.28 | 4.27 | 4.28 | 4.03 |
| (iii) auto, threshold 4 | 0.00 | 2.11 | 2.00 | 1.96 | 2.25 | 1.39 | 2.65 | 2.47 | 10.00 | 5.72 | 10.00 | 3.05 |

**fr3, kabsch edges, k3** ¡ª unaligned centre RMSE (cm)

| setting | Clean | TransL5 | RotL5 | Mixed | ScaleL4 | YawL4 | ScaleL4+TransL5 | YawL4+TransL5 | ScaleL5 | YawL5 | worst | mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| input X (do nothing) | 0.00 | 12.54 | 0.00 | 2.99 | 3.58 | 4.82 | 13.18 | 13.30 | 15.88 | 20.19 | 20.19 | 8.65 |
| prior x1 (current) | 1.81 | 2.20 | 1.87 | 1.83 | 3.66 | 5.24 | 4.29 | 5.15 | 14.30 | 20.37 | 20.37 | 6.07 |
| prior x0.25 | 1.17 | 2.93 | 1.32 | 1.47 | 3.70 | 5.01 | 5.12 | 5.57 | 15.59 | 20.27 | 20.27 | 6.22 |
| no prior, first-20 anchor | 7.06 | 8.32 | 8.90 | 8.10 | 6.79 | 6.63 | 8.12 | 7.87 | 7.34 | 5.69 | 8.90 | 7.48 |
| (i) between 20cm/10deg, mean anchor | 3.14 | 3.29 | 3.20 | 3.14 | 4.13 | 5.24 | 4.35 | 5.04 | 12.28 | 18.45 | 18.45 | 6.23 |
| (i) between 5cm/3deg, mean anchor | 2.88 | 4.20 | 3.88 | 3.11 | 3.91 | 5.04 | 5.07 | 5.55 | 12.20 | 18.22 | 18.22 | 6.41 |
| (i) between 1cm/0.5deg, mean anchor | 1.59 | 12.08 | 2.30 | 3.17 | 3.27 | 4.43 | 12.67 | 12.79 | 13.21 | 18.42 | 18.42 | 8.39 |
| (i) between 1cm/0.5deg, first-20 anchor | 4.70 | 13.85 | 4.21 | 5.60 | 4.48 | 2.79 | 13.62 | 13.08 | 7.98 | 8.98 | 13.85 | 7.93 |
| (ii) drift-model-corrected X as output | 5.59 | 14.00 | 2.26 | 4.17 | 5.59 | 5.59 | 13.87 | 14.02 | 5.59 | 5.60 | 14.02 | 7.63 |
| (ii) corrected X + prior x1 | 5.78 | 6.43 | 3.09 | 3.26 | 5.78 | 5.78 | 6.41 | 6.48 | 5.78 | 5.79 | 6.48 | 5.46 |
| (iii) auto, threshold 4 | 0.00 | 2.20 | 1.87 | 1.83 | 3.58 | 4.82 | 4.29 | 5.15 | 15.88 | 20.19 | 20.19 | 5.98 |

**fr3, reproj edges, k3** ¡ª unaligned centre RMSE (cm)

| setting | Clean | TransL5 | RotL5 | Mixed | ScaleL4 | YawL4 | ScaleL4+TransL5 | YawL4+TransL5 | ScaleL5 | YawL5 | worst | mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| input X (do nothing) | 0.00 | 12.54 | 0.00 | 2.99 | 3.58 | 4.82 | 13.18 | 13.30 | 15.88 | 20.19 | 20.19 | 8.65 |
| prior x1 (current) | 1.50 | 1.77 | 1.57 | 1.47 | 3.30 | 5.11 | 3.90 | 4.95 | 14.05 | 20.31 | 20.31 | 5.79 |
| prior x0.25 | 0.73 | 2.67 | 0.89 | 1.11 | 3.56 | 4.89 | 4.96 | 5.41 | 15.55 | 20.22 | 20.22 | 6.00 |
| no prior, first-20 anchor | 12.12 | 11.75 | 12.26 | 12.00 | 11.47 | 12.00 | 11.11 | 11.57 | 9.97 | 11.91 | 12.26 | 11.61 |
| (i) between 20cm/10deg, mean anchor | 8.55 | 8.60 | 8.42 | 8.50 | 8.97 | 9.51 | 9.05 | 9.35 | 14.64 | 19.43 | 19.43 | 10.50 |
| (i) between 5cm/3deg, mean anchor | 7.83 | 8.73 | 6.57 | 7.54 | 8.33 | 8.98 | 9.19 | 9.42 | 14.37 | 19.35 | 19.35 | 10.03 |
| (i) between 1cm/0.5deg, mean anchor | 2.37 | 12.19 | 1.96 | 3.38 | 3.89 | 5.43 | 12.87 | 13.07 | 13.53 | 19.25 | 19.25 | 8.79 |
| (i) between 1cm/0.5deg, first-20 anchor | 4.45 | 13.40 | 4.03 | 4.74 | 4.07 | 4.92 | 13.28 | 13.20 | 7.47 | 12.40 | 13.40 | 8.20 |
| (ii) drift-model-corrected X as output | 5.19 | 13.31 | 13.17 | 8.64 | 5.19 | 5.18 | 13.19 | 13.30 | 5.19 | 5.17 | 13.31 | 8.75 |
| (ii) corrected X + prior x1 | 5.45 | 5.08 | 13.60 | 8.48 | 5.45 | 5.45 | 5.11 | 5.04 | 5.45 | 5.44 | 13.60 | 6.45 |
| (iii) auto, threshold 4 | 0.00 | 1.77 | 1.57 | 1.47 | 3.58 | 4.82 | 3.90 | 4.95 | 15.88 | 20.19 | 20.19 | 5.81 |

**fr1, kabsch edges, k4** ¡ª unaligned centre RMSE (cm)

| setting | Clean | TransL5 | RotL5 | Mixed | ScaleL4 | YawL4 | ScaleL4+TransL5 | YawL4+TransL5 | ScaleL5 | YawL5 | worst | mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| input X (do nothing) | 0.00 | 7.18 | 0.00 | 2.89 | 2.25 | 1.39 | 7.47 | 7.34 | 10.00 | 5.72 | 10.00 | 4.42 |
| prior x1 (current) | 2.39 | 2.43 | 2.50 | 2.40 | 3.07 | 2.67 | 3.05 | 2.80 | 8.88 | 6.04 | 8.88 | 3.62 |
| prior x0.25 | 1.54 | 2.26 | 1.85 | 1.75 | 2.65 | 2.05 | 3.01 | 2.70 | 9.78 | 5.90 | 9.78 | 3.35 |
| no prior, first-20 anchor | 3.52 | 4.81 | 4.87 | 4.02 | 3.70 | 3.53 | 5.11 | 4.83 | 4.63 | 3.58 | 5.11 | 4.26 |
| (i) between 20cm/10deg, mean anchor | 3.17 | 3.14 | 3.34 | 3.18 | 3.62 | 3.23 | 3.52 | 3.20 | 8.41 | 5.56 | 8.41 | 4.04 |
| (i) between 5cm/3deg, mean anchor | 3.27 | 3.75 | 3.33 | 3.33 | 3.71 | 3.31 | 4.07 | 3.78 | 8.44 | 5.57 | 8.44 | 4.26 |
| (i) between 1cm/0.5deg, mean anchor | 2.92 | 7.41 | 2.54 | 3.73 | 3.40 | 2.80 | 7.59 | 7.37 | 8.62 | 5.04 | 8.62 | 5.14 |
| (i) between 1cm/0.5deg, first-20 anchor | 4.12 | 9.70 | 4.50 | 5.37 | 4.63 | 3.86 | 10.20 | 9.56 | 7.22 | 3.57 | 10.20 | 6.27 |
| (ii) drift-model-corrected X as output | 0.80 | 7.24 | 2.18 | 2.93 | 0.80 | 0.80 | 7.12 | 7.24 | 0.80 | 0.81 | 7.24 | 3.07 |
| (ii) corrected X + prior x1 | 2.57 | 2.57 | 3.64 | 2.47 | 2.57 | 2.57 | 2.56 | 2.58 | 2.57 | 2.56 | 3.64 | 2.67 |
| (iii) auto, threshold 4 | 0.00 | 2.43 | 2.50 | 2.40 | 2.25 | 1.39 | 3.05 | 2.80 | 10.00 | 5.72 | 10.00 | 3.26 |

**fr1, reproj edges, k4** ¡ª unaligned centre RMSE (cm)

| setting | Clean | TransL5 | RotL5 | Mixed | ScaleL4 | YawL4 | ScaleL4+TransL5 | YawL4+TransL5 | ScaleL5 | YawL5 | worst | mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| input X (do nothing) | 0.00 | 7.18 | 0.00 | 2.89 | 2.25 | 1.39 | 7.47 | 7.34 | 10.00 | 5.72 | 10.00 | 4.42 |
| prior x1 (current) | 1.88 | 1.99 | 2.00 | 1.92 | 2.51 | 2.29 | 2.53 | 2.48 | 8.51 | 5.95 | 8.51 | 3.21 |
| prior x0.25 | 1.06 | 2.01 | 1.32 | 1.35 | 2.36 | 1.71 | 2.77 | 2.51 | 9.67 | 5.79 | 9.67 | 3.06 |
| no prior, first-20 anchor | 7.98 | 7.21 | 7.96 | 7.44 | 7.83 | 8.03 | 7.17 | 7.27 | 7.51 | 8.19 | 8.19 | 7.66 |
| (i) between 20cm/10deg, mean anchor | 4.21 | 4.26 | 4.47 | 4.29 | 4.56 | 4.42 | 4.55 | 4.48 | 8.85 | 6.70 | 8.85 | 5.08 |
| (i) between 5cm/3deg, mean anchor | 3.87 | 4.61 | 4.93 | 4.58 | 4.25 | 4.10 | 4.88 | 4.81 | 8.70 | 6.48 | 8.70 | 5.12 |
| (i) between 1cm/0.5deg, mean anchor | 1.94 | 6.92 | 3.37 | 3.74 | 2.60 | 2.39 | 7.08 | 7.08 | 8.28 | 5.63 | 8.28 | 4.90 |
| (i) between 1cm/0.5deg, first-20 anchor | 3.79 | 7.52 | 5.80 | 4.97 | 3.53 | 4.20 | 7.62 | 7.78 | 4.34 | 5.64 | 7.78 | 5.52 |
| (ii) drift-model-corrected X as output | 3.60 | 8.03 | 2.23 | 4.91 | 3.60 | 3.60 | 7.96 | 8.04 | 3.60 | 3.59 | 8.04 | 4.92 |
| (ii) corrected X + prior x1 | 4.01 | 4.16 | 2.77 | 4.29 | 4.01 | 4.01 | 4.20 | 4.17 | 4.01 | 4.00 | 4.29 | 3.96 |
| (iii) auto, threshold 4 | 0.00 | 1.99 | 2.00 | 1.92 | 2.25 | 1.39 | 2.53 | 2.48 | 10.00 | 5.72 | 10.00 | 3.03 |

**fr3, kabsch edges, k4** ¡ª unaligned centre RMSE (cm)

| setting | Clean | TransL5 | RotL5 | Mixed | ScaleL4 | YawL4 | ScaleL4+TransL5 | YawL4+TransL5 | ScaleL5 | YawL5 | worst | mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| input X (do nothing) | 0.00 | 11.69 | 0.00 | 2.78 | 3.58 | 4.82 | 12.15 | 12.43 | 15.88 | 20.19 | 20.19 | 8.35 |
| prior x1 (current) | 1.85 | 2.59 | 1.95 | 1.95 | 3.69 | 5.25 | 3.74 | 5.13 | 14.32 | 20.38 | 20.38 | 6.09 |
| prior x0.25 | 1.21 | 3.33 | 1.39 | 1.47 | 3.71 | 5.02 | 4.51 | 5.54 | 15.60 | 20.28 | 20.28 | 6.21 |
| no prior, first-20 anchor | 8.10 | 7.75 | 8.53 | 8.00 | 7.80 | 7.65 | 7.31 | 7.29 | 8.08 | 6.59 | 8.53 | 7.71 |
| (i) between 20cm/10deg, mean anchor | 3.37 | 3.60 | 3.54 | 3.44 | 4.30 | 5.36 | 4.09 | 5.37 | 12.34 | 18.55 | 18.55 | 6.40 |
| (i) between 5cm/3deg, mean anchor | 3.03 | 3.86 | 4.88 | 3.61 | 4.03 | 5.11 | 4.32 | 5.48 | 12.24 | 18.28 | 18.28 | 6.48 |
| (i) between 1cm/0.5deg, mean anchor | 1.62 | 12.25 | 2.63 | 3.24 | 3.30 | 4.45 | 12.39 | 12.84 | 13.24 | 18.44 | 18.44 | 8.44 |
| (i) between 1cm/0.5deg, first-20 anchor | 5.11 | 17.79 | 7.80 | 6.87 | 4.88 | 3.22 | 16.72 | 16.58 | 8.06 | 8.81 | 17.79 | 9.58 |
| (ii) drift-model-corrected X as output | 6.47 | 13.65 | 14.19 | 9.02 | 6.47 | 6.47 | 13.52 | 13.63 | 6.47 | 6.49 | 14.19 | 9.64 |
| (ii) corrected X + prior x1 | 6.62 | 7.29 | 14.09 | 8.64 | 6.62 | 6.63 | 7.25 | 7.25 | 6.62 | 6.65 | 14.09 | 7.77 |
| (iii) auto, threshold 4 | 0.00 | 2.59 | 1.95 | 1.95 | 3.58 | 4.82 | 3.74 | 5.13 | 15.88 | 20.19 | 20.19 | 5.98 |

**fr3, reproj edges, k4** ¡ª unaligned centre RMSE (cm)

| setting | Clean | TransL5 | RotL5 | Mixed | ScaleL4 | YawL4 | ScaleL4+TransL5 | YawL4+TransL5 | ScaleL5 | YawL5 | worst | mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| input X (do nothing) | 0.00 | 11.69 | 0.00 | 2.78 | 3.58 | 4.82 | 12.15 | 12.43 | 15.88 | 20.19 | 20.19 | 8.35 |
| prior x1 (current) | 1.53 | 2.20 | 1.57 | 1.55 | 3.32 | 5.11 | 3.25 | 4.90 | 14.06 | 20.31 | 20.31 | 5.78 |
| prior x0.25 | 0.75 | 3.08 | 0.88 | 1.13 | 3.56 | 4.89 | 4.33 | 5.33 | 15.55 | 20.22 | 20.22 | 5.97 |
| no prior, first-20 anchor | 11.73 | 12.71 | 11.96 | 11.94 | 11.09 | 11.60 | 12.01 | 12.59 | 9.64 | 11.48 | 12.71 | 11.68 |
| (i) between 20cm/10deg, mean anchor | 8.32 | 8.51 | 8.35 | 8.36 | 8.74 | 9.29 | 8.70 | 9.37 | 14.51 | 19.32 | 19.32 | 10.34 |
| (i) between 5cm/3deg, mean anchor | 7.60 | 9.24 | 7.89 | 8.12 | 8.11 | 8.77 | 9.41 | 10.06 | 14.24 | 19.24 | 19.24 | 10.27 |
| (i) between 1cm/0.5deg, mean anchor | 2.31 | 12.33 | 3.01 | 4.35 | 3.85 | 5.37 | 12.56 | 13.09 | 13.51 | 19.19 | 19.19 | 8.96 |
| (i) between 1cm/0.5deg, first-20 anchor | 4.52 | 16.84 | 8.12 | 7.62 | 4.19 | 4.78 | 15.84 | 16.12 | 7.52 | 12.06 | 16.84 | 9.76 |
| (ii) drift-model-corrected X as output | 4.60 | 12.30 | 4.16 | 3.87 | 4.60 | 4.59 | 12.17 | 12.31 | 4.60 | 4.59 | 12.31 | 6.78 |
| (ii) corrected X + prior x1 | 4.87 | 4.58 | 3.94 | 3.03 | 4.87 | 4.87 | 4.57 | 4.60 | 4.87 | 4.86 | 4.87 | 4.51 |
| (iii) auto, threshold 4 | 0.00 | 2.20 | 1.57 | 1.55 | 3.58 | 4.82 | 3.25 | 4.90 | 15.88 | 20.19 | 20.19 | 5.79 |

- (i) Between-factors on consecutive inputs, Z = X_{i+1}⁻¹ X_i for all i, added to the real edges, no absolute prior, Huber 1 (Kabsch k3, mean anchor, σ_b = 20 cm/10° → 5 cm/3° → 1 cm/0.5°): fr1 Clean 3.15 → 3.17 → 2.75, TransL5 3.16 → 3.59 → 7.52, ScaleL4 3.60 → 3.62 → 3.30, YawL4 3.20 → 3.20 → 2.61; fr3 Clean 3.14 → 2.88 → 1.59, TransL5 3.29 → 4.20 → 12.08, ScaleL4 4.13 → 3.91 → 3.27, YawL4 5.24 → 5.04 → 4.43. With the wide σ the result is the edge-only solution (3.15 / 3.19); with the tight σ a locally exact input is used (fr3 ScaleL4 3.27 and YawL4 4.43, both below the input error 3.58 / 4.82) but jitter passes through (7.52 / 12.08 ≈ input 7.50 / 12.54) and LM reaches its iteration limit in the Y_0 = X_0 variant. — [tables_exp4.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp4.md), [out_exp4_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp4_k3.json)
- (i) The one L4 drift cell that falls clearly below the input: fr3 YawL4, Kabsch, σ_b = 1 cm/0.5° with the first-20 anchor, 2.79 cm / 0.62° (k4: 3.22 / 0.67) against 4.82 / 1.27 — the input supplies the high frequencies, the edges the low ones, and the early-frame anchor removes the rigid offset. The same setting gives 4.70 cm on fr3 Clean (k4 5.11), 4.48 on fr3 ScaleL4 and 3.49 on fr1 YawL4 (input 1.39), so it is not a general improvement. — [tables_exp4.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp4.md)
- (ii) Drift model: yaw rate κ̂ = least-squares slope of the unwrapped yaw of X relative to the edge-only solution over path length (the generator's own `recover_yaw`), undone with the generator's exact inverse; then scale ε̂ from the Umeyama similarity between the edge-only centres and the yaw-corrected input, undone about frame 0. Estimates on a **Clean** input, where the truth is 0 (k3 / k4): fr1 Kabsch −0.35 / −0.24 % and +0.029 / +0.082 °/m; fr1 reproj +0.85 / +0.89 % and −0.431 / −0.389 °/m; fr3 Kabsch −0.30 / −0.44 % and +0.120 / +0.139 °/m; fr3 reproj −0.07 / −0.12 % and −0.104 / −0.090 °/m. The L4 levels are 1.62 % and 0.165 °/m (fr1), 1.15 % and 0.0981 °/m (fr3): the zero error of the yaw-rate estimate is 18–260 % of L4 in fr1 and 92–142 % of L4 in fr3. — [out_exp4_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp4_k3.json), [out_exp4_k4.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp4_k4.json)
- (ii) On a drift input the estimate is the true level plus that same zero error (fr1 Kabsch k3: ScaleL4 1.27 % = 1.62 − 0.35, YawL4 0.194 °/m = 0.165 + 0.029; ScaleL5 6.84 %, YawL5 0.712 °/m), so the corrected input is the same pose set for Clean and all four drift inputs: 0.57 cm / 0.17° (fr1 Kabsch k3; 0.80 cm k4), 3.90 cm (fr1 reproj), 5.59 cm (fr3 Kabsch; 6.47 k4), 5.19 cm (fr3 reproj; 4.60 k4). It therefore turns fr1 L4 drift from 2.25 / 1.39 into 0.57 cm and L5 drift from 10–20 cm into 0.6–5.6 cm, and turns a clean fr3 input from 0 into 4.6–6.5 cm and fr3 L4 drift from 3.58 / 4.82 into 5.59. With rotation jitter the yaw-rate fit breaks down (fr3 reproj RotL5: κ̂ = −0.28 °/m, corrected input 13.2 cm from an input centre error of 0). — [tables_exp4.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp4.md)
- (iii) Statistic: r = (median over gap-1 edges of the residual of Log(Z⁻¹ X_{i+1}⁻¹ X_i)) / (the same for the edge-only solution), for translation and rotation separately; no reference involved. Over 2 scenes × 2 edge sets × 2 seeds: max(r_trans, r_rot) is 1.6–2.9 for Clean, ScaleL4, YawL4, ScaleL5, YawL5 (40 cases) and 7.3–50.5 for TransL5, ScaleL4+TransL5, YawL4+TransL5, RotL5, Mixed (40 cases). Examples (fr1 Kabsch k3, trans / rot): Clean 2.1 / 1.9, ScaleL4 2.1 / 1.9, YawL5 2.1 / 1.9, TransL5 17.7 / 1.9, RotL5 2.3 / 31.0, Mixed (3 cm, 2°) 7.9 / 8.6. — [out_exp4_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp4_k3.json), [out_exp4_k4.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp4_k4.json)
- (iii) The threshold is post hoc: the script was first run with r > 2, which labelled the Clean and drift inputs of fr1 as jitter (their r is 2.06–2.22: the gap-1 residual of a clean input is 1.14 cm / 0.59°, of the edge-only solution 0.54 cm / 0.30°); the tables use r > 4, chosen after seeing the two clusters. — [log_exp4_k3.txt](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/log_exp4_k3.txt), [summ.py](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/summ.py)
- (iii) Other statistics separate less well. Lag-1 autocorrelation of the centre difference between X and the mean-aligned edge-only solution: 0.80–0.99 for Clean and drift, 0.08–0.41 for inputs with translation jitter, but 0.81–0.99 for RotL5 and 0.44–0.90 for Mixed. RMS of that difference (cm), fr1 Kabsch k3: Clean 3.2, ScaleL4 3.4, YawL4 3.4, ScaleL5 6.8, YawL5 4.8; fr3 Kabsch: Clean 3.2, ScaleL4 4.4, YawL4 4.9, ScaleL5 11.7, YawL5 12.1; fr3 reproj: Clean 8.6, ScaleL4 8.7, YawL4 6.8, ScaleL5 12.8, YawL5 5.9. A clean input and an L4-drifted input differ from the edge-only solution by about the same amount. — [tables_exp4.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp4.md)
- (iii) Result of the automatic choice "r > 4 → prior × 1 (today's method), else return X unchanged" (Kabsch k3, fr1 / fr3): Clean 0.00 / 0.00 (today 2.41 / 1.81), ScaleL4 2.25 / 3.58 (today 3.09 / 3.66), YawL4 1.39 / 4.82 (today 2.67 / 5.24), TransL5, RotL5, Mixed and drift + jitter as today (2.47 / 2.20, 2.47 / 1.87, 2.41 / 1.83, 3.11 / 4.29, 2.73 / 5.15); ScaleL5 and YawL5 are returned unchanged (10.00 / 15.88, 5.72 / 20.19; today 8.90 / 14.30, 6.02 / 20.37). — [tables_exp4_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp4_compact.md)
- Full tables for seed k3, including rotation RMS, estimated drift parameters and the statistics per input (the same tables for k4 are in `tables_exp4.md` in the scratch folder; the compact table above covers both seeds):

**fr1, kabsch edges, seed k3** (centre RMSE cm / rotation RMS deg, unaligned)

| input | input error | prior x0.25 | prior x1 | none first20 | between 20cm/10deg mean | between 5cm/3deg mean | between 1cm/0.5deg mean | between 1cm/0.5deg first20 | Xcorr as output | Xcorr + prior x1 | est. scale pct / yaw deg per m | gap-1 residual ratio X : edge-only (trans / rot) | lag-1 autocorr | auto (thr 4): choice -> error |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.53 / 0.67 | 2.41 / 1.30 | 3.26 / 2.61 | 3.15 / 2.31 | 3.17 / 2.22 | 2.75 / 1.42 | 3.72 / 1.60 | 0.57 / 0.17 | 2.49 / 1.30 | -0.35 / 0.029 | 2.1 / 1.9 | 0.80 | keep X -> 0.00 / 0.00 |
| TransL5 | 7.50 / 0.00 | 2.59 / 0.72 | 2.47 / 1.29 | 4.46 / 2.63 | 3.16 / 2.32 | 3.59 / 2.28 | 7.52 / 1.33 | 9.04 / 1.47 | 7.62 / 0.15 | 2.70 / 1.29 | -0.90 / 0.011 | 17.7 / 1.9 | 0.14 | prior x1 -> 2.47 / 1.29 |
| ScaleL4 | 2.25 / 0.00 | 2.64 / 0.66 | 3.09 / 1.31 | 3.40 / 2.61 | 3.60 / 2.31 | 3.62 / 2.22 | 3.30 / 1.42 | 4.28 / 1.59 | 0.57 / 0.17 | 2.49 / 1.30 | 1.27 / 0.028 | 2.1 / 1.9 | 0.83 | keep X -> 2.25 / 0.00 |
| YawL4 | 1.39 / 0.95 | 2.04 / 1.17 | 2.67 / 1.63 | 3.27 / 2.63 | 3.20 / 2.50 | 3.20 / 2.42 | 2.61 / 1.66 | 3.49 / 1.62 | 0.57 / 0.17 | 2.49 / 1.30 | -0.35 / 0.194 | 2.1 / 1.9 | 0.83 | keep X -> 1.39 / 0.95 |
| ScaleL4+TransL5 | 7.75 / 0.00 | 3.23 / 0.72 | 3.11 / 1.30 | 4.75 / 2.63 | 3.63 / 2.32 | 4.01 / 2.28 | 7.73 / 1.33 | 9.39 / 1.49 | 7.51 / 0.15 | 2.73 / 1.29 | 0.72 / 0.011 | 17.8 / 1.9 | 0.14 | prior x1 -> 3.11 / 1.30 |
| YawL4+TransL5 | 7.64 / 0.95 | 2.92 / 1.21 | 2.73 / 1.64 | 4.49 / 2.65 | 3.21 / 2.52 | 3.60 / 2.49 | 7.40 / 1.59 | 8.86 / 1.52 | 7.63 / 0.15 | 2.71 / 1.29 | -0.91 / 0.082 | 17.7 / 1.9 | 0.16 | prior x1 -> 2.73 / 1.64 |
| ScaleL5 | 10.00 / 0.00 | 9.78 / 0.66 | 8.90 / 1.33 | 4.26 / 2.61 | 8.40 / 2.31 | 8.41 / 2.22 | 8.64 / 1.43 | 7.05 / 1.58 | 0.57 / 0.17 | 2.49 / 1.30 | 6.84 / 0.027 | 2.2 / 1.9 | 0.95 | keep X -> 10.00 / 0.00 |
| YawL5 | 5.72 / 3.94 | 5.89 / 4.00 | 6.02 / 4.10 | 3.35 / 2.70 | 5.53 / 4.16 | 5.49 / 4.11 | 4.94 / 3.72 | 3.33 / 2.18 | 0.57 / 0.17 | 2.48 / 1.31 | -0.35 / 0.712 | 2.1 / 1.9 | 0.91 | keep X -> 5.72 / 3.94 |
| RotL5 | 0.00 / 7.28 | 1.83 / 1.66 | 2.47 / 1.42 | 3.97 / 2.96 | 3.25 / 2.43 | 3.57 / 2.75 | 4.59 / 7.25 | 8.70 / 8.20 | 3.08 / 7.64 | 4.16 / 2.61 | -0.17 / 0.361 | 2.3 / 31.0 | 0.81 | prior x1 -> 2.47 / 1.42 |
| Mixed | 3.02 / 1.98 | 1.79 / 0.87 | 2.41 / 1.30 | 3.80 / 2.68 | 3.16 / 2.35 | 3.41 / 2.49 | 4.10 / 2.34 | 5.41 / 2.62 | 3.14 / 2.01 | 2.58 / 1.33 | -0.56 / 0.036 | 7.9 / 8.6 | 0.44 | prior x1 -> 2.41 / 1.30 |

**fr1, reproj edges, seed k3** (centre RMSE cm / rotation RMS deg, unaligned)

| input | input error | prior x0.25 | prior x1 | none first20 | between 20cm/10deg mean | between 5cm/3deg mean | between 1cm/0.5deg mean | between 1cm/0.5deg first20 | Xcorr as output | Xcorr + prior x1 | est. scale pct / yaw deg per m | gap-1 residual ratio X : edge-only (trans / rot) | lag-1 autocorr | auto (thr 4): choice -> error |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.06 / 0.57 | 1.90 / 1.21 | 8.47 / 4.54 | 4.41 / 2.32 | 4.04 / 2.17 | 2.04 / 1.19 | 4.05 / 2.55 | 3.90 / 2.48 | 4.28 / 2.78 | 0.85 / -0.431 | 2.1 / 2.9 | 0.94 | keep X -> 0.00 / 0.00 |
| TransL5 | 7.50 / 0.00 | 2.34 / 0.61 | 2.11 / 1.19 | 7.84 / 4.60 | 4.43 / 2.34 | 4.41 / 2.22 | 6.98 / 1.07 | 7.91 / 2.40 | 8.33 / 2.50 | 4.12 / 2.80 | 0.34 / -0.186 | 28.3 / 2.9 | 0.24 | prior x1 -> 2.11 / 1.19 |
| ScaleL4 | 2.25 / 0.00 | 2.36 / 0.57 | 2.52 / 1.22 | 8.32 / 4.54 | 4.74 / 2.32 | 4.40 / 2.17 | 2.69 / 1.19 | 3.79 / 2.55 | 3.90 / 2.48 | 4.28 / 2.78 | 2.48 / -0.424 | 2.1 / 2.9 | 0.95 | keep X -> 2.25 / 0.00 |
| YawL4 | 1.39 / 0.95 | 1.71 / 1.13 | 2.29 / 1.58 | 8.52 / 4.58 | 4.61 / 2.44 | 4.26 / 2.30 | 2.48 / 1.52 | 4.46 / 2.85 | 3.90 / 2.48 | 4.28 / 2.78 | 0.85 / -0.265 | 2.1 / 2.9 | 0.93 | keep X -> 1.39 / 0.95 |
| ScaleL4+TransL5 | 7.75 / 0.00 | 3.00 / 0.61 | 2.65 / 1.20 | 7.79 / 4.60 | 4.78 / 2.34 | 4.75 / 2.22 | 7.21 / 1.07 | 7.86 / 2.41 | 8.22 / 2.50 | 4.11 / 2.80 | 1.97 / -0.186 | 28.2 / 2.9 | 0.28 | prior x1 -> 2.65 / 1.20 |
| YawL4+TransL5 | 7.64 / 0.95 | 2.70 / 1.16 | 2.47 / 1.58 | 7.90 / 4.64 | 4.63 / 2.46 | 4.59 / 2.36 | 7.06 / 1.47 | 8.05 / 2.76 | 8.35 / 2.49 | 4.14 / 2.80 | 0.33 / -0.115 | 28.3 / 2.9 | 0.20 | prior x1 -> 2.47 / 1.58 |
| ScaleL5 | 10.00 / 0.00 | 9.67 / 0.57 | 8.51 / 1.26 | 7.98 / 4.54 | 8.95 / 2.33 | 8.77 / 2.17 | 8.31 / 1.19 | 4.52 / 2.55 | 3.90 / 2.48 | 4.28 / 2.78 | 8.12 / -0.402 | 2.5 / 2.9 | 0.98 | keep X -> 10.00 / 0.00 |
| YawL5 | 5.72 / 3.94 | 5.78 / 3.99 | 5.94 / 4.10 | 8.67 / 4.72 | 6.82 / 3.99 | 6.57 / 3.93 | 5.68 / 3.73 | 5.90 / 3.88 | 3.90 / 2.48 | 4.27 / 2.77 | 0.85 / 0.253 | 2.1 / 2.9 | 0.91 | keep X -> 5.72 / 3.94 |
| RotL5 | 0.00 / 7.28 | 1.32 / 1.64 | 2.00 / 1.32 | 8.81 / 5.08 | 4.43 / 2.39 | 4.16 / 2.53 | 2.97 / 7.19 | 7.75 / 8.38 | 1.59 / 7.28 | 2.52 / 1.34 | 0.99 / -0.081 | 2.6 / 50.5 | 0.94 | prior x1 -> 2.00 / 1.32 |
| Mixed | 3.02 / 1.98 | 1.39 / 0.82 | 1.96 / 1.20 | 8.25 / 4.70 | 4.42 / 2.35 | 4.20 / 2.40 | 3.11 / 2.12 | 4.38 / 2.98 | 4.70 / 3.03 | 4.02 / 2.61 | 0.66 / -0.311 | 12.0 / 13.9 | 0.64 | prior x1 -> 1.96 / 1.20 |

**fr3, kabsch edges, seed k3** (centre RMSE cm / rotation RMS deg, unaligned)

| input | input error | prior x0.25 | prior x1 | none first20 | between 20cm/10deg mean | between 5cm/3deg mean | between 1cm/0.5deg mean | between 1cm/0.5deg first20 | Xcorr as output | Xcorr + prior x1 | est. scale pct / yaw deg per m | gap-1 residual ratio X : edge-only (trans / rot) | lag-1 autocorr | auto (thr 4): choice -> error |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 1.17 / 0.43 | 1.81 / 0.76 | 7.06 / 2.09 | 3.14 / 1.32 | 2.88 / 1.18 | 1.59 / 0.57 | 4.70 / 1.23 | 5.59 / 1.55 | 5.78 / 1.77 | -0.30 / 0.120 | 1.6 / 1.4 | 0.88 | keep X -> 0.00 / 0.00 |
| TransL5 | 12.54 / 0.00 | 2.93 / 0.56 | 2.20 / 0.77 | 8.32 / 2.44 | 3.29 / 1.32 | 4.20 / 1.28 | 12.08 / 0.47 | 13.85 / 1.16 | 14.00 / 1.55 | 6.43 / 1.85 | -0.03 / 0.071 | 22.4 / 1.4 | 0.08 | prior x1 -> 2.20 / 0.77 |
| ScaleL4 | 3.58 / 0.00 | 3.70 / 0.43 | 3.66 / 0.76 | 6.79 / 2.09 | 4.13 / 1.32 | 3.91 / 1.18 | 3.27 / 0.59 | 4.48 / 1.27 | 5.59 / 1.55 | 5.78 / 1.77 | 0.85 / 0.118 | 1.6 / 1.4 | 0.93 | keep X -> 3.58 / 0.00 |
| YawL4 | 4.82 / 1.27 | 5.01 / 1.29 | 5.24 / 1.38 | 6.63 / 1.99 | 5.24 / 1.68 | 5.04 / 1.58 | 4.43 / 1.17 | 2.79 / 0.62 | 5.59 / 1.55 | 5.78 / 1.77 | -0.30 / 0.218 | 1.6 / 1.4 | 0.94 | keep X -> 4.82 / 1.27 |
| ScaleL4+TransL5 | 13.18 / 0.00 | 5.12 / 0.56 | 4.29 / 0.78 | 8.12 / 2.45 | 4.35 / 1.32 | 5.07 / 1.28 | 12.67 / 0.48 | 13.62 / 1.18 | 13.87 / 1.55 | 6.41 / 1.85 | 1.12 / 0.071 | 22.5 / 1.4 | 0.14 | prior x1 -> 4.29 / 0.78 |
| YawL4+TransL5 | 13.30 / 1.27 | 5.57 / 1.30 | 5.15 / 1.31 | 7.87 / 2.34 | 5.04 / 1.62 | 5.55 / 1.71 | 12.79 / 1.23 | 13.08 / 0.49 | 14.02 / 1.55 | 6.48 / 1.85 | -0.02 / 0.129 | 22.4 / 1.4 | 0.15 | prior x1 -> 5.15 / 1.31 |
| ScaleL5 | 15.88 / 0.00 | 15.59 / 0.43 | 14.30 / 0.80 | 7.34 / 2.09 | 12.28 / 1.32 | 12.20 / 1.19 | 13.21 / 0.64 | 7.98 / 1.40 | 5.59 / 1.55 | 5.78 / 1.77 | 4.78 / 0.114 | 1.9 / 1.4 | 0.98 | keep X -> 15.88 / 0.00 |
| YawL5 | 20.19 / 5.25 | 20.27 / 5.21 | 20.37 / 5.10 | 5.69 / 1.73 | 18.45 / 4.79 | 18.22 / 4.73 | 18.42 / 4.66 | 8.98 / 2.18 | 5.60 / 1.55 | 5.79 / 1.77 | -0.30 / 0.525 | 1.6 / 1.5 | 0.97 | keep X -> 20.19 / 5.25 |
| RotL5 | 0.00 / 4.35 | 1.32 / 1.34 | 1.87 / 0.95 | 8.90 / 2.49 | 3.20 / 1.32 | 3.88 / 1.58 | 2.30 / 4.10 | 4.21 / 4.19 | 2.26 / 4.46 | 3.09 / 1.22 | 0.57 / -0.044 | 1.9 / 16.2 | 0.89 | prior x1 -> 1.87 / 0.95 |
| Mixed | 2.99 / 1.96 | 1.47 / 0.80 | 1.83 / 0.79 | 8.10 / 2.33 | 3.14 / 1.31 | 3.11 / 1.29 | 3.17 / 1.85 | 5.60 / 2.10 | 4.17 / 1.99 | 3.26 / 1.03 | 0.10 / 0.053 | 5.7 / 7.3 | 0.49 | prior x1 -> 1.83 / 0.79 |

**fr3, reproj edges, seed k3** (centre RMSE cm / rotation RMS deg, unaligned)

| input | input error | prior x0.25 | prior x1 | none first20 | between 20cm/10deg mean | between 5cm/3deg mean | between 1cm/0.5deg mean | between 1cm/0.5deg first20 | Xcorr as output | Xcorr + prior x1 | est. scale pct / yaw deg per m | gap-1 residual ratio X : edge-only (trans / rot) | lag-1 autocorr | auto (thr 4): choice -> error |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 0.73 / 0.34 | 1.50 / 0.65 | 12.12 / 2.73 | 8.55 / 2.13 | 7.83 / 1.95 | 2.37 / 0.63 | 4.45 / 0.85 | 5.19 / 1.34 | 5.45 / 1.43 | -0.07 / -0.104 | 1.5 / 1.8 | 0.99 | keep X -> 0.00 / 0.00 |
| TransL5 | 12.54 / 0.00 | 2.67 / 0.48 | 1.77 / 0.65 | 11.75 / 2.63 | 8.60 / 2.12 | 8.73 / 1.95 | 12.19 / 0.41 | 13.40 / 0.73 | 13.31 / 1.35 | 5.08 / 1.35 | 0.18 / -0.062 | 35.1 / 1.8 | 0.34 | prior x1 -> 1.77 / 0.65 |
| ScaleL4 | 3.58 / 0.00 | 3.56 / 0.34 | 3.30 / 0.65 | 11.47 / 2.73 | 8.97 / 2.13 | 8.33 / 1.95 | 3.89 / 0.62 | 4.07 / 0.85 | 5.19 / 1.34 | 5.45 / 1.43 | 1.08 / -0.103 | 1.6 / 1.8 | 0.98 | keep X -> 3.58 / 0.00 |
| YawL4 | 4.82 / 1.27 | 4.89 / 1.30 | 5.11 / 1.37 | 12.00 / 2.78 | 9.51 / 2.42 | 8.98 / 2.28 | 5.43 / 1.39 | 4.92 / 1.00 | 5.18 / 1.34 | 5.45 / 1.43 | -0.07 / -0.006 | 1.5 / 1.8 | 0.98 | keep X -> 4.82 / 1.27 |
| ScaleL4+TransL5 | 13.18 / 0.00 | 4.96 / 0.48 | 3.90 / 0.67 | 11.11 / 2.63 | 9.05 / 2.12 | 9.19 / 1.95 | 12.87 / 0.41 | 13.28 / 0.73 | 13.19 / 1.35 | 5.11 / 1.35 | 1.32 / -0.062 | 35.0 / 1.8 | 0.35 | prior x1 -> 3.90 / 0.67 |
| YawL4+TransL5 | 13.30 / 1.27 | 5.41 / 1.29 | 4.95 / 1.28 | 11.57 / 2.66 | 9.35 / 2.35 | 9.42 / 2.29 | 13.07 / 1.35 | 13.20 / 0.76 | 13.30 / 1.35 | 5.04 / 1.35 | 0.18 / -0.004 | 35.1 / 1.8 | 0.25 | prior x1 -> 4.95 / 1.28 |
| ScaleL5 | 15.88 / 0.00 | 15.55 / 0.34 | 14.05 / 0.72 | 9.97 / 2.73 | 14.64 / 2.13 | 14.37 / 1.94 | 13.53 / 0.60 | 7.47 / 0.90 | 5.19 / 1.34 | 5.45 / 1.43 | 5.02 / -0.099 | 2.3 / 1.8 | 0.99 | keep X -> 15.88 / 0.00 |
| YawL5 | 20.19 / 5.25 | 20.22 / 5.23 | 20.31 / 5.14 | 11.91 / 2.97 | 19.43 / 5.01 | 19.35 / 4.96 | 19.25 / 4.88 | 12.40 / 3.11 | 5.17 / 1.34 | 5.44 / 1.43 | -0.07 / 0.302 | 1.5 / 1.8 | 0.96 | keep X -> 20.19 / 5.25 |
| RotL5 | 0.00 / 4.35 | 0.89 / 1.27 | 1.57 / 0.83 | 12.26 / 2.41 | 8.42 / 2.14 | 6.57 / 1.95 | 1.96 / 4.14 | 4.03 / 4.32 | 13.17 / 6.06 | 13.60 / 3.95 | 0.92 / -0.282 | 2.0 / 30.3 | 0.99 | prior x1 -> 1.57 / 0.83 |
| Mixed | 2.99 / 1.96 | 1.11 / 0.73 | 1.47 / 0.66 | 12.00 / 2.54 | 8.50 / 2.13 | 7.54 / 1.96 | 3.38 / 1.93 | 4.74 / 2.21 | 8.64 / 3.18 | 8.48 / 2.38 | 0.38 / -0.165 | 8.8 / 13.7 | 0.88 | prior x1 -> 1.47 / 0.66 |

#### Code (essential parts; `exp4.py`)

```python
BETWEEN = {"20cm/10deg": F.PRIOR_SIGMA, "5cm/3deg": F.EDGE_SIGMA, "1cm/0.5deg": np.array([0.01] * 3 + [math.radians(0.5)] * 3)}
def between_edges(X, sigma):                       # (i) the input used only relatively
    return [(i, i + 1, F.inv(X[i + 1]) @ X[i], sigma) for i in range(len(X) - 1)]
# Yb = F.solve(X, E + between_edges(X, sig), priors=(), fixed=(0,), max_iters=100); then the anchor as in Experiment 1

def drift_model(X, Ye):                            # (ii) Ye = edge-only solution (no reference)
    u = VP.up_axis(X[:, :3, :3]); s = VP.path_length(X[:, :3, 3])
    kap, psi = VP.recover_yaw(Ye[:, :3, :3], X[:, :3, :3], u, s)        # deg per metre
    Xy = VP.perturb_poses("drift_yaw", -kap, X)[0]                      # exact inverse of the generator
    c, _, _ = V.umeyama(Ye[:, :3, 3], Xy[:, :3, 3], with_scale=True)    # scale of the input relative to the edges
    Xc = Xy.copy(); Xc[:, :3, 3] = Xy[0, :3, 3] + (Xy[:, :3, 3] - Xy[0, :3, 3]) / c
    return Xc, 100.0 * (c - 1.0), kap

def med_edge_resid(P, E, gap=1):                   # (iii)
    Es = [(i, j, Z) for i, j, Z in E if j - i == gap]
    ii = np.array([e[0] for e in Es]); jj = np.array([e[1] for e in Es]); Z = np.array([e[2] for e in Es])
    D = F.inv(Z) @ F.inv(P[jj]) @ P[ii]
    return np.median(np.linalg.norm(D[:, :3, 3], axis=1)) * 100, np.median(F.rot_angle_deg(D[:, :3, :3]))
# r_trans = med_edge_resid(X, E)[0] / med_edge_resid(Ye, E)[0];  r_rot likewise;  jitter iff max(r_trans, r_rot) > 4
```

### Inferences
- The three alternatives fail for the same reason the derivation gives: the difference between the input and the edge-only solution at low frequency is the sum of input drift and odometry drift, and at L4 the two are the same size (input shape error 0.7–2.4 cm, edge-only 2.9–8.6 cm). A low-dimensional fit (ii) inherits the odometry's low-frequency error as its zero error; it looked perfect in fr1 with Kabsch edges (0.57 cm) only because that particular edge-only solution happens to have little scale and yaw-rate error and because the model is the exact inverse of the synthetic generator.
- High-frequency inconsistency, by contrast, is measurable: the edges are good at high frequency (0.5 cm / 0.3° median gap-1 residual), so jitter stands out by a factor of 7 or more even at the Mixed level (3 cm, 2°). The decision "is there jitter?" is reliable; the decision "is there drift?" is not available without loop edges.
- The automatic choice is a "do no harm" rule: on clean inputs it avoids the 1.8–2.4 cm that Robust adds today and on L4-drifted inputs the 0.1–1.3 cm, on jittered inputs it changes nothing, and on drift + jitter it removes the jitter and keeps the drift. Whether returning X unchanged is also better for the Gaussian-splatting result is a separate question, because Robust's output is more consistent with the depth maps than the reference is (§3).

### Gaps
- The threshold 4 was set after looking at these data (80 cases, gap between the clusters 2.9 → 7.3); it has not been tested on jitter levels below Mixed (3 cm / 2°), where the two clusters must eventually merge, nor on other scenes.
- The drift-model variant is the best case for that idea (two parameters, exact inverse of the generator). Real drift from a SLAM front end is not a constant scale plus a constant yaw rate; no such input is available here.
- Between-factors were tested for consecutive frames only and with the Huber kernel only; a redescending kernel on the between-factors (so that jittered ones switch themselves off) was not tried.

## 6. Recommendation: keep, weaken or replace the prior; which anchor; how many loop edges; expected error per input type; what stays unknown

### Takeaway
Keep the prior at × 1 for inputs with per-frame jitter — it is the right tool for that case and weakening it makes every tested case without loops worse or no better — but stop applying it blindly: test for jitter first (gap-1 edge residual ratio > 4) and return the input unchanged when there is none, which removes the 0.1–2.4 cm that Robust adds to clean and L4-drifted inputs today. Drift cannot be reduced without loop edges at L4; with loop edges the working configuration (simulated) is not "weaken the prior" but "replace it": the input as odometry (between-factors), the loop edges, and the first frame fixed — about 10 loop edges bring fr3 yaw drift from 4.8 / 20.2 cm to 2.7 / 2.2 cm and 100 bring it to about 1 cm — while scale drift needs the metric image-based edges and is only partly corrected.

### Cited Findings
- Question 1, today [REAL]: the prior passes 85–100 % of an L4/L5 drift through (gain 0.85–0.90 scale, 1.00 yaw) and 10–11 % of Translation-L5 jitter; removing or weakening it does not reduce L4 drift with either edge set, because the edge-only trajectory is 3.2 cm (Kabsch) to 8.6 cm (reproj, fr3) off; at L5 it does hinder (fr3 YawL5: 20.37 cm with the prior, 5.69 cm without it and with an early-frame anchor; fr1 ScaleL5 8.90 vs 4.26). — §1 table of real gains ([out_exp1b.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp1b.json)), §2 tables ([tables_exp1.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp1.md))
- Question 1, once loops exist [SIMULATED]: the prior strength hinders the correction of scale-type drift (shape error kept with 100 loops and prior × 1: 3.42 of 6.28 cm in fr1, 6.95 of 10.54 cm in fr3; 2.1–2.5 cm with × 4 or no prior) and not of yaw-type drift beyond the first 10–30 loops; as a gauge it always hinders: any all-camera prior returns the rigid offset of the drifted input (1.2–4.2 cm at L4, 4.9–17.5 cm at L5). — §4 ([tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md))
- Question 2, how much loops help [SIMULATED, gap-10-level noise]: clean / jittered inputs with prior × 1 and Kabsch edges: −0.4 cm with 100 loops (fr1 2.41 → 2.04, 2.47 → 2.07), −0.1 to −0.2 cm in fr3 (1.81 → 1.68, 2.20 → 1.97); −1.6 cm with all 2,999 in fr1 (0.81 / 0.90), −0.3 to −0.4 cm with all 848 in fr3 (1.47 / 1.78). With reproj edges and no prior: −2.2 to −4.9 cm with the first 10 loops (4.46 → 2.29, 8.62 → 3.73). Yaw drift with the input as odometry and Y_0 = X_0: fr3 YawL4 4.82 → 2.72 (10 loops) → 1.07 (100); fr3 YawL5 20.19 → 2.24 → 0.94; fr1 YawL5 5.72 → 2.69 → 1.46; fr1 YawL4 1.39 → 1.99 → 1.35 (no gain). Scale drift with the Kabsch edges added: fr1 ScaleL5 10.00 → 4.28 → 3.64, fr3 ScaleL5 15.88 → 7.33 → 6.25, fr3 ScaleL4 3.58 → 3.27 → 2.47, fr1 ScaleL4 2.25 → 2.79 → 2.29 (no gain). — §4 ([tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md), [tables_exp3e.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3e.md))
- Question 2, which anchor [REAL without loops, SIMULATED with]: (a) Y_0 = X_0 on top of image-based odometry is the worst choice everywhere (Clean, no loops: 4.69 / 7.28 cm against 3.15 / 3.19 with the mean anchor; with all loops 3.67 against 0.84 in fr1) and on a jittered input it adds frame 0's own error (9.62 / 12.15 cm); (b) the mean anchor — equivalently an all-camera prior of any weakness — is right for zero-mean jitter (TransL5 with all loops 0.93 / 2.23) and wrong for drift (ScaleL5 7.83 / 12.06 and YawL5 5.24 / 17.96 with all loops, against 8.40 / 12.29 and 5.54 / 18.48 with none); (c) an early-frames anchor is right for drift (first 20 frames: ScaleL5 2.42 / 5.79, YawL5 1.15 / 3.69 with all loops) and costs 0.3–1.8 cm on jitter and on clean inputs (Clean with all loops 1.18 / 3.14 against 0.84 / 2.11; TransL5 2.72 / 3.74 against 0.93 / 2.23), and it moves by up to 1 cm with the RANSAC seed; (d) Y_0 = X_0 becomes the best anchor once the input itself is the odometry and has no jitter (fr3 YawL5, 100 loops: 0.94 against 3.05 with the first-20 anchor and 17.77 with the mean anchor). — §2, §4 ([tables_exp1.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp1.md), [tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md), [tables_exp3e.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3e.md))
- Question 3, one setting for jitter and drift: none of the fixed settings tested (4 prior strengths, 3 anchors, 3 between-factor strengths, the drift model) is acceptable on all inputs. Worst case over the ten inputs (Kabsch k3, fr1 / fr3): 8.90 / 20.37 cm today; 8.4–9.8 / 18.2–20.3 cm for the other settings with a mean-type anchor; 4.75 / 8.90 cm for "no prior, first-20 anchor", which is 0.9–7.0 cm worse than today on the four inputs without drift (Clean, TransL5, RotL5, Mixed); 4.16 / 6.48 cm for the drift-model variant, the best worst case only because it removes L5 drift — on the same four inputs it is 0.1–1.7 cm (fr1) and 1.2–4.2 cm (fr3) worse than today. — §5 ([tables_exp4_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp4_compact.md))
- What can be decided without knowing the input type: (1) jitter present or not, from the gap-1 edge residual ratio [REAL: 1.6–2.9 against 7.3–50, 80 cases, threshold 4 post hoc]; (2) with loop edges, whether a locally consistent input disagrees with them [SIMULATED: median loop residual at X with 100 loops 2.4 / 3.0 cm for Clean against 5.8 / 27.7 cm for YawL5, 3.9 / 5.2 cm for ScaleL5 and 7.6 cm for fr3 YawL4; fr1 YawL4 and both ScaleL4 inputs not separable]. — §5 ([out_exp4_k3.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp4_k3.json)), §4 ([out_exp3f.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp3f.json))
- Expected error per input type, Kabsch edges, seed k3, unaligned centre RMSE in cm as fr1 / fr3. Column "step 1" is measured on real data; column "step 2" uses simulated loop edges and the branch named in brackets:

| input | input error | today (prior × 1) [REAL] | step 1: jitter test, no loops [REAL] | step 2: + about 100 loop edges [SIMULATED] | step 2 with all candidates [SIMULATED] |
|---|---|---|---|---|---|
| Clean | 0.00 / 0.00 | 2.41 / 1.81 | 0.00 / 0.00 (X returned) | 0.00 / 0.00 if the loop-residual test leaves X alone; 2.04 / 1.68 if prior × 1 + loops is run anyway | 0.81 / 1.47 (prior × 1 + loops) |
| TransL5 | 7.50 / 12.54 | 2.47 / 2.20 | 2.47 / 2.20 (Robust) | 2.07 / 1.97 (prior × 1 + loops) | 0.90 / 1.78 |
| RotL5 | 0 cm, 7.28° / 0 cm, 4.35° | 2.47 / 1.87 | 2.47 / 1.87 (Robust) | not simulated | not simulated |
| Mixed (3 cm, 2°) | 3.02 / 2.99 | 2.41 / 1.83 | 2.41 / 1.83 (Robust) | not simulated | not simulated |
| ScaleL4 | 2.25 / 3.58 | 3.09 / 3.66 | 2.25 / 3.58 (X returned) | 2.25 / 3.58 (drift not detectable, X returned); 2.29 / 2.47 if input-as-odometry + Kabsch edges + loops, Y_0 = X_0, is run anyway | 1.75 / 1.88 (same, run anyway) |
| YawL4 | 1.39 / 4.82 | 2.67 / 5.24 | 1.39 / 4.82 (X returned) | fr1 1.39 (not detectable, X returned); fr3 1.07 (input-as-odometry + loops, Y_0 = X_0) or 2.05 (with the Kabsch edges kept) | fr3 1.40 (1.57 with the Kabsch edges kept) |
| ScaleL4 + TransL5 | 7.75 / 13.18 | 3.11 / 4.29 | 3.11 / 4.29 (Robust) | 2.77 / 3.99 (prior × 1 + loops) | 2.00 / 3.90 |
| YawL4 + TransL5 | 7.64 / 13.30 | 2.73 / 5.15 | 2.73 / 5.15 (Robust) | 2.24 / 4.44 (prior × 1 + loops) | 1.58 / 4.36 |
| ScaleL5 | 10.00 / 15.88 | 8.90 / 14.30 | 10.00 / 15.88 (X returned; without loops nothing flags it) | 3.64 / 6.25 (input-as-odometry + Kabsch edges + loops, Y_0 = X_0) | 1.98 / 5.62 |
| YawL5 | 5.72 / 20.19 | 6.02 / 20.37 | 5.72 / 20.19 (X returned) | 1.46 / 0.94 (input-as-odometry + loops, Y_0 = X_0); 2.09 / 1.64 with the Kabsch edges kept | 0.75 / 1.36; 1.52 / 1.50 |

  — columns 2–4: [tables_exp4_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp4_compact.md); columns 5–6: [tables_exp3_compact.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_compact.md), [tables_exp3e.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3e.md)
- How many loop edges [SIMULATED]: about 10 already correct a detectable yaw-type drift to 2–3 cm (fr3) and 100 to 1–1.5 cm; for clean or jittered inputs fewer than 30 do nothing measurable in fr1, 100 give 0.1–0.4 cm, and a halving needs of the order of 1,000 (fr1) — fr3 has only 848 candidates and stops at 1.5–1.8 cm; scale drift is not a loop-closure problem at all. Candidates are plentiful (2,999 / 848 at ≥ 30 % overlap and ≤ 30° rotation; about 2,400 / 800 expected to be accepted if far pairs behave like near pairs of equal overlap), so the number of loop edges is not the binding constraint — their quality and independence are. — §3 ([out_exp2b.json](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/out_exp2b.json)), §4
- Outliers [SIMULATED]: Huber alone tolerates 30 % random gross outliers among the loop edges with at most 0.74 cm of extra error; a residual trim at 3σ removes them all but must not be run with the prior at × 1 on a strongly drifted input with few loops (true loops rejected, §4). — §4 ([tables_exp3_outliers.md](F:/Temp/claude/s/174793706671/scratchpad/loopdrift_D/tables_exp3_outliers.md))

### Inferences
- Recommended procedure, in the order in which it can be adopted:
  1. **Now, no new edges [REAL evidence]:** keep prior × 1 and the all-camera prior as the gauge, unchanged, for inputs that fail the jitter test (ratio > 4); for inputs that pass it, return X. Do not weaken the prior and do not switch to reproj edges without a prior: both make the low-frequency error worse.
  2. **With loop edges, input has jitter [SIMULATED evidence]:** add the loop edges to today's graph and keep the prior at × 1 (it stays the best setting for clean and jittered inputs at every loop count); expect a small gain unless there are thousands of loop edges. The output still carries the rigid offset and most of the scale-type shape of any drift hidden under the jitter (ScaleL4 + TransL5: 2.77 / 3.99 cm with 100 loops, of which 1.75 / 2.68 cm is the input's rigid offset).
  3. **With loop edges, input has no jitter [SIMULATED evidence]:** compare the loop residuals at X with those at a solved trajectory; if they are not elevated, return X; if they are, replace the prior by between-factors on consecutive inputs (1 cm / 0.5°), keep the Kabsch edges (they are the only source of metric scale), add the loops and fix Y_0 = X_0.
- The prior is therefore neither kept, weakened nor replaced across the board: kept at full strength where its assumption (zero-mean, independent per-frame error) is verified by the jitter test, bypassed where the input is already locally consistent, and replaced by the relative use of the input plus one fixed frame where loop edges show a drift. Weakening it (× 4, × 16) is the one option the experiments do not support in any branch: it is worse than × 1 for clean and jittered inputs with or without loops, and it leaves the gauge problem of drifted inputs untouched.
- The largest single improvement available today is unrelated to loops: not running Robust on inputs that are already consistent with the image-based edges (Clean 2.41 / 1.81 → 0, ScaleL4 3.09 → 2.25 in fr1, YawL4 2.67 → 1.39 in fr1 and 5.24 → 4.82 in fr3).
- For the project's L4 drift conditions the realistic expectation from loop closure is: a clear gain for fr3 yaw drift (4.82 → 1–3 cm), a moderate one for fr3 scale drift (3.58 → 2.5–3.3 cm), none for fr1 (2.25 and 1.39 cm stay; the drift there is smaller than what loop edges of 3–4 cm noise resolve with fewer than about a thousand edges).

### Gaps
- Because the loop edges were simulated, the following are unknown: (1) whether SIFT + depth + RANSAC accepts the far candidates at the 69–100 % rate of near pairs with the same overlap; (2) the real error of loop edges and its correlation between neighbouring pairs — the "all candidates" columns assume independence; (3) the rate and structure of wrong loop matches (the simulated outliers are random and gross; a wrong match between two similar desks would be consistent across many pairs and pass both Huber and the trim); (4) whether the two tests (jitter ratio > 4; loop residuals at X elevated) work at intermediate levels and with real loop noise — the second test was only evaluated as a statistic, the branch it selects was not run end to end as one procedure.
- The simulated loops are built from the reference, which is itself only good to about 0.34–0.5° and under 1 cm; results below about 1 cm (0.6–0.9 cm with all loops in fr1) are below what this reference can certify, and a real loop-closed trajectory may score worse against G while being more self-consistent, as Robust's Y already is in the co-visibility test of §3.
- All drift inputs are synthetic, exact at the first frame, and either pure scale or pure constant yaw rate; "Y_0 = X_0 is exact" and "the input is locally exact" are properties of these generators. A real drifting front end would also have local noise, which the jitter test would then flag and send to the prior branch.
- Two scenes, two RANSAC seeds, one draw of the Translation-L5 noise per seed; fr3 at stride gives only 186 frames with one loop closure. No statement here is tested on a scene with several separate loops or with no revisit at all.
- Effects on the downstream Gaussian-splatting quality were not measured; every number is a trajectory error against G.

