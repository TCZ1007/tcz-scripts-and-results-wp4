# WP4 round 1: one lightweight correction against the WP2 v2 degradations

WP4 tests one lightweight correction on the WP2 v2 conditions (TUM RGB-D fr1/desk and fr3/long_office_household) and
measures its effect and its cost. Main method `so3hi_exp_linear`: per-frame `SO3xR3` pose correction with learning rate
1e-3 plus a per-frame linear exposure gain. Ablations: `so3hi` (pose only), `exp_linear` (exposure only),
`so3hi_exp_blur` (main method + a motion-blur model). Baselines: WP2 v2's own `fixed` and `so3` runs, re-scored.
Round 1 ran only the 1–3 levels per degradation next to WP2's critical points, with repeats k0 and k1, on the
validation views only (the test views were not opened).

The full results are in **[docs/results.md](docs/results.md)** (13 figures in `docs/figures/`). The plan (in Chinese)
is [refine-logs/实验计划.md](refine-logs/实验计划.md), the runbook [refine-logs/使用说明.md](refine-logs/使用说明.md),
the code changes against the reference bundle [refine-logs/代码改动.md](refine-logs/代码改动.md), the integrity audit
[refine-logs/EXPERIMENT_AUDIT.md](refine-logs/EXPERIMENT_AUDIT.md).

## Main results (from docs/results.md)

Main score: localw PSNR (the held-out view's pose is registered with the corrections of about 5 neighbouring training
frames). The decision numbers at the top of `analyze.py` were fixed before any result (`MIN_ADV` 0.2 dB, `SIDE`
−0.1 dB, `COLLAPSE` 1.0 dB, `ATE_MARGIN` 0.2 cm).

- 240 runs, all ok: 120 trainings and 120 re-scores of WP2 runs; the main report covers 224 runs and 17 cells.
- `so3hi_exp_linear` is the clear winner in 12 of the 17 cells and the best-scoring method in all 17; the other 5
  cells are ties. Gain over `fixed`: clean +1.09 dB, `pose_rot` L5 +7.74 dB, `pose_trans` L5 +8.19 dB, `exposure` L5
  +4.24 dB.
- No side effect beyond 0.1 dB. Drift: map better, trajectory worse.
- Cost: 10.5 min per training against 10.3 min for `fixed`, 7 extra parameters per frame; the blur model takes 1.92×
  the main method's training time.
- Limits: two seeds, validation only, a host difference of about 0.1–0.15 dB between the two GPU hosts
  (docs/results.md §10).

## Layout

| Path | Contents |
|---|---|
| `code/wp4_bundle_20261212/` | the exact code that ran (`sha256sum -c MANIFEST.sha256` passes): `Towards_Robuster_3DGS/` (package `robust3dgs`: methods, evaluator, WP2 protocol, tests, env notes) and `formal/` (scheduling: `start.sh`, `run.sh`, `formal.py`, `analyze.py`, `env.sh`, `test_formal.py`; quick reference in `formal/README.md`). `CODE_VERSION.txt` says what changed against the earlier bundle |
| `outputs/report_v2_localw/` | **main report** (k0 + k1, localw): `report.md`, `cells.csv`, `winners.csv`; `report_v2/` = same runs, score local; `report_v1*/` = k0 only |
| `outputs/<scene>/runs/<run>/` | the 120 trainings: `run_meta.json`, `cost.json`, `eval/val_metrics.json`, `eval/val_record.json` |
| `outputs/wp2_rescore/<scene>/<run>/eval/` | the 120 re-scores of WP2 runs |
| `outputs/plan.tsv`, `outputs/formal_log.tsv` | planned cells and level values; one row per finished run |
| `data/` | the WP2 runs needed (`wp2_needed_runs.tsv`), WP2 run lists per host, the window table (`wp2_window_table.md`), the archive check |
| `logs/env/`, `logs/train/` | offline-test results of the deployed bundle (pytest XML); queue status, run tables and write checks of each step |
| `analysis/` | `s06_tables.py` (derived tables of docs §3–§8), `make_figures.py` (the 13 figures; `requirements-figures.txt`), `wp2_window_table.py` |

## Reproducing

- **Analysis from the stored runs (no GPU).** See the top-level [README](../../README.md#reproducing-without-a-gpu),
  step 3: `analyze.py` re-creates `outputs/report_v2_localw/` byte for byte; `analysis/make_figures.py` re-creates the 13
  figures byte for byte (run `analysis/s06_tables.py` first; both write into this folder).
- **Training.** Needs the WP2 v2 environment `nerfstudio_wp2` (locks in
  [`../wp2-v2-degradations/logs/env/`](../wp2-v2-degradations/logs/env/)), the WP2 v2 data and conditions, and the WP2
  checkpoints for the re-scores. Set the paths in `code/wp4_bundle_20261212/formal/env.sh` (`WP2`, `WP2_ARCHIVE`, `OUT`,
  `REPO`, `GPUS`), then `UNTIL=controls bash start.sh`, `UNTIL=v1 bash start.sh`, `bash start.sh` (stages in
  `formal/README.md`). One training took about 10.5 min on an RTX 4060 Ti 16 GB.

Host workspace of the original runs: `/home/ryan/ws/vamr/wp4` (host `tool`).
Later rounds: [`../wp4-v2-pose`](../wp4-v2-pose/README.md) (pose refinement), [`../wp4-v3-direct`](../wp4-v3-direct/README.md)
(direct rendering at the given test pose).
