# s04 k0 + k1 队列 → 报告 v1、v2 — 报告
结论：DONE

`bash start.sh` (UNTIL=v2) ran in tmux session `wp4` on tool, through report v2. The code bundle, the plan and `analyze.py` are unchanged.
- **Start:** 2026-12-12 14:25:34 CET (t0, `logs/train/s04_t0.txt`).
- **Paused by the user:** from 17:16 to 19:03, after C1 run 9. The orchestrator relayed both the pause and the "继续". Details below.
- **End:** 2026-12-13 16:34:30 CET, exit 0, last line `=== 12-13 16:34 DONE: report v2 (UNTIL=v2)`.
- **Time:** 26 h 09 min wall clock, of which about 24 h 22 min was queue time (1 h 47 min paused).

No run failed and no run was retried. All 240 runs are ok.

All files named below are also local, under `remote-mirror/`: `logs/train/` there is tool `wp4/logs/train/`, and `outputs/` is tool `wp4/outputs/`.

| 放行条件 | 结果 | 证据（文件:行 / 日志 / JSON 键） |
|---|---|---|
| 1. `formal.py status` counts; every run's last row ok | PASS | **Status:** `logs/train/s04_status.txt`:1–7 reads A 4/4, B0 72/72, C1 34/34, C2 26/26, B1 48/48, D 56/56, E 0/0 (`status exit 0`). The same counts are in `s04_start.log`:410–416.<br>**Last row per run:** `outputs/formal_log.tsv` has 240 rows. `logs/train/s04_after.txt` "last row per run" gives A ok 4, B0 ok 72, B1 ok 48, C1 ok 34, C2 ok 26, D ok 56. "rows whose status is not ok" is empty, and "runs with more than one row" is empty.<br>**Retries:** none. start.sh printed no FAIL or STOPPED line (`s04_after.txt` "FAIL / STOPPED lines": none). |
| 2. Last line DONE, exit 0; no OOM or unhandled Traceback | PASS | **End:** `logs/train/s04_start.log`:418 reads `=== 12-13 16:34 DONE: report v2 (UNTIL=v2)`, and :419 reads `### s04 start.sh exit 0 at 2026-12-13 16:34:30 CET`.<br>**grep:** `s04_after.txt` counts `out of memory\|OOM\|Traceback\|KeyboardInterrupt` in `s04_start.log` as **0**. In the 240 `train.log` files of the runs, `Traceback\|CUDA out of memory` matches 0 files.<br>**One expected hit:** among the 240 run logs `outputs/logs/*.log`, only `C1_fr1_stride_4_k0_so3hi_exp_linear.log` matches. Its lines 3–22 are the `KeyboardInterrupt` from the user pause at 17:16. The same file then holds the re-run after the resume: `exit 0, 566 s` at line 25, written at 19:15. That run is ok in `formal_log.tsv`:86. |
| 3. Report v1 (k0) and report v2 (k0+k1) exist, non-empty, synced | PASS | **Files:** `outputs/report_v1/{report.md 8121 B, cells.csv, winners.csv}` and `report_v1_localw/` were written 12-13 04:50 (`s04_start.log`:277–280, `wrote … (116 runs, 17 cells judged)`). `outputs/report_v2/{report.md 8046 B, …}` and `report_v2_localw/` were written 16:34 (`s04_start.log`:406–409, `224 runs, 17 cells judged`). Sizes are in `s04_after.txt` "report files".<br>**Seeds:** `report_v1/report.md`:3 and `report_v1_localw/report.md`:3 read `116 finished runs, repeats k = 0.`. `report_v2/report.md`:3 and `report_v2_localw/report.md`:3 read `224 finished runs, repeats k = 0,1.`.<br>**Synced:** all four folders are in local `remote-mirror/outputs/`. |
| 4. Measured cost per method × degradation | DONE | Tables below. Sources:<br>– per run: `run_meta.json` `train_wall_s` and `cost.peak_gpu_mem_{allocated,reserved}_mb`, and `eval/val_record.json` `wall_s` and `n_gaussians`;<br>– per run total: `formal_log.tsv` column 5.<br>Script: `refine-logs/orchestration/s04_cost_candidates.py`. Full output: `s04_cost_candidates_v2.md`. Per-run CSV: `s04_cost_runs.csv`. |
| 5. Stage E candidates (pairs < 0.3 dB) | DONE (listed, not judged) | 22 pairs with localw and 24 with local, from `outputs/report_v2/cells.csv`. The localw table is below. Both tables: `s04_cost_candidates_v2.md`. CSV: `s04_stageE_candidates_report_v2.csv`. |
| 6. Writes only in `wp4/`; GPU idle, tmux gone; `/data` free | PASS | `logs/train/s04_writecheck.txt` (16:35:32, t0 = 2026-12-12 14:25:34) counts the files newer than t0. That count is 0 for each of `/home/ryan/ws/vamr/wp2v2`, `/data/vamr/wp2v2`, `/data/vamr-va`, the env `nerfstudio_wp2`, and `wp4/code`, so the code bundle is unchanged too.<br>**Machine:** `tmux: no server running`, `compute processes: 0`, 91 MiB in use, driver 580.196.07.<br>**Disk:** `wp4/outputs` is 33 GB; `/data` has 294 GB free (43 % used). |
| 7. `sync_from_tool.sh` ran (at v1 and at the end) | PASS | `remote-mirror/SYNC_LOG.txt`: `2026-12-13T04:51:42+0100 files=591` (right after report v1, 04:50) and `2026-12-13T16:35:53+0100 files=1025` (after the end). A last sync after this report is added to the log as well. |

