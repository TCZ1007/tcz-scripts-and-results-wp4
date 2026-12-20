# WP4 round 3: direct rendering at the given test pose

Round 3 changes the evaluation premise: after the map is delivered, each query is rendered **at its original test
pose**. The scorer fits no alignment to the reference trajectory, places no view locally and uses neutral exposure, so
every correction must happen before delivery. On TUM fr1/desk and fr3/long_office_household (WP2 v2 split) it asks:

- **experiment 1** (no training, the 72 round-2 models): can the global offset of a trained map be estimated without the
  reference trajectory (map transforms U / T / R / S)?
- **main experiment 3a**: geometric correction before mapping (`Robust`: a pose graph from SIFT + depth + 3D RANSAC
  edges, then mapping with frozen cameras) against photometric joint optimisation (`NF`, = round 2's `H`) and mapping
  with the noisy poses (`Frozen`), on Clean, Rotation L5, Translation L5 and Mixed;
- **added analysis O12**: `NF` with the same kind of GT-free whole-map transform (report only);
- **experiment 2**: locking a correct first frame (`CL` vs `CF`).

Every decision was taken on validation with rules frozen before the runs; test was scored once at the end, report only.
The full results are in **[docs/results.md](docs/results.md)** (9 figures in `docs/figures/`).

## Main results (from docs/results.md)

- Experiment 1: a rigid transform fitted without GT between the trained and the noisy input cameras raises in-place
  PSNR (Clean +2.15 / +2.11 dB on fr1 / fr3), so gate G1 = true; where the input itself is biased it can only return the
  map to the input coordinate frame.
- Main experiment: `Robust` beats `NF` in all four conditions (+1.476 to +3.528 dB) and beats `Frozen` on the three
  perturbed conditions (+0.899 to +4.053 dB), but loses to `Frozen` on Clean (−3.142 / −2.588 dB). G2 = true only
  through Clean, so the network stage 3b was not run.
- O12: once `NF` gets a GT-free whole-map transform, `Robust` stays better only on Rotation L5.
- Experiment 2: locking the first frame gives a small image gain (e.g. Clean +0.409 / +0.526 dB) and no stable gain for the
  later trajectory; it is a coordinate fix only.
- Test: all 52 comparisons that hold on validation keep their sign. GPU time 20.58 h; `Robust` adds a CPU solve of about
  68 s per run.

## Layout

| Path | Contents |
|---|---|
| `docs/results.md`, `docs/figures/` | results document, figures (plus the render crops `fig_renders` uses) |
| `code/wp4v3_bundle_20261216d/` | the code of every new run, every scoring and the test (`sha256sum -c MANIFEST.sha256` passes): round 2's code plus `robust3dgs/v3/` (map transforms and scorer, pose graph and solver, matching, sandboxed training, access checker) and `wp2gen/` |
| `code/wp4v3_bundle_20261216{a,b,c}/` | earlier bundles: a (estimators) and b (rule E4 of revision V1) scored experiment 1; c was used for diagnostics only (`CODE_VERSION.txt` in each says what changed) |
| `scripts/` | the step scripts that ran on the GPU host (bundle builds, queues, estimates, post-processing, tables, renders) |
| `outputs/exp1/`, `outputs/g2.json` | experiment 1 scores and gate G1; gate G2 |
| `outputs/{fr1,fr3}/runs/`, `outputs/{fr1,fr3}/traj*/` | per-run records of the main experiment and experiment 2; pose-graph trajectories and edge statistics |
| `outputs/s05/`–`outputs/s07b/`, `outputs/test/` | reproduction gate R0, step outputs of 3a, experiment 2 and O12, the test lock and test tables |
| `data/` | inventory of the 72 experiment-1 models, condition folders already present for seeds k3–k5, first-frame errors of the inputs, the conditions rebuilt for the reproduction gate R0 (`gen_ws/`) |
| `logs/` | `env/`: environment facts, offline-test results, manifests, access checks; `s12/`: the final sync check of the results document |
| `refine-logs/` | the plan as given (`WP4_v3_Plan.md`), the frozen experiment plan, the decision log, code changes, source facts, step tables (`s03`–`s09`), Chinese results, audit |
| `analysis/` | `make_figures.py`: the 9 figures from the step tables and run records |

Training needs the WP2 v2 environment `nerfstudio_wp2` (locks in
[`../wp2-v2-degradations/logs/env/`](../wp2-v2-degradations/logs/env/)) and the WP2 v2 condition generator; how the
bundle is used is in `code/wp4v3_bundle_20261216d/CODE_VERSION.txt`. Host workspace of the original runs:
`/home/ryan/ws/vamr/wp4v3` (host `tool`). Earlier rounds: [`../wp4-correction`](../wp4-correction/README.md),
[`../wp4-v2-pose`](../wp4-v2-pose/README.md).
