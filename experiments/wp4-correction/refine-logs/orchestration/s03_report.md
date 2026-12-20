# s03 检查 + 试跑 + 对照 — 报告
结论：DONE

`UNTIL=controls bash start.sh` ran in tmux session `wp4` on tool from 12:31:30 to 13:46:14 CET on 2026-12-12, which is
1 h 15 min. It ended with exit 0 and the last line `=== 12-12 13:46 DONE: the controls (UNTIL=controls)`. Preflight
passed, the trial run printed `SMOKE OK`, all 4 stage A trainings and all 20 B0 clean re-scores are ok, and the controls
printed `CONTROLS PASSED` (8/8). Nothing ran past the controls. The local copies of all files named below are under
`remote-mirror/`: `logs/train/` there is tool `wp4/logs/train/`, and `outputs/` is tool `wp4/outputs/`.

| 放行条件 | 结果 | 证据（文件:行 / 日志 / JSON 键） |
|---|---|---|
| 1. Preflight all PASS | PASS | `remote-mirror/logs/train/s03_start.log`:6–35, ending `PREFLIGHT PASSED` (:35). torch 2.1.2+cu118, nerfstudio 1.1.5 and gsplat 1.4.0 are each "WP2 used …" (:7–9). `CUDA visible: True 1` (:27), `GPU 0: 91 MB in use` (:28), `351 GB free at OUT` (:29). WP2 runs `120 of 120`, hosts va 113 / tool 7, `conditions missing []`, `lock the same on both True` (:32). Checkpoints through the lock: `120 of 120` (:33). Conditions `50 of 50` (:34). Prepare: `13 linked to tool's WP2, 37 linked to the va archive, 0 built, 0 problems` (:43). Preflight does not print the driver; I checked it before the start with `nvidia-smi`: **580.196.07**, CUDA 13.0, no compute process, no tmux server. |
| 2. Trial run ends `SMOKE OK` | PASS | `s03_start.log`:46–48. `fr1_clean_k0_so3hi_exp_linear_smoke: exit 0, 190 s`, `localw 18.76 dB`, `SMOKE OK`. The gsplat JIT step took far less than the 10 minutes the runbook allows: the whole 200-step run took 190 s (`run_meta.train_wall_s` 189.7). |
| 3. A 4 + B0 clean all ok, no OOM | PASS | `remote-mirror/outputs/formal_log.tsv` has 24 rows: 4 A + 20 B0, and column 3 is `ok` in all 24. `s03_start.log`:75 reads `24 runs done now, 0 failed, 0 not finished`. A search for `out of memory\|OOM\|Traceback` finds 0 hits in `s03_start.log` and in `outputs/logs/*.log` (24 run logs). |
| 4. `formal.py controls` ends `CONTROLS PASSED` | PASS | `remote-mirror/logs/train/s03_controls.txt` (a CPU-only re-run after the queue, `controls exit 0`) is identical to `s03_start.log`:76–84. Table below. |
| 5. Measured times | DONE | See below. The source is `remote-mirror/logs/train/s03_extra_check.txt` §2: `run_meta.train_wall_s`, `cost.json`, and `eval/val_record.json` `wall_s`, plus `formal_log.tsv`. `实验计划.md` §4 is updated, both the "估计时间" column and the time note at line 96. |
| 6. Did not go past the controls; writes only to `wp4/`; GPU idle afterwards | PASS | `remote-mirror/logs/train/s03_status.txt`: A 4/4, B0 20/72, **C1 0/34, C2 0/26, B1 0/48, D 0/56**. `remote-mirror/logs/train/s03_writecheck.txt`, written at 13:49: files newer than 2026-12-12 12:30 number 0 in `wp2v2/scripts`, `wp2v2/data`, `wp2v2/outputs`, `/data/vamr-va` and the env `nerfstudio_wp2`. `tmux ls` shows `no server running`, there are 0 compute processes, and the GPU has 91 MiB in use. The driver is 580.196.07. |
| 7. `scripts/sync_from_tool.sh` ran | PASS | `=== 2026-12-12T13:47:34+0100 sync tool:/home/ryan/ws/vamr/wp4 -> …/remote-mirror`, `files=122 size=2.8M`. A second sync at 13:49, after the write check, gave `files=123`. No zsh "no matches" warning appeared, because `outputs/*/runs` is no longer empty. |