## 暂停（用户要求）

The orchestrator relayed the user's words "实验可以暂停吗？…只是暂停". Pause point: between two runs.
- **How:** `wp4/scripts/s04_tool_pause.sh` waited until C1 run 9, `fr1_noise_42p1dn_k0_so3hi_exp_linear`, was written to `formal_log.tsv` (17:15:48). It then stopped tmux `wp4` with C-c (17:16:03).
- **The interrupted run:** `fr1_stride_4_k0_so3hi_exp_linear` had been running for a few seconds. Its folder then held only `train.log`, and `formal.py status` did not count it as done (C1 9/34 = `formal_log.tsv` C1 9/9 ok).
- **State after the pause:** no tmux session and 0 compute processes. Evidence: `logs/train/s04_pause.log`, `s04_pause_check.txt`.

The user's "继续" was relayed next. `wp4/scripts/s04_tool_resume.sh` ran at 19:03:48. It made the same checks, kept t0 and ran the same `start.sh` in a new tmux `wp4` (`s04_resume.txt`; `s04_start.log`:134 onwards).
- **Before the queue:** preflight, the trial run (skipped, `SMOKE OK`) and `CONTROLS PASSED` ran again.
- **The interrupted run:** C1 started over with `fr1_stride_4_k0_so3hi_exp_linear` at 19:04, a fresh `ns/`, and it ended ok at 19:15.

I did not treat the pause as a failure, and nothing was re-run because of it. The first start.log section (lines 1–133) has no exit line, because the C-c ended that pipe.

## 代价表

All runs were on tool: RTX 4060 Ti 16 GB, one GPU job at a time.
- "train s" = `run_meta.train_wall_s`. Each training is 30k steps.
- "eval s" = `val_record.wall_s`, which includes tto.
- Peak memory is the maximum over the group's runs.
- "fixed" and "so3" are the 4 stage-A runs (clean, k0). In stages B0/B1 these two methods are only re-scored from WP2's own runs, so the 120 WP4 trainings have no other fixed/so3 runs.

Per method (all trainings, A + C1 + C2 + D = 120):

| method | n | train s mean (min–max) | eval s mean | train+eval min | formal_log total min mean (min–max) | peak alloc / reserved MB max | Gaussians mean |
|---|---|---|---|---|---|---|---|
| fixed | 2 | 534 (534–535) | 84 | 10.3 | 10.3 (10.2–10.5) | 950 / 1278 | 238k |
| so3 | 2 | 573 (570–576) | 84 | 11.0 | 11.0 (11.0–11.0) | 960 / 1292 | 228k |
| so3hi | 28 | 540 (510–567) | 81 | 10.4 | 10.4 (9.8–10.9) | 1148 / 1498 | 196k |
| exp_linear | 12 | 540 (521–553) | 86 | 10.4 | 10.5 (10.2–10.7) | 949 / 1280 | 229k |
| so3hi_exp_linear | 64 | 548 (522–586) | 82 | 10.5 | 10.5 (10.0–11.4) | 1130 / 1482 | 189k |
| **so3hi_exp_blur** (blur model, listed apart) | 12 | **1053 (1021–1088)** | 82 | 18.9 | **19.0 (18.3–19.7)** | **1183 / 1704** | 196k |

Per method × degradation type:

