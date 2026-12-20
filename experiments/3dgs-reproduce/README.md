# Reproducing official 3D Gaussian Splatting on an RTX 4060 Ti 16GB

This workspace reproduces the **official** 3D Gaussian Splatting implementation
([graphdeco-inria/gaussian-splatting](https://github.com/graphdeco-inria/gaussian-splatting),
commit `54c035f`, unmodified) on the Tanks&Temples *truck* scene, on a single
RTX 4060 Ti 16GB. It is the baseline step (WP1) of the VAMR project on degradation-aware 3DGS
for robotic mapping.

**Result in one line.** With all official defaults, training on *truck* finished without OOM and
gave test PSNR **25.439 dB**, SSIM **0.8808**, LPIPS **0.1433** (single run; the paper reports
25.187 / 0.879 / 0.148 for this scene). The training peak was 8005 MiB of the card's 16380 MiB
(nvidia-smi). No memory adaptation was needed. Details: [docs/results.md](docs/results.md).

## Documents

| Document | Contents |
|---|---|
| [docs/environment.md](docs/environment.md) | Building the conda environment from scratch; every difference from the official install and the error that forced it |
| [docs/training.md](docs/training.md) | Data, the run wrapper, parameters used, memory plan (why no adaptation ran), exact commands |
| [docs/evaluation.md](docs/evaluation.md) | Train/test split, rendering, metric definitions, how VRAM and time are measured, the automatic run checks |
| [docs/results.md](docs/results.md) | Main table, comparison with the paper, curves, figures, same-seed rerun, audit status |
| [docs/discussion.md](docs/discussion.md) | Differences from the official setup, limitations, next steps |
| [docs/reference/paper_3dgs_tables.md](docs/reference/paper_3dgs_tables.md) | Paper PDF sha256 and the Table 1 / 7–9 rows we compare against |

Each fact lives in one document; the others link to it.

## How to read the documents

The documents keep three kinds of statements apart:

- **Official**: behaviour or defaults of the official code and data, unchanged.
- **Our change**: something we added or did differently. The complete list is in
  [docs/discussion.md §1](docs/discussion.md#1-what-differs-from-the-official-setup). No file of
  the official repository or its submodules was modified.
- **Observed**: what our runs produced. Each number names its raw file. Where we give a reason that
  was not tested, we say so.

## Quick start

Host-specific paths are hard-coded (`/home/ryan/ws/vamr/3dgs`); see
[docs/environment.md §2](docs/environment.md#2-quick-start-from-scratch) to change them.

```bash
cd /home/ryan/ws/vamr/3dgs
# 1. environment (about 3 min with cached packages)
scripts/01_setup_env.sh gaussian_splatting
# 2. official tandt_db data, sha256-checked
scripts/10_get_data.sh
# 3. main experiment E0: official defaults, train -> render -> metrics (about 45 min)
tmux new-session -d -s e0 "scripts/20_run_3dgs.sh E0_truck_default"
```

The wrapper refuses to overwrite an existing run name, so use a new name for a repeat run.
Results land in `outputs/<run>/results.json` (official) and `logs/train/<run>/summary.json`
(our collector). The same experiment without our wrapper is three official commands; see
[docs/training.md §4](docs/training.md#4-running-an-experiment).

## Runs

| Run | Purpose | Status |
|---|---|---|
| `M0_smoke`, `M0_smoke_r2` | Pipeline check, 1000 iterations; not a result | r2: 15/15 checks |
| **`E0_truck_default`** | **Main result**: official defaults, 30k iterations | 15/15 checks, no OOM |
| `E0b_truck_curves` | Same as E0 plus an evaluation every 500 iterations; used only for curves and the same-seed rerun difference | 15/15 checks, no OOM |
| E1–E3 (memory adaptation) | Planned only for an OOM in E0 | Not triggered |

## Workspace layout

```
/home/ryan/ws/vamr/3dgs/
├── README.md                  this file
├── docs/                      the documents above; docs/figures/ holds the result figures
├── gaussian-splatting/        official repo at 54c035f with submodules (unmodified)
├── scripts/                   our scripts: env build, data, run wrapper, collector, tests
├── data/tandt_db/             official dataset + DATA_MANIFEST.json (immutable)
├── outputs/<run>/             official model dirs (point clouds, renders, results.json); _wrap/ = ours
└── logs/{env,data,train}/     every log, lock file and per-run CSV/JSON
```

There is no git repository here. Small files (scripts, logs, docs, per-run JSON/CSV and
TensorBoard files up to 50 MB) are mirrored after every run to the project repository
`vamr/3dgs-reproduce/remote-mirror/`. Point clouds, renders and the dataset stay on this host only.
The Phase 5 analysis, figure scripts, audit reports and the progress log live in that repository
(`3dgs-reproduce/refine-logs/`, `figures/`, `PROGRESS_LOG.md`).

## Status

- Done: environment, data, E0 (main result), E0b (curves + rerun), analysis, figures, three
  external audit rounds: core checks pass and every result number traces to a raw file, but the
  strict traceability check still fails on process records (see
  [docs/results.md §7](docs/results.md#7-verification-and-audit)).
- Not done: other scenes, repeated runs for variance, a 24 GB comparison, TUM RGB-D (planned
  later). See [docs/discussion.md](docs/discussion.md).
