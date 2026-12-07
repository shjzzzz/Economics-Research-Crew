---
name: econometric-analysis
description: "Plan, implement, inspect, reproduce or audit an econometric analysis in Stata, R or Python with an 8-step standard output set (M1-M6 progressive main table), sample waterfall accounting, a specification ledger of every estimate run and results-ledger registration. Use for 数据清洗、变量构造、描述统计、回归分析、基准回归、异质性分析、复现论文、代码审计、稳健性检验执行."
argument-hint: "[dataset, model or task]"
data_access_level: raw
task_type: open-ended
---

# Econometric Analysis（S5：可复现计量执行、代码审计与结果入簿）

## 1. 目标与边界
严格按冻结的分析计划在 Stata / R / Python 中执行数据审计、变量构造、模型估计、复现或代码审计，输出**完整样本瀑布、经济量级与可机读结果表**，并登记入 `Meta/results-ledger.json`；**跑过的每一个规格（含不报告的）都登记入 `Meta/spec-ledger.json`**，让“试了多少、报告了多少”可审计。**绝不修改 `06-Data/raw`，绝不事后挑设定追显著性。**

## 2. 前置读取
- 读取 `06-Data/metadata/` 数据卡（若缺失先按 `Templates/dataset-card.md` 建卡）、项目 `analysis-plan.md`（若尚未冻结且涉及因果估计，提醒先走 `/causal-inference-audit`）。
- 核对 `07-Code/{stata,python,R}/` 既有脚本与环境版本。
- **先学 help 文档再优化逻辑**：执行 Python、R、Stata 代码前，先查本机帮助或官方文档核实语法、默认值、版本差异与内置最优用法（Stata：`help 命令` / `.sthlp` / `which` / `ado describe`，核对吸收、singleton、聚类与 `e()` 返回值；R：`?函数` / `args()` / `vignette()` / `packageVersion()`；Python：`help()` / `inspect.signature()` / `__version__` / Context7）。**优先用官方原生向量化与内置选项优化实现逻辑**，不手写低效循环，不凭记忆猜选项；把“命令 → 包 → 版本”写进 `analysis-log.md`，拿不准就停下问。

## 3. 核心流程与委派规则
- **委派授权**：长脚本执行、大数据集清洗或系统代码审计可派出 `econometrics-agent`（按 `Templates/handoff.md` 交接，一次一个；仅该 Agent 具备 Bash 执行权限）。
### 3.1 标准实证执行模式
1. **原始数据审计（只读）**：核查观测粒度、唯一主键、重复行、缺失模式、时间/地区覆盖与异常值；严禁原地修改 `06-Data/raw/`。
2. **确认执行清单**：动代码前向研究者复核 $Y$、$D$、控制变量、固定效应、样本筛选、权重、聚类层级与输入/输出路径。
3. **模块化可复现实现**：在 `07-Code/<lang>/<project>/` 按步骤组织脚本（`01_clean` → `02_build` → `03_main` → `04_robustness` → `05_mechanisms`），衍生数据仅写入 `06-Data/processed/<项目>/`，结果表写入 `01-Research-Projects/<项目>/output/tables/`，图写入 `01-Research-Projects/<项目>/output/figures/`；文件名固定，不加 `_v9`、`_final`、`备份` 之类后缀（旧版本由 `results refresh` 的 history 与 `_erc-trash/` 管理）；运行任何写文件脚本前先说明输入与输出。标准产出覆盖 8 步：① 数据清洗 ② 变量构造 ③ 描述统计（Table 1，含处理组/对照组均值差）④ 诊断检验 ⑤ 基准估计 ⑥ 稳健性 ⑦ 进一步分析（机制、异质性）⑧ 出版级表图；计划未要求的步骤写明“不适用”而非静默跳过。
   - **单一自包含精简面板**：上游为多源或千列宽表时，先由 `build_panel` 脚本裁剪出仅含本文变量的精简数据文件至 `06-Data/processed/`，并对关键变量做与上游的数值对齐断言（容差写明），全套估计脚本只读该单一文件，避免各脚本各自读上游、口径漂移。
   - **主表 M1→M6 渐进式**：从无控制变量起，逐列加入控制变量、固定效应与聚类调整（列数按计划，不必凑满 6 列）；表注写明每列设定、聚类层级与样本 $N$，读者能看出系数随设定如何变化。
