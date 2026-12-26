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

研究框架图、机制图、识别路线图等概念示意图见 `references/research-framework-figure.md`。

## 经济学论文配图（默认 `Templates/plot-style/`）

经济学、管理学、社会学论文的配图默认用 `Templates/plot-style/` 下的 Python (`erc.mplstyle`) 与 R (`erc_theme.R`) 模板：`plt.style.use("Templates/plot-style/erc.mplstyle")` 或 `source("Templates/plot-style/erc_theme.R")`。目标期刊明确要求 Nature/Science 开放轴规格时，再改用 `.claude/skills/scientific-visualization/assets/nature.mplstyle`。

### 默认中文/国际经济学顶刊风格（Python & R 统一）
- **边框与刻度**：**封闭四面黑框**（`0.75 pt`）+ **四面朝内刻度**（`direction: in`，长度 `3.5 pt`）+ **无背景网格线**；白底纯黑字，图内不写总标题（图题置于图下）。
- **字体与五号字对齐**：英文与数字用 **Times New Roman**，中文用 **宋体（SimSun）**；坐标轴标题 `10.5 pt`（匹配五号正文），刻度与图例 `9.5 pt`；导出 PDF 嵌入可编辑 TrueType 字体（`pdf.fonttype: 42`），Word 插图用 300–600 dpi PNG。
- **配色与标记层级**：主色序为 **深海蓝 `#1F4E79`、砖红 `#C8452D`、孔雀绿 `#2A9D8F`、典雅紫 `#6A4C93`**（双 Panel 默认：Panel A 蓝圆 `o` / 红方 `s`，Panel B 绿圆 `o` / 紫三角 `^`）；主折线默认实线（`lw=1.4–1.6 pt`）配实心几何标记（`ms=4.5–5.0 pt`），同一点多组误差棒做**横向微错位（dodge `±0.06`）**避免重叠。
- **误差棒与置信区间**：离散系数/分组均值用同色误差棒（`elinewidth=1.1 pt`，端帽 `capsize=3.0 pt`）；连续动态效应可用浅色带（`alpha=0.18`）；参考/零线用浅灰虚线。事件研究图优先用 95% 区间，效果不理想可用 90%，同一张图各期各子图水平一致；图注写明置信水平和“按公式（n）估计”（估计图必写，描述图不写）。
- **图例与多 Panel**：图例**无边框**放在图内空白处（右上/左上）；相关的图优先合并：共用纵轴、比较高低时**横向**并排（`subplots(1, n, sharey=True)`、`merge_erc(ncol=n)`），共用横轴、比较时点时**纵向**叠放（`subplots(n, 1, sharex=True)`、`ncol=1`），细则见 `.claude/skills/paper-draft/references/results-tables-figures.md` §4；布局紧凑，子图标签（`Panel A：…`、`Panel B：…`）置于各子图**下方居中**。
- **常见图型**：
  - 分组趋势/队列对比图：实线 + 实心几何标记 + 同色带端帽误差棒 + 横向微错位 dodge。
  - 事件研究图：标出基期（系数归零）与处理时点（`axvline(-0.5, ls=":")`），横轴为相对年份。
  - 系数图/异质性图：比较组间差异须另做组间差值检验。
  - 分箱散点图：散点加拟合线，只作描述。
- **同源绑定**：作图数据与正文数字同源（`results import` 登记）。

Python 示例（双 Panel 误差棒折线图，默认 `erc.mplstyle`）：

```python
import matplotlib.pyplot as plt
plt.style.use("Templates/plot-style/erc.mplstyle")
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.8, 3.0))
ax1.errorbar(x - 0.06, y1, yerr=1.96*se1, fmt="-o", color="#1F4E79", lw=1.6, ms=5.0, elinewidth=1.1, capsize=3.0, label="系列一")
ax1.errorbar(x + 0.06, y2, yerr=1.96*se2, fmt="-s", color="#C8452D", lw=1.6, ms=5.0, elinewidth=1.1, capsize=3.0, label="系列二")
ax1.set_ylabel("占受访者的比例（%）"); ax1.set_xlabel("Panel A：按首次结婚年代", labelpad=6); ax1.legend(loc="upper right")
ax2.errorbar(x - 0.06, z1, yerr=1.96*sz1, fmt="-o", color="#2A9D8F", lw=1.6, ms=5.0, elinewidth=1.1, capsize=3.0, label="2011年调查")
ax2.errorbar(x + 0.06, z2, yerr=1.96*sz2, fmt="-^", color="#6A4C93", lw=1.6, ms=5.0, elinewidth=1.1, capsize=3.0, label="2013年调查")
ax2.set_ylabel("住在本县以外的比例（%）"); ax2.set_xlabel("Panel B：按子女出生年代", labelpad=6); ax2.legend(loc="upper left")
fig.savefig("figure1.pdf"); fig.savefig("figure1.png", dpi=600)
```

R 示例（`erc_theme.R` + `patchwork`）：

```r
source("Templates/plot-style/erc_theme.R")
pd <- position_dodge(width = 0.15)
p1 <- ggplot(df1, aes(x = cohort, y = est, color = grp, shape = grp, group = grp)) +
  geom_line(position = pd, linewidth = 0.55) +
  geom_errorbar(aes(ymin = lo, ymax = hi), position = pd, width = 0.14, linewidth = 0.38) +
  geom_point(position = pd, size = 2.2) +
  scale_color_manual(values = ERC_COLORS[1:2]) + scale_shape_manual(values = c(16, 15)) +
  labs(x = "Panel A：按首次结婚年代", y = "占受访者的比例（%）") +
  theme_erc() + legend_inside_erc(0.72, 0.88)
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
