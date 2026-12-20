# WP4 round 2: pose refinement on top of round 1's main method

Round 2 asks where round 1's image gain comes from and whether a better pose refinement can be found for mapping. It
starts from round 1's main method `H` (= `so3hi_exp_linear`: per-frame `SO3xR3` pose correction, learning rate 1e-3,
plus a per-frame linear exposure gain) on the WP2 v2 conditions of TUM fr1/desk and fr3/long_office_household:

- **experiment 1**: four-way scoring of the 24 round-1 `H` models (and the WP2 `fixed` models), no training: how much of
  the gain is local registration of the held-out view, how much is exposure;
- **experiment 2**: separate rotation / translation learning rates (`H`, `L`, `S`, `D`) and single-DOF diagnostics
  (`DOFrot`, `DOFtrans`);
- **experiment 3**: a single-pair SIFT epipolar loss (`HE`, `LE`, `SE`, `DE`);
- **selection and confirmation**: screening on fr1 k0 (44 trainings) with rules frozen in advance, then cross-scene
  confirmation of the selected method on fr1 and fr3 with seeds k1 and k2 (72 trainings).

Every choice was made on the validation views; the test views were scored once at the end, report only. The full
results are in **[docs/results.md](docs/results.md)** (8 figures in `docs/figures/`).

## Main results (from docs/results.md)

- Most of `H`'s image gain comes from registering the held-out view locally (+3.70 to +5.99 dB); the exposure part is
  only +0.45 to +1.08 dB. With one global pose plus exposure, `H` is below `fixed` on Clean (−2.70 dB).
- For a pure rotation error (fr1 Rotation L5, one seed) `H` moves the exact input camera centres by 6.05 cm and ends at
  ATE 5.68 cm: it compensates rotation with a wrong translation.
- The epipolar term lowers the Rotation L5 ATE for `H` (−0.621 cm) and `D` (−0.743 cm) and changes the other conditions
  by less than 0.06 cm.
- The frozen rules select `HE`; cross-scene confirmation: **not confirmed** (the Rotation L5 ATE drops by ≥ 0.2 cm only in
  2 of the 4 scene/seed pairs); cost +9.0 % (fr1) and +8.8 % (fr3). Negative result: no pose-refinement strategy of this
  round is selected for mapping.
- Total GPU time about 20.4 h on one RTX 4060 Ti 16 GB.

## Layout

| Path | Contents |
|---|---|
| `docs/results.md`, `docs/figures/` | results document, figures (plus the input frames and depth renders some figures use) |
| `code/wp4v2_bundle_20261214d/` | the code of every training and scoring from s04 on (`sha256sum -c MANIFEST.sha256` passes): round 1's `Towards_Robuster_3DGS` with the round-2 methods (`robust3dgs/v2/`: learning rates, DOF modes, epipolar loss, four-way scorer), `formal/` and `formal_v2/` (queue, `env.sh`, `start.sh`) |
| `code/wp4v2_bundle_20261214e/` | same as d except the k2 queue tooling (`formal_v2/make_k2.py`, its test, `CODE_VERSION.txt`) |
| `scripts/` | the step scripts that ran on the GPU host (start, post-checks, records, tables, depth view, epipolar inputs) |
| `outputs/<scene>/runs/<run>/` | per-run records: `run_meta.json`, `cost.json`, `eval_v2/val_summary.json`, `eval_v2/val_record.json`, epipolar logs |
| `outputs/e1/` | experiment 1 re-scores; `candidate.json`, `verdict.json`, `lambda.json`, `plan.tsv`, `formal_log.tsv`, `checks/`, `test/` |
| `data/` | inventory of the reused round-1 models |
| `logs/env/` | offline-test results, bundle manifests, write checks, dry-run command lists, common-support depth (`s07_common_depth.json`) |
| `refine-logs/` | the plan as given (`WP4_Pose_Refinement_Experiments.md`), the frozen experiment plan, the decision log (frozen thresholds, λ, learning rates), code changes, source facts, step tables (`s04`–`s06t`), Chinese results, audit |
| `analysis/` | `make_figures.py` (the 8 figures) with `results_check.py` (its run-file reader) |

Training needs the WP2 v2 environment `nerfstudio_wp2` (locks in
[`../wp2-v2-degradations/logs/env/`](../wp2-v2-degradations/logs/env/)), the WP2 v2 conditions and round 1's `H`
models; paths are set in `code/wp4v2_bundle_20261214d/formal_v2/env.sh`. Host workspace of the original runs:
`/home/ryan/ws/vamr/wp4v2` (host `tool`). Earlier round: [`../wp4-correction`](../wp4-correction/README.md); next round:
[`../wp4-v3-direct`](../wp4-v3-direct/README.md).
