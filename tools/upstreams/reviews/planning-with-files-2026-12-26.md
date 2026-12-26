# planning-with-files 审计 2026-12-26

- 范围：首次审计 → `82adfce1`（`OthmanAdi/planning-with-files`）；只看了 `skills/planning-with-files/SKILL.md`，没看其余代码。
- 许可：MIT；只借设计模式，原生重写

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 后来的决定替换旧的，不因旧规则还写在计划里就恢复 | `SKILL.md` | ADAPT | 正是换设计后误用旧程序的原因；放弃项单列一节并转为归档候选 | `CURRENT.md` 的“已放弃”、`trails.py code_candidates` | cleanup lists abandoned, duplicated, versioned and unreferenced scripts but not the live ones |
| 每次提问、每次工具调用都重新注入计划 | `SKILL.md` hooks | REJECT | 重复耗 token；ERC 只在会话开始与压缩后注入一次 | — | 不采用 |
| 三个计划文件 | `SKILL.md` | REJECT | 与 STATE.json、decisions.md、analysis-log.md 重复 | — | 不采用 |

- 未决：无
