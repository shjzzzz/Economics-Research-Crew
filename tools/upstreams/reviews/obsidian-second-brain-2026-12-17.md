# obsidian-second-brain 审计 2026-12-17

- 范围：v0.22.0 (34277225) → v0.22.0 (f8245927)，8 个 commit。
- 只借设计模式，原生重写。

| 设计 | 结论 | 理由 | ERC 落点 |
|---|---|---|---|
| 给“先读 `index.md`”设定体积上限，超过阈值改用索引检索 | ADAPT | 研究库积累上百篇文献后整篇读 `Meta/index.md` 会严重膨胀上下文 | `payload/.claude/scripts/wiki_lint.py`（>200 行 `index-size` 警告）、`query-wiki/SKILL.md`、`ingest-source/SKILL.md` |
| `CLAUDE_CONFIG_DIR` 插件扫描、`idle-save` 后台自动保存 | REJECT | ERC 不依赖第三方插件扫描与后台自动保存机制 | — |
