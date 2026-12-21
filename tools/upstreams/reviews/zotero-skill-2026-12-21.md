# zotero-skill 审计 2026-12-21

- 范围：首次审计 → `454c5e66`（`AkaLiu/zotero-skill`）；审阅了 `README.md`、`SKILL.md`、`scripts/zotero_api.py`（前 100 行）与 `scripts/bilingual_aliases.json`。
- 许可：MIT；本机已安装到 `~/.claude/skills/zotero` 与 `~/.agents/skills/zotero`，并在 ERC 内以 Level-3 按需参考与 `[zotero]` 路由提示原生桥接现有 RAG/Wiki（`kb_search.py`、`wiki_lint.py`、`paper_tools.py cite zotero`）。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| Zotero Local API (`localhost:23119`) 只读检索、中英双语扩展、`overview`/`abstract`/`notes`/`attachments`/`pdf` 渐进式阅读工作流 | `SKILL.md`、`scripts/zotero_api.py`、`scripts/bilingual_aliases.json` | ADAPT | 纯 stdlib 只读查询与 ERC 的 `wiki_lint.py inspect --out`（防长 PDF 撑爆上下文）和 `paper_tools.py cite zotero` + `kb_search.py` 本地 RAG/Wiki 高度互补；本机版额外修复了 Windows 代理拦截 `localhost` 问题并扩充经济学/财政双语词表 | `literature-review/references/zotero-local-rag.md`、`literature-review/SKILL.md`、`ingest-source/SKILL.md`、`hooks/routing_hint.py` | 本轮按用户要求未跑全量测试 |
| 上游附带的 Claude Scholar 联动列表（`research-ideation`/`paper-self-review`/`review-response` 等） | `SKILL.md` | REJECT | 与 ERC 既有 S1–S12 流水线重复 | — | 不采用 |

- 未决：本机 Zotero Desktop 当前未运行，待用户启动 Zotero 并确认开启本地 API 后可实测检索与 5 篇论文对比。
