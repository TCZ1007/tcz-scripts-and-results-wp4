# WP4 第一轮：在 tool 上怎么跑（wp4_bundle_20261212）

完整说明在 `wp4-correction/使用说明.md`，计划在 `wp4-correction/实验计划.md`；这里只是速查。所有脚本只读 WP2 的目录（tool 的
`/home/ryan/ws/vamr/wp2v2` 和 va 存档 `/data/vamr-va/vamr/wp2v2`），输出全部写到 `$OUT`；不碰 `sealed/`，只用 val。
方法和评测代码（`Towards_Robuster_3DGS/`）与 va 版 `wp4_bundle_20261211` 逐字节相同，只有 `formal/` 改了。

## 1. 放代码、检查存档

```bash
cd /home/ryan/ws/vamr/wp4/code && sha256sum -c wp4_bundle_20261212.tar.gz.sha256 && tar -xzf wp4_bundle_20261212.tar.gz
cd wp4_bundle && sha256sum -c --quiet MANIFEST.sha256 && echo 完整
cd formal && cat env.sh                                     # 路径：WP2、WP2_ARCHIVE、OUT、REPO、GPUS=0
TSV=wp2_needed_runs.tsv python3 check_wp2_archive.py        # 要 "ok": 120、"cond_missing": []、"lock_same_on_both": true
```

## 2. 一条命令

```bash
tmux new -s wp4
cd /home/ryan/ws/vamr/wp4/code/wp4_bundle/formal
UNTIL=controls bash start.sh     # 检查 → 试跑 → A + B0 clean → 对照，然后停下（exit 0 = 全部通过）
UNTIL=v1 bash start.sh           # 接着跑 B0 其余、C1、C2，写报告 v1（k0），停下
bash start.sh                    # 全部：再跑 B1、D，写报告 v2（k0 + k1）
```

重跑同一条命令时跑完的 run 跳过。最后一行是 `=== ... DONE: ...`（exit 0）或 `=== ... STOPPED: FAIL: ...`（exit 1）；
任何问题都打印含 `FAIL` 的行，全部也写在 `$OUT/start.log`。检查、试跑、对照出问题立即停；之后的阶段某些 run 失败时打印
`FAIL: stage X ...`，继续下一阶段，到 UNTIL 点以 STOPPED 结束。一个阶段内连续 3 个 run 失败、磁盘 < 30 GB、GPU 被占用：立即停。

## 3. 阶段（`python formal.py plan` 打印各阶段行数）

| 阶段 | 内容 | 行数 |
|---|---|---|
| A | 对照：WP4 代码重训 fixed、so3（clean，k0） | 4 训练 |
| B0 | WP2 的 fixed / so3 重新打分：clean k0–k4 + 窗口内所有格子 k0 | 72 只打分 |
| C1 | 主方法 so3hi_exp_linear，k0：clean + 窗口内所有格子 | 34 训练 |
| C2 | 消融 k0：clean 上 so3hi、exp_linear、so3hi_exp_blur；pose_rot、pose_trans 上 so3hi；exposure 上 exp_linear；blur 上 so3hi_exp_blur | 26 训练 |
| B1 | WP2 run 的 k1 重新打分（不含 noise、stride） | 48 只打分 |
| D | C1 + C2 的 k1（不含 noise、stride） | 56 训练 |
| E | 可选：在 `formal.py` 的 `E_CELLS` 里填格子后 `bash run.sh E 0` | 默认 0 |

窗口（`formal.py` 的 `ORDER`，每阶段先跑临界那一档）：pose_rot、pose_trans L4 L3 L5；drift_scale、drift_yaw L4 L3；
exposure L5 L4；blur L6 L5；noise L5；stride L2。WP2 的 run 按 WP2 清单锁找：host tool → `$WP2`，host va → `$WP2_ARCHIVE`；
找不到就报 FAIL，不会重训。

## 4. 看进度、出报告

```bash
source env.sh && python formal.py status
tail $OUT/formal_log.tsv
python analyze.py --out $OUT/report_now --score localw --seeds 0
python formal.py run --stage C1 --gpu 0 --dry-run          # 只打印还没跑的命令
```

判定数字写死在 `analyze.py` 开头（0.2 dB、1 dB、0.1 dB、0.2 cm），和 va 版相同，看到结果后不改。
