---
paths:
  - "01-Research-Projects/*/code/**"
  - "09-Code/**"
---

# 代码与实证路径提示（编辑分析脚本时生效）

- **原始层受保护**：`03-Data/raw/` 与 `02-Literature/_sources/` 不改写；派生数据可写入项目 `data/` 或 `03-Data/processed/`。
- **编码前查文档**：写 Python / R / Stata 代码前核实参数默认值、缺失值、singleton 与聚类选项，比凭记忆可靠。
- **规格与结果入账**：估计记入 `spec-ledger.json`，报告数值记入 `results-ledger.json`（含输出文件、脚本与输入数据 SHA256），便于复现与核对。
- 脚本文件名不带 `_v2`/`_final` 之类版本后缀，版本交给 git。
