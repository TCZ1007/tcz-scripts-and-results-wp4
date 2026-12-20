# wp4-report-site：WP4 按故事线写的报告页 / WP4 told as one story

**中文.** 一个手写的中文 HTML 页面 `index.html`（给同学和老师看），没有构建步骤，用浏览器直接打开即可。公式用 KaTeX
（从 cdnjs 加载 0.16.9），字体从 Google Fonts 加载，所以需要联网才能正常显示；柱状图由页内脚本从写死的数组画出。

故事线：光度联合优化（H/NF）→ 直接渲染时 Clean 也变差 → 整体偏移（GT 配准 P00；不用 GT 的 T/R）→ 旋转误差被错误平移补偿
（学习率 S、极线 HE、锁首帧 CL 都没有稳定修好）→ 建图前几何纠偏 Robust（Clean 更差，漂移不改善；O12 限定）→ 图像退化
（曝光、模糊、噪声、丢帧，只有第一轮 localw / aligned 分数）→ 四个维度总结 → 局限。

数字来源（反例同样列出）：
- 第一轮 [`../../experiments/wp4-correction/docs/results.md`](../../experiments/wp4-correction/docs/results.md)（§2、§3、§4、§6、§8）
- 第二轮 [`../../experiments/wp4-v2-pose/docs/results.md`](../../experiments/wp4-v2-pose/docs/results.md)（§0、§2、§3、§5）
- 第三轮 [`../../experiments/wp4-v3-direct/docs/results.md`](../../experiments/wp4-v3-direct/docs/results.md)（§2、§3、§4、§5、§7、§8、§10）

本页自己算的只有 Robust 对 NF 的百分比（两个方法各自中位数之比，页面上注明）。页内指向技术网站的链接是它的在线版本；
同样的内容在本仓库的 [`../technical-site/index.html`](../technical-site/index.html)。

**English.** One hand-written Chinese page (`index.html`, no build step; open it in a browser). It needs internet access
for KaTeX (cdnjs 0.16.9) and Google Fonts. It tells WP4's three rounds as one story; every number comes from the three
results documents linked above, except the Robust/NF percentages, which the page computes from the two medians and says so.
