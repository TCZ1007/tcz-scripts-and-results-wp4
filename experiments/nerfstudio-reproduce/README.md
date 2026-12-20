# Nerfstudio splatfacto vs official 3D Gaussian Splatting on an RTX 4060 Ti 16GB

This workspace trains 3D Gaussian Splatting with **Nerfstudio's `splatfacto`** on the Tanks&Temples
*truck* scene and compares it with the **official 3DGS** result E0 from the sibling workspace
`/home/ryan/ws/vamr/3dgs`, under one evaluation protocol (same 32 test views, same GT pixels, same
metric code). It is a reproduction and a comparison between implementations, not a new method.
It is part of the WP1 baseline work of the VAMR project (degradation-aware 3DGS for robotic mapping).

| Item | Value |
|---|---|
| Implementation | nerfstudio **v1.1.5** (git tag, commit `6b60855`, editable install, unmodified) |
| Rasterizer | gsplat **1.4.0** (the version nerfstudio pins; CUDA kernels JIT-compiled for sm_89) |
| Conda env | `nerfstudio`, env spec hash **`37fe5e5f`** (`scripts/env/env-spec.json`) |
| Reference | official 3DGS `54c035f`, run `E0_truck_default` (env `gaussian_splatting`) |
| Data | official `tandt_db` *truck*, 251 images at 979×546, 219 train / 32 test |
| GPU | 1× RTX 4060 Ti 16 GB |

