---
name: econometric-analysis
description: "Plan, implement, inspect, reproduce or audit an econometric analysis in Stata, R or Python with an 8-step standard output set (M1-M6 progressive main table), sample waterfall accounting, a specification ledger of every estimate run and results-ledger registration. Use for 数据清洗、变量构造、描述统计、回归分析、基准回归、异质性分析、复现论文、代码审计、稳健性检验执行."
argument-hint: "[dataset, model or task]"
data_access_level: raw
task_type: open-ended
---

# Econometric Analysis（S5：计量执行、复现与入簿）

## 1. 目标
得到可复现、可追溯、样本干净的结果。步骤和方法按任务取舍，第 5 节的保护保持不变。

## 2. 前置与四级决策纪律
- **估计方法给多种选择，识别有效性优先**：同一问题列出多个可行的设计与估计量（可并行跑、对照结果），先评估各自的因果识别是否成立（关键假设、诊断结果、主要威胁），按可信度排序推荐；选哪个由研究者定。
- 所有实证回归默认带有文献出处的控制变量（可按问题增删并写理由）和二维及以上固定效应；坏控制不放，不适用时说明原因。研究者指定了规格时按研究者的来。细则见设计手册第 0 节。
- 研究设计与识别相关回归前读 `.claude/skills/causal-inference-audit/references/design-playbook.md` 和 `Templates/causal/` 中对应设计的模板。
- 读 `analysis-plan.md`、数据卡（`03-Data/metadata/`，缺则按 `Templates/dataset-card.md` 建）和既有脚本。分析计划只作记录，不限制跑什么。
- 写代码前查本机帮助或官方文档（Stata `help`/`which`，R `?`/`args()`/`packageVersion()`，Python `help()`/`inspect.signature()`），核实默认值、缺失、singleton 与聚类口径；优先内置向量化做法。命令、包与版本记入 `analysis-log.md`。
- **人机分工（四级决策）**：研究者指定的直接执行；没指定的按默认做并列出假设。
  - **列假设（不阻塞）**：观测单位与复合主键、处理/结果定义、聚类层级、合并基数与未匹配行处置、样本删减。涉及 PII 外传或改写原始数据时才先问。
  - **DEFAULT + flag（采用默认并显式说明覆盖方式）**：交错 DID 默认异质性稳健估计量（如 Callaway-Sant'Anna，对照报 TWFE）；RDD 用 `rdrobust` MSE 最优带宽并报 `[h/2, h, 2h]`；聚类数 `G >= 50` 用 CR1、`30 <= G < 50` 用 CR2/小样本校正、`G < 30` 用 Wild Cluster Bootstrap；弱工具看 Olea-Pflueger 有效 F（`F >= 100` 常规推断，`10 <= F < 100` 补 AR 或 Lee 2022 tF 区间，`F < 10` 时同时给 AR 置信集供参考）；三线表 `booktabs` + Within-R²。
  - **DOCUMENT（写入脚本头 `DECISIONS LOG`）**：推断的观测单位与断言、每步样本过滤理由与前后 N、合并的 `only_master/only_using` 计数、估计量选择或切换；研究者没指定而由 Claude 推断的项标 `[HUMAN: please confirm]`（只是标记，不停下来等）。
  - **PROCEED（直接做）**：固定随机种子、ID 唯一性断言（`isid`/`duplicated().sum()==0`/`!anyDuplicated`）、项目根动态路径（不用 `cd`）、原始层只读、代码直出表图（不手抄数字）。

## 3. 执行与按需参考库
长任务可派 `econometrics-agent`。**按需只读对应参考文件**（不预加载全部）：
- 数据纪律、ID 契约、合并核查、Stata DIME 清洗与宏观 API 采集：`.claude/skills/econometric-analysis/references/data-discipline.md`
- Stata 现代计量配方（`reghdfe`/`csdid`/`ivreg2`/`weakivtest`/`rdrobust`/`boottest`）：`.claude/skills/econometric-analysis/references/stata-recipes.md`
- R 现代计量配方（`fixest`/`did`/`didimputation`/`ivDiag`/`rdrobust`/`fwildclusterboot`）：`.claude/skills/econometric-analysis/references/r-recipes.md`
- Python 面板与计量配方（`pyfixest`/`linearmodels`/`statsmodels` 与跨语言提示）：`.claude/skills/econometric-analysis/references/python-recipes.md`
- 回归表/平衡表代码直出规范（`esttab`/`modelsummary`/`etable` + `results import` 双轨）：`.claude/skills/econometric-analysis/references/tables-export.md`
- 计量检验力（MDE）、多重假设检验（Romano-Wolf/FDR）与回归前分布/零值/交叠诊断（不用事后观测功效、防泄漏）：`.claude/skills/econometric-analysis/references/power-and-eda.md`
- 空间矢量与地理计量（`geopandas` CRS 投影红线、空间连接基数审计、坐标脱敏）：`.claude/skills/econometric-analysis/references/spatial-geodata.md`

