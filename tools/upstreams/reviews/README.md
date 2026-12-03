# 上游评估记录

每次审计一个上游，写一份 `<上游名>-<YYYY-MM-DD>.md`（上游名同 `tools/upstreams/<上游名>.json`）。
`check_upstreams.py mark-audited` 只在存在一份写明新基线 SHA（前 8 位）的记录时才前移基线；`verify` 检查每份记录至少有一行结论。

固定格式：

```markdown
# <上游名> 审计 <日期>

- 范围：<旧基线 SHA/标签> → <新基线 SHA/标签>，看了什么（release、commit、具体文件），没看什么
- 许可：<许可证>；只借设计模式，原生重写

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| … | commit/文件 | ADOPT / ADAPT / INSPIRE / REJECT | 功能价值、架构兼容、收益、实现与维护成本、重复程度、稳定性中起决定作用的几项 | 文件 | 测试名或 eval:<id>，无则写理由 |

- 未决：<需要研究者决定的事>
```

结论含义：ADOPT 照思路原生实现；ADAPT 改造后实现；INSPIRE 只记录思路、暂不实现；REJECT 不采用（写进清单的 explicitly_excluded）。
ADOPT/ADAPT 项须同时写进清单的 `adopted_patterns`，并在 `tests` 里给出测试锚点。
