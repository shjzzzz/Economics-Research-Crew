# zotero-mcp 审计 2026-12-25

- 范围：首次审计 → `896282df`（`54yyyu/zotero-mcp`）；审阅了 `README.md`、`docs/for-agents.md`、`docs/cli.md` 的 Agent skill 部分，以及本机 0.17.5 版 `install-skill` 生成的 `SKILL.md`。
- 许可：MIT（`plugin/` 为 AGPL-3.0，不采用）；未复制代码或提示词。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 有 shell 时用 CLI + Skill 代替常驻 MCP | `docs/for-agents.md` | ADAPT | 复用既有 Zotero 桥接，不新增常驻说明 | `zotero-local-rag.md`、`routing_hint.py`、`docs/USAGE.md` | zotero routing hint names the optional zotero-cli read path |
| 破坏性改动前先确认 | `docs/for-agents.md` 规则节 | ADAPT | 用 hook 落实，不只靠提示 | `hooks/orchestrator_guard.py` | zotero-cli library writes and authorize-local ask |
| MCP server 与 Zotero Agent 插件 | `README.md` | REJECT | 前者占上下文，后者超出范围且为 AGPL | — | 不采用 |