4. **样本瀑布与诊断核验**：逐行记录原始 $N$ → 去重 → 合并（检查合并前后行数变化防多对多爆炸）→ 筛选 → 最终估计样本 $N$；核查系数符号与量纲、标准误、收敛状态与软件/包版本。
5. **计算经济量级并导出机读表**：同步计算因变量处理前均值/标准差、系数占均值/标准差比例或隐含弹性；对数因变量的系数换算为百分比时用 $(e^{b}-1)\times 100$，正文写 `{{res:id:pct}}` 由工具换算，不手算；将关键回归表导出为清晰 CSV；并按 `Meta/style-guide.md` §IV.10C 给出结果解释要点（发现、量级、精度、边界，零结果附置信区间），供 S10 成稿使用。
6. **规格账本（每跑一次估计就登记，不论是否报告）**：`python .claude/scripts/paper_tools.py spec log --id <项目.sN> --purpose baseline|robustness|heterogeneity|mechanism|placebo|exploration [--planned] --outcome Y --treatment D --controls … --fe … --cluster … --estimate b --se s --p p --n N --script <脚本>`。`--planned` 只给冻结分析计划中预设的规格；事后新增的一律不加。
7. **强制结果入簿（打通 S5 → S8/S10）**：使用 `python .claude/scripts/paper_tools.py results import <CSV> --prefix <项目.表号> --source <CSV路径> --script <脚本路径> --spec <规格id>` 或 `results register … --spec <规格id>` 登记全部待引用核心数值、标准误与样本量；优先由脚本写出机读 CSV 再 `results import`，并加 `--data <输入数据> --software <软件与版本> --seed <种子>` 记下运行配方（手填 `results register` 的数值终检前须研究者 `results confirm`）；交 S6 前运行 `paper_tools.py results verify --prefix <项目.表号>`，有 `different` 先查明原因；交给 S6 前运行 `paper_tools.py spec summary`，把“试了 N 个、报告 M 个、非预设被报告的规格”原样写入分析日志。
   - **机读 CSV 的唯一键与编码**：`results import` 以第 0 列的 ASCII slug 作键，因此每个结果表第 0 列须为全表唯一的 ASCII `row_id`，同名行会互相覆盖并使 `results verify` 报 `different`；Windows 下 Stata 导出的含中文 CSV 常为 GB18030，入簿前先转为无 BOM 的 UTF-8。
   - **跑完一轮后刷新**：整批重跑脚本前先 `python .claude/scripts/paper_tools.py results refresh --mark`，跑完后 `results refresh`：按输出文件更新登记值（旧值留在 history，复现与确认状态清空），新增单元格自动登记，来源已消失且无人引用的条目删除；仍被稿件引用的过期数字标 `stale`（退出码 1），须在稿件中改正。本次未重新生成的表图移入 `_erc-trash/<时间>/`（由研究者清空；登记的输出文件与稿件引用的图不移动，只报警）。
   - **脚本文件编码**：生成 `.do` 文件用 UTF-8 无 BOM 写入（Stata 批处理遇 BOM 会在首行报错；Windows PowerShell 5.1 的 `Set-Content -Encoding UTF8` 默认带 BOM，改用 Python `open(..., encoding="utf-8")`）。
   - **文稿生成脚本的锚定与归仓**：文稿脚本跨版本升级时，复用已核验的参考文献、法条脚注与推导，不凭记忆重写书目或补造页码；定稿后去掉对临时缓存目录（如 `scratch/`）的依赖，把自包含的文稿与编译脚本放入 `07-Code/`，保证独立可运行。
   - **出版级图**：先加载 `Templates/plot-style/` 的样式（matplotlib `plt.style.use("Templates/plot-style/erc.mplstyle")`；R `source("Templates/plot-style/erc_theme.R")` 后用 `erc_theme()`、`erc_save()`；Stata `do Templates/plot-style/erc_graph.do` 后用 `erc_export`）。图内不写标题（图题写在论文里）；坐标轴写明变量与单位；序列靠线型和标记区分，黑白打印也能分清；估计图画出置信区间并在图注写明置信水平与聚类；中文用宋体、西文用 Times New Roman；同名导出矢量 PDF 和 300 dpi PNG。
   - **放置核查**：交 S6 前运行 `python .claude/scripts/paper_tools.py layout check --project <项目>`，脚本、数据、表图放错目录或文件名带版本后缀会报错（只报告，不移动文件；搬动既有文件须研究者同意）。
8. **记录分析日志与偏离**：按 `Templates/analysis-log.md` 写入日志；任何偏离冻结分析计划的调整（含缩尾、控制变量或样本变更）必须逐条记录原因，明确区分“预设主分析”与“探索性补充”。

### 3.2 论文复现与代码审计模式
用于复现既有论文或审计已有实证代码：
1. 登记复现目标（论文、表/图号、原文报告估计值、标准误、$N$、软件）。
2. 定位数据与代码，明确缺失或受限部分，绝不静默替换数据。
3. 先原封不动运行原始代码并记录环境与包版本。
4. 逐格比对复现值与原文报告值（系数、SE、$N$），分级标注：`exact` / `within rounding` / `different`。
5. 差异归因（数据版本、样本筛选、聚类方式、包版本、编码 bug），先定位根因再修改。
6. 代码审计必查项：合并行数前后对比、重复键、样本过滤、变量定义是否与正文一致、聚类层级、硬编码数字。
7. 输出复现对照表与差异清单；**忠实复现完成后再做稳健性拓展**。

## 4. 产出与知识回流
- 产出：模块化代码（`07-Code/`）、衍生数据（`06-Data/processed/`）、数据卡（`06-Data/metadata/`）、分析日志（`analysis-log.md`）、机读结果 CSV 及更新后的 `Meta/results-ledger.json` 与 `Meta/spec-ledger.json`（两本账都进入 `kb_search` 索引，可用 `--scope meta` 检索“这个数来自哪个规格”）。
- 下游交接：仅把产物路径（不含作者辩护推理）交给 S6 `/academic-review`。

## 5. 硬性禁止
严禁写入/覆盖 `06-Data/raw`；严禁未告知输入输出即运行写文件脚本；严禁静默删样本、未记录缩尾或以追逐显著性为目的更改设定；严禁只登记报告的规格、漏记试过的规格，或事后给规格补 `--planned`；不得把“代码跑通”等同于“因果识别成立”。
