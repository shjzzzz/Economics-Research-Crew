# get-shit-done 审计 2026-12-26

- 范围：首次审计 → `bdcaab2c`（`gsd-build/get-shit-done`）；只看了 `templates/state.md`，没看其余代码。
- 许可：MIT；只借设计模式，原生重写

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 一页状态摘要：先读、整页更新、只是摘要不是档案，限制长度 | `templates/state.md` | ADAPT | 研究项目缺一处写明“哪份现行”；上限由 100 行改为 60 行，并加机检（文件不存在、清单过时） | `Templates/current-state.md`、`orchestrator.py current`、`session_context.py` | SessionStart injects CURRENT.md and warns about listed files that are gone |
| 阶段进度条与速度统计 | `templates/state.md` | REJECT | 软件开发口径，ERC 已有 S1–S12 与 STATE.json | — | 不采用 |

- 未决：无；该仓库已归档，不再更新
