# Experiment Tracker — WP4 v2 (frozen plan, s01, 2026-12-14)

One row per planned job (training, smoke, λ calibration, re-score of an existing model, CPU preparation); generated from
the frozen plan ([EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md)) and `../data/reuse_inventory.tsv`. Est. min: 10.5 min per
training and 1.4 min per re-score are round-1 measurements; E overhead (+5 %), snapshot scoring (1.4 min × 4 per curve run),
λ (5 min) and smoke (3.2 min, from round 1's 190 s) are **estimates**. Status is TODO for every row.

Method keys: `H`, `L`, `S`, `D` (pose strategies), `HE`, `LE`, `SE`, `DE` (+ epipolar term), `DOFrot`, `DOFtrans`
(diagnostics), `fixed` (v2 bundle, no pose/exposure), `H(r1)` / `exp_linear(r1)` / `so3hi(r1)` = round-1 models,
`fixed(WP2)` = WP2 models, `CAND` = the candidate of `candidate.json`, `CAND-noE` = its non-E version.
Rows with "only if" in column 8 are conditional (confirmation pairing runs).
The whole s06 block runs only with a qualified candidate. The final test scoring is one row (T217) for the whole set.

## Counts (check against the plan, §4 and §7)

| Group | Rows | Est. GPU h |
|---|---:|---:|
| s03 smokes | 14 | 0.75 |
| s03 λ calibration | 1 | 0.08 |
| s03 re-score (round-1 fr1 clean k0 H; counts in E1's 24) | 1 | 0.02 |
| s03 training R0 (`fr1_clean` k0 H; counts in the 44) | 1 | 0.17 |
| s04 minimal 8 (incl. snapshot scoring of 4 curve runs) | 8 | 1.81 |
| s05 trainings (incl. snapshot scoring of 8 curve runs) | 35 | 7.01 |
| s05 re-scores (23 H + 24 fixed + 8 negative controls) | 55 | 1.28 |
| **Screening trainings (1 + 8 + 35)** | **44** | |
| **E1 re-scores (1 + 23 H, 24 fixed, 8 controls)** | **56** | |
| s06 new trainings (fixed 24, H 24, CAND 24; no reuse, plan :178) | 72 | 12.81 |
| s06 pairing runs (conditional) | 24 | 4.20 |
| CPU preparation (fr1 match cache in s03; per scene k2 folders and match caches in s06) | 5 | 0 |
| test scoring (one row; ≤ 196 re-scores) | 1 | ≤ 4.57 |
| **Rows** | **217** | |

Screening by method: H 5, L 5, S 5, D 5, HE 5, LE 5, SE 5, DE 5, DOFrot 2, DOFtrans 2 = 44 (no deduction, plan D5).
Confirmation: fixed/H/CAND × 2 scenes × 6 conditions × k1, k2 = 72 new trainings + ≤ 24 pairing = ≤ 96 (= the source's
72 + 24); nothing reused (plan D14).

## Runs

| ID | Stage | Exp. | Scene | Condition folder | k | Method / group | New or reuse (source run_dir) | Est. min | Status | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| T001 | s03 | prep | fr1 | `fr1 clean-RGB set (clean/rot/trans/scale/yaw k0)` | - | match cache | new (CPU) | 0 | TODO | SIFT cache build + identity check (E3-5) + checks (E3-6); CPU only, time recorded as preprocessing cost |
| T002 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | H_r1ref | new (200 steps) | 3.2 | TODO | round-1 bundle so3hi_exp_linear (byte copy), code-path reference |
| T003 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | H | new (200 steps) | 3.2 | TODO | v2 H |
| T004 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | H_rerun | new (200 steps) | 3.2 | TODO | v2 H again: GPU non-determinism reference |
| T005 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | HE_lambda0 | new (200 steps) | 3.2 | TODO | v2 H+E with lambda*w == 0: pairing check |
| T006 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | L | new (200 steps) | 3.2 | TODO |  |
| T007 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | S | new (200 steps) | 3.2 | TODO |  |
| T008 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | D | new (200 steps) | 3.2 | TODO | D schedule check at 20/50 % of the smoke length |
| T009 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | HE | new (200 steps) | 3.2 | TODO | with the provisional lambda=1 (smoke only) |
| T010 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | LE | new (200 steps) | 3.2 | TODO |  |
| T011 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | SE | new (200 steps) | 3.2 | TODO |  |
| T012 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | DE | new (200 steps) | 3.2 | TODO |  |
| T013 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | DOFrot | new (200 steps) | 3.2 | TODO |  |
| T014 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | DOFtrans | new (200 steps) | 3.2 | TODO |  |
| T015 | s03 | smoke | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | fixed | new (200 steps) | 3.2 | TODO | v2 fixed |
| T016 | s03 | lambda | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | H@1% | new (300 steps + 32 gradient evals) | 5.0 | TODO | lambda calibration E3-11 (estimate) |
| T017 | s03 | exp1 | fr1 | `fr1_clean` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_clean_k0_so3hi_exp_linear | 1.4 | TODO | v2 re-score; recompute check E1-4; reference for R0 |
| T018 | s03 | screen | fr1 | `fr1_clean` | 0 | H | new | 10.5 | TODO | R0 reproduction control vs round-1 (counts in the 44) |
| T019 | s04 | min8 | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | H | new | 16.1 | TODO | R0b vs round-1; curve run: snapshots 0/10/30/60 % |
| T020 | s04 | min8 | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | HE | new | 11.03 | TODO | paired with H |
| T021 | s04 | min8 | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | S | new | 16.1 | TODO | curve run: snapshots 0/10/30/60 % |
| T022 | s04 | min8 | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | SE | new | 11.03 | TODO | paired with S |
| T023 | s04 | min8 | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | H | new | 16.1 | TODO | R0b vs round-1; curve run: snapshots 0/10/30/60 % |
| T024 | s04 | min8 | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | HE | new | 11.03 | TODO | paired with H |
| T025 | s04 | min8 | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | S | new | 16.1 | TODO | curve run: snapshots 0/10/30/60 % |
| T026 | s04 | min8 | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | SE | new | 11.03 | TODO | paired with S |
| T027 | s05 | screen | fr1 | `fr1_drift_scale_1p62pct` | 0 | H | new | 10.5 | TODO | R0b vs round-1 |
| T028 | s05 | screen | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | H | new | 10.5 | TODO | R0b vs round-1 |
| T029 | s05 | screen | fr1 | `fr1_clean` | 0 | L | new | 10.5 | TODO |  |
| T030 | s05 | screen | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | L | new | 16.1 | TODO | curve run: snapshots 0/10/30/60 % |
| T031 | s05 | screen | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | L | new | 16.1 | TODO | curve run: snapshots 0/10/30/60 % |
| T032 | s05 | screen | fr1 | `fr1_drift_scale_1p62pct` | 0 | L | new | 10.5 | TODO |  |
| T033 | s05 | screen | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | L | new | 10.5 | TODO |  |
| T034 | s05 | screen | fr1 | `fr1_clean` | 0 | S | new | 10.5 | TODO |  |
| T035 | s05 | screen | fr1 | `fr1_drift_scale_1p62pct` | 0 | S | new | 10.5 | TODO |  |
| T036 | s05 | screen | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | S | new | 10.5 | TODO |  |
| T037 | s05 | screen | fr1 | `fr1_clean` | 0 | D | new | 10.5 | TODO |  |
| T038 | s05 | screen | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | D | new | 16.1 | TODO | curve run: snapshots 0/10/30/60 % |
| T039 | s05 | screen | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | D | new | 16.1 | TODO | curve run: snapshots 0/10/30/60 % |
| T040 | s05 | screen | fr1 | `fr1_drift_scale_1p62pct` | 0 | D | new | 10.5 | TODO |  |
| T041 | s05 | screen | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | D | new | 10.5 | TODO |  |
| T042 | s05 | screen | fr1 | `fr1_clean` | 0 | HE | new | 11.03 | TODO | paired with H |
| T043 | s05 | screen | fr1 | `fr1_drift_scale_1p62pct` | 0 | HE | new | 11.03 | TODO | paired with H |
| T044 | s05 | screen | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | HE | new | 11.03 | TODO | paired with H |
| T045 | s05 | screen | fr1 | `fr1_clean` | 0 | LE | new | 11.03 | TODO | paired with L |
| T046 | s05 | screen | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | LE | new | 11.03 | TODO | paired with L |
| T047 | s05 | screen | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | LE | new | 11.03 | TODO | paired with L |
| T048 | s05 | screen | fr1 | `fr1_drift_scale_1p62pct` | 0 | LE | new | 11.03 | TODO | paired with L |
| T049 | s05 | screen | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | LE | new | 11.03 | TODO | paired with L |
| T050 | s05 | screen | fr1 | `fr1_clean` | 0 | SE | new | 11.03 | TODO | paired with S |
| T051 | s05 | screen | fr1 | `fr1_drift_scale_1p62pct` | 0 | SE | new | 11.03 | TODO | paired with S |
| T052 | s05 | screen | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | SE | new | 11.03 | TODO | paired with S |
| T053 | s05 | screen | fr1 | `fr1_clean` | 0 | DE | new | 11.03 | TODO | paired with D |
| T054 | s05 | screen | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | DE | new | 11.03 | TODO | paired with D |
| T055 | s05 | screen | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | DE | new | 11.03 | TODO | paired with D |
| T056 | s05 | screen | fr1 | `fr1_drift_scale_1p62pct` | 0 | DE | new | 11.03 | TODO | paired with D |
| T057 | s05 | screen | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | DE | new | 11.03 | TODO | paired with D |
| T058 | s05 | dof | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | DOFrot | new | 16.1 | TODO | mechanism diagnostic; snapshots 0/10/30/60 % |
| T059 | s05 | dof | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | DOFtrans | new | 16.1 | TODO | mechanism diagnostic; snapshots 0/10/30/60 % |
| T060 | s05 | dof | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | DOFrot | new | 16.1 | TODO | mechanism diagnostic; snapshots 0/10/30/60 % |
| T061 | s05 | dof | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | DOFtrans | new | 16.1 | TODO | mechanism diagnostic; snapshots 0/10/30/60 % |
| T062 | s05 | exp1 | fr1 | `fr1_clean` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_clean_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T063 | s05 | exp1 | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_pose_rot_7p34deg_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T064 | s05 | exp1 | fr1 | `fr1_pose_rot_7p34deg_k1` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_pose_rot_7p34deg_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T065 | s05 | exp1 | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_pose_trans_7p46cm_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T066 | s05 | exp1 | fr1 | `fr1_pose_trans_7p46cm_k1` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_pose_trans_7p46cm_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T067 | s05 | exp1 | fr1 | `fr1_drift_scale_1p62pct` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_drift_scale_1p62pct_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T068 | s05 | exp1 | fr1 | `fr1_drift_scale_1p62pct` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_drift_scale_1p62pct_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T069 | s05 | exp1 | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_drift_yaw_0p165degpm_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T070 | s05 | exp1 | fr1 | `fr1_drift_yaw_0p165degpm` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_drift_yaw_0p165degpm_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T071 | s05 | exp1 | fr1 | `fr1_exposure_1p27ev_k0` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_exposure_1p27ev_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T072 | s05 | exp1 | fr1 | `fr1_exposure_1p27ev_k1` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_exposure_1p27ev_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T073 | s05 | exp1 | fr3 | `fr3_clean` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_clean_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T074 | s05 | exp1 | fr3 | `fr3_clean` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_clean_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T075 | s05 | exp1 | fr3 | `fr3_pose_rot_4p44deg_k0` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_pose_rot_4p44deg_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T076 | s05 | exp1 | fr3 | `fr3_pose_rot_4p44deg_k1` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_pose_rot_4p44deg_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T077 | s05 | exp1 | fr3 | `fr3_pose_trans_12p6cm_k0` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_pose_trans_12p6cm_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T078 | s05 | exp1 | fr3 | `fr3_pose_trans_12p6cm_k1` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_pose_trans_12p6cm_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T079 | s05 | exp1 | fr3 | `fr3_drift_scale_1p15pct` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_drift_scale_1p15pct_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T080 | s05 | exp1 | fr3 | `fr3_drift_scale_1p15pct` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_drift_scale_1p15pct_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T081 | s05 | exp1 | fr3 | `fr3_drift_yaw_0p0981degpm` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_drift_yaw_0p0981degpm_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T082 | s05 | exp1 | fr3 | `fr3_drift_yaw_0p0981degpm` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_drift_yaw_0p0981degpm_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T083 | s05 | exp1 | fr3 | `fr3_exposure_1p19ev_k0` | 0 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_exposure_1p19ev_k0_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T084 | s05 | exp1 | fr3 | `fr3_exposure_1p19ev_k1` | 1 | H(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_exposure_1p19ev_k1_so3hi_exp_linear | 1.4 | TODO | 4-cell re-score |
| T085 | s05 | exp1 | fr1 | `fr1_clean` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_clean_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T086 | s05 | exp1 | fr1 | `fr1_clean` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_clean_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T087 | s05 | exp1 | fr1 | `fr1_pose_rot_7p34deg_k0` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_pose_rot_7p34deg_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T088 | s05 | exp1 | fr1 | `fr1_pose_rot_7p34deg_k1` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_pose_rot_7p34deg_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T089 | s05 | exp1 | fr1 | `fr1_pose_trans_7p46cm_k0` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_pose_trans_7p46cm_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T090 | s05 | exp1 | fr1 | `fr1_pose_trans_7p46cm_k1` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_pose_trans_7p46cm_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T091 | s05 | exp1 | fr1 | `fr1_drift_scale_1p62pct` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_drift_scale_1p62pct_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T092 | s05 | exp1 | fr1 | `fr1_drift_scale_1p62pct` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_drift_scale_1p62pct_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T093 | s05 | exp1 | fr1 | `fr1_drift_yaw_0p165degpm` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_drift_yaw_0p165degpm_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T094 | s05 | exp1 | fr1 | `fr1_drift_yaw_0p165degpm` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_drift_yaw_0p165degpm_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T095 | s05 | exp1 | fr1 | `fr1_exposure_1p27ev_k0` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_exposure_1p27ev_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T096 | s05 | exp1 | fr1 | `fr1_exposure_1p27ev_k1` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr1/runs/fr1_exposure_1p27ev_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T097 | s05 | exp1 | fr3 | `fr3_clean` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_clean_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T098 | s05 | exp1 | fr3 | `fr3_clean` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_clean_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T099 | s05 | exp1 | fr3 | `fr3_pose_rot_4p44deg_k0` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_pose_rot_4p44deg_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T100 | s05 | exp1 | fr3 | `fr3_pose_rot_4p44deg_k1` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_pose_rot_4p44deg_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T101 | s05 | exp1 | fr3 | `fr3_pose_trans_12p6cm_k0` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_pose_trans_12p6cm_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T102 | s05 | exp1 | fr3 | `fr3_pose_trans_12p6cm_k1` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_pose_trans_12p6cm_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T103 | s05 | exp1 | fr3 | `fr3_drift_scale_1p15pct` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_drift_scale_1p15pct_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T104 | s05 | exp1 | fr3 | `fr3_drift_scale_1p15pct` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_drift_scale_1p15pct_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T105 | s05 | exp1 | fr3 | `fr3_drift_yaw_0p0981degpm` | 0 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_drift_yaw_0p0981degpm_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T106 | s05 | exp1 | fr3 | `fr3_drift_yaw_0p0981degpm` | 1 | fixed(WP2) | reuse: /data/vamr-va/vamr/wp2v2/outputs/fr3/runs/fr3_drift_yaw_0p0981degpm_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T107 | s05 | exp1 | fr3 | `fr3_exposure_1p19ev_k0` | 0 | fixed(WP2) | reuse: /home/ryan/ws/vamr/wp2v2/outputs/fr3/runs/fr3_exposure_1p19ev_k0_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T108 | s05 | exp1 | fr3 | `fr3_exposure_1p19ev_k1` | 1 | fixed(WP2) | reuse: /home/ryan/ws/vamr/wp2v2/outputs/fr3/runs/fr3_exposure_1p19ev_k1_fixed/a1 | 1.4 | TODO | 4-cell re-score (E1-6; k0 fr1: fixed reference of screening; k1: reference for the reproduction report of v2 fixed) |
| T109 | s05 | exp1-negctl | fr1 | `fr1_clean` | 0 | exp_linear(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_clean_k0_exp_linear | 1.4 | TODO | negative control E1-5 |
| T110 | s05 | exp1-negctl | fr1 | `fr1_clean` | 0 | so3hi(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_clean_k0_so3hi | 1.4 | TODO | negative control E1-5 |
| T111 | s05 | exp1-negctl | fr1 | `fr1_clean` | 1 | exp_linear(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_clean_k1_exp_linear | 1.4 | TODO | negative control E1-5 |
| T112 | s05 | exp1-negctl | fr1 | `fr1_clean` | 1 | so3hi(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_clean_k1_so3hi | 1.4 | TODO | negative control E1-5 |
| T113 | s05 | exp1-negctl | fr3 | `fr3_clean` | 0 | exp_linear(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_clean_k0_exp_linear | 1.4 | TODO | negative control E1-5 |
| T114 | s05 | exp1-negctl | fr3 | `fr3_clean` | 0 | so3hi(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_clean_k0_so3hi | 1.4 | TODO | negative control E1-5 |
| T115 | s05 | exp1-negctl | fr3 | `fr3_clean` | 1 | exp_linear(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_clean_k1_exp_linear | 1.4 | TODO | negative control E1-5 |
| T116 | s05 | exp1-negctl | fr3 | `fr3_clean` | 1 | so3hi(r1) | reuse: /home/ryan/ws/vamr/wp4/outputs/fr3/runs/fr3_clean_k1_so3hi | 1.4 | TODO | negative control E1-5 |
| T117 | s06 | prep | fr1 | `k2 condition folders rot/trans/exposure L5` | 2 | WP2 s03_60_make_condition.py | new (CPU) | 0 | TODO | 3 folders; validated by rebuilding an existing k0 folder first (C3) |
| T118 | s06 | prep | fr1 | `match caches: clean-RGB set (fr3 only) + exposure k1, k2` | 1,2 | match cache | new (CPU) | 0 | TODO | only if the candidate has E |
| T119 | s06 | prep | fr3 | `k2 condition folders rot/trans/exposure L5` | 2 | WP2 s03_60_make_condition.py | new (CPU) | 0 | TODO | 3 folders; validated by rebuilding an existing k0 folder first (C3) |
| T120 | s06 | prep | fr3 | `match caches: clean-RGB set (fr3 only) + exposure k1, k2` | 1,2 | match cache | new (CPU) | 0 | TODO | only if the candidate has E |
| T121 | s06 | conf | fr1 | `fr1_clean` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr1_clean_k1_fixed |
| T122 | s06 | conf | fr1 | `fr1_clean` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr1_clean_k1_so3hi_exp_linear |
| T123 | s06 | conf | fr1 | `fr1_clean` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T124 | s06 | conf-pair | fr1 | `fr1_clean` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T125 | s06 | conf | fr1 | `fr1_clean` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T126 | s06 | conf | fr1 | `fr1_clean` | 2 | H | new | 10.5 | TODO |  |
| T127 | s06 | conf | fr1 | `fr1_clean` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T128 | s06 | conf-pair | fr1 | `fr1_clean` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T129 | s06 | conf | fr1 | `fr1_pose_rot_7p34deg_k1` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr1_pose_rot_7p34deg_k1_fixed |
| T130 | s06 | conf | fr1 | `fr1_pose_rot_7p34deg_k1` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr1_pose_rot_7p34deg_k1_so3hi_exp_linear |
| T131 | s06 | conf | fr1 | `fr1_pose_rot_7p34deg_k1` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T132 | s06 | conf-pair | fr1 | `fr1_pose_rot_7p34deg_k1` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T133 | s06 | conf | fr1 | `fr1_pose_rot_7p34deg_k2` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T134 | s06 | conf | fr1 | `fr1_pose_rot_7p34deg_k2` | 2 | H | new | 10.5 | TODO |  |
| T135 | s06 | conf | fr1 | `fr1_pose_rot_7p34deg_k2` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T136 | s06 | conf-pair | fr1 | `fr1_pose_rot_7p34deg_k2` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T137 | s06 | conf | fr1 | `fr1_pose_trans_7p46cm_k1` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr1_pose_trans_7p46cm_k1_fixed |
| T138 | s06 | conf | fr1 | `fr1_pose_trans_7p46cm_k1` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr1_pose_trans_7p46cm_k1_so3hi_exp_linear |
| T139 | s06 | conf | fr1 | `fr1_pose_trans_7p46cm_k1` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T140 | s06 | conf-pair | fr1 | `fr1_pose_trans_7p46cm_k1` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T141 | s06 | conf | fr1 | `fr1_pose_trans_7p46cm_k2` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T142 | s06 | conf | fr1 | `fr1_pose_trans_7p46cm_k2` | 2 | H | new | 10.5 | TODO |  |
| T143 | s06 | conf | fr1 | `fr1_pose_trans_7p46cm_k2` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T144 | s06 | conf-pair | fr1 | `fr1_pose_trans_7p46cm_k2` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T145 | s06 | conf | fr1 | `fr1_drift_scale_1p62pct` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr1_drift_scale_1p62pct_k1_fixed |
| T146 | s06 | conf | fr1 | `fr1_drift_scale_1p62pct` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr1_drift_scale_1p62pct_k1_so3hi_exp_linear |
| T147 | s06 | conf | fr1 | `fr1_drift_scale_1p62pct` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T148 | s06 | conf-pair | fr1 | `fr1_drift_scale_1p62pct` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T149 | s06 | conf | fr1 | `fr1_drift_scale_1p62pct` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T150 | s06 | conf | fr1 | `fr1_drift_scale_1p62pct` | 2 | H | new | 10.5 | TODO |  |
| T151 | s06 | conf | fr1 | `fr1_drift_scale_1p62pct` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T152 | s06 | conf-pair | fr1 | `fr1_drift_scale_1p62pct` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T153 | s06 | conf | fr1 | `fr1_drift_yaw_0p165degpm` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr1_drift_yaw_0p165degpm_k1_fixed |
| T154 | s06 | conf | fr1 | `fr1_drift_yaw_0p165degpm` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr1_drift_yaw_0p165degpm_k1_so3hi_exp_linear |
| T155 | s06 | conf | fr1 | `fr1_drift_yaw_0p165degpm` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T156 | s06 | conf-pair | fr1 | `fr1_drift_yaw_0p165degpm` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T157 | s06 | conf | fr1 | `fr1_drift_yaw_0p165degpm` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T158 | s06 | conf | fr1 | `fr1_drift_yaw_0p165degpm` | 2 | H | new | 10.5 | TODO |  |
| T159 | s06 | conf | fr1 | `fr1_drift_yaw_0p165degpm` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T160 | s06 | conf-pair | fr1 | `fr1_drift_yaw_0p165degpm` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T161 | s06 | conf | fr1 | `fr1_exposure_1p27ev_k1` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr1_exposure_1p27ev_k1_fixed |
| T162 | s06 | conf | fr1 | `fr1_exposure_1p27ev_k1` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr1_exposure_1p27ev_k1_so3hi_exp_linear |
| T163 | s06 | conf | fr1 | `fr1_exposure_1p27ev_k1` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T164 | s06 | conf-pair | fr1 | `fr1_exposure_1p27ev_k1` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T165 | s06 | conf | fr1 | `fr1_exposure_1p27ev_k2` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T166 | s06 | conf | fr1 | `fr1_exposure_1p27ev_k2` | 2 | H | new | 10.5 | TODO |  |
| T167 | s06 | conf | fr1 | `fr1_exposure_1p27ev_k2` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T168 | s06 | conf-pair | fr1 | `fr1_exposure_1p27ev_k2` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T169 | s06 | conf | fr3 | `fr3_clean` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr3_clean_k1_fixed |
| T170 | s06 | conf | fr3 | `fr3_clean` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr3_clean_k1_so3hi_exp_linear |
| T171 | s06 | conf | fr3 | `fr3_clean` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T172 | s06 | conf-pair | fr3 | `fr3_clean` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T173 | s06 | conf | fr3 | `fr3_clean` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T174 | s06 | conf | fr3 | `fr3_clean` | 2 | H | new | 10.5 | TODO |  |
| T175 | s06 | conf | fr3 | `fr3_clean` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T176 | s06 | conf-pair | fr3 | `fr3_clean` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T177 | s06 | conf | fr3 | `fr3_pose_rot_4p44deg_k1` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr3_pose_rot_4p44deg_k1_fixed |
| T178 | s06 | conf | fr3 | `fr3_pose_rot_4p44deg_k1` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr3_pose_rot_4p44deg_k1_so3hi_exp_linear |
| T179 | s06 | conf | fr3 | `fr3_pose_rot_4p44deg_k1` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T180 | s06 | conf-pair | fr3 | `fr3_pose_rot_4p44deg_k1` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T181 | s06 | conf | fr3 | `fr3_pose_rot_4p44deg_k2` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T182 | s06 | conf | fr3 | `fr3_pose_rot_4p44deg_k2` | 2 | H | new | 10.5 | TODO |  |
| T183 | s06 | conf | fr3 | `fr3_pose_rot_4p44deg_k2` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T184 | s06 | conf-pair | fr3 | `fr3_pose_rot_4p44deg_k2` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T185 | s06 | conf | fr3 | `fr3_pose_trans_12p6cm_k1` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr3_pose_trans_12p6cm_k1_fixed |
| T186 | s06 | conf | fr3 | `fr3_pose_trans_12p6cm_k1` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr3_pose_trans_12p6cm_k1_so3hi_exp_linear |
| T187 | s06 | conf | fr3 | `fr3_pose_trans_12p6cm_k1` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T188 | s06 | conf-pair | fr3 | `fr3_pose_trans_12p6cm_k1` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T189 | s06 | conf | fr3 | `fr3_pose_trans_12p6cm_k2` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T190 | s06 | conf | fr3 | `fr3_pose_trans_12p6cm_k2` | 2 | H | new | 10.5 | TODO |  |
| T191 | s06 | conf | fr3 | `fr3_pose_trans_12p6cm_k2` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T192 | s06 | conf-pair | fr3 | `fr3_pose_trans_12p6cm_k2` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T193 | s06 | conf | fr3 | `fr3_drift_scale_1p15pct` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr3_drift_scale_1p15pct_k1_fixed |
| T194 | s06 | conf | fr3 | `fr3_drift_scale_1p15pct` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr3_drift_scale_1p15pct_k1_so3hi_exp_linear |
| T195 | s06 | conf | fr3 | `fr3_drift_scale_1p15pct` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T196 | s06 | conf-pair | fr3 | `fr3_drift_scale_1p15pct` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T197 | s06 | conf | fr3 | `fr3_drift_scale_1p15pct` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T198 | s06 | conf | fr3 | `fr3_drift_scale_1p15pct` | 2 | H | new | 10.5 | TODO |  |
| T199 | s06 | conf | fr3 | `fr3_drift_scale_1p15pct` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T200 | s06 | conf-pair | fr3 | `fr3_drift_scale_1p15pct` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T201 | s06 | conf | fr3 | `fr3_drift_yaw_0p0981degpm` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr3_drift_yaw_0p0981degpm_k1_fixed |
| T202 | s06 | conf | fr3 | `fr3_drift_yaw_0p0981degpm` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr3_drift_yaw_0p0981degpm_k1_so3hi_exp_linear |
| T203 | s06 | conf | fr3 | `fr3_drift_yaw_0p0981degpm` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T204 | s06 | conf-pair | fr3 | `fr3_drift_yaw_0p0981degpm` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T205 | s06 | conf | fr3 | `fr3_drift_yaw_0p0981degpm` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T206 | s06 | conf | fr3 | `fr3_drift_yaw_0p0981degpm` | 2 | H | new | 10.5 | TODO |  |
| T207 | s06 | conf | fr3 | `fr3_drift_yaw_0p0981degpm` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T208 | s06 | conf-pair | fr3 | `fr3_drift_yaw_0p0981degpm` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T209 | s06 | conf | fr3 | `fr3_exposure_1p19ev_k1` | 1 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code; k1: reproduction report vs WP2 fr3_exposure_1p19ev_k1_fixed |
| T210 | s06 | conf | fr3 | `fr3_exposure_1p19ev_k1` | 1 | H | new | 10.5 | TODO | k1: reproduction report vs round-1 fr3_exposure_1p19ev_k1_so3hi_exp_linear |
| T211 | s06 | conf | fr3 | `fr3_exposure_1p19ev_k1` | 1 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T212 | s06 | conf-pair | fr3 | `fr3_exposure_1p19ev_k1` | 1 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T213 | s06 | conf | fr3 | `fr3_exposure_1p19ev_k2` | 2 | fixed | new (v2 bundle fixed) | 10.5 | TODO | plan :178 same host and code |
| T214 | s06 | conf | fr3 | `fr3_exposure_1p19ev_k2` | 2 | H | new | 10.5 | TODO |  |
| T215 | s06 | conf | fr3 | `fr3_exposure_1p19ev_k2` | 2 | CAND | new | 11.03 | TODO | candidate from candidate.json (E overhead assumed) |
| T216 | s06 | conf-pair | fr3 | `fr3_exposure_1p19ev_k2` | 2 | CAND-noE | new (only if CAND has E and its non-E version is not H) | 10.5 | TODO | pairing run (plan :176), max 24 |
| T217 | test | test | fr1,fr3 | `every non-smoke model of the round (≤ 196)` | 0,1,2 | P00/P01/P10/P11 on test | re-score | 0 | TODO | one row for the whole set; count and time in the budget table |
