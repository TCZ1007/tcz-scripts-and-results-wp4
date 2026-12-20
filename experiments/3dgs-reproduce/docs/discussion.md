# Discussion: differences, limitations, next steps

Results are in [results.md](results.md). This page lists everything that differs from the
official setup, what the results do not show, and what could come next.

## 1. What differs from the official setup

**Official code: no change.** No file tracked by the official repository or its submodules was
modified. This is checked before every run (`git status --porcelain --untracked-files=no` in the
repo and every submodule, plus submodule commits) and was confirmed by the external audit.
Building leaves untracked files in `submodules/simple-knn`; that is not a code change
([environment.md §4](environment.md#4-differences-from-the-official-installation-and-why)).

Every difference is outside the official code:

| Area | Official | Ours | Why | Details |
|---|---|---|---|---|
| Environment | `environment.yml` as is | + `mkl=2024.0` | `import torch` failed: `undefined symbol: iJIT_NotifyEvent` (mkl ≥ 2024.1) | [environment.md](environment.md) Issue 1 |
| Environment | system CUDA SDK assumed | `cuda-nvcc 11.6.124`, `cuda-cudart-dev`, `cuda-cccl` from `nvidia/label/cuda-11.6.2` inside the env | No `nvcc` on the host; `CUDA_HOME` not set; no system-level install | Issue 2 |
| Environment | `pip install` of submodules | Delete `submodules/*/build` and `*.egg-info` first | A rebuild silently reused stale object files | Issue 3 |
| Environment | no TensorBoard | + `tensorboard==2.11.2`, `six==1.16.0` | Loss and evaluation curves; without `six` the official import fails silently | §3.2 |
| Build | — | Extensions compile for `sm_86` + PTX and run on the sm_89 GPU | PyTorch 1.12.1 caps the arch list at 8.6; no error occurred | "Note — sm_89" |
| Running | `python train.py / render.py / metrics.py` | Same scripts, run unchanged through `runpy` by our wrapper, with nvidia-smi sampling, torch peak recording, preflight and post checks | Measurement and provenance | [training.md §4](training.md#4-running-an-experiment) |
| Arguments | defaults | `--eval` on every run; E0b adds `--test_iterations` every 500 | Held-out test set; E0b curves | [training.md §2](training.md#2-parameters) |
| Data | `tandt_db.zip` | Same file, sha256-checked; *truck* only | Scope | [training.md §1](training.md#1-data) |
| Hardware | Paper: NVIDIA A6000 | RTX 4060 Ti 16 GB | Task | — |

No memory adaptation (lower resolution, densification, iterations) was applied, because E0 did
not run out of memory.

## 2. Limitations

What the results do **not** show:

1. **One scene.** Only *truck*. The paper's Tanks&Temples average also includes *train*, and
   other datasets (Mip-NeRF360, Deep Blending) were not run. The memory finding (peak 8005 MiB)
   holds for this scene at 979×546. Larger scenes or higher resolutions may need more.
2. **One run per configuration.** E0 is a single run. The only repeat is E0b, which also had
   extra evaluations. Two samples give no run-to-run variance. So we cannot say whether the
   +0.25 dB over the paper is meaningful.
3. **No 24 GB comparison.** Nothing here supports a claim that the 16 GB card changes quality or
   speed, so we make none.
4. **Different software and hardware from the paper.** Driver, CUDA, PyTorch and GPU differ. The
   extensions run as `sm_86` code (plus PTX) on an sm_89 GPU, not compiled natively for Ada.
   The effect of this on speed or numerics was not measured.
5. **Measurement limits.** nvidia-smi samples every 0.5 s and can miss short spikes. The torch
   peaks are whole-stage maxima with no timestamp. `iter_time` covers only forward and backward
   passes. About 995 s of E0's training wall time (2583 s − 1588 s) was not broken down.
6. **Unexplained observations.** E0b used more GPU memory than E0 (peak 12281 vs 8005 MiB) while
   running frequent evaluations. The cause was not isolated. The 0.01 dB gap between in-training
   and `metrics.py` PSNR is attributed to 8-bit PNG quantisation without a test. The link from the
   PSNR/Gaussian dips to opacity resets is inferred from the schedule, not from logged events.
7. **Paper numbers.** The comparison uses one published number per metric, taken from the
   arXiv v1 PDF. Later versions or the official evaluation images were not checked.
8. **Audit status.** The strict traceability check of the external audit still fails on
   process records. Fixes after the third round were not re-audited
   ([results.md §7](results.md#7-verification-and-audit)).
9. **Live monitoring.** Official console output is block-buffered when piped, so evaluation
   lines appear only at the end of a run ([training.md §4.3](training.md#43-files-a-run-produces)).

## 3. Next steps

Not done; listed in rough order of usefulness for the VAMR project:

1. **TUM RGB-D (milestone M3).** Run the same official pipeline on TUM RGB-D sequences. This
   moves the baseline toward the robotic-mapping data that VAMR targets. Data preparation for
   it was not part of this phase. Protocol decisions are in the
   WP1 literature review (`vamr/wp1-baseline-3dgs-rgbd-literature-review.md`).
2. **Run-to-run variance.** Three or more further E0 runs with the same seed (about 45 min of GPU
   each) would give a real spread to compare the paper difference against.
3. **More scenes.** *train*, then the full Tanks&Temples and Deep Blending sets. This would give
   a like-for-like comparison with paper Table 1.
4. **E0b memory.** An isolation run that changes only the evaluation frequency and records torch
   memory before and after each evaluation would show whether evaluation causes the extra memory.
5. **Small wrapper improvements** (no official code change): set `PYTHONUNBUFFERED=1`; tighten the
   weak checks of the audit helper script listed in `EXPERIMENT_AUDIT.md`.
