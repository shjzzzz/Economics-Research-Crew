---
type: memory-index
writer: researcher
inject: true
updated: YYYY-MM-DD
---

# Memory 索引（记忆层入口）

> **分层读取**：L0 会话开始注入 `inject: true` 的文件（本文件与 [[rules]]，合计 ≤3 KB）；L1 按需读本表其余文件；L2 用 `kb_search.py search … --scope meta` 检索。无 hook 的平台（agy / Codex）可自行先读本文件。
> **一处一事实**：记忆层只放别处没有的事实；已有正本的内容只写 `[[链接]]`，不复制。
> **冲突优先级**：`CLAUDE.local.md` 中研究者的约定 > [[constraints]] > [[rules]] > Skill / Agent 默认。

| 文件 | 只放什么 | 不放什么（正本在哪） | writer |
|---|---|---|---|
| [[user]] | 研究者本人：阶段、技能熟练度、反馈口吻的个人差异 | 研究方向 → [[purpose]]；通用协作准则 → [[collaboration-protocol]] | researcher |
| [[rules]] | 稳定的工作习惯与工具偏好 | 写作规范 → [[style-guide]]；证据标准 → [[research-standards]]；单次纠正 → [[constraints]] | researcher |
| [[writing-rules]] | 研究者的写作与设计规则：说出长期要求时自动记入，写到相应部分时自动调出 | ERC 自带规则 → Skill 与 `.claude/rules/` | ai-append |
| [[environment]] | 本机软件、路径、系统坑 | 密钥、密码、token（lint 拦截） | ai-append |
| [[lessons]] | 可跨项目复用的已验证教训 | 单项目走不通的路径 → [[decisions]] | ai-append |
| [[submissions]] | 投稿去向、结果、审稿要点与材料位置 | 审稿意见全文 → 项目目录 | researcher |

## 已登记条目

> 一行一条：`- 双链到目标文件 — 一句话`。

## 待确认（AI 建议，等研究者处理）

> AI 的建议可在此追加：`- YYYY-MM-DD · 建议 · 目标文件 · 来源`。研究者确认后搬进目标文件并删除此行。`writer: researcher` 的文件由研究者维护。
