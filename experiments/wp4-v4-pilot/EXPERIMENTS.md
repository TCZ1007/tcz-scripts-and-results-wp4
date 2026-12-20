# 实验记录：wp4-v4-pilot（只追加，不删改旧行）

2026-12-20：本文件之前的结果都是 CPU 上的轨迹实验，没有训练过地图。指标是训练相机中心的不对齐 RMSE（cm，相对动捕参考）。本地训练的环境（`r3dgs-sfw`）和第三轮不同，所以之后本地训练的数字不能和第三轮的数字直接比较。

| Run | Date | Commit | Change vs previous | Command / config | Result | Checkpoint | Verdict |
|---|---|---|---|---|---|---|---|
| diag-s00 | 2026-12-20 | 781c14fa + 未提交 | 第一次在真实数据上诊断边估计方式 | `scripts/s00_diag.py --root data/tool --scene {fr1,fr3} --k {3,4,5}` | 复现了存档的边；`reproj_all` 让 Clean 轨迹 2.41→1.90（fr1）、1.81→1.39–1.50（fr3）；落点误差中位数 6.2→5.3 px（fr1）、3.7→3.3 px（fr3） | `outputs/diag_*.md`、`Y_*.npz` | 采用重投影精修 |
| diag-s01/s02 | 2026-12-20 | 同上 | 检验固定偏移和时间偏移 | `scripts/s01_offset_fit.py`、`s02_time_shift.py` | NF 的平移误差有 60–80 % 是相机坐标系里沿光轴后退 1.4–2.0 cm；各方法位姿比参考早 13–17 ms，但平移时间只改善约 0.3 px | `outputs/offset_fit.json`、`time_shift.json` | 时间偏移不值得补偿；NF 偏移原因未明 |
| loops-s03 | 2026-12-20 | 同上 | 用本地 RGB 生成真实回环边，按 L1–L4 验证 | `scripts/s03_loops.py all` | 闸门 1 全部通过；fr1 约 2,740 条、1.63 cm / 0.99°；fr3 约 980 条、1.56 cm / 0.57°；粗差 ≤ 0.2 % | `outputs/loops/` | 回环边可用 |
| backends-s04 | 2026-12-20 | 同上 | 8 种后端设置 × 8 类输入 × 2 场景 × 3 种子 | `scripts/s04_backends.py` | 按冻结规则第 5 节没有可接受的设置（规则有缺陷）；修订后 B3 唯一可接受；抖动判断 48/48 全对 | `outputs/backends/summary.md`、`cells_*.json` | B3 进入试点；规则改为修订 1 |
| scale-s05 | 2026-12-20 | 同上 | 诊断图像几何与动捕的尺度差（读参考位姿） | `scripts/s05_scale_check.py` | 边与参考位移的长度比：fr1 0.983–0.986，fr3 0.996–1.004 | `outputs/backends/scale_check.json` | 解释了 κ 自由的 drift 拟合为何在 fr1 失败 |
| explore-s06 | 2026-12-20 | 同上 | 事后探索：κ 固定为 0 | `scripts/s06_explore_rotonly.py` | Yaw L4：fr1 1.39→0.18、fr3 4.82→0.66；Clean：fr1 0→0.17、fr3 0→0.69；两组变量在 fr3 Mixed+Yaw L4 上 5.60→1.74 | `outputs/backends/explore_rotonly.md` | E1 作为候选进入试点（事后选择，需要验证） |