## 对照明细表

The score is aligned PSNR (val). The tolerance is max(0.1 dB, 3·sd). The WP2 numbers are our own re-scores of WP2's checkpoints
k0–k4, and those re-scores match WP2's stored per-view values (next table). Source: `s03_controls.txt`.

| run | WP4 code on tool (dB) | WP2 mean ± sd, 5 seeds (dB) | difference | tolerance | result |
|---|---|---|---|---|---|
| fr1_clean_k0_fixed | 22.344 | 22.375 ± 0.014 | −0.031 | 0.10 | PASS |
| fr1_clean_k0_so3 | 19.265 | 19.217 ± 0.066 | +0.048 | 0.20 | PASS |
| fr3_clean_k0_fixed | 23.514 | 23.379 ± 0.125 | +0.135 | 0.37 | PASS |
| fr3_clean_k0_so3 | 21.986 | 21.891 ± 0.118 | +0.095 | 0.35 | PASS |

| re-score (B0 clean) | max \|ΔPSNR\| per view vs WP2's stored `eval/val_metrics.json` | tolerance | result |
|---|---|---|---|
| fr1_clean_k0_fixed / fr1_clean_k0_so3 / fr3_clean_k0_fixed / fr3_clean_k0_so3 (controls) | 1.9e-06 dB each | 1e-3 | PASS ×4 |
| all 20 B0 clean re-scores, k0–k4 (my extra read-only check, `s03_extra_check.txt` §1) | ≤ 3.8e-06 dB (aligned; for so3, unaligned too), same view sets | 1e-3 | 20/20, 0 over |

For each score type, the WP2-stored and the re-scored files share only `aligned`, plus `unaligned` for so3. The other
types exist in only one of the two files: `tto`/`unaligned` for fixed, and `local`/`localw`/`tto` for so3. These are
the new scores WP4 adds, as the plan intends.

## 实测时间和重新估计

The measurements below are from `s03_extra_check.txt` §2 and `formal_log.tsv`.

| run | train (s) | eval, with tto (s) | total (formal_log) | peak GPU mem allocated / reserved (MB) |
|---|---|---|---|---|
| A fr1_clean_k0_fixed | 534.8 | 90.1 | 10.5 min | 921 / 1220 |
| A fr1_clean_k0_so3 | 570.1 | 89.2 | 11.0 min | 919 / 1292 |
| A fr3_clean_k0_fixed | 533.8 | 77.8 | 10.2 min | 950 / 1278 |
| A fr3_clean_k0_so3 | 576.4 | 78.8 | 11.0 min | 960 / 1246 |
| smoke (200 steps, so3hi_exp_linear) | 189.7 | (in the 190 s) | 190 s | 712 / 784 |

- **Re-scores:** 20 of them, each 1.3 min (fr3, `wall_s` 77–79) or 1.5 min (fr1, `wall_s` 89–90). The 20 together took 29 min (13:17 → 13:46).
- **Overhead between runs:** small. The 4 A runs add up to 42.7 min, and 12:35 → 13:17 is 42 min.
- **Checks plus trial run:** 4 min.

How I re-estimated the rest:
- WP4 method training: about 11 min each, taken from the measured so3 runs.
- Training with the blur model: train time × 1.5, which is the plan's own assumption, so 9.5 × 1.5 + 1.4 ≈ 15.7 min.
- Re-score: 1.4 min each.
- Run counts come from `outputs/plan.tsv`:
  - C2 is so3hi 14, exp_linear 6, so3hi_exp_blur 6;
  - D is so3hi_exp_linear 30, so3hi 14, exp_linear 6, so3hi_exp_blur 6.

