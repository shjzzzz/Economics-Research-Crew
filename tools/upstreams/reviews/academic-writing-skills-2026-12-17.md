# academic-writing-skills 审计 2026-12-17

- 范围：v2.1.0 (dda89236) → v2.1.2 (95f3295a)，8 个 commit（聚焦 `envelope` 预算截断与附录图表范围解析）。
- 只借设计模式，原生重写。

| 设计 | 结论 | 理由 | ERC 落点 |
|---|---|---|---|
| `envelope` 按完整记录/整行拟合剩余预算，避免在句子或占位符中间硬截断 | ADAPT | 防止局部改稿时把 `{{res:id}}` 或引文键拦腰截断 | `payload/.claude/scripts/paper_tools.py`（`_fit_whole_lines`、`scoped.truncated`） |
| 提取附录/补充材料表图范围（如 `Table S1-S3`、`Appendix Table A1-A4`），先抹去范围再扫单条避免重复 | ADAPT | 经济学实证论文附录表图多，防止范围被拆成重复单条 | `payload/.claude/scripts/paper_tools.py`（`_extract_supp_refs`、`supp_refs`） |
| 针对其 `.paper/` 专有目录与 F1 指标的特定过滤 | REJECT | ERC 使用 `01-Research-Projects/<项目>/paper/` 与实证结果账本，无对应目录 | — |
