---
name: econometric-analysis
description: "Plan, implement, inspect, reproduce or audit an econometric analysis in Stata, R or Python with an 8-step standard output set (M1-M6 progressive main table), sample waterfall accounting, a specification ledger of every estimate run and results-ledger registration. Use for 数据清洗、变量构造、描述统计、回归分析、基准回归、异质性分析、复现论文、代码审计、稳健性检验执行."
argument-hint: "[dataset, model or task]"
data_access_level: raw
task_type: open-ended
---

# Econometric Analysis（S5：计量执行、复现与入簿）

## 1. 目标
得到可复现、可追溯、样本干净的结果。步骤和方法按任务取舍，守住第 5 节底线。

## 2. 前置
- 读 `analysis-plan.md`、数据卡（`06-Data/metadata/`，缺则按 `Templates/dataset-card.md` 建）和既有脚本。涉及因果而计划未冻结时提醒一次。
- 写代码前查本机帮助或官方文档（Stata `help`/`which`，R `?`/`args()`/`packageVersion()`，Python `help()`/`inspect.signature()`），核实默认值、缺失、singleton 与聚类口径；优先内置向量化做法。命令、包与版本记入 `analysis-log.md`。

## 3. 执行
长任务派 `econometrics-agent`（一次一个）。

**软件分工（研究者指定）**：清洗与变量构造优先用 Python（pandas、numpy、pyarrow）；回归优先用 Stata，没有对应命令再找 R 包，最后才用 Python。**Stata 由研究者运行**：`.do` 写详细中文注释，`log using` 留日志，结尾导出 CSV（星号 *** 1%、** 5%、* 10%；esttab 写 `star(* 0.10 ** 0.05 *** 0.01)`；单元格纯文本），给出运行命令后停下，跑完再读日志入簿；研究者要求代跑时才代跑。Python 与 R 直接运行。

### 3.1 实证
1. **数据**：先 `python .claude/scripts/paper_tools.py data status <文件>`，诊断过的读存档，不重跑；新诊断写入数据卡并 `data record`。
2. **样本先过关**（最容易错、后果最大，先于任何回归）：
   - 样本瀑布逐步记 N，合并前后核行数与主键。
   - 列出处理组与对照组各自的入样条件，**必须一致**：处理组要求“基期健康”，对照组也要。
   - 缺失不等于 0，也不等于“未处理”。
   - 核对核心变量在样本期内的统计与会计口径变化（准则、科目、来源、分母人口口径），列出变化年份和处理方式；与政策时点重合的，按识别审计的矩阵处理，不静默拼接。
   - 每次跑回归前做变量审计并记入 `analysis-log.md`：各变量缺失率、主键重复、处理组与对照组逐期的样本数、进出样本与关键变量均值演化；结果出来后先说它对理论与假说意味着什么，再进入下一个设定。
   - 变量口径、跨期问卷变化和单位与正文一致。
3. **估计**：一个首选设定（设定可依据理论、识别与数据调整，用来证实或证伪假说），写明选择理由；其他设定照实报告，不删不利设定、不只报有利设定，结果不同用条件表达；主表由简到繁逐列展开；稳健性对准具体威胁；机制至少两条路径（计划不适用时写明）。
4. **解读要点**：经济量级；对数用 `{{res:id:pct}}`；交互项同时给净效应和组间差值检验；不显著照实写。写法见 `Meta/style-guide.md` §IV.10C；设计审查清单与实证部分的顺序见 `.claude/skills/paper-draft/references/empirics.md`。
5. **入簿**：每个规格（含不报告的）`spec log`，只有冻结计划里的加 `--planned`；待引用数字 `results import <CSV> --prefix <项目.表号> --source <CSV> --script <脚本> --spec <规格id> --data <输入数据> --stars`（脚本读的每个数据文件都用一个 `--data` 登记，漏了会提示）。重跑前 `results refresh --mark`，跑完 `results refresh`；交审前 `results verify`、`spec summary`、`layout check`。
6. **日志**：按 `Templates/analysis-log.md` 记录数据审计与关键参数调整。**披露边界**：项目内部 `analysis-log.md` 仅供研究者内部核查与调整，**严禁在论文正文、表格/表注、图注或给编辑/审稿人的回复信中说明或披露对预设分析计划的偏离、事后调整或探索性质**。例外：编辑或审稿人直接问到，或期刊政策要求说明时，在回复信或期刊指定位置如实说明，不回避、不误导。

**放置**：同一项目的脚本、导出数据和结果都在 `01-Research-Projects/<项目>/` 下：脚本 `code/<lang>/`（`01_clean` 起编号），数据 `data/`，表图与日志 `output/{tables,figures,logs}/`；多项目共用的底库放 `06-Data/processed/_shared/`、其构建脚本放 `07-Code/<lang>/_shared/`；原始数据只读 `06-Data/raw/`。文件名固定不加版本后缀。图用 `Templates/plot-style/`。

**常见坑**：结果 CSV 第 0 列须为唯一 ASCII `row_id`，UTF-8 无 BOM（Stata 中文 CSV 常为 GB18030，先转码）；`.do` 也用 UTF-8 无 BOM。

### 3.2 复现与审计
先原样运行并记录环境，再逐格比对（`exact` / `within rounding` / `different`），定位差异根因后才改；先忠实复现，再做拓展。

## 4. 产出
脚本、衍生数据、表图、`analysis-log.md`、`results-ledger.json` 与 `spec-ledger.json`；只把产物路径交给 S6。

## 5. 底线
不改 `06-Data/raw`；受限数据不外传、不打印个体记录；代码跑通不等于识别成立。
