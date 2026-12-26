# 回归表、平衡表与描述统计的代码直出规范（按需参考）

> 遵循 DIME“完全可复现”标准与 ERC 同源绑定纪律：**表格由分析脚本直接生成，默认不从控制台手抄数字、不手改生成的 `.tex`/`.csv` 文件**；需要改动版式或标签时，改脚本重跑。确需手改时，研究者批准后在 `analysis-log.md` 记下改动与原因。

## 1. 双轨产出（兼容 ERC 账本与 LaTeX / Word 投稿）
在 ERC 中，每张正式表建议由同一分析脚本产出两份同源产物到 `01-Research-Projects/<项目>/output/tables/`：
1. **机器核验 CSV**（UTF-8 无 BOM，第 0 列为唯一 ASCII `row_id`）：用于 `paper_tools.py results import` 登记到 `results-ledger.json`，支撑正文 `{{res:id}}` 绑定与 `results verify`。
2. **排版直出表**（LaTeX `.tex` 供 `\input{}` 直接引用；中文期刊 Word 投稿可同时导出 `.rtf`/`.xlsx` 或交由排版脚本生成三线表）。

## 2. 按语言选择标准导出工具
- **Stata**：
  - 回归表：`esttab`（`estout` 包），固定星号 `star(* 0.10 ** 0.05 *** 0.01)`，LaTeX 加 `booktabs label se`，固定效应模型优先报 `r2_within` 而非总体 `r2`。
  - 平衡性检验表：`iebaltab`（`ietoolkit`）或 `orth_out`，同时报告处理/对照均值、标准差与组间差异检验 p 值（如有聚类则在表注标明）。
- **R**：
  - `fixest` 模型组：优先 `fixest::etable(..., tex = TRUE, style.tex = style.tex("aer"))`。
  - 跨模型类（`lm`/`glm`/`feols`/`ivreg` 混排）或描述/平衡表：`modelsummary::modelsummary(..., output = "output/tables/tab_main.tex")`、`modelsummary::datasummary_balance(...)`；Word 可输出 `.docx`。
- **Python**：
  - `pyfixest` 模型组：`pf.etable([m1, m2], type="tex", file_name=...)`。
  - `statsmodels`：`stargazer`；`linearmodels`：`compare(...)` 配合自定义导出，避免同一张表混排不同库的 FE 模型。

## 3. 出版级三线表核查清单（Submit Table Checklist）
- **版式**：`booktabs` 三线（`\toprule`、`\midrule`、`\bottomrule`），**无竖线**；小数位对齐且精度统一（通常 3 位或 4 位）。
- **独立可读性**：表题简洁、变量用经济含义清晰的中文或英文标签（不用原始字段名 `ln_rev_w1`），单位在变量名或表注写明。
- **底部表注（`threeparttable`）**：先写“按公式（n）估计”（各列不同时逐列写，每张表都写），再集中说明样本范围、括号内为标准误类型与聚类层级（含聚类数 G）、固定效应控制情况、显著性星号定义（`* p<0.10, ** p<0.05, *** p<0.01`）。进论文时，星号定义和括号说明只在全文第一个表注写一次，加“（下同）”。
- **交叉引用**：LaTeX 使用 `\label{tab:main}` 与 `\Cref{tab:main}`；正文 Markdown 稿件的数值全部经 `{{res:id}}` 绑定。
- **合并表**：同一问题的表优先合并。解释变量相同就横向并列（分组表头），列设定相同就纵向分 Panel A、Panel B；各 Panel 保留自己的 N 与统计量。
- **FE 模型统计量**：必报 `Observations`、聚类数（如适用）、各固定效应（`Yes/No` 行）与 `Within R²`（IV 表底必报 KP rk Wald F、有效 F 及临界值、KP rk LM 的 p 值、Hansen J 的 p 值或“恰好识别”、AR 95% 置信集；用 `Templates/causal/iv.R/.do` 直出）。
