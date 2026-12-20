# claude-code-best-practice 审计 2026-12-20

- 范围：基线仍为 33d3e286，不前移；只看了 X @claudecode84 2026-12-19 的帖子（https://x.com/claudecode84/status/2134176849454670316）及配图，未审上游新 commit。
- 许可：MIT；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 仓库要讲清 Why / Map / Rules / Workflows：根 CLAUDE.md 写明目的，并指向按需读取的文档 | 上述帖子 | ADAPT | 根 CLAUDE.md 原来只有 Map 与命令，缺目的与 docs 指针；各加一句即可，不预载文档 | CLAUDE.md | 无（纯文字） |
| 由 skills、hooks、docs、按路径规则承载工作流与规则 | 同上 | REJECT | payload 已有 | — | 已有 |
| 各子目录放局部 CLAUDE.md | 同上 | REJECT | payload/ 下放会被装进研究库；根文件的 `<important if>` 已按条件分区 | — | 不采用 |
| 编辑后自动格式化或跑测试的仓库 hook | 同上 | REJECT | 多文件同步途中会误报；已有 repo_lint 与收尾全量测试 | — | 已有 |

- 未决：无
