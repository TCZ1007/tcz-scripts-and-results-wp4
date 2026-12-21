# WP4 第四轮：方法实现说明（B3、E1、E1-dz 和对照方法）

这份说明面向要复现或继续开发第四轮方法的组员：每个方法做什么、算法细节、代码在哪、数据和输出放在哪、怎么跑。判定规则和结果以 [`FROZEN_RULES_v4_pose.md`](FROZEN_RULES_v4_pose.md) 和 [`EXPERIMENTS.md`](EXPERIMENTS.md) 为准；本目录原有的 [`README.md`](README.md) 是第三轮之后诊断的说明，与本文件互不替代。

**现状（2026-12-21）**：GPU 试点（种子 k3）已按冻结规则做完；正式实验的打分标准和判定规则已冻结（规则第 11、12 节），k4、k5 已训练并打了中期分数（两个种子，不下结论），第三个种子 k6 在方法定下来后补。目前最有希望的组合是 **B3 修抖动 + E1-dz 修偏航漂移**。

## 1. 方法一览

| 方法 | 做什么 | 代码入口 | 状态 |
|---|---|---|---|
| **X**（`plain`） | 原样使用输入位姿，相机冻结，splatfacto 训练 30,000 步，不带曝光模型 | `configs/wp4v3/methods.yaml` 的 `plain` | 基线 |
| **B3**（主方法，`b3_plain`） | 先判断输入位姿有没有逐帧抖动；有就用图像加深度的位姿图修正（B1），没有就原样返回输入，然后冻结相机建图 | `psolve.py solve --mode b3` → `robust3dgs/v4p/solve_v4p.py` | 主方法 |
| **E1**（`e1_plain`） | 同 B3；没有抖动、且接受的回环边 ≥ 10 条时，拟合一个只含旋转的漂移模型来修正输入 | `psolve.py solve --mode e1` | 作为"代价和收益"报告 |
| **E1-dz** | E1 加一个门槛：拟合出的累计旋转漂移 \|ω\| < 0.5° 时原样返回输入 | 目前只在选 run 时实现（`code/score_k45.py`），见 §5 | 最有希望的漂移补充（事后提出） |
| **Robust**（`robust_plain`） | 第三轮方法：Kabsch 边加逐相机先验的位姿图，总是修正 | 第三轮 `robust3dgs/v3/solve.py` | 对照 |
| **Frozen**（`frozen`） | 每张图一个线性光照增益（对数增益零均值惩罚），相机冻结 | `methods.yaml` 的 `frozen` | 曝光修正；中性打分下是负结果 |

所有方法内部都不读参考位姿：解算和训练在沙箱里进行，沙箱只挂载训练包、帧池、缓存和代码（§7）。

## 2. 共同前端：相对位姿边（gap edges）

B3 和 E1 共用这部分，代码在 [`v4p/edges.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/edges.py) 的 `gap_edges` 和 [`v4p/geom.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/geom.py)。

