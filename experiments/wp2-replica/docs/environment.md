# Environment: host, software, JIT cache and deployment records

Where the runs ran and with which software. Index of all documents: [../README.md](../README.md); training:
[training.md](training.md). All times are CET.

## 1. Hosts

| Host | Role | GPU |
|---|---|---|
| va | every training and evaluation run, all data products used by the runs, the reports | NVIDIA GeForce RTX 4090 24 GB, driver 550.127.08; **GPUs 6 and 7 only** (the other GPUs belong to other users and were never used) |
| tool | download and extraction of the archive, the s01 data facts, the first preparation (data route, [data.md §2](data.md#2-archive-and-integrity-chain-plan-revision-v1-accepted-by-the-user)) | its GPU is unusable since 2026-12-04 (WP2 v2 decision O16; a reboot is the user's decision); no run used it |

On va every GPU process is started with `CUDA_VISIBLE_DEVICES=6` or `=7` set **before** the env is activated, one job per
GPU at a time; VRAM is sampled with the physical index (`nvidia-smi -i 6` / `-i 7`). Workspace:
`/mnt/public/users/va/vamr/wp2replica` (a network file system shared with other users).

## 2. Software

| Component | Version |
|---|---|
| nerfstudio | v1.1.5, commit `6b60855003011b2ca23c2fe3f8e2ca6314c69924`, editable install, unmodified (`git status --porcelain` lines: 0, checked before and after every run) |
| gsplat | 1.4.0 (JIT-built CUDA extension) |
| torch | 2.1.2+cu118 |
| Conda env | `nerfstudio_wp2`, the env of WP2 v2, **used read-only** (never modified) |

Env locks (decision O11, S04-3): wp2-replica's own setup step did not write the env lock files that the run wrapper
checks; the first two smoke attempts were therefore refused before training (no GPU use). The three lock files
(`logs/env/s00_lock_nerfstudio_wp2_{conda_explicit,conda_list,pip_freeze}_va.txt`) were then written in the activated env
with WP2 v2's commands; they are byte-identical to WP2 v2's lock files. Every run records the sha256 of the locks and of
a live `pip freeze` (`run_meta.json`); the run wrapper refuses a run without the lock files.

## 3. JIT cache (one per GPU slot)

gsplat compiles its CUDA extension on first import. Each slot has its own cache under the workspace
(`.torch_extensions/va_gpu6`, `.torch_extensions/va_gpu7`), never WP2 v2's or the pilot's. Both were compiled once before
the first run (`scripts/s04_15_jit_warm.sh`); the compile time is reported apart from the run times:

| Slot | Cold compile (s) | Extension `.so` sha256 (prefix) |
|---|---|---|
| `va_gpu6` | 317.8 | `acd682b36c66` |
| `va_gpu7` | 317.8 | `13fc62922a59` |

Every run records its slot's JIT record and requires a cache hit (no compile during a run).

## 4. Code and its deployment record

Our code is `scripts/` (57 files): copies of the reviewed WP2 v2 scripts (unchanged where the plan's reuse
rule allowed it) and new code for the Replica adapter, checks and levels; every change against the v2 copy was reviewed.
Before the campaign, `logs/env/code_deployed.json` recorded the deployed list (sha256 `be712f39f5bfb305b697069904745dc9116a57b4b98ed1c2784c9c57f81e9495`,
57 files; decision S05-1, written only after every file equalled the verified deployment list).
The campaign's code guard compares the live `scripts/` against it before a slot claims a run. Guard snapshots before and after
each step of the coarse study (`logs/env/s04_guard_*`) show the same digest, up to `logs/env/s04_guard_after_s07_is-ddbfr7aczqedftb7-devmachine-0_20261207_025207.log` with
digest `be712f39f5bfb305b697069904745dc9116a57b4b98ed1c2784c9c57f81e9495` and no gsplat process.

Two later deployments, each recorded with the code list before and after: the code of plan revision V2
(`logs/env/s13_deploy_v2.json`: 6 changed and 6 new files, 63 files, list
`91ccf9d6c17dafc85a0404f52ca1a824363011b9a8f5d96f3b0f9c39a3bf1ae7`), deployed before the fine round, and in s15b a change of the offline test t24
(`logs/env/s15b/deploy_t24.json`: `scripts/tests/test_offline_b.py`, list `c84f112a20e424698db4429df4c74ca1fbc3cb3d631200306b9b03231fdfd08b`; a test file, used by no run).
The latest guard, `logs/env/s04_guard_after_s15b_is-ddbfr7aczqedftb7-devmachine-0_20261208_181852.log`, has digest `c84f112a20e424698db4429df4c74ca1fbc3cb3d631200306b9b03231fdfd08b` (63 files).

## 5. tool's role

tool holds the verified archive and its extraction (read-only, never synced) and ran the s01 data facts and the first
preparation of the frames. No training, evaluation or scoring ran on tool, and nothing in the results depends on tool's
GPU.
