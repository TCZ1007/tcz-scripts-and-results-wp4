# WP4 methods under the WP2 v2 protocol

Runs WP4's `robust-splatfacto` variants on WP2 v2's own inputs and scores them with
WP2 v2's evaluation, so every WP4 number has a WP2 partner with the same input and seeds.

| What | Same as WP2 v2 | Checked by |
| --- | --- | --- |
| Inputs | WP2 condition folders (`data/<scene>/conditions/...`), split, fixed normalisation, depth-initialised `sparse_pc.ply` | `tests/test_wp2.py` |
| Training | `ns-train` with WP2's options and seeds (`--machine.seed k --pipeline.datamanager.train-cameras-sampling-seed k`), 30 000 steps; only the method's switches are added | config equal field by field to WP2's `config.yml` (`robust3dgs.wp2.check`, tests) |
| Checkpoint | `slim.ckpt` = {step, pipeline} of the final step | |
| Evaluation | unaligned / SE(3)-aligned scores, ATE/RPE, depth vs sensor, phase-correlation shift | reproduces WP2's stored per-view metrics of `fr1_clean_k0_fixed` and `_so3` to 2e-6 dB, poses bitwise |

**Added score `tto`** (test-time pose optimisation): the held-out camera's pose is optimised
against its own image with the map frozen (200 Adam steps from the aligned pose). It is
reported next to WP2's scores, never instead of them. Reason: the TUM ground-truth poses
carry a systematic error (about -10 ms between images and motion capture, 0.5-0.9 cm), so
any method that corrects the training poses is penalised by the WP2 scores even when its
map is better (WP2's `so3` clean reference: aligned 19.32 dB, `tto` 26.80 dB vs `fixed`
22.38 / 24.73 dB on fr1 val). Note that `tto` measures map quality, not pose accuracy:
read it together with ATE, especially for drift.

**Added score `local`** (no optimisation): the global alignment made local. Each held-out
view is rendered at the pose its two neighbouring training cameras (in time) predict:
P_k . Q_k^-1 . c2w_gt (training pose in the map, moved by the ground-truth relative motion),
blended by time. It follows a drifting or per-frame-corrected trajectory and uses only
training poses and held-out ground truth. Example (fr1 drift_scale 1.62 %, local
reproduction): `fixed` aligned 18.21 / local 22.36 dB, `so3` 16.77 / 23.21 dB. Re-score old
runs with `--score-types aligned,local --out-dir <run>/eval_local`.

Models with a per-image exposure (scalar / affine / linear) are rendered in `local` and `tto`
with the exposure interpolated in time from the neighbouring training images (TUM fr1 has
real auto exposure, sd about 0.3 EV, which these models learn); `unaligned` / `aligned` keep
the neutral setting as WP2 would. On a condition with injected exposure the held-out views are
clean, so the injected gains (pert.npz) are removed before interpolating.

The **test split is sealed** as in WP2: `evaluate` refuses it unless called with
`--split test --allow-test` and then writes to `<run>/sealed/`.

## Methods

`configs/wp2/methods.yaml`: name, flags (see `robust3dgs/methods/cli.py`) and the WP2 kinds
each method runs on. `fixed` and `so3` reproduce WP2's two arms with the WP4 code; compare
them with WP2's numbers before reading anything else.

## On the cluster (va), in WP2's environment

Nothing needs to be installed: the scripts put this repository on `PYTHONPATH` and register
`robust-splatfacto` through `NERFSTUDIO_METHOD_CONFIGS`. The modules used here run on
Python 3.8 (WP2's `nerfstudio_wp2`: torch 2.1.2, nerfstudio 1.1.5, gsplat 1.4.0).

```bash
conda activate nerfstudio_wp2
cd /path/to/Towards_Robuster_3DGS && export PYTHONPATH=$PWD
WP2=/mnt/public/users/va/vamr/wp2v2          # WP2 workspace root (has data/ and outputs/)
OUT=/path/to/wp4_outputs

# 1. controls first: fixed and so3 on the clean references, compare with WP2
python -m robust3dgs.wp2.plan --wp2-root $WP2 --out $OUT --methods fixed,so3 --kinds clean > controls.sh
CUDA_VISIBLE_DEVICES=6 bash controls.sh
python -m robust3dgs.wp2.check --ours $OUT/fr1/runs/fr1_clean_k0_fixed --wp2 $WP2/outputs/fr1/runs/fr1_clean_k0_fixed/a1 --expect-all-off

# 2. the campaign, one shard per GPU (every method on the WP2 (condition, k) pairs of its target kinds)
python -m robust3dgs.wp2.plan --wp2-root $WP2 --out $OUT --methods so3_time,spline_time,exp_linear,exp_scalar --max-k 1 --shard 0/2 > s0.sh
python -m robust3dgs.wp2.plan --wp2-root $WP2 --out $OUT --methods so3_time,spline_time,exp_linear,exp_scalar --max-k 1 --shard 1/2 > s1.sh
CUDA_VISIBLE_DEVICES=6 bash s0.sh &  CUDA_VISIBLE_DEVICES=7 bash s1.sh &
```

One run: `python -m robust3dgs.wp2.train ...` (add `--dry-run` to see the command) then
`python -m robust3dgs.wp2.evaluate --wp2-root $WP2 --run-dir $OUT/<scene>/runs/<run_id>`.

Outputs per run (`$OUT/<scene>/runs/<run_id>/`): `slim.ckpt`, `run_meta.json`, `train.log`,
`ns/` (config.yml, tensorboard), `eval/val_metrics.json` (per view, all score types, TTO pose
changes), `eval/val_record.json` (alignment, ATE/RPE before/after, learned time offset,
spline, exposure gains), `eval/poses.npz`.

## Locally

Same commands with `--max-iters` for smoke runs; the local RTX 5070 Ti cannot run WP2's
torch 2.1.2, so use `r3dgs-sfw` (nerfstudio 1.1.5, gsplat 1.4.0, torch 2.13). Its evaluation
of WP2's checkpoints is identical to WP2's (see above), but training is not bitwise WP2's.