1. **匹配**：沿用第三轮的匹配缓存（`robust3dgs/v3/match_v3.py`：SIFT 默认参数，互为最近邻加 0.8 比值测试），帧对为间隔 1、3、10 的训练帧。缓存只取决于图像、深度和内参，同一场景同一图像集的所有条件共用。
2. **抬升到 3D**：匹配点取最近像素的深度，两端都要在 0.1–5 m。
3. **RANSAC + Kabsch**：第三轮的 [`ransac.py`](../wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/ransac.py)，3 点采样，512 次，内点门限 5 cm；随机流 `edge_rng(scene, k, i, j)`，所以结果可复现、只随种子 k 变化。
4. **`reproj_all` 精修**：在 RANSAC 内点上做对称重投影精修（Huber 2 px）；再从全部匹配里取两个方向重投影误差都 ≤ 3 px 的内点，≥ 16 个时再精修一次（`GAP_REPROJ_PX`、`MIN_REFINE`）。
5. **位姿图的噪声模型**（[`v4p/fastpg.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/fastpg.py)）：边 σ = 5 cm / 3°，逐相机先验 σ = 20 cm / 10°，归一化残差上的 Huber δ = 1，Levenberg–Marquardt 最多 30 次迭代。

## 3. B3（主方法）

代码：[`v4p/backend.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/backend.py)（`jitter_test`、`b1`）和 [`v4p/solve_v4p.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/solve_v4p.py)（`cmd_solve`）。

1. **抖动判断**（`jitter_test`）：只用 gap edges、固定第 0 帧解一个位姿图（≤ 100 次迭代），得到与图像自洽的轨迹 Ye。分别计算输入 X 和 Ye 在间隔 1 的边上的残差中位数，平移、旋转各一份。只要有一个比值 X / Ye 大于 4（`JIT_THR`），就判为有抖动。
   - 原理：抖动是逐帧独立的噪声，相邻两帧的输入位姿和图像测出的运动对不上；干净输入、曝光、模糊不改位姿，而漂移是慢慢累积的，在相邻帧之间几乎看不出来。
   - 实测比值（k3–k5）：没有注入抖动的条件，两个比值都在 1.4–2.9 之间；有抖动的条件，两个比值中较大的那个在 12.3–45.6 之间。到目前为止约 90 次判断全部正确（CPU 阶段 48 次，试点 10 次，k4、k5 32 次）。
2. **有抖动 → B1**（`b1`）：gap edges 加逐相机先验（把每个相机拉向自己的输入位姿，20 cm / 10°）解位姿图，输出 Y。
3. **没有抖动 → Y = X**：逐位原样返回（`solve_record.json` 里 `X_sha256 == Y_sha256`），这时 B3 的地图就是 X 的地图，不另训。
4. **建图**：用 Y 生成初始点云（`package.cloud_bytes`），打成 Y 包（`package.py ypkg`），相机冻结训练（`b3_plain`）。

无泄露检验：[`code/checks/leak_test_b3.sh`](code/checks/leak_test_b3.sh)（把标签和位姿交换，判断只跟位姿走；结果见 `outputs/checks/leak_test_b3_20261221.txt`）。

## 4. E1（B3 + 只修旋转的漂移拟合）

在 B3 判为"没有抖动"、且接受的回环边 ≥ 10 条（`MIN_LOOPS`）时执行；判为有抖动时和 B3 完全相同。

**回环边**（`edges.py` 的 `loop_match`、`loop_edges`；规则第 2 节）：
1. 候选：所有间隔 > 10 的训练帧对；帧池里的图像做 SIFT 匹配，结果按图像集缓存（`psolve.py loopmatch` → `~/wp4v4p/outputs/loop_cache_v4p/<key>/`）。深度有效的匹配少于 30 个的帧对直接跳过。
2. 位姿：按 4×4 网格抽样最多 128 个匹配跑 RANSAC（512 次、5 cm），再做与 gap edges 相同的重投影精修。
3. 验证：
   - **L1**：用 RANSAC 的变换，3D 距离 ≤ 5 cm 的内点 ≥ 30 个；
   - **L2**：不退化，帧 i 内点在前两个主方向上的标准差满足 4σ₁σ₂ ≥ 0.032 m²；
   - **L3**：至少有一个相邻帧对（两端各差 ≤ 2 帧）也通过 L1、L2，并且用间隔 1 的边换算过来后与本边相差 ≤ 3° / 5 cm；
   - **L4**：在只含边和回环、固定第 0 帧的位姿图里，剔除归一化残差 > 中位数 + 3 × 1.4826 × MAD 的回环，重复两轮。

**漂移模型和拟合**（`backend.py` 的 `apply_drift`、`fit_rot_drift`）：
- s_i 是输入轨迹从第 0 帧起的累计中心距离除以总长（0 到 1）。修正为 R'_i = Exp(s_i ω) R_i，C'_0 = C_0，C'_{i+1} = C'_i + Exp(s_i ω)(C_{i+1} − C_i)：走得越远，往回转的角度越大，把慢慢弯掉的轨迹掰直。
- ω 是三维旋转漂移（单位：整条轨迹终点处的累计角度），用 gap edges 加回环边、IRLS Huber（6 次迭代，σ 5 cm / 3°）拟合，带先验 ω 每个分量 ~ N(0, (10°)²)。
- 尺度项 κ 固定为 0。原因（规则第 7 节）：图像加深度的几何与动捕参考在 fr1 上本来就差约 1.5% 的尺度；在 Clean 上拟合尺度会把准确的轨迹改偏 2.3 cm，而且和 Scale L4 的 1.62% 分不开。所以 E1 修不了尺度漂移。

解算耗时见 `outputs/cost_summary.md`：E1 每条轨迹 80–257 s（串行），回环缓存首次构建 26–56 s。

## 5. E1-dz（E1 加门槛，事后变体）

**定义**（规则 11.1）：E1 拟合出的 |ω|（`solve_record.json` 中 `omega_deg` 的模）小于 0.5° 时原样返回输入，否则用 E1 的输出。

- 门槛依据：动捕参考自身的朝向精度约 0.3–0.5°；k3 上 Clean、Exposure、Blur 的 |ω| 为 0.07–0.32°，Yaw L4 为 1.35° / 2.44°（fr1 / fr3）。门槛在看 k4、k5 的 ω 和任何分数之前定下；k4、k5 上 Clean、Exposure、Scale、Blur 都 ≤ 0.32°，只有 Yaw L4 超过（1.35° / 2.44°）。
- **实现现状**：还没有独立的解算模式。现在是在打分时选 run：|ω| < 0.5° 用 X 的 run，否则用 E1 的 run（[`code/score_k45.py`](code/score_k45.py) 的 `runs()`）。要把它做成独立方法，只需在 `solve_v4p.py` 里 `fit_rot_drift` 之后加这个判断，让 Y = X（待做，改动后要新建 bundle）。

## 6. 对照方法

- **Robust**（第三轮）：[`robust3dgs/v3/solve.py`](../wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/solve.py)，Kabsch 边加逐相机先验（20 cm / 10°）的位姿图，不判断有没有抖动，总是修正。第四轮用 `robust_plain`（plain 建图）。
- **Frozen**：`methods.yaml` 的 `frozen` = `{exposure: linear, exposure_reg: 1.0}`，每张训练图学一个对数增益，惩罚所有增益的平均值，防止整张地图变亮或变暗；评测时验证视角按增益 0（中性）渲染。
- 第四轮新增的方法项在 [`configs/wp4v3/methods.yaml`](code/overlay/Towards_Robuster_3DGS/configs/wp4v3/methods.yaml)：`plain`、`robust_plain`、`b3`、`b3_plain`、`e1`、`e1_plain`（不带 `_plain` 的版本带线性曝光增益，正式实验不用）。

## 7. 流程、沙箱和代码位置

第四轮的代码是在第三轮代码包 bundle d（[`../wp4-v3-direct/code/wp4v3_bundle_20261216d/`](../wp4-v3-direct/code/wp4v3_bundle_20261216d/)）上叠加改动。改动放在 [`code/overlay/`](code/overlay/)，由 [`code/build_bundle.sh`](code/build_bundle.sh) 组装成只读的 bundle（带 sha256 清单），放到 WSL 的 `~/wp4v4p/code/<名字>`。目前全部运行都用 `wp4v4p_bundle_20261220e`。

| 阶段 | 做什么 | 代码 |
|---|---|---|
| P-gen | 帧池、N 包（来自 WP2 条件文件夹）、Y 包（来自解算输出）、包检查 | `robust3dgs/v3/package.py`（`pool`、`cell`、`ypkg`、`verify`） |
| P-solve | 匹配缓存、回环缓存、位姿解算，在 bwrap 沙箱里运行，strace 记录文件访问 | `robust3dgs/v3/psolve.py`（`match`、`loopmatch`、`solve`）；B3、E1 实际调用 `robust3dgs/v4p/solve_v4p.py` |
| P-map | 检查包，在沙箱里训练 splatfacto，写 `run_meta.json` | `robust3dgs/v3/train_v3.py` |
| P-score | 宿主侧在验证视角上渲染并打分：N（中性曝光）和额外曝光分数 I、S、I−inj | `robust3dgs/v3/score_v3.py run --split val [--extra-exposure]` |
| 访问检查 | 按挂载清单逐条检查 strace 日志，失败即不通过；本机特有的两处放宽见 HANDOFF.md 的 Decisions 4 | `robust3dgs/v3/check_access.py`、`sandbox_v3.py` |

overlay 里的文件：

- `robust3dgs/v4p/`：第四轮新增（`edges.py`、`backend.py`、`fastpg.py`、`geom.py`、`solve_v4p.py`）；与 CPU 阶段脚本逐项对照过（`code/checks/check_v4p_port.py`）。
- `robust3dgs/v3/`：对第三轮的改动，包括曝光和模糊条件的打包、b3 / e1 解算模式、额外曝光打分、沙箱适配本机。
- `formal_v4p/`：环境变量 `env.sh` 和试点驱动 `pilot.py`。
- `tests/test_v4p_units.py`（17 项）和更新后的 `tests/test_v3_newproto.py`。

运行驱动（都在 `code/` 下，WSL 里执行）：

| 脚本 | 用途 |
|---|---|
| `make_conditions.sh`、`make_conditions_formal.sh` | 用 WP2 生成器生成条件（k3 和 k4、k5） |
| `prep_caches.sh` | 建只读的 gsplat 编译缓存和 torch hub 缓存 |
| `run_pilot.sh <bundle> <命令>` | 试点：`packages`、`probes`、`caches`、`solves`、`cpucheck`、`ypkgs`、`run P1…`、`decide P1…` |
| `formal_train_baseline.sh` | k4、k5 的 N 包和基线 X 训练（不打分） |
| `formal_prep_k45.sh` + `.py` | k4、k5 的 B3、Robust 解算、CPU 确认、Y 包，B3、Robust、Frozen 训练（不打分） |
| `formal_prep_e1_k45.sh` + `.py` | E1：回环缓存、解算（`SOLVE_JOBS` 个并行）、Y 包、训练（`GPU_JOBS`，**建议 1**，两个并行实测更慢） |
| `score_k45.sh` + `.py` | 按冻结的第 11 节打分，生成中期表 `~/wp4v4p/outputs/formal/interim_k45.md` |
| `collect_*.sh` | 把小记录文件拷进仓库 `outputs/` |
| `keep_awake.ps1` | Windows 端：跑 GPU 期间请求不睡眠，停止文件出现后退出 |

## 8. 数据和输出路径

| 内容 | 位置 |
|---|---|
| WP2 条件（输入） | WSL `~/wp2_local/data/<scene>/{conditions,v4p}/<cell>/`，`<scene>` = `fr1_desk` 或 `fr3_long_office_household`；生成器副本 `~/wp2_local/scripts_v4p`（conda 环境 `wp2-replica-cpu`）；Windows 原始副本 `F:\ETH\Vision Algorithm\WP2\vamr_scripts\wp2v2_for_wp4\` |
| 帧池 | `~/wp4v4p/data/pkg/<fr1\|fr3>/frames_train/`（干净 RGB 和配准深度）、`frames_train__<cell>/`（曝光、模糊条件的退化 RGB） |
| 训练包 | N 包 `~/wp4v4p/data/pkg/<fr1\|fr3>/<cell>/{train,score}/`（`score/` 只给打分用）；Y 包 `~/wp4v4p/data/pkg/<fr1\|fr3>/<traj 名>/` |
| 缓存 | `~/wp4v4p/outputs/match_cache_v3/<key>/`、`~/wp4v4p/outputs/loop_cache_v4p/<key>/`；只读编译缓存 `~/wp4v4p/.torch_extensions`、`.torch_hub` |
| 解算输出 | `~/wp4v4p/outputs/<fr1\|fr3>/traj/<traj 名>/`：`Y.npz`、`solve_record.json`（抖动判断、分支、ω、Y 是否等于 X）、`edges_v4p.npz`、`sparse_pc_Y.ply`、`cost.json`、`psolve_meta.json`、`access/` |
| 训练输出 | `~/wp4v4p/outputs/<fr1\|fr3>/runs/<run 名>/`：`run_meta.json`、`cost.json`、`record_check.json`、`access/`、`slim.ckpt`；打分后多出 `eval_v3/`（`val_summary.json` 等） |
| 日志和汇总 | `~/wp4v4p/outputs/pilot/`（试点）、`~/wp4v4p/outputs/formal/`（正式：日志、CPU 确认、中期表、驱动副本） |
| 仓库里的小记录 | `outputs/gpu_pilot/`、`outputs/formal_baseline/`、`outputs/formal_prep_k45/`、`outputs/formal_interim/`、`outputs/checks/`、`outputs/expo_diag/`、`outputs/cost_summary.md` |

命名规则：

- **cell**（条件）= WP2 条件文件夹名。和种子有关的带 `_k<k>`，例如 `fr1_pose_rot_7p34deg_k4`、`fr3_exposure_1p19ev_k5`；与种子无关的不带，例如 `fr1_clean`、`fr1_drift_scale_1p62pct`、`fr1_drift_yaw_0p165degpm`、`fr1_blur_0p032s`。
- **traj 名** = `<cell>_k<k>_<mode>`，例如 `fr1_clean_k4_e1`、`fr3_pose_trans_12p6cm_k5_b3`（已带 `_k<k>` 的 cell 不重复）。
- **run 名** = `<cell 或 traj 名>_<method>`，例如 `fr1_clean_k4_plain`、`fr1_pose_rot_7p34deg_k4_b3_plain`、`fr3_clean_k5_frozen`。

| 条件 | fr1 | fr3 |
|---|---|---|
| Clean | `v4p/fr1_clean` | `v4p/fr3_clean` |
| Rotation L5 | `v4p/fr1_pose_rot_7p34deg_k<k>` | `v4p/fr3_pose_rot_4p44deg_k<k>` |
| Translation L5 | `v4p/fr1_pose_trans_7p46cm_k<k>` | `v4p/fr3_pose_trans_12p6cm_k<k>` |
| Mixed（2° + 3 cm） | `v4p/fr1_pose_rot_2deg__pose_trans_3cm_k<k>` | `v4p/fr3_pose_rot_2deg__pose_trans_3cm_k<k>` |
| Scale L4 | `v4p/fr1_drift_scale_1p62pct` | `v4p/fr3_drift_scale_1p15pct` |
| Yaw L4 | `conditions/fr1_drift_yaw_0p165degpm` | `v4p/fr3_drift_yaw_0p0981degpm` |
| Exposure L5 | `v4p/fr1_exposure_1p27ev_k<k>` | `v4p/fr3_exposure_1p19ev_k<k>` |
| Blur（32 ms） | `conditions/fr1_blur_0p032s` | `v4p/fr3_blur_0p0321s` |

注意：曝光档位是对数增益（log2）的**标准差**，每帧独立地从正态分布抽取，不是均匀分布。

## 9. 怎么跑

环境：WSL Ubuntu（用户 `devcontainers`），conda 环境 `r3dgs-sfw`（Python 3.11、torch 2.13 + cu129、gsplat 1.4.0、nerfstudio 1.1.5），已装 `bwrap`、`strace`。从 Windows 调用时把命令写进脚本文件，再用 `wsl.exe -d Ubuntu -u devcontainers -- bash <脚本>` 执行（PowerShell 会改写复杂的引号）。

```bash
# 组装 bundle（第三轮 bundle d + overlay），只读，带清单
bash code/build_bundle.sh wp4v4p_bundle_20261220e
# 单元测试（在 bundle 的 Towards_Robuster_3DGS 目录里）
python -m unittest discover -s tests
# k4/k5：基线 X → B3、Robust、Frozen → E1（都只训练、不打分），然后按冻结规则打分
bash code/formal_train_baseline.sh wp4v4p_bundle_20261220e [停止文件]
bash code/formal_prep_k45.sh       wp4v4p_bundle_20261220e [停止文件] [起始步骤]
GPU_JOBS=1 bash code/formal_prep_e1_k45.sh wp4v4p_bundle_20261220e [停止文件] [起始步骤]
bash code/score_k45.sh             wp4v4p_bundle_20261220e score table
```

每个驱动都会跳过已经完成且检查通过的输出，在第一个失败处停下。驱动先拷一份到 `~/wp4v4p/outputs/formal/driver/` 再运行，sha256 记在 `commands.log` 里。

## 10. 当前结果（中期：k4、k5 两个种子的平均，验证集，N 分数，fr1 / fr3）

| 比较 | 条件 | Δ（dB） |
|---|---|---|
| B3 − X | Rotation L5 / Translation L5 / Mixed | +4.04 / +5.01，+2.60 / +3.14，+1.13 / +2.85 |
| B3 − Robust | 同上 | +0.12 / +0.04，+0.19 / −0.01，+0.17 / +0.32 |
| B3 − Robust | Clean（第 12 节；B3 在这里就是 X） | +4.00 / +3.09（Robust 把本来准确的位姿按图像改了） |
| X 的退化损失 | Scale L4 / Yaw L4 / Exposure L5 / Blur | −5.44 / −5.96，−3.62 / −5.28，−2.25 / −3.87，+0.11 / +0.13 |
| E1 − X | Clean / Exposure L5 / Blur / Scale L4 / Yaw L4 | −0.34 / −0.95，−0.03 / −0.54，−0.03 / −0.86，−0.13 / +0.17，+3.33 / +4.18 |
| E1-dz − X | Clean、Exposure、Scale、Blur / Yaw L4 | 0 / +3.33 / +4.18（收回 Yaw 损失的 92% / 79%） |
| Frozen − X | Clean / Exposure L5 | −1.68 / −1.75，+0.55 / +1.75 |

完整表：[`outputs/formal_interim/interim_k45.md`](outputs/formal_interim/interim_k45.md)。计算代价：[`outputs/cost_summary.md`](outputs/cost_summary.md)（B3 每条轨迹约 30 s CPU，训练约 6.5 分钟，显存约 1.1 GB）。

## 11. 还没实现、但有希望的方向

- **曝光的"渲染测光"**：用验证视角中性渲染的亮度，按相机自动曝光的规律推测它的曝光，不看验证帧像素。准备先在 k3 的模型上做一次约 15 分钟 GPU 的探针。见 [`reports/曝光修正手段与评测.md`](../../reports/曝光修正手段与评测.md)。
- **尺度漂移**：同时估尺度和旋转的版本（CPU 阶段的 B4）在 fr3 上有效、在 fr1 上不行，卡在 fr1 那约 1.5% 的尺度差上；正在诊断这个差有多少来自预处理或已知的标定问题。
- **锁住地图修位姿再重建**：预计只有 +0.1–0.5 dB，暂不做。见 [`reports/先修位姿联合优化还是交替.md`](../../reports/先修位姿联合优化还是交替.md)。
- **运动连续性约束和机器人数据集**：在调研中。

## 12. 相关文件

- [`FROZEN_RULES_v4_pose.md`](FROZEN_RULES_v4_pose.md)：判定规则（第 1–6、8、9、11、12 节）和结果（第 7、10 节）。
- [`EXPERIMENTS.md`](EXPERIMENTS.md)：每一步的记录（只追加）。
- [`HANDOFF.md`](HANDOFF.md)：当前状态、自行做的决定、待定问题、环境和踩过的坑。
- [`../../reports/`](../../reports/)：调研报告；对应笔记在 [`../../research_notes/`](../../research_notes/)。
