---
paths:
  - "01-Research-Projects/*/code/**"
  - "09-Code/**"
---

# 代码与实证路径提示（编辑分析脚本时生效）

- **先审后跑**：新写或改过的分析代码，执行前必须由另一个子代理只读审查通过（`.claude/skills/econometric-analysis/references/code-review-before-run.md`）；写代码者不能自审代替。
- **原始层受保护**：`03-Data/raw/` 与 `02-Literature/_sources/` 不改写；派生数据可写入项目 `data/` 或 `03-Data/processed/`；PII 与 API 密钥不进 git 或复现包（密钥走环境变量）。
- **四级决策与脚本头 `DECISIONS LOG`**：观测单位、处理定义、聚类层级、合并基数与不可逆样本删减先与研究者确认（ASK）；脚本顶部写 `DECISIONS LOG`（Estimand、Unit、Sample filters、Cluster、Seed），未获确认的推断标 `[HUMAN: please confirm]`；切换估计量先说明理由，研究者同意后再换。
- **ID 与合并断言**：读入、合并后、保存前断言主键唯一（`isid` / `duplicated().sum()==0` / `!anyDuplicated`）；合并须显式声明基数（1:1 / m:1 / 1:m，默认不用 `m:m`，研究者批准并记录原因后可用）并记录未匹配计数与每步样本瀑布 N。
- **编码前查文档与包管理**：写 Python / R / Stata 代码前核实参数默认值、缺失值、singleton 与聚类选项；安装 Python 程序包默认用 `uv`（`uv pip install` / `uv add`），不用 `pip`；表格与图由代码直出（不手抄数字）。
- **默认自动调用绘图模板**：未指定语言时用 Python，`erc.mplstyle` 是基准样式，R 主题向它对齐。凡用 Python（matplotlib/seaborn）或 R（ggplot2）画图，默认先加载 `Templates/plot-style/erc.mplstyle` 或 `Templates/plot-style/erc_theme.R` 并遵循 `/scientific-visualization`（封闭四面黑框+朝内刻度、无网格、Times New Roman+宋体、10.5pt/9.5pt 五号对齐、蓝/红/绿/紫实线+实心几何形、图题置图下）。
- **规格与结果入账**：估计记入 `spec-ledger.json`，报告数值记入 `results-ledger.json`（含输出文件、脚本与输入数据 SHA256），便于复现与核对。
- 脚本文件名不带 `_v2`/`_final` 之类版本后缀，版本交给 git；不使用 `cd` 硬编码路径。
