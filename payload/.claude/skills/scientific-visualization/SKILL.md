---
name: scientific-visualization
description: Meta-skill for publication-ready figures. Use when creating journal submission figures requiring multi-panel layouts, significance annotations, error bars, colorblind-safe palettes, and specific journal formatting (Nature, Science, Cell). Orchestrates matplotlib/seaborn/plotly with publication styles. For quick exploration use seaborn or plotly directly.
license: MIT license
metadata:
    skill-author: K-Dense Inc.
data_access_level: redacted
task_type: outcome-gradable
---

# Scientific Visualization

## 经济学论文配图（默认 `Templates/plot-style/`）

经济学、管理学、社会学论文的配图默认用 `Templates/plot-style/` 的三套模板（matplotlib `erc.mplstyle`、R `erc_theme.R`、Stata `erc_graph.do`）：`plt.style.use("Templates/plot-style/erc.mplstyle")`。目标期刊要求 Nature 规格时改用 `.claude/skills/scientific-visualization/assets/nature.mplstyle`。下列尺寸、字体、边框与线宽是 Nature 规格，用模板时以模板为准；其余各条通用。

- **尺寸与字号**：单栏宽 89 mm、双栏宽 183 mm（`figsize=(89/25.4, h)`）；成图字号 5–7 pt，坐标轴标签 8 pt，子图标号用加粗小写 a、b、c（8 pt），放在子图左上角外侧。
- **字体**：英文与数字用 Arial，中文自动回落到微软雅黑（样式文件已设置，matplotlib ≥ 3.6）；macOS、Linux 把样式里的 Microsoft YaHei 换成 PingFang SC 或 Noto Sans CJK SC。导出 PDF 时字体嵌入为可编辑的 TrueType（`pdf.fonttype: 42`）。
- **克制**：图内不写标题（标题和说明放图注）；去掉上、右边框和网格；线宽 0.5–1.2 pt；零线和参考线用浅灰虚线（`color="0.6", lw=0.5, ls="--"`）。
- **颜色**：一张图只突出一个对象，核心估计用主色（样式默认蓝色 `C0`），对照或参考用灰色；多组用 Okabe-Ito 色盲友好配色，黑白打印也要能分辨（配合空心标记或线型）。
- **置信区间**：连续的动态效应用浅色带（`fill_between(..., alpha=0.18, lw=0)`）；离散的系数用误差线（端帽 1.5 pt）。图注写明置信水平。
- **常见图型**：
  - 事件研究图：标出基期（系数归零、空心点）和处理时点（`axvline(-0.5, ls=":")`），横轴为相对年份。
  - 系数图、分组图：类别放纵轴、估计放横轴，零线竖直；比较组间要另做差值检验。
  - 调节效应图：横轴为调节变量，画边际效应及其置信带，标出效应显著的区间。
  - 分箱散点图：散点加拟合线，只作描述。
- **导出**：投稿用矢量 PDF；插入 Word 用 300–600 dpi 的 PNG。作图数据与正文数字同源（`results import` 登记）。

示例（事件研究图 + 分组系数图，双栏）：

```python
import numpy as np, matplotlib.pyplot as plt
plt.style.use("Templates/plot-style/erc.mplstyle")
fig, (a, b) = plt.subplots(1, 2, figsize=(183/25.4, 2.4))
a.axhline(0, color="0.6", lw=0.5, ls="--"); a.axvline(-0.5, color="0.6", lw=0.5, ls=":")
a.fill_between(k, est - 1.96*se, est + 1.96*se, color="C0", alpha=0.18, lw=0)
a.plot(k, est, "o-", color="C0", mfc="white")
a.set_xlabel("相对政策实施的年份"); a.set_ylabel("实际税负（百分点）")
b.axvline(0, color="0.6", lw=0.5, ls="--")
b.errorbar(coef, y, xerr=1.96*coef_se, fmt="o", color="C0", mfc="white", elinewidth=0.8)
b.set_yticks(y, labels); b.set_xlabel("估计系数（95% 置信区间）")
b.spines["left"].set_visible(False); b.tick_params(axis="y", length=0)
for ax, tag in zip((a, b), "ab"):
    ax.text(-0.12, 1.02, tag, transform=ax.transAxes, fontsize=8, fontweight="bold", va="bottom")
fig.savefig("figure1.pdf"); fig.savefig("figure1.png", dpi=600)
```

## 目标期刊不用经济学模板时

样式与导出脚本在本 Skill 目录下，按需读取，不整份载入：

| 需要 | 去处 |
|---|---|
| 期刊的图幅、格式与分辨率 | `references/journal_requirements.md` |
| 排版、统计标注与投稿前清单 | `references/publication_guidelines.md` |
| 色盲友好配色、连续与发散色带 | `references/color_palettes.md`、`assets/color_palettes.py` |
| 完整 matplotlib、seaborn、plotly 示例 | `references/matplotlib_examples.md` |
| 套用期刊样式 | `scripts/style_presets.py`（`configure_for_journal`）、`assets/*.mplstyle` |
| 导出与检查图幅 | `scripts/figure_export.py`（`save_for_journal`、`check_figure_size`） |

- 样式先于 seaborn 主题设置；`sns.set_theme` 会覆盖样式文件，之后要再应用一次。
- 误差线写明是标准差、标准误还是置信区间；柱状图纵轴从零开始；不用 JPEG、彩虹色带、红绿对比和三维效果。
- 导出后按成图尺寸看一遍：文字可读、图例不遮数据、灰度下能分辨。