| method | kind | n | train s mean (min–max) | eval s | peak alloc MB | peak reserved MB | Gaussians mean (min–max) |
|---|---|---|---|---|---|---|---|
| fixed | clean | 2 | 534 (534–535) | 84 | 950 | 1278 | 238k (236k–239k) |
| so3 | clean | 2 | 573 (570–576) | 84 | 960 | 1292 | 228k (223k–233k) |
| so3hi | clean | 4 | 542 (530–557) | 81 | 937 | 1272 | 197k (188k–208k) |
| so3hi | pose_rot | 12 | 540 (510–567) | 81 | 1148 | 1498 | 194k (165k–220k) |
| so3hi | pose_trans | 12 | 539 (527–552) | 81 | 976 | 1308 | 197k (185k–214k) |
| exp_linear | clean | 4 | 549 (545–553) | 87 | 949 | 1280 | 237k (234k–241k) |
| exp_linear | exposure | 8 | 536 (521–551) | 85 | 940 | 1270 | 225k (212k–240k) |
| so3hi_exp_linear | clean | 4 | 551 (546–555) | 82 | 937 | 1254 | 193k (187k–197k) |
| so3hi_exp_linear | pose_rot | 12 | 551 (528–574) | 82 | 1130 | 1482 | 189k (164k–207k) |
| so3hi_exp_linear | pose_trans | 12 | 548 (528–555) | 82 | 974 | 1374 | 189k (170k–198k) |
| so3hi_exp_linear | drift_scale | 8 | 549 (543–554) | 82 | 932 | 1262 | 191k (184k–198k) |
| so3hi_exp_linear | drift_yaw | 8 | 549 (544–554) | 82 | 930 | 1268 | 191k (183k–197k) |
| so3hi_exp_linear | blur | 8 | 536 (526–541) | 80 | 934 | 1314 | 175k (166k–181k) |
| so3hi_exp_linear | exposure | 8 | 538 (522–551) | 81 | 923 | 1240 | 182k (165k–195k) |
| so3hi_exp_linear | noise | 2 | 568 (551–586) | 88 | 913 | 1166 | 240k (208k–273k) |
| so3hi_exp_linear | stride | 2 | 569 (566–572) | 87 | 714 | 988 | 206k (203k–209k) |
| so3hi_exp_blur | clean | 4 | 1073 (1057–1088) | 84 | 1183 | 1686 | 207k (198k–215k) |
| so3hi_exp_blur | blur | 8 | 1044 (1021–1064) | 81 | 1179 | 1704 | 190k (179k–202k) |

Re-scores (B0 + B1 = 120 WP2 runs): eval `wall_s` mean 83 s, min 72 s, max 112 s (`wp2_rescore/*/*/eval/val_record.json`).

Compared with the s03 estimate (`s03_report.md`, `实验计划.md` §4). "Measured" is the sum of `formal_log.tsv` column 5 for each stage:

| What | s03 estimate | measured |
|---|---|---|
| WP4 method training, per run | about 11 min | so3hi / exp_linear / so3hi_exp_linear 10.4–10.5 min mean (9.8–11.4) |
| Blur-model training, per run | about 15.7 min (train × 1.5) | **19.0 min** (18.3–19.7). train 1053 s = 1.92 × so3hi_exp_linear's 548 s |
| Re-score, per run | 1.4 min | 83 s mean = 1.4 min |
| B0 rest (52) | 1.2 h | 1.69 h for B0 in total, minus 0.48 h for the 20 clean runs (s03) = about 1.2 h |
| C1 (34) | 6.2 h | 6.00 h |
| C2 (26) | 5.2 h | 5.38 h |
| B1 (48) | 1.1 h | 1.11 h |
| D (56) | 10.7 h | 10.61 h |
| s04 in total | about 24.4 h (12.7 + 11.8) | about 24.4 h of queue time (26 h 09 min wall clock minus the 1 h 47 min pause) |

Not computed here: the "per-frame extra parameter count" from plan §5. It is not in `cost.json` and has to be derived from the method definitions in s06. The flags (pose SO3xR3, `exposure: linear`, `blur_model: frame`) are in each `run_meta.json` under `resolved_flags`.

## 阶段 E 候选

**Rule.** I applied 实验计划.md §4 row E and §6 line 135 only mechanically: two methods differ by less than 0.3 dB in v2.

**Source.** `outputs/report_v2/cells.csv`. That file has the same content in `report_v2_localw/`; both scores are columns in it.

**How the difference is computed.**
- For each cell (kind, level) and each method pair present in both scenes and both seeds, A − B = PSNR(A) − PSNR(B).
- That difference is averaged over fr1 and fr3, once per seed (k0, k1).
- A pair is listed when |mean of k0 and k1| < 0.3 dB.

**What I did not judge.** I did not judge whether a difference "decides the conclusion". That second condition of §4 is left to the orchestrator and the user.

