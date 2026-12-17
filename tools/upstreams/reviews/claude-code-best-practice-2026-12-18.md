# claude-code-best-practice 审计 2026-12-18

- 范围：首次登记基线 `cee187ab`（`shanraisshan/claude-code-best-practice`）。
- 只借 Claude Code 原生工程设计模式，原生落地并保持 `build_platform.py` 双平台（Claude Code + `agy` CLI）兼容。

| 设计 | 结论 | 理由 | ERC 落点 |
|---|---|---|---|
| 精简常驻指令（CLAUDE.md <200 行）、仅保留极简不可妥协红线，其余下沉到路径规则与按需 Skill | ADOPT | 减少常驻噪音与教条摩擦，让模型聚焦真正底线 | `payload/.claude/ECONOMICS-RESEARCH.md`（收束 3 条最低硬红线） |
| 用 `<important if="...">` 包裹按条件生效的专项规则 | ADAPT | 在常驻文件中为写作与计量专项提供精准触发条件，降低忽略率 | `payload/.claude/ECONOMICS-RESEARCH.md` |
| Hooks 分级：确定性底线用 `ask`/`deny`，其余全部转为 `additionalContext` 智能提醒不打断；支持 `ERC_HOOK_MODE=advisory` | ADAPT | 避免频繁权限弹窗打断研究思路，同时在撞熔断前提前预警 | `payload/.claude/hooks/orchestrator_guard.py`、`session_context.py` |
| 显式 `/compact` 聚焦提示与子代理上下文隔离 | ADAPT | ERC 已有 `PreCompact` + `CHECKPOINT.md` + 7 隔离 Agent；在 `session_context.py` 补压缩恢复的聚焦引导 | `payload/.claude/hooks/session_context.py` |
| 第三方 Skill/Agent 合集、视频播客列表、赞助链接 | REJECT | 社区展示目录，非 ERC 核心机制 | — |
