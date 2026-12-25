# 完整实验的结果和逐次记录（规则第 23 节）

实验还在跑，每打一批分就更新一次。下面的数是 2026-12-25 04:21 那次的：结果表有 548 条，来自 452 个训练好的模型。
**全部是验证集的分数**，测试集最后只评一次。

| 文件 | 内容 |
|---|---|
| [`final_v23.md`](final_v23.md) | 结果表，给人看：每个比较的配对差、判定、逐个 run 的指标、位姿优化后的分数、耗时 |
| [`final_v23.json`](final_v23.json) | 同一张表，给程序读：`metrics` 的键是 `条件\|配置\|场景\|种子` |
| `runs/<场景>/<run>/` | 每个模型的记录（见下表） |
| `solve/<场景>/<输入>_e1h.json` | Method B 对每个输入的判断和解算记录：抖动和漂移的检查结果、修了什么、位姿图的边和残差 |
| `logs/` | 训练队列、编排和命令的日志；`final_v23_log.tsv` 是每一步的开始时间、退出码和秒数 |

场景 `fr1` 是 desk，`fr3` 是 office。配置名：`frozen` 不修正，`e1h` 是 Method B（2026-12-25 以前的旧版；带漂移的格子以后由新 B 代替，没有漂移的两版相同），`nf` 是 Method A（H），`nf_depth` 加深度损失，
`nf_e` 只加对极损失，`nf_depth_e` 两种都加，`frozen_depth` 是不修正、只加深度损失，`robust` 是第三轮的位姿图（报告里叫 simplified pose graph），`ext` 是 ORB-SLAM3，名字里有 `plain` 的不带曝光增益。`e1s` 是 Method B 换判断方式之前的版本（规则 23.25），
只作比较。组合条件里 B 的 run 名字以 `e1h` 结尾；单独的退化没有这样的 run，B 原样返回输入的格子用 Frozen 的模型，其余格子的修正和 `e1s` 相同，用 `e1s` 的模型。
每一条用的是哪个 run，看 `final_v23.json` 里的 `run`。

## 每个 run 的文件

| 文件 | 内容 |
|---|---|
| `run_meta.json` | 训练设置：条件、种子、配置、参数、代码包 |
| `cost.json` | 训练时间、显存、高斯数量 |
| `record_check.json` | 训练记录的完整性检查，固定位姿的配置确认位姿没有动 |
| `access_check.json` | 训练时打开过的文件的检查：没有读过参考位姿和评测数据 |
| `val_metrics.json`、`val_summary.json`、`val_record.json` | 不预测曝光的分数（表里的 N），逐张和平均，含深度误差 |
| `expoP.json` | 用预测曝光的分数（表里的 P，判定用这个），逐张和平均；不带曝光增益的 run 看上一行 |
| `val_summary_extra_exposure.json` | 给每张评测图单独拟合曝光后的分数，只用于诊断 |
| `tto.json` | 先优化每张评测图的位姿再打的分，只报告，不参与判定；目前 126 个 run 有 |
| `poses.npz` | 训练结束时的相机位姿：`c2w`（N × 3 × 4，米，OpenCV 坐标轴）和 `names` |

## 核对和更新

不用 GPU，只要 `numpy`，在仓库根目录运行：

```bash
python experiments/wp4-v4-pilot/code/checks/check_collected_v23.py
```

它用上面的逐次记录把整张表重新算一遍（PSNR、SSIM、LPIPS、深度误差、三种轨迹误差），和 `final_v23.json` 逐条比较。
参考位姿取自 [`../../data/tool/data/pkg/`](../../data/tool/data/pkg)。

这些记录由 [`../../code/collect_final_v23.py`](../../code/collect_final_v23.py) 从跑实验的电脑拷来，每次打完分再运行一次，没有变的文件不动。

**没有放进来的**（太大，留在跑实验的电脑上）：训练好的模型（每个约 200 MB）、渲染图、训练过程的日志、退化后的图像和位姿包
（可以用脚本和种子重新生成）。报告里的图和它们用到的渲染图在 [`report_wp4/`](../../../../report_wp4/README.md)。