**Result in a few lines.** With all splatfacto defaults, on the main protocol (official `metrics.py`,
LPIPS-VGG, E0's GT pixels), N0 gives PSNR **25.4301** / SSIM **0.87485** / LPIPS **0.15744**, against
**25.4392 / 0.88076 / 0.14329** for official 3DGS (E0). The PSNR difference (−0.0091 dB) is smaller than
one same-seed rerun difference on either side and changes sign when the GT is decoded with
libjpeg-turbo instead (+0.0155 dB). SSIM and LPIPS are slightly worse for splatfacto under both GT
choices and in 28/32 views. Splatfacto ends with 572,691 Gaussians (E0: 2,050,685) and needs less
training time and memory. The differences come from several system differences at once, none isolated,
so none is attributed to a single cause. Details: [docs/results.md](docs/results.md).

## Documents

| Document | Contents |
|---|---|
| [docs/environment.md](docs/environment.md) | Building the conda env from scratch; differences from the official install; findings after the build (JPEG decoder, two OpenCV packages) |
| [docs/training.md](docs/training.md) | Data and split, the D2 symlink setup, why every command runs with `</dev/null`, the full command of every run, what the wrapper does and records, the defaults left unchanged |
| [docs/evaluation.md](docs/evaluation.md) | The two metric sets, the unified evaluation, the GT choice (D3), the sensitivity 2×2, the 14 run checks, how to re-check results independently |
| [docs/results.md](docs/results.md) | Main table, GT sensitivity, per-view comparison, time / VRAM / Gaussians, same-seed rerun N0b, camera optimization N2, figures |
| [docs/discussion.md](docs/discussion.md) | Every difference from official 3DGS, limitations, what is not concluded, next steps |

Each fact lives in one document; the others link to it. Every result number names the file it comes from.

## How to read the documents

- **Official**: behaviour or defaults of nerfstudio / gsplat / official 3DGS code, unchanged.
- **Our change**: something we added or did differently. The complete list is in
  [docs/discussion.md §1](docs/discussion.md#1-differences-from-official-3dgs). No file of nerfstudio,
  gsplat or official 3DGS was modified.
- **Observed**: what our runs produced. Where a reason is given that was not tested, the text says so.

## Quick start

Prerequisites on this host: the sibling 3dgs workspace `/home/ryan/ws/vamr/3dgs` with its data
(`data/tandt_db`, read-only), its `gaussian_splatting` env (used only to call the official `metrics.py`),
the E0 run (`outputs/E0_truck_default`) and the split file `outputs/SPLIT_truck_llffhold8.txt`.
Paths are hard-coded for this host.

```bash
ssh tool
cd /home/ryan/ws/vamr/nerfstudio
# 1. environment (once; 9 min with empty caches plus ~3 min gsplat JIT compile), see docs/environment.md
tmux new-session -d -s ns_setup "bash scripts/01_setup_env.sh nerfstudio"
# 2. D2 data layout: data/truck_ns with three symlinks (idempotent)
bash scripts/05_make_truck_ns.sh
# 3. M0a: dataparser check, CPU only. It writes into --out; logs/train/M0a_dataparser already exists on
#    this host, so a repeat goes to a new directory (here MY_M0A)
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio
mkdir -p MY_M0A
python scripts/10_check_ns_dataparser.py --out MY_M0A </dev/null 2>&1 | tee MY_M0A/check.log
# 4. main run N0: train -> ns-eval -> PNG export -> official metrics x2 -> checks (~18 min).
#    N0 exists on this host, so this exact command is refused; it is shown as it was run
tmux new-session -d -s n0 "scripts/20_run_ns.sh N0_truck_default splatfacto </dev/null; echo \$? > logs/train/N0_truck_default.exit"
```

The wrapper refuses to overwrite an existing run and accepts only run names listed in
`scripts/collect_run.py` `PROFILES`; a repeat needs a new name (see
[docs/training.md §5](docs/training.md#5-the-run-wrapper)). Results land in
`outputs/<run>/unified/results.json` (main table), `outputs/<run>/unified_gt_turbo/results.json`
(sensitivity), `logs/train/<run>/ns_eval.json` (nerfstudio's own metrics) and
`logs/train/<run>/summary.json` (checks, time, memory, Gaussians).

## Runs

| Run | Purpose | Status |
|---|---|---|
| `M0a_dataparser` | CPU check of the dataparser setup (D2), the split and the cameras | 13/13 checks |
| `E0_gt_sensitivity` | E0's existing renders scored against two GT decodes (official `metrics.py`) | PASS; E0-GT recomputation equals E0's published `results.json` |
| `M0_smoke` | 1000-step pipeline check; not a result | 19/19 checks |
| **`N0_truck_default`** | **Main result**: splatfacto, all defaults, 30k steps | 19/19 checks, no OOM |
| `N0b_truck_rerun` | N0 again, same command and seed (one rerun) | 19/19 checks |
| `N2_truck_camopt` | N0 + `camera-optimizer.mode SO3xR3` (test poses not aligned) | 19/19 checks |
| `N1_truck_big` | `splatfacto-big`; planned, optional | Not run |
| `M0_doccheck` | Smoke run of the documentation check (2026-11-19); same parameters as `M0_smoke`; not a result | 19/19 checks |

## Workspace layout

```
/home/ryan/ws/vamr/nerfstudio/
├── README.md            this file
├── docs/                the documents above; docs/figures/ holds the 5 result figures
├── nerfstudio/          official repo at tag v1.1.5 (6b60855), editable install, unmodified
├── scripts/             our scripts: env build, data layout, run wrapper, export, collector, audit, tests
├── data/tandt_db        -> /home/ryan/ws/vamr/3dgs/data/tandt_db   (shared, read-only)
├── data/truck_ns/       images, images_2, sparse: symlinks into the shared truck data (D2)
├── outputs/<run>/       nerfstudio run dir (splatfacto/run/), unified/ and unified_gt_turbo/ PNGs + metrics, _wrap/
└── logs/{env,data,train,audit,figures}/   every log, lock file and per-run CSV/JSON
```

There is no git repository here. Small files (scripts, logs, docs, per-run JSON/CSV) are mirrored to the
project repository `vamr/nerfstudio-reproduce/remote-mirror/`; checkpoints, renders, TensorBoard event
files and the dataset stay on this host (`REMOTE_INVENTORY.txt` in the mirror lists them). The plan,
the result analysis, the figure scripts, the audit reports and the progress log live in the project
repository (`nerfstudio-reproduce/refine-logs/`, `figures/`, `PROGRESS_LOG.md`).

## Status

- Done (2026-11-18/19): environment, M0a, E0 GT sensitivity, M0_smoke, N0, N0b, N2, analysis, figures,
  experiment audit (round 1 FAIL on two documentation/evidence points, fixed; round 2 PASS, see
  [docs/evaluation.md §7](docs/evaluation.md#7-independent-re-checking)), these documents and their check
  (number check and fresh-agent reproduction, see "Revisions and errata").
- Not done: N1 (`splatfacto-big`), test-time pose alignment for N2, more reruns, other scenes.
  See [docs/discussion.md §4](docs/discussion.md#4-next-steps).

## Revisions and errata

**2026-11-19, first version** of README.md, training.md, evaluation.md, results.md and discussion.md;
environment.md (Phase 1, 2026-11-18) got Section 9 and cross-links, nothing else rewritten.

**Number check.** Every number in these documents was traced by `nerfstudio-reproduce/scripts/docs_check.py`
(project repository) to a raw file or to `EXPERIMENT_RESULTS.md`, key table rows were regenerated from the raw
files, and wording rules were applied (no "variance" for the rerun, no "worse reconstruction" for N2, every causal
sentence reviewed): all checks pass (`refine-logs/DOCS_CHECK.json`; 8 injected errors were all caught,
`refine-logs/DOCS_CHECK_NEGATIVE_TESTS.txt`).

**Fresh-agent check (2026-11-19).** An agent with no context and only these documents re-ran M0a into a new
directory (13/13, outputs byte-identical to the original M0a), recomputed N0's main-table metrics with the official
`metrics.py` in a new directory (`results.json` and `per_view.json` byte-identical), re-checked the GT identity (32/32),
ran the offline tests (ALL PASS), ran the smoke run `M0_doccheck` through the wrapper (19/19 checks, 2 min 36 s) and
spot-checked 57 numbers of results.md against raw files. Its work is in `doccheck_20261119/` (plus
`outputs/M0_doccheck/`, `logs/train/M0_doccheck/`). One change to our scripts was needed: one inserted line in
`scripts/collect_run.py` `PROFILES` (`"M0_doccheck": ("splatfacto", {"max-num-iterations": 1000}),`; original kept as
`doccheck_20261119/collect_run.py.orig`). No existing run was changed.

Deviations it found, all corrected in this version:

| # | Where | Was | Now |
|---|---|---|---|
| 1 | results.md §4 | E0 per-view PSNR SD across views "1.219" (rounding of an already rounded value) | **1.218** (raw `per_view.json`: 1.218455). The same wrong value in `refine-logs/EXPERIMENT_RESULTS.md` was corrected too |
| 2 | results.md §7 | pose-correction source named the export file without saying that its `summary`/`rotation_deg` fields are the superseded float32-acos values | source is the `raw_se3_6d` field; formula and computing script given |
| 3 | training.md §6 | M0a command without `2>&1` | `2>&1 \| tee`, as in the Quick start |
| 4 | training.md §6 | M0_smoke shown as the logged `tmux new -s m0 "…"`, which attaches and writes no exit file, while `M0_smoke.exit` exists with `EXIT=0` | note: the typed command differed from the logged one and was not kept |
| 5 | training.md §1 | `DATA_MANIFEST.json` without a path | full path |
| 6 | evaluation.md §7a | no `source …conda.sh`; "read-only" although the tests can rewrite a `.pyc` | full command with `PYTHONDONTWRITEBYTECODE=1`; note |
| 7 | evaluation.md §7b | `diff <(python …) <(python …) && echo SAME` also prints SAME when both commands fail | `cmp` on `results.json` and `per_view.json` |
| 8 | evaluation.md §7c | hash lists written to fixed names in `/tmp` | `mktemp -d` |
| 9 | evaluation.md §7e, results.md | did not say that the analysis/check scripts and reports are only in the project repository | stated |
| 10 | README | errata section empty | this section |
| 11 | README Quick start (found while fixing) | M0a step wrote into the existing `logs/train/M0a_dataparser` (would overwrite `check.log`) | new directory; N0 step marked as refused on this host |
| 12 | results.md §4 (found 2026-11-20 while building the project site) | the header of the "other pairs" table wrote the absolute-value bars around Δ as plain pipe characters, so the table had more header cells than columns and rendered as plain text | pipes escaped; no number changed. The same table in `refine-logs/EXPERIMENT_RESULTS.md` was fixed too |

After the corrections, the new commands of evaluation.md §7a–c were run once on this host
(`doccheck_20261119/verify_fixed_cmds.{sh,log}`): `SAME` for N0, a differing N0b as negative control, GT 32/32,
offline tests `ALL PASS` with the `.pyc` untouched. The corrected documents were not re-read by a second fresh agent.

Side effect recorded by the agent: its own read-only `git status` on the 3dgs repository (without
`GIT_OPTIONAL_LOCKS=0`) and `scripts/60_code_state.sh` updated directory mtimes under the two `.git` directories at
12:57; no file content and no `index` changed. This matters only for the "newest mtime" guard of
[docs/environment.md §7](docs/environment.md#7-attempt-log).
