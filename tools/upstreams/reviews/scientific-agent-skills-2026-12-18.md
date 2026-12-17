# scientific-agent-skills (K-Dense-AI) 审计 2026-12-18

- 范围：首次登记基线 `157fc7be`（`K-Dense-AI/scientific-agent-skills`，MIT）。
- ERC 已必装其 `scientific-visualization` Skill（保留上游 `LICENSE`），本次将其顶刊出版级视觉层级与点/线/形状规范统一落地到 ERC 的 3 个跨语言绘图模板。

| 设计 | 结论 | 理由 | ERC 落点 |
|---|---|---|---|
| 出版级点线视觉层级（数据主线 > 坐标轴框线/刻度 > 误差棒/参考线），避免 5.5pt 粗点与过粗框线在事件研究图中拥挤 | ADOPT | 原 `erc_theme.R` 框线 `0.8 mm`（2.27pt）比数据线还粗，原 `erc.mplstyle` 点 `5.5pt` 偏大；按物理 pt 统一三模板 | `erc.mplstyle`、`erc_theme.R`、`erc_graph.do` |
| 色盲安全与黑白打印冗余编码：4 实心几何形 + 2 均衡/空心形、`viridis` 连续色阶、`svg.fonttype: none`、`axes.axisbelow: True` | ADOPT | 替换掉视觉重量失衡的 `X`/细叉，补齐 Stata 预设宏 | `erc.mplstyle`、`erc_theme.R`、`erc_graph.do` |
| 生物信息学/化学/临床医学等垂直科学 Skill | REJECT | 超出经济、管理与社会科学实证研究范围 | — |
