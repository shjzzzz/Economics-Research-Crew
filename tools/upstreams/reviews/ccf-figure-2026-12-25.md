# ccf-figure 审计 2026-12-25

- 范围：首次审计 → `37f46a77`（`Deepshare-Official/CCF-Figure`）；审阅了 `README.md`、`SKILL.md`、`figure-types.md`、`prompt-template.md`、`LICENSE`。
- 许可：MIT；仓库只有文本文件。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 先判断论文类型再选图结构，禁止套用三段式 | `SKILL.md` | ADAPT | 改写为经济学结构选择表 | `scientific-visualization/references/research-framework-figure.md` | 无（纯文字参考） |
| CS/AI 论文分类与提示词全文 | `prompt-template.md` | REJECT | 学科不符 | — | 不采用 |