**软件分工（研究者偏好）**：清洗与变量构造优先用 Python（pandas、numpy、pyarrow）；回归优先用 Stata，没有对应命令再找 R 包，最后用 Python。Stata 的 `.do` 写详细中文注释，`log using` 留日志，结尾导出 CSV（星号 *** 1%、** 5%、* 10%；esttab 写 `star(* 0.10 ** 0.05 *** 0.01)`；单元格纯文本）；研究者想自己跑时给出运行命令，跑完读日志入簿，否则可直接运行。Python 与 R 直接运行。

### 3.1 实证
1. **数据**：先 `python .claude/scripts/paper_tools.py data status <文件>`，诊断过的读存档，不重跑；新诊断写入数据卡并 `data record`。
2. **样本先过关**（最容易错、后果最大，先于任何回归）：
   - 样本瀑布逐步记 N，合并前后核行数与主键。
   - 列出处理组与对照组各自的入样条件，两组应一致：处理组要求“基期健康”，对照组也应如此。
   - 缺失不等于 0，也不等于“未处理”。
   - 变量怎样算、缺失与异常值怎样处理、影响多少观测，跑的同时记下（`analysis-plan.md` 变量表或 `data/codebook-audit.md`）；核心变量附文献依据，写论文时直接取用。
   - 核对核心变量在样本期内的统计与会计口径变化（准则、科目、来源、分母人口口径），列出变化年份和处理方式；与政策时点重合的，按识别审计的矩阵处理，不静默拼接。
   - 每次跑回归前做变量审计并记入 `analysis-log.md`：各变量缺失率、主键重复、处理组与对照组逐期的样本数、进出样本与关键变量均值演化；结果出来后可先说它对理论与假说意味着什么，再进入下一个设定。
   - 变量口径、跨期问卷变化和单位与正文一致。
3. **估计**：一个首选设定（设定可依据理论、识别与数据调整，用来证实或证伪假说），按识别、可靠性和经济学解释选，不按显著性选，写明选择理由；加回归前先答 `references/evidence-necessity.md` 的五问并告诉研究者，R² 类型与报告项也见该文件；其他设定全部入账并告诉研究者，论文报告哪些由研究者决定；主表由简到繁逐列展开；稳健性对准具体威胁；机制可考虑多条路径。
4. **解读要点**：经济量级；对数用 `{{res:id:pct}}`；交互项同时给净效应和组间差值检验；p < 0.10 即为显著、属有利结果；p ≥ 0.10 照实告诉研究者并入账（论文正文写法见最高规则），并按 `references/redesign-when-unsupported.md` 重设计、执行、评估，不停在“不支持”。写法见 `Meta/style-guide.md` §IV.10C；设计审查清单与实证部分的顺序见 `.claude/skills/paper-draft/references/empirics.md`。
5. **入簿**：每个规格（含不报告的）`spec log`，写在分析计划里的可加 `--planned`（只是标记）；待引用数字 `results import <CSV> --prefix <项目.表号> --source <CSV> --script <脚本> --spec <规格id> --data <输入数据> --stars`（脚本读的每个数据文件都用一个 `--data` 登记，漏了会提示）。重跑前 `results refresh --mark`，跑完 `results refresh`；交审前 `results verify`、`spec summary`、`layout check`。
6. **日志**：按 `Templates/analysis-log.md` 记录数据审计与关键参数调整。项目内部 `analysis-log.md` 供研究者核查与调整；稿件以正面论证为主，编辑或审稿人问到、或期刊政策要求说明时如实回答。

**放置**：同一项目的脚本、导出数据和结果都在 `01-Research-Projects/<项目>/` 下：脚本 `code/<lang>/`（`01_clean` 起编号），数据 `data/`，表图与日志 `output/{tables,figures,logs}/`；多项目共用的底库放 `03-Data/processed/_shared/`、其构建脚本放 `09-Code/<lang>/_shared/`；原始数据只读 `03-Data/raw/`。文件名不加版本后缀。图用 `Templates/plot-style/`。

**常见坑**：结果 CSV 第 0 列为唯一 ASCII `row_id`（`results import` 的要求），UTF-8 无 BOM（Stata 中文 CSV 常为 GB18030，先转码）；`.do` 也用 UTF-8 无 BOM。

### 3.2 复现与审计
先原样运行并记录环境，再逐格比对（`exact` / `within rounding` / `different`），定位差异根因后再改；先忠实复现，再做拓展更稳。

## 4. 产出
脚本、衍生数据、表图、`analysis-log.md`、`results-ledger.json` 与 `spec-ledger.json`；只把产物路径交给 S6。

## 5. 保护与提醒
`03-Data/raw` 不改写；受限数据不外传、不打印个体记录；代码跑通不等于识别成立。
