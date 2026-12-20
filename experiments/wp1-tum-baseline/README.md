# WP1: 3DGS baselines and the evaluation protocol on TUM RGB-D

This workspace builds the WP1 baseline of the VAMR project (degradation-aware 3DGS for robotic mapping):
3D Gaussian Splatting trained with **Nerfstudio's `splatfacto`** on one TUM RGB-D sequence from ground-truth
poses and the original images, a fixed train/test split stored as a file, and fixed rendering, depth and cost
metrics that WP2–WP4 reuse unchanged. It is baseline work, not a new method: no claims, no hyper-parameter
search, one seed, and one same-seed rerun.

| Item | Value |
|---|---|
| Implementation | nerfstudio **v1.1.5** (commit `6b60855`, editable install, unmodified) with gsplat **1.4.0** |
| Our code | `scripts/` only: data conversion, run wrapper, evaluation, checks, and one nerfstudio method plugin (`scripts/ns_wp1_plugin/`) |
| Conda env | `nerfstudio_wp1`, a clone of the `nerfstudio` env of the truck reproduction |
| Data | TUM RGB-D `rgbd_dataset_freiburg3_long_office_household` (Asus Xtion), 249 frames at 640×480 |
| Split | split A: **217 train / 32 test**, `outputs/SPLIT_fr3_long_office_household_A.txt` |
| GPU | 1× RTX 4060 Ti 16 GB |

**Result in a few lines.** With all splatfacto defaults (B0, RGB only) the 32 test views give PSNR **23.349** /
SSIM **0.7980** / LPIPS-VGG **0.2415** (official 3DGS `metrics.py` on lossless PNGs), and the rendered expected
depth agrees with the sensor depth to L1 **0.1258 m**. The same command run again with the same seed (B0b) differs
by −0.041 dB in PSNR; this one rerun difference is called ε and is not a variance. Adding one sensor-depth L1 loss
term (B1, weight 0.2) gives PSNR **23.316** and depth L1 **0.0441 m**, with 41.8 s more training time. B1 − B0 is
described only, not attributed, and B1 is supervised with the same kind of signal its depth numbers compare
against. Details: [docs/results.md](docs/results.md).

## Documents

| Document | Contents |
|---|---|
| [docs/data.md](docs/data.md) | Sequence and download, formats and intrinsics, association, down-sampling and split, poses and the nerfstudio dataset, the initial point cloud, the files WP2–WP4 must reuse, the M-data checks D01–D08 |
| [docs/evaluation.md](docs/evaluation.md) | The two rendering metric sets, the unified evaluation, the depth metrics, the alignment hook for WP2, cost metrics, the M0a checks, the run checks C01–C20, the run-to-run noise |
| [docs/results.md](docs/results.md) | Rendering, depth and cost of B0, B0b and B1, the B1 depth-loss record, per-run consistency checks, `ns-eval` appendix, limitations |

Not written yet: `docs/environment.md`, `docs/training.md`, `docs/discussion.md` (see "Status").

## Runs

| Run | Purpose | Status |
|---|---|---|
| `M0a_dataparser` | CPU check of nerfstudio's dataparser with the training arguments, incl. the depth-unit check and its 1e-3 negative control | 18/18 checks |
| `M0_smoke` | 1000-step pipeline check of the RGB-only run; not a result | C01–C18, C20 pass |
| **`B0_A`** | **Main result**: splatfacto, all defaults, 30k steps, RGB only | C01–C18, C20 pass |
| `B0b_A` | B0 again, same command and seed (one rerun, ε) | C01–C18, C20 pass |
| `B1_smoke` | 1000-step pipeline check of the RGB + depth run; not a result | C01–C20 pass |
| **`B1_A`** | B0 plus one sensor-depth L1 term (`splatfacto-depth-wp1`), 30k steps | C01–C20 pass |
| `B0_B` | RGB only on split B (a contiguous held-out block); optional | Not run |

## Status

- Done (2026-11-24 to 2026-11-29): data download and conversion with checks D01–D08 (D04 record only since plan
  revision R1), M0a, the two smoke runs, B0, B0b, the plugin with its offline tests (installed after B0 and B0b),
  B1, the documents above, and an experiment audit by a second model. The audit first failed on five wording
  points in the documents (no number was wrong, no leakage was found); after the fixes the re-audit verdict is
  **WARN**. The open warnings concern evidence that is not mirrored locally (the conversion manifest and the raw
  bytes), weak checks (the result-number checker, key-name-only config whitelist, some unit tests) and the
  monitoring of the test views during training (disclosed in [docs/results.md §7](docs/results.md#7-limitations)).
- Not done: `docs/environment.md`, `docs/training.md`, `docs/discussion.md`; a fresh-agent reproduction from the
  documents; the optional run `B0_B`; the hardening of the checks named by the audit.

Plan, tracker, results analysis, audit report and progress log live in the project repository
(`vamr/wp1-tum-baseline/refine-logs/` and `PROGRESS_LOG.md`), not in this workspace.

## Workspace layout

```
/home/ryan/ws/vamr/wp1/
├── README.md            this file
├── docs/                data.md, evaluation.md, results.md
├── scripts/             our scripts: download, conversion, checks, run wrapper, export, depth metrics, collector, plugin, tests
├── data/tum/            raw sequence (read-only) + DATA_MANIFEST.json
├── data/tum_ns/         derived nerfstudio dataset (transforms.json, init_points_A.ply, CONVERT_MANIFEST.json)
├── outputs/<run>/       nerfstudio run dir, unified/ exports and metrics; SPLIT_fr3_long_office_household_A.txt
└── logs/{env,data,tests,train}/   every log and per-run JSON/CSV
```

Small files (scripts, logs, docs, per-run JSON/CSV) are mirrored to the project repository
`vamr/wp1-tum-baseline/remote-mirror/`; checkpoints, renders, TensorBoard event files and the dataset stay on
this host.

## Revisions and errata

| # | Date | Where | Change |
|---|---|---|---|
| 1 | 2026-11-29 | docs/evaluation.md §4 | Found while building the project site: one inline-code span (`scene = scale · (T_dp · world)`) was broken across two lines, which the site build reads as mismatched backticks. The line break was moved out of the span; no word or number changed (backup `logs/site/evaluation.md.before_site_20261129`). |