| What is left | Calculation | Estimate (h) |
|---|---|---|
| B0 rest (52 re-scores) | 52 × 1.4 min | 1.2 |
| C1 (34 trainings) | 34 × 11 min | 6.2 |
| C2 (26 trainings) | 20 × 11 + 6 × 15.7 min | 5.2 |
| **To report v1 (after s03)** | | **≈ 12.7** (≈ 14 h counted from the start; the plan said 21 h) |
| B1 (48 re-scores) | 48 × 1.4 min | 1.1 |
| D (56 trainings) | 50 × 11 + 6 × 15.7 min | 10.7 |
| **B1 + D (v1 → v2)** | | **≈ 11.8** (plan: 17 h) |
| **Total, whole round** | | **≈ 26** (plan: 38 h) |

Where the plan was off:
- **Eval:** 78–90 s, against the plan's 4 min.
- **Re-score:** 1.3–1.5 min, against 4 min.

Not yet measured:
- training times under degraded conditions;
- the main method itself over 30k steps;
- the blur model.

The first C1 runs will show these. All the times in this section are estimates, not run results.

## 改动的文件

**Local**
- `实验计划.md` §4: only the "估计时间" column, marked "s03 实测 / 实测推算", and the time note at line 96. The old estimate is kept in brackets. No level, count or decision changed.
- `refine-logs/orchestration/s03_{report.md,progress.md,tool_start.sh,tool_launch.sh,tool_after.sh,tool_writecheck.sh,extra_check.py}`
- `PROGRESS_LOG.md`, appended.
- `CLAUDE.md`: Status.
- `remote-mirror/`, from the sync.

**Remote (tool)**
- `wp4/scripts/s03_{tool_start.sh,tool_launch.sh,tool_after.sh,tool_writecheck.sh,extra_check.py}`
- `wp4/logs/train/s03_{start.log,outputs_start.log,formal_log.tsv,controls.txt,status.txt,extra_check.txt,writecheck.txt}`
- `wp4/outputs/`: `start.log`, `formal_log.tsv`, `plan.tsv`, `smoke/`, `logs/`, `fr1|fr3/runs/` (4 A runs), `wp2_rescore/` (20), and the link tree `vamr/`. `outputs/` takes 1.3 GB in total; an A run is 285 MB.

The code bundle is unchanged, and so are `wp2v2/`, `/data/vamr-va/` and the env.

## 新发现 / 风险 / 需要编排者或用户决定的事

1. **The same seed does not reproduce bit for bit across hosts.** Comparing WP4-on-tool k0 with WP2's own k0 re-score, fr3 fixed gives 23.514 vs 23.36 (+0.15 dB) and fr1 fixed gives 22.344 vs 22.38. For fr3 fixed, the WP4 value is as high as the best of WP2's 5 seeds (23.18–23.51). All of this is inside the frozen tolerance, but it means a single WP4-vs-WP2 comparison at k0 carries about ±0.1–0.15 dB of seed/host noise. That is of the same size as `SIDE` = −0.1 dB and close to `MIN_ADV` = 0.2 dB. The plan already handles this with k1 and the seed-spread rows in B0, so nothing needs to change. It is worth keeping in mind when reading report v1, which is one seed only.
2. **What the controls check:** per-view agreement only for the 4 k0 re-scores. I checked all 20 clean re-scores in addition (20/20 ≤ 3.8e-06 dB). The 52 degraded-condition re-scores of B0 are checked only later, by their `ok` status.
3. **Time:** about 12.7 h to report v1 and about 26 h in total, against the plan's 21 h and 38 h. This is an estimate until the main method and the blur model have run under degraded conditions. `实验计划.md` line 146 still says "v1 在约 21 h 时出". I did not change it, because it is outside the lines this brief allows me to edit. The orchestrator can update it.
4. **Preflight prints no driver line.** The driver (580.196.07) is recorded only from my `nvidia-smi` check before the start. If it should be in the run log, that is a change to the bundle for a later step; I made no change.
5. **For the user gate:** all 7 gate conditions pass. Next is `UNTIL=v1 bash start.sh`, the s04 step, after the user has looked at the controls.
