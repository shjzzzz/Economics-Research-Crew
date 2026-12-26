---
paths:
  - "01-Research-Projects/*/code/**"
  - "09-Code/**"
---

# 代码与实证路径提示（编辑分析脚本时生效）

- **原始层受保护**：`03-Data/raw/` 与 `02-Literature/_sources/` 不改写；派生数据可写入项目 `data/` 或 `03-Data/processed/`；PII 与 API 密钥不进 git 或复现包（密钥走环境变量）。
- **脚本头 `DECISIONS LOG`**：写明 Estimand、Unit、Sample filters、Cluster、Seed；研究者没指定的项按合理默认做，记为假设，不停下来等确认；研究者要换估计量、样本或规格就直接换。
- **变量处理当场记**：新建或改动核心变量时，同一轮更新 `analysis-plan.md` 的变量表（原始字段、公式、单位、缺失与异常值处理、文献依据）；没有文献依据的标“自创”或“待查”，并提醒研究者，不因此停工。
- **估计命令标公式编号**：每条估计命令前注释它对应稿件或 `analysis-plan.md` 的哪个公式（如 `* 公式（1）：基准`），导出的表注写同一编号。
- **工具变量检验没通过就接着解决**：F 过低、识别不足、过度识别被拒绝或排他性存疑时，按 `.claude/skills/causal-inference-audit/references/iv-remedies.md` 逐项试，全部入账，并把办法与结果对照表交给研究者。
- **ID 与合并断言**：读入、合并后、保存前断言主键唯一（`isid` / `duplicated().sum()==0` / `!anyDuplicated`）；合并须显式声明基数（1:1 / m:1 / 1:m）并记录未匹配计数与每步样本瀑布 N。
- **编码前查文档与包管理**：写 Python / R / Stata 代码前核实参数默认值、缺失值、singleton 与聚类选项；安装 Python 程序包默认用 `uv`（`uv pip install` / `uv add`），不用 `pip`；表格与图由代码直出（不手抄数字）。
- **结果优先用图**：程序输出能用图说清的就画图（趋势、分布、事件研究、系数与置信区间、异质性、稳健性对比、机制、规格曲线），不适合画图的（描述统计、多列回归主表、需要逐个查数的）用三线表；同一结果不图表重复。图的底层数字照样导出 CSV 以便登记核对，样式用默认绘图模板。
- **默认自动调用绘图模板**：未指定语言时用 Python，`erc.mplstyle` 是基准样式，R 主题向它对齐。凡用 Python（matplotlib/seaborn）或 R（ggplot2）画图，默认先加载 `Templates/plot-style/erc.mplstyle` 或 `Templates/plot-style/erc_theme.R` 并遵循 `/scientific-visualization`（封闭四面黑框+朝内刻度、无网格、Times New Roman+宋体、10.5pt/9.5pt 五号对齐、蓝/红/绿/紫实线+实心几何形、图题置图下）。
- **规格与结果入账**：估计记入 `spec-ledger.json`，报告数值记入 `results-ledger.json`（含输出文件、脚本与输入数据 SHA256），便于复现与核对。
- **一件事只留一份程序**：改程序就改原文件，不另存 `_v2`/`_new`/`_final`；旧版靠 git 或 `11-Archive/` 找回。新建脚本前先查 `CURRENT.md` 和 `code/` 里有没有做同一件事的。不使用 `cd` 硬编码路径。
- **换设计时同一轮收尾**：更新项目的 `CURRENT.md`（现行设计、主程序、结果），旧方案和旧程序写进“已放弃”一节，再跑 `orchestrator.py cleanup` 把候选列给研究者，确认后归档。“已放弃”只记录现状，研究者随时可以重开。
