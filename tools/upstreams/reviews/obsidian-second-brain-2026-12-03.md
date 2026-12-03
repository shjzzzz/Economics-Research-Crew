# obsidian-second-brain 审计 2026-12-03

- 范围：v0.20.0 7f4ddfda → 8c74eaeb，18 个 commit。读了 #417、#420、#423、#432、#440 的说明与改动文件；对 ERC 自身做了对照检查（kb_search、wiki_lint）。
- 许可：MIT；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 检索降权已取代笔记 | #417 | ADAPT | ERC 只有行级 valid_to/retracted，没有页级取代；改为排序后移并标 stale，不删结果 | `kb_search.py` demote_stale | 见 obsidian-second-brain.json supersession-rerank |
| 跳跃题检索基准 | #440 | ADAPT | 可检验 --expand-links 是否真有用；单独计分，不混入主召回率 | `kb_search.py` eval | 见 obsidian-second-brain.json hop-retrieval-cases |
| frontmatter 解析误报修复 | #420、#423 | ADAPT | 对照后确认 ERC 有同类 bug：行尾 # 注释被当成值 | `wiki_lint.py` parse_frontmatter | 见 obsidian-second-brain.json frontmatter-trailing-comment |
| 跨会话可见 | #432 | INSPIRE | 与 run-ledger/log.md 部分重叠；要动会话开始 hook，先不做 | — | — |
| MCP v2、star/sponsor、依赖升级 | 多个 commit | REJECT | 与研究库无关或引入依赖 | — | — |