**Winner column.** The "winner / best" column is copied from the `winners.csv` of the report with the same score.

**Totals.** Main score localw (§8: 主分数 localw): **22 pairs**, 17 of them with the cell's winner or best as one method. With local: 24 pairs (table in `s04_cost_candidates_v2.md`).

| kind | level | A | B | A−B k0 | A−B k1 | mean | k0 fr1/fr3 | k1 fr1/fr3 | report_v2_localw winner / best |
|---|---|---|---|---|---|---|---|---|---|
| blur | 5 | so3hi_exp_blur | so3hi_exp_linear | -0.263 | -0.268 | -0.266 | -0.35/-0.18 | -0.36/-0.17 | so3hi_exp_linear / so3hi_exp_linear |
| blur | 6 | so3hi_exp_blur | so3hi_exp_linear | +0.003 | -0.054 | -0.026 | +0.09/-0.08 | +0.03/-0.14 | so3hi_exp_linear / so3hi_exp_linear |
| clean | 0 | exp_linear | fixed | +0.232 | +0.330 | +0.281 | +0.14/+0.33 | +0.17/+0.49 | so3hi_exp_linear / so3hi_exp_linear |
| clean | 0 | so3 | so3hi | +0.036 | +0.318 | +0.177 | -0.03/+0.10 | -0.07/+0.71 | so3hi_exp_linear / so3hi_exp_linear |
| clean | 0 | so3 | so3hi_exp_blur | +0.239 | +0.196 | +0.218 | +0.39/+0.09 | +0.34/+0.05 | so3hi_exp_linear / so3hi_exp_linear |
| clean | 0 | so3 | so3hi_exp_linear | -0.216 | -0.221 | -0.218 | -0.21/-0.22 | -0.25/-0.19 | so3hi_exp_linear / so3hi_exp_linear |
| clean | 0 | so3hi | so3hi_exp_blur | +0.204 | -0.122 | +0.041 | +0.42/-0.01 | +0.41/-0.66 | so3hi_exp_linear / so3hi_exp_linear |
| drift_scale | 3 | so3 | so3hi_exp_linear | -0.209 | -0.244 | -0.226 | -0.22/-0.19 | -0.25/-0.24 | so3hi_exp_linear / so3hi_exp_linear |
| drift_scale | 4 | so3 | so3hi_exp_linear | -0.268 | -0.181 | -0.225 | -0.25/-0.28 | -0.26/-0.10 | so3hi_exp_linear / so3hi_exp_linear |
| drift_yaw | 3 | so3 | so3hi_exp_linear | -0.295 | -0.086 | -0.191 | -0.21/-0.38 | -0.25/+0.08 | so3 / so3hi_exp_linear |
| drift_yaw | 4 | so3 | so3hi_exp_linear | -0.293 | -0.250 | -0.271 | -0.25/-0.34 | -0.25/-0.25 | so3hi_exp_linear / so3hi_exp_linear |
| pose_rot | 3 | so3 | so3hi | -0.171 | -0.035 | -0.103 | -0.06/-0.28 | -0.06/-0.01 | so3hi / so3hi_exp_linear |
| pose_rot | 3 | so3 | so3hi_exp_linear | -0.367 | -0.227 | -0.297 | -0.23/-0.50 | -0.22/-0.24 | so3hi / so3hi_exp_linear |
| pose_rot | 3 | so3hi | so3hi_exp_linear | -0.196 | -0.193 | -0.195 | -0.17/-0.22 | -0.16/-0.22 | so3hi / so3hi_exp_linear |
| pose_rot | 4 | so3 | so3hi | +0.157 | -0.012 | +0.072 | -0.14/+0.45 | -0.14/+0.11 | so3hi_exp_linear / so3hi_exp_linear |
| pose_rot | 4 | so3 | so3hi_exp_linear | -0.247 | -0.293 | -0.270 | -0.30/-0.19 | -0.33/-0.26 | so3hi_exp_linear / so3hi_exp_linear |
| pose_trans | 3 | so3 | so3hi | -0.005 | -0.013 | -0.009 | -0.05/+0.04 | -0.04/+0.02 | so3hi / so3hi_exp_linear |
| pose_trans | 3 | so3 | so3hi_exp_linear | -0.246 | -0.169 | -0.208 | -0.22/-0.27 | -0.23/-0.11 | so3hi / so3hi_exp_linear |
| pose_trans | 3 | so3hi | so3hi_exp_linear | -0.241 | -0.156 | -0.199 | -0.17/-0.31 | -0.19/-0.13 | so3hi / so3hi_exp_linear |
| pose_trans | 4 | so3 | so3hi | -0.229 | +0.010 | -0.110 | -0.37/-0.09 | -0.07/+0.09 | so3 / so3hi_exp_linear |
| pose_trans | 4 | so3 | so3hi_exp_linear | -0.418 | -0.020 | -0.219 | -0.55/-0.28 | -0.24/+0.21 | so3 / so3hi_exp_linear |
| pose_trans | 4 | so3hi | so3hi_exp_linear | -0.189 | -0.030 | -0.109 | -0.18/-0.19 | -0.17/+0.12 | so3 / so3hi_exp_linear |

