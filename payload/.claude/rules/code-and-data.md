---
paths:
  - "01-Research-Projects/*/code/**"
  - "07-Code/**"
---

# 代码与实证路径规则（编辑分析脚本时生效）

- **原始层只读**：严禁改写 `06-Data/raw/` 与 `03-Literature/_sources/`；派生数据写入项目 `data/` 或 `06-Data/processed/`。
- **编码前查文档**：写 Python / R / Stata 代码前核实参数默认值、缺失值、singleton 与聚类选项，不凭记忆猜选项。
- **规格与结果入账**：每次估计记入 `spec-ledger.json`，报告数值记入 `results-ledger.json`（含输出文件、脚本与输入数据 SHA256）。
- **执行边界**：Stata `.do` 详注后交研究者运行；不擅自重跑未获同意的回归脚本，脚本文件名不带 `_v2`/`_final` 版本后缀。