No stage E run was started (`formal.py status`: E 0/0). Per `start.sh`, stage E is run with `E_CELLS` in `formal.py` and then `bash run.sh E 0`.

## 改动的文件

**Local**
- New in `refine-logs/orchestration/`:
  - tool scripts: `s04_{tool_start,tool_launch,tool_writecheck,tool_pause,tool_pausecheck,tool_resume,tool_after}.sh`
  - local scripts: `s04_monitor.sh` (local watcher) and `s04_cost_candidates.py`
  - outputs: `s04_cost_candidates_v2.md`, `s04_cost_runs.csv`, `s04_stageE_candidates_report_v{1,2}.csv`, `s04_progress.md`, and this report
- `PROGRESS_LOG.md`, appended.
- `CLAUDE.md`: Status.
- `remote-mirror/`, from the sync.

**Remote (tool)**
- `wp4/scripts/s04_{tool_start,tool_launch,tool_writecheck,tool_pause,tool_pausecheck,tool_resume,tool_after}.sh`
- `wp4/logs/train/s04_{t0.txt,start.log,pause.log,pause_check.txt,resume.txt,outputs_start.log,formal_log.tsv,status.txt,after.txt,writecheck.txt}`
- `wp4/outputs/`, written by start.sh: 216 new runs (B0 52, C1 34, C2 26, B1 48, D 56), `formal_log.tsv`, `start.log`, `logs/`, `report_v1{,_localw}/`, `report_v2{,_localw}/`.

The code bundle, the plan, `analyze.py`, `wp2v2/`, `/data/vamr-va/` and the env are unchanged.

## 新发现 / 风险 / 需要编排者或用户决定的事

1. **Stage E (user or orchestrator to decide).** With localw, 22 method pairs are less than 0.3 dB apart (table above), and 17 of them involve the cell's winner or best. Pairs that run against the main method or decide a winner include:
   - clean: so3 vs so3hi_exp_linear;
   - pose_rot L3: so3hi vs so3hi_exp_linear;
   - pose_trans L3/L4;
   - drift_scale L3/L4 and drift_yaw L3/L4: so3 vs so3hi_exp_linear;
   - blur L5/L6: so3hi_exp_blur vs so3hi_exp_linear.

   Which of these "decide the conclusion" is not judged here.
2. **Main score and report folder names.** `start.sh` writes `report_vN/` with the default score of `analyze.py`, which is **local** (`report_v2/report.md`:1 "WP4 formal results (local PSNR)"). The localw report goes to `report_vN_localw/`. The plan's main score is **localw** (`实验计划.md` §5, §8), so for s06 the main report is `report_v2_localw/`.

   The winners differ between the two scores in 3 of 17 cells:

   | cell | local winner | localw winner |
   |---|---|---|
   | clean | so3 | so3hi_exp_linear |
   | pose_trans L3 | so3 | so3hi |
   | drift_scale L4 | so3 | so3hi_exp_linear |

   (`report_v2/winners.csv` vs `report_v2_localw/winners.csv`.) I made no change.
3. **Blur-model cost above the plan's assumption.** Training takes 1.92 × as long as so3hi_exp_linear, not the assumed 1.5 ×: 19.0 min per run instead of 15.7. Peak reserved memory is up to 1704 MB, against 1482 MB for so3hi_exp_linear. The total time still came out at the s03 estimate, because the other runs were slightly faster.
4. **The pause is in the logs.**
   - `s04_start.log` has two launch sections (lines 1 and 135); the first has no exit line.
   - `outputs/logs/C1_fr1_stride_4_k0_so3hi_exp_linear.log` holds the KeyboardInterrupt trace from 17:16, followed by the successful re-run.
   - `formal_log.tsv` has one ok row per run, with no duplicates.

   s08 (audit) should read these as the user pause, not as a failure.
5. **Times.** Measured times match the s03 estimates within ±0.2 h per stage (table above). Disk use: `wp4/outputs` is 33 GB; `/data` has 294 GB free.
